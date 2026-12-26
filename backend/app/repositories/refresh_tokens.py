from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken, User


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(
        self, *, user_id: UUID, family_id: UUID, token_hash: bytes, expires_at: datetime
    ) -> None:
        self._session.add(
            RefreshToken(
                user_id=user_id, family_id=family_id, token_hash=token_hash, expires_at=expires_at
            )
        )

    async def get_locked(self, token_hash: bytes) -> RefreshToken | None:
        """Read a token, and make other requests with tokens of the same user wait their turn.

        Without the lock, a logout could miss a token that a refresh is adding at that moment.
        """
        # key_share=True still lets others add rows that point to this user, such as favourites.
        await self._session.execute(
            select(User.id)
            .join(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update(of=User, key_share=True)
        )
        # A second query, so that it sees what was saved while the first one waited.
        token: RefreshToken | None = await self._session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        return token

    async def revoke_family(self, family_id: UUID, *, now: datetime) -> None:
        await self._session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    async def delete_expired(self, user_id: UUID, *, now: datetime) -> None:
        await self._session.execute(
            delete(RefreshToken).where(
                RefreshToken.user_id == user_id, RefreshToken.expires_at <= now
            )
        )
