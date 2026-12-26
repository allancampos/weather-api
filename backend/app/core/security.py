"""Password hashes, and the two kinds of token."""

import hashlib
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from anyio import CapacityLimiter, to_thread
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.domain.errors import NotAuthenticated

ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
JWT_ALGORITHM = "HS256"

# The second recommended setting of RFC 9106. Every guess costs an attacker this much too.
ARGON2_MEMORY_KIB = 64 * 1024
ARGON2_ROUNDS = 3
ARGON2_THREADS = 4
# Each hash needs 64 MB for a moment, so many logins at once could use up the server's memory.
HASHES_AT_ONCE = 2


@dataclass(frozen=True, slots=True)
class PasswordCheck:
    matches: bool
    # Set when the stored hash was made with older settings and should be replaced by this one.
    new_hash: str | None = None


class PasswordHasher:
    """Hashing is slow on purpose, so it runs in a thread and other requests carry on."""

    def __init__(self) -> None:
        self._argon2 = PasswordHash(
            [
                Argon2Hasher(
                    time_cost=ARGON2_ROUNDS,
                    memory_cost=ARGON2_MEMORY_KIB,
                    parallelism=ARGON2_THREADS,
                )
            ]
        )
        self._limiter = CapacityLimiter(HASHES_AT_ONCE)
        self._nobodys_hash = self._argon2.hash(secrets.token_urlsafe())

    async def hash(self, password: str) -> str:
        return await to_thread.run_sync(
            self._argon2.hash, _normalize(password), limiter=self._limiter
        )

    async def verify(self, password: str, password_hash: str | None) -> PasswordCheck:
        """Without a hash the answer is no, but it takes as long as with one."""
        matches, new_hash = await to_thread.run_sync(
            self._argon2.verify_and_update,
            _normalize(password),
            password_hash or self._nobodys_hash,
            limiter=self._limiter,
        )
        if password_hash is None:
            return PasswordCheck(matches=False)
        return PasswordCheck(matches, new_hash)


def _normalize(password: str) -> str:
    # The same letter can be stored in two ways. Which one is sent depends on the device.
    return unicodedata.normalize("NFC", password)


class AccessTokens:
    """Signed, not encrypted: clients can read a token but cannot change it."""

    def __init__(self, secret: str) -> None:
        self._secret = secret

    def create(self, user_id: UUID) -> str:
        now = datetime.now(UTC)
        claims = {"sub": str(user_id), "iat": now, "exp": now + ACCESS_TOKEN_LIFETIME}
        return jwt.encode(claims, self._secret, algorithm=JWT_ALGORITHM)

    def read(self, token: str) -> UUID:
        """The user it was made for."""
        try:
            claims = jwt.decode(
                token,
                self._secret,
                # Never taken from the token itself, which could name a weaker algorithm or none.
                algorithms=[JWT_ALGORITHM],
                options={"require": ["exp", "sub"]},
            )
            return UUID(claims["sub"])
        except (jwt.InvalidTokenError, ValueError) as error:
            raise NotAuthenticated from error


def create_refresh_token() -> str:
    """256 random bits. It means nothing by itself: PostgreSQL knows whose it is."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> bytes:
    # A fast hash is enough here, because nobody can guess 256 random bits.
    return hashlib.sha256(token.encode()).digest()
