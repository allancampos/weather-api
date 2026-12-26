from collections import Counter
from collections.abc import Callable, Coroutine, Sequence
from dataclasses import replace
from datetime import timedelta
from itertools import groupby
from typing import Any

import structlog

from app.cache.entries import (
    Entry,
    current_entry,
    forecast_entry,
    place_name_entry,
    search_entry,
)
from app.cache.store import Cache, Cached
from app.core.single_flight import SingleFlight
from app.domain.errors import CityNotFound, ProviderError
from app.domain.weather import (
    Condition,
    Coordinates,
    CurrentWeather,
    DailyForecast,
    ForecastDay,
    ForecastStep,
    Place,
    Units,
    WeatherReport,
)
from app.providers.weather import WeatherProvider

FORECAST_DAYS = 5
STEPS_PER_DAY = 8

logger = structlog.get_logger(__name__)


class WeatherService:
    """One object serves the whole application, so that simultaneous requests can share work."""

    def __init__(self, provider: WeatherProvider, cache: Cache) -> None:
        self._provider = provider
        self._cache = cache
        self._flights = SingleFlight()

    async def search(self, city: str) -> list[Place]:
        found = await self._look_up(search_entry(city), lambda: self._provider.search_places(city))
        return found.value

    async def get_current(
        self, where: str | Coordinates, units: Units
    ) -> WeatherReport[CurrentWeather]:
        return await self.get_current_at(await self._resolve(where), units)

    async def get_current_at(self, place: Place, units: Units) -> WeatherReport[CurrentWeather]:
        """For a place that is known already, which saves looking up its name."""
        found = await self._look_up(
            current_entry(place.coordinates, units),
            lambda: self._provider.get_current(place.coordinates, units),
        )
        return WeatherReport(place, found.value, is_stale=not found.is_fresh)

    async def get_forecast(
        self, where: str | Coordinates, units: Units
    ) -> WeatherReport[DailyForecast]:
        place = await self._resolve(where)
        found = await self._look_up(
            forecast_entry(place.coordinates, units),
            lambda: self._provider.get_forecast(place.coordinates, units),
        )
        forecast = found.value
        daily = DailyForecast(
            days=group_by_day(forecast.steps, forecast.utc_offset_seconds),
            utc_offset_seconds=forecast.utc_offset_seconds,
            fetched_at=forecast.fetched_at,
        )
        return WeatherReport(place, daily, is_stale=not found.is_fresh)

    async def _resolve(self, where: str | Coordinates) -> Place:
        if isinstance(where, str):
            matches = await self.search(where)
            if not matches:
                raise CityNotFound(where)
            return matches[0]
        found = await self._look_up(
            place_name_entry(where), lambda: self._provider.find_place(where)
        )
        nearest = found.value
        if nearest is None:
            raise CityNotFound(str(where))
        # Keep the coordinates that were asked for: clients use them to recognise a place.
        return replace(nearest, coordinates=where)

    async def _look_up[T](
        self, entry: Entry[T], fetch: Callable[[], Coroutine[Any, Any, T]]
    ) -> Cached[T]:
        """From the cache, or else from the provider. This pattern is called cache-aside.

        Reading the cache is part of the shared work. A request that comes just after another one
        has finished then finds the new entry, instead of calling the provider again.
        """
        return await self._flights.run(entry.key, lambda: self._read_through(entry, fetch))

    async def _read_through[T](
        self, entry: Entry[T], fetch: Callable[[], Coroutine[Any, Any, T]]
    ) -> Cached[T]:
        cached = await self._cache.get(entry)
        if cached is not None and cached.is_fresh:
            logger.debug("cache_hit", kind=entry.kind)
            return cached
        logger.debug("cache_miss", kind=entry.kind)
        try:
            value = await fetch()
        except ProviderError as error:
            if cached is None:
                raise
            logger.warning("stale_weather_served", kind=entry.kind, error=type(error).__name__)
            return cached
        await self._cache.set(entry, value)
        return Cached(value, is_fresh=True)


def group_by_day(steps: Sequence[ForecastStep], utc_offset_seconds: int) -> list[ForecastDay]:
    """The first five dates, as the calendar reads in the city itself."""
    offset = timedelta(seconds=utc_offset_seconds)
    days = []
    # groupby joins neighbours only, which is enough because the steps are in time order.
    for date, group in groupby(steps, key=lambda step: (step.at + offset).date()):
        of_day = list(group)
        days.append(
            ForecastDay(
                date=date,
                is_partial=len(of_day) < STEPS_PER_DAY,
                condition=main_condition(of_day),
                temperature_min=min(step.temperature for step in of_day),
                temperature_max=max(step.temperature for step in of_day),
                precipitation_chance_percent=max(
                    step.precipitation_chance_percent for step in of_day
                ),
                steps=of_day,
            )
        )
    return days[:FORECAST_DAYS]


def main_condition(steps: Sequence[ForecastStep]) -> Condition:
    """The most frequent condition, always with the daytime icon."""
    [(code, _)] = Counter(step.condition.code for step in steps).most_common(1)
    first = next(step.condition for step in steps if step.condition.code == code)
    return replace(first, is_day=True)
