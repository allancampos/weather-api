from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.weather import Place
from app.models import FavouriteCity
from app.models.place import place_values


class FavouriteRepository:
    """Every query names the user, so nobody can reach the favourites of someone else."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self, user_id: UUID) -> Sequence[FavouriteCity]:
        """In the order they were added, because the IDs start with the time."""
        favourites = await self._session.scalars(
            select(FavouriteCity).where(FavouriteCity.user_id == user_id).order_by(FavouriteCity.id)
        )
        return favourites.all()

    async def count(self, user_id: UUID) -> int:
        statement = (
            select(func.count()).select_from(FavouriteCity).where(FavouriteCity.user_id == user_id)
        )
        return await self._session.scalar(statement) or 0

    async def add(self, user_id: UUID, place: Place) -> FavouriteCity | None:
        """The new favourite, or None when the user has this place already."""
        statement = (
            insert(FavouriteCity)
            .values(user_id=user_id, **place_values(place))
            .on_conflict_do_nothing(
                index_elements=[
                    FavouriteCity.user_id,
                    FavouriteCity.latitude,
                    FavouriteCity.longitude,
                ]
            )
            .returning(FavouriteCity)
        )
        favourite: FavouriteCity | None = await self._session.scalar(statement)
        return favourite

    async def remove(self, user_id: UUID, favourite_id: UUID) -> bool:
        """False when the user has no such favourite."""
        removed = await self._session.scalar(
            delete(FavouriteCity)
            .where(FavouriteCity.id == favourite_id, FavouriteCity.user_id == user_id)
            .returning(FavouriteCity.id)
        )
        return removed is not None
