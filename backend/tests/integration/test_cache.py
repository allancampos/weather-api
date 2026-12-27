"""The cache against a real Redis."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from redis.asyncio import Redis
from structlog.testing import capture_logs

from app.cache.client import OptionalRedis
from app.cache.entries import (
    Entry,
    current_entry,
    forecast_entry,
    place_name_entry,
    search_entry,
)
from app.cache.store import RedisCache
from app.domain.weather import (
    Condition,
    Coordinates,
    CurrentWeather,
    Forecast,
    ForecastStep,
    Place,
    Wind,
)

NOW = datetime(2026, 12, 26, 21, 55, tzinfo=UTC)
DUBLIN = Place("Dublin", "Leinster", "IE", Coordinates(53.3498, -6.2603))
RAIN = Condition("rain", "light rain", is_day=False)
WIND = Wind(speed=5.1, gust=None, direction_degrees=230)
WEATHER = CurrentWeather(
    observed_at=NOW,
    condition=RAIN,
    temperature=8.4,
    feels_like=5.9,
    humidity_percent=87,
    pressure_hpa=1009,
    visibility_m=None,
    wind=WIND,
    sunrise=NOW,
    sunset=None,
    utc_offset_seconds=0,
    fetched_at=NOW,
)
FORECAST = Forecast(
    steps=[ForecastStep(NOW, RAIN, 8.4, 5.9, 87, 35, WIND)], utc_offset_seconds=0, fetched_at=NOW
)
CURRENT = current_entry(DUBLIN.coordinates, "metric")


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def cache(redis: Redis, clock: Clock) -> RedisCache:
    return RedisCache(OptionalRedis(redis), clock=clock)


@pytest.mark.parametrize(
    ("entry", "value"),
    [
        (CURRENT, WEATHER),
        (forecast_entry(DUBLIN.coordinates, "metric"), FORECAST),
        (search_entry("Dublin"), [DUBLIN]),
        (search_entry("Dublinn"), []),
        (place_name_entry(DUBLIN.coordinates), DUBLIN),
        (place_name_entry(Coordinates(0, -30)), None),
    ],
    ids=["current", "forecast", "search", "no match", "place", "no place"],
)
async def test_a_stored_value_comes_back_equal(
    cache: RedisCache, entry: Entry[Any], value: object
) -> None:
    assert await cache.get(entry) is None

    await cache.set(entry, value)

    cached = await cache.get(entry)
    assert cached is not None
    assert cached.value == value
    assert cached.is_fresh


@pytest.mark.parametrize(
    ("entry", "minutes"),
    [(CURRENT, 10), (forecast_entry(DUBLIN.coordinates, "metric"), 30)],
    ids=["current", "forecast"],
)
async def test_weather_stops_being_fresh(
    cache: RedisCache, clock: Clock, entry: Entry[Any], minutes: int
) -> None:
    await cache.set(entry, WEATHER if minutes == 10 else FORECAST)

    clock.now = NOW + timedelta(minutes=minutes, seconds=-1)
    before = await cache.get(entry)
    clock.now = NOW + timedelta(minutes=minutes)
    after = await cache.get(entry)

    assert before is not None
    assert before.is_fresh
    assert after is not None
    assert not after.is_fresh


@pytest.mark.parametrize(
    ("entry", "value", "kept_for"),
    [
        (CURRENT, WEATHER, timedelta(hours=1)),
        (forecast_entry(DUBLIN.coordinates, "metric"), FORECAST, timedelta(hours=3)),
        (search_entry("Dublin"), [DUBLIN], timedelta(days=30)),
        (search_entry("Dublinn"), [], timedelta(minutes=10)),
        (place_name_entry(DUBLIN.coordinates), DUBLIN, timedelta(days=30)),
        (place_name_entry(Coordinates(0, -30)), None, timedelta(minutes=10)),
    ],
    ids=["current", "forecast", "search", "no match", "place", "no place"],
)
async def test_redis_deletes_each_entry_by_itself(
    cache: RedisCache, redis: Redis, entry: Entry[Any], value: object, kept_for: timedelta
) -> None:
    await cache.set(entry, value)

    seconds_left = await redis.ttl(entry.key)

    assert kept_for.total_seconds() - 5 <= seconds_left <= kept_for.total_seconds()


async def test_a_miss_is_not_reported_as_a_problem(cache: RedisCache) -> None:
    with capture_logs() as logs:
        assert await cache.get(CURRENT) is None

    assert logs == []


@pytest.mark.parametrize("stored", ["not json", "{}", '{"stored_at": "2026-12-26T21:55:00Z"}'])
async def test_an_entry_that_cannot_be_read_is_a_miss(
    cache: RedisCache, redis: Redis, stored: str
) -> None:
    await redis.set(CURRENT.key, stored)

    with capture_logs() as logs:
        assert await cache.get(CURRENT) is None

    # The key would say which place someone looked up.
    assert [log["event"] for log in logs] == ["cache_entry_unreadable"]
    assert "53.3498" not in str(logs)
