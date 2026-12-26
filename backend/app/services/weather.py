from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from itertools import groupby

from app.domain.errors import CityNotFound
from app.domain.weather import (
    Condition,
    Coordinates,
    CurrentWeather,
    DailyForecast,
    ForecastDay,
    ForecastStep,
    Place,
    Units,
)
from app.providers.weather import WeatherProvider

FORECAST_DAYS = 5
STEPS_PER_DAY = 8


class WeatherService:
    def __init__(self, provider: WeatherProvider) -> None:
        self._provider = provider

    async def search(self, city: str) -> list[Place]:
        return await self._provider.search_places(city)

    async def get_current(
        self, where: str | Coordinates, units: Units
    ) -> tuple[Place, CurrentWeather]:
        place = await self._resolve(where)
        return place, await self._provider.get_current(place.coordinates, units)

    async def get_forecast(
        self, where: str | Coordinates, units: Units
    ) -> tuple[Place, DailyForecast]:
        place = await self._resolve(where)
        forecast = await self._provider.get_forecast(place.coordinates, units)
        return place, DailyForecast(
            days=group_by_day(forecast.steps, forecast.utc_offset_seconds),
            utc_offset_seconds=forecast.utc_offset_seconds,
            fetched_at=forecast.fetched_at,
        )

    async def _resolve(self, where: str | Coordinates) -> Place:
        if isinstance(where, str):
            matches = await self._provider.search_places(where)
            if not matches:
                raise CityNotFound(where)
            return matches[0]
        nearest = await self._provider.find_place(where)
        if nearest is None:
            raise CityNotFound(str(where))
        # Keep the coordinates that were asked for: clients use them to recognise a place.
        return replace(nearest, coordinates=where)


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
