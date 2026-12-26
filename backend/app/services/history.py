from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog

from app.domain.errors import ProviderError
from app.domain.history import HistoryPosition
from app.domain.weather import CurrentWeather, Place
from app.models import WeatherSearchHistory
from app.repositories.history import HistoryRepository
from app.repositories.users import UserRepository
from app.services.weather import WeatherService

# Picking the same place again within this time moves its entry to the top.
REPEAT_WINDOW = timedelta(minutes=10)

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class HistoryPage:
    entries: Sequence[WeatherSearchHistory]
    # None on the last page.
    next_position: HistoryPosition | None


@dataclass(frozen=True, slots=True)
class RecordedSearch:
    entry: WeatherSearchHistory
    is_new: bool


class HistoryService:
    def __init__(
        self,
        history: HistoryRepository,
        users: UserRepository,
        weather: WeatherService,
        *,
        release_connection: Callable[[], Awaitable[None]],
    ) -> None:
        self._history = history
        self._users = users
        self._weather = weather
        self._release_connection = release_connection

    async def read(
        self, user_id: UUID, *, after: HistoryPosition | None, limit: int
    ) -> HistoryPage:
        # One more than the page needs, to find out whether another page follows.
        entries = await self._history.list(user_id, after=after, limit=limit + 1)
        page = entries[:limit]
        has_more = len(entries) > limit
        return HistoryPage(
            entries=page,
            next_position=HistoryPosition(page[-1].searched_at, page[-1].id) if has_more else None,
        )

    async def record(self, user_id: UUID, *, query: str, place: Place) -> RecordedSearch:
        # OpenWeather can take seconds to answer. Checking the access token used a database
        # connection, and other requests may need it in the meantime.
        await self._release_connection()
        weather = await self._get_weather(place)
        # Without the lock, a double click could add the same search twice.
        await self._users.lock(user_id)
        now = datetime.now(UTC)
        recent = await self._history.find_since(user_id, place.coordinates, now - REPEAT_WINDOW)
        entry = await self._history.save(
            recent, user_id=user_id, query=query, place=place, weather=weather, searched_at=now
        )
        return RecordedSearch(entry, is_new=recent is None)

    async def _get_weather(self, place: Place) -> CurrentWeather | None:
        """The search is worth keeping without its weather, so a failure is not an error here."""
        try:
            report = await self._weather.get_current_at(place, "metric")
        except ProviderError as error:
            logger.warning("search_recorded_without_weather", error=type(error).__name__)
            return None
        return report.weather
