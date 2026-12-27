from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

import structlog

from app.core.rate_limit import RateLimiter
from app.core.security import (
    ACCESS_TOKEN_LIFETIME,
    AccessTokens,
    PasswordHasher,
    create_refresh_token,
    hash_refresh_token,
)
from app.domain.auth import Tokens
from app.domain.errors import (
    EmailTaken,
    InvalidCredentials,
    InvalidRefreshToken,
    NotAuthenticated,
    RateLimited,
)
from app.models import User
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository

REFRESH_TOKEN_LIFETIME = timedelta(days=14)
# Two open tabs can send the same token at almost the same moment. That is not theft.
REUSE_GRACE = timedelta(seconds=10)

logger = structlog.get_logger(__name__)


class AuthService:
    """Accounts and sessions.

    One login starts a session, which is a family of refresh tokens: each refresh replaces the
    token with a new one of the same family.
    """

    def __init__(
        self,
        users: UserRepository,
        refresh_tokens: RefreshTokenRepository,
        *,
        passwords: PasswordHasher,
        access_tokens: AccessTokens,
        login_limiter: RateLimiter,
        save_now: Callable[[], Awaitable[None]],
    ) -> None:
        self._users = users
        self._refresh_tokens = refresh_tokens
        self._passwords = passwords
        self._access_tokens = access_tokens
        self._login_limiter = login_limiter
        self._save_now = save_now

    async def register(self, email: str, password: str) -> User:
        password_hash = await self._passwords.hash(password)
        user = await self._users.add(email=email, password_hash=password_hash)
        if user is None:
            raise EmailTaken
        return user

    async def log_in(self, email: str, password: str, *, address: str) -> Tokens:
        # With the address in the key, a stranger cannot lock the owner out of an account.
        if wait := await self._login_limiter.take(f"{address}:{email}"):
            raise RateLimited(wait)
        user = await self._users.get_by_email(email)
        # A commit gives the database connection back. Passwords are checked two at a time, and
        # everyone who waits would otherwise keep a connection that other requests need.
        await self._save_now()
        # Checked even without a user, so that the time taken does not reveal which emails exist.
        check = await self._passwords.verify(password, user.password_hash if user else None)
        if user is None or not check.matches:
            raise InvalidCredentials
        if check.new_hash:
            user.password_hash = check.new_hash
        now = datetime.now(UTC)
        await self._refresh_tokens.delete_expired(user.id, now=now)
        return self._issue_tokens(user.id, family_id=uuid7(), now=now)

    async def refresh(self, refresh_token: str) -> Tokens:
        token = await self._refresh_tokens.get_locked(hash_refresh_token(refresh_token))
        now = datetime.now(UTC)
        if token is None or token.revoked_at or token.expires_at <= now:
            raise InvalidRefreshToken
        if token.replaced_at and now - token.replaced_at > REUSE_GRACE:
            # Two parties hold this token, and we cannot tell which one is the thief.
            await self._refresh_tokens.revoke_family(token.family_id, now=now)
            # The error below rolls the request back, which would undo the line above.
            await self._save_now()
            logger.warning(
                "refresh_token_reused", user_id=str(token.user_id), family_id=str(token.family_id)
            )
            raise InvalidRefreshToken
        # The first use counts. Otherwise a token could be kept alive by using it again.
        token.replaced_at = token.replaced_at or now
        return self._issue_tokens(token.user_id, family_id=token.family_id, now=now)

    async def log_out(self, refresh_token: str) -> None:
        """An unknown token is not an error: the client is logged out either way."""
        token = await self._refresh_tokens.get_locked(hash_refresh_token(refresh_token))
        if token:
            await self._refresh_tokens.revoke_family(token.family_id, now=datetime.now(UTC))

    async def get_user(self, access_token: str) -> User:
        user = await self._users.get(self._access_tokens.read(access_token))
        if user is None:  # Deleted after the token was made.
            raise NotAuthenticated
        return user

    def _issue_tokens(self, user_id: UUID, *, family_id: UUID, now: datetime) -> Tokens:
        refresh_token = create_refresh_token()
        self._refresh_tokens.add(
            user_id=user_id,
            family_id=family_id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=now + REFRESH_TOKEN_LIFETIME,
        )
        return Tokens(
            access_token=self._access_tokens.create(user_id),
            access_lifetime=ACCESS_TOKEN_LIFETIME,
            refresh_token=refresh_token,
            refresh_lifetime=REFRESH_TOKEN_LIFETIME,
        )
