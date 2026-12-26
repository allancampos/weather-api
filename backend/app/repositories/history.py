from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.history import HistoryPosition
from app.domain.weather import Coordinates, CurrentWeather, Place
from app.models import WeatherSearchHistory
from app.models.place import coordinate_values, place_values


class HistoryRepository:
    """Every query names the user, so nobody can reach the history of someone else."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self, user_id: UUID, *, after: HistoryPosition | None, limit: int
    ) -> Sequence[WeatherSearchHistory]:
        """Newest first. The index has this order, so a late page is as fast as the first."""
        statement = (
            select(WeatherSearchHistory)
            .where(WeatherSearchHistory.user_id == user_id)
            .order_by(WeatherSearchHistory.searched_at.desc(), WeatherSearchHistory.id.desc())
            .limit(limit)
        )
        if after is not None:
            # PostgreSQL compares the times first, and the IDs only when the times are equal.
            position = tuple_(WeatherSearchHistory.searched_at, WeatherSearchHistory.id)
            statement = statement.where(position < (after.searched_at, after.id))
        return (await self._session.scalars(statement)).all()

    async def find_since(
        self, user_id: UUID, coordinates: Coordinates, since: datetime
    ) -> WeatherSearchHistory | None:
        """The user's latest search for this place, if it was later than `since`."""
        entry: WeatherSearchHistory | None = await self._session.scalar(
            select(WeatherSearchHistory)
            .where(
                WeatherSearchHistory.user_id == user_id, WeatherSearchHistory.searched_at > since
            )
            .filter_by(**coordinate_values(coordinates))
            .order_by(WeatherSearchHistory.searched_at.desc())
            .limit(1)
        )
        return entry

    async def save(
        self,
        entry: WeatherSearchHistory | None,
        *,
        user_id: UUID,
        query: str,
        place: Place,
        weather: CurrentWeather | None,
        searched_at: datetime,
    ) -> WeatherSearchHistory:
        """Update the entry, or add a new one when it is None."""
        if entry is None:
            entry = WeatherSearchHistory(user_id=user_id, **place_values(place))
            self._session.add(entry)
        entry.query = query
        entry.searched_at = searched_at
        entry.temperature_celsius = Decimal(str(round(weather.temperature, 1))) if weather else None
        entry.condition_code = weather.condition.code if weather else None
        await self._session.flush()
        return entry
