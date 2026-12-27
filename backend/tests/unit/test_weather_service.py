import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from app.cache.entries import Entry
from app.cache.store import Cached
from app.domain.errors import (
    CityNotFound,
    DomainError,
    ProviderBadResponse,
    ProviderError,
    ProviderMisconfigured,
    ProviderQuotaExceeded,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.domain.weather import (
    Condition,
    ConditionCode,
    Coordinates,
    CurrentWeather,
    Forecast,
    ForecastStep,
    Place,
    Units,
    Wind,
)
from app.services.weather import WeatherService, group_by_day

NOW = datetime(2026, 12, 26, 21, 55, tzinfo=UTC)
DUBLIN = Place("Dublin", "Leinster", "IE", Coordinates(53.3498, -6.2603))
DUBLIN_OHIO = Place("Dublin", "Ohio", "US", Coordinates(40.0992, -83.1141))


def step(
    at: datetime,
    *,
    temperature: float = 6.0,
    code: ConditionCode = "cloudy",
    is_day: bool = True,
    rain_chance: int = 0,
) -> ForecastStep:
    return ForecastStep(
        at=at,
        condition=Condition(code, f"{code} text", is_day),
        temperature=temperature,
        feels_like=temperature,
        humidity_percent=80,
        precipitation_chance_percent=rain_chance,
        wind=Wind(speed=4.0, gust=None, direction_degrees=None),
    )


def steps_from(start: datetime, count: int = 40) -> list[ForecastStep]:
    return [step(start + timedelta(hours=3 * index)) for index in range(count)]


class FakeProvider:
    """Matches the WeatherProvider protocol by having the same methods."""

    def __init__(self, places: list[Place]) -> None:
        self.places = places
        self.place_requests = 0
        self.weather_requests: list[tuple[Coordinates, Units]] = []
        self.failure: ProviderError | None = None

    async def search_places(self, text: str) -> list[Place]:
        self.place_requests += 1
        return self.places

    async def find_place(self, coordinates: Coordinates) -> Place | None:
        self.place_requests += 1
        return self.places[0] if self.places else None

    async def get_current(self, coordinates: Coordinates, units: Units) -> CurrentWeather:
        await self._request(coordinates, units)
        return CurrentWeather(
            observed_at=NOW,
            condition=Condition("rain", "light rain", is_day=False),
            temperature=8.4,
            feels_like=5.9,
            humidity_percent=87,
            pressure_hpa=1009,
            visibility_m=10000,
            wind=Wind(speed=5.1, gust=None, direction_degrees=230),
            sunrise=None,
            sunset=None,
            utc_offset_seconds=0,
            fetched_at=NOW,
        )

    async def get_forecast(self, coordinates: Coordinates, units: Units) -> Forecast:
        await self._request(coordinates, units)
        return Forecast(steps=steps_from(NOW), utc_offset_seconds=0, fetched_at=NOW)

    async def _request(self, coordinates: Coordinates, units: Units) -> None:
        self.weather_requests.append((coordinates, units))
        await asyncio.sleep(0)  # Gives other requests a turn, as the network would.
        if self.failure is not None:
            raise self.failure


class FakeCache:
    """A dictionary that matches the Cache protocol. Entries age only when a test says so."""

    def __init__(self) -> None:
        self.entries: dict[str, Any] = {}
        self.weather_is_fresh = True

    async def get[T](self, entry: Entry[T]) -> Cached[T] | None:
        if entry.key not in self.entries:
            return None
        is_fresh = self.weather_is_fresh or entry.kind not in {"current", "forecast"}
        return Cached(self.entries[entry.key], is_fresh)

    async def set[T](self, entry: Entry[T], value: T) -> None:
        self.entries[entry.key] = value


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider([DUBLIN, DUBLIN_OHIO])


@pytest.fixture
def cache() -> FakeCache:
    return FakeCache()


@pytest.fixture
def service(provider: FakeProvider, cache: FakeCache) -> WeatherService:
    return WeatherService(provider, cache)


async def test_a_city_name_uses_the_first_match(
    service: WeatherService, provider: FakeProvider
) -> None:
    report = await service.get_current("Dublin", "metric")

    assert report.place == DUBLIN
    assert provider.weather_requests == [(DUBLIN.coordinates, "metric")]


async def test_coordinates_stay_as_the_client_sent_them(
    service: WeatherService, provider: FakeProvider
) -> None:
    """The nearest named place is slightly elsewhere, but a favourite must keep matching."""
    asked = Coordinates(53.35, -6.27)

    report = await service.get_forecast(asked, "imperial")

    assert (report.place.name, report.place.coordinates) == ("Dublin", asked)
    assert provider.weather_requests == [(asked, "imperial")]


@pytest.mark.parametrize("where", ["Dublinn", Coordinates(0, -30)])
async def test_an_unknown_place_is_an_error_and_costs_no_weather_call(
    service: WeatherService, provider: FakeProvider, where: str | Coordinates
) -> None:
    provider.places = []

    for _ in range(2):
        with pytest.raises(CityNotFound):
            await service.get_current(where, "metric")

    assert provider.weather_requests == []
    assert provider.place_requests == 1  # The empty answer is remembered too.


@pytest.mark.parametrize("where", ["Dublin", DUBLIN.coordinates])
async def test_a_repeated_request_makes_no_calls(
    service: WeatherService, provider: FakeProvider, where: str | Coordinates
) -> None:
    first = await service.get_current(where, "metric")

    second = await service.get_current(where, "metric")

    assert second == first
    assert not second.is_stale
    assert (provider.place_requests, len(provider.weather_requests)) == (1, 1)


async def test_current_and_forecast_and_units_are_cached_apart(
    service: WeatherService, provider: FakeProvider
) -> None:
    for _ in range(2):
        for units in ("metric", "imperial"):
            await service.get_current("Dublin", units)
            await service.get_forecast("Dublin", units)

    assert (provider.place_requests, len(provider.weather_requests)) == (1, 4)


async def test_search_and_weather_share_the_place_lookup(
    service: WeatherService, provider: FakeProvider
) -> None:
    await service.search("Dublin")
    await service.get_current("dublin ", "metric")

    assert provider.place_requests == 1


async def test_simultaneous_requests_share_the_calls(
    service: WeatherService, provider: FakeProvider
) -> None:
    await asyncio.gather(*(service.get_current("Dublin", "metric") for _ in range(10)))

    assert (provider.place_requests, len(provider.weather_requests)) == (1, 1)


async def test_old_weather_is_replaced(
    service: WeatherService, provider: FakeProvider, cache: FakeCache
) -> None:
    await service.get_current("Dublin", "metric")
    cache.weather_is_fresh = False

    report = await service.get_current("Dublin", "metric")

    assert not report.is_stale
    assert len(provider.weather_requests) == 2


@pytest.mark.parametrize(
    "failure",
    [
        ProviderTimeout,
        ProviderUnavailable,
        ProviderBadResponse,
        ProviderQuotaExceeded,
        ProviderMisconfigured,
    ],
)
async def test_old_weather_is_better_than_an_error(
    service: WeatherService,
    provider: FakeProvider,
    cache: FakeCache,
    failure: type[ProviderError],
) -> None:
    current = await service.get_current("Dublin", "metric")
    await service.get_forecast("Dublin", "metric")
    cache.weather_is_fresh = False
    provider.failure = failure()

    stale = await service.get_current("Dublin", "metric")

    assert stale.is_stale
    assert stale.weather == current.weather
    assert (await service.get_forecast("Dublin", "metric")).is_stale


async def test_without_old_weather_the_failure_is_reported(
    service: WeatherService, provider: FakeProvider
) -> None:
    await service.get_current("Dublin", "metric")
    provider.failure = ProviderTimeout()

    with pytest.raises(DomainError) as error:
        await service.get_current("Dublin", "imperial")

    assert isinstance(error.value, ProviderTimeout)


def test_steps_are_grouped_into_five_days() -> None:
    days = group_by_day(steps_from(datetime(2026, 12, 26, 21, tzinfo=UTC)), utc_offset_seconds=0)

    assert [day.date for day in days] == [date(2026, 12, 26) + timedelta(n) for n in range(5)]
    assert [len(day.steps) for day in days] == [1, 8, 8, 8, 8]
    assert [day.is_partial for day in days] == [True, False, False, False, False]


def test_a_day_begins_at_midnight_in_the_city_not_in_utc() -> None:
    """21:00 UTC on the 26th is already 06:00 on the 27th in Tokyo."""
    days = group_by_day(
        steps_from(datetime(2026, 12, 26, 21, tzinfo=UTC), count=1), utc_offset_seconds=9 * 3600
    )

    assert [day.date for day in days] == [date(2026, 12, 27)]


def test_a_day_summarises_its_steps() -> None:
    start = datetime(2026, 12, 27, tzinfo=UTC)
    [day] = group_by_day(
        [
            step(start, temperature=2.0, code="clear", is_day=False, rain_chance=0),
            step(
                start + timedelta(hours=3),
                temperature=-1.5,
                code="rain",
                is_day=False,
                rain_chance=80,
            ),
            step(start + timedelta(hours=6), temperature=7.0, code="rain"),
        ],
        utc_offset_seconds=0,
    )

    assert (day.temperature_min, day.temperature_max) == (-1.5, 7.0)
    assert day.precipitation_chance_percent == 80
    # A whole day is shown with the daytime icon.
    assert day.condition == Condition("rain", "rain text", is_day=True)


def test_coordinates_are_rounded_and_never_minus_zero() -> None:
    assert Coordinates(53.34976, -6.26027) == Coordinates(53.3498, -6.2603)
    # Greenwich and the equator would otherwise have two keys in the cache.
    assert str(Coordinates(-0.00001, -0.00001)) == "0.0, 0.0"
