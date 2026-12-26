from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, email: str, password_hash: str) -> User | None:
        """The new user, or None when the email is taken.

        PostgreSQL decides. Looking first and inserting afterwards would let two simultaneous
        registrations both find the email free.
        """
        statement = (
            insert(User)
            .values(email=email, password_hash=password_hash)
            .on_conflict_do_nothing(index_elements=[User.email])
            .returning(User)
        )
        user: User | None = await self._session.scalar(statement)
        return user

    async def get(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def lock(self, user_id: UUID) -> None:
        """Make other requests that lock this user wait until this one is saved.

        Use it to check something about the user's rows and then change them. Without the lock, two
        requests could both pass the check.
        """
        # key_share=True: rows that point to this user can still be added without the lock.
        await self._session.execute(
            select(User.id).where(User.id == user_id).with_for_update(key_share=True)
        )

    async def get_by_email(self, email: str) -> User | None:
        user: User | None = await self._session.scalar(select(User).where(User.email == email))
        return user
