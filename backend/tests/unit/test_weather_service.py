from datetime import UTC, date, datetime, timedelta

import pytest

from app.domain.errors import CityNotFound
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
        self.weather_requests: list[tuple[Coordinates, Units]] = []

    async def search_places(self, text: str) -> list[Place]:
        return self.places

    async def find_place(self, coordinates: Coordinates) -> Place | None:
        return self.places[0] if self.places else None

    async def get_current(self, coordinates: Coordinates, units: Units) -> CurrentWeather:
        self.weather_requests.append((coordinates, units))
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
        self.weather_requests.append((coordinates, units))
        return Forecast(steps=steps_from(NOW), utc_offset_seconds=0, fetched_at=NOW)


async def test_a_city_name_uses_the_first_match() -> None:
    provider = FakeProvider([DUBLIN, DUBLIN_OHIO])

    place, _ = await WeatherService(provider).get_current("Dublin", "metric")

    assert place == DUBLIN
    assert provider.weather_requests == [(DUBLIN.coordinates, "metric")]


async def test_coordinates_stay_as_the_client_sent_them() -> None:
    """The nearest named place is slightly elsewhere, but a favourite must keep matching."""
    asked = Coordinates(53.35, -6.27)
    provider = FakeProvider([DUBLIN])

    place, _ = await WeatherService(provider).get_forecast(asked, "imperial")

    assert (place.name, place.coordinates) == ("Dublin", asked)
    assert provider.weather_requests == [(asked, "imperial")]


@pytest.mark.parametrize("where", ["Dublinn", Coordinates(0, -30)])
async def test_an_unknown_place_is_an_error_and_costs_no_weather_call(
    where: str | Coordinates,
) -> None:
    provider = FakeProvider([])

    with pytest.raises(CityNotFound):
        await WeatherService(provider).get_current(where, "metric")

    assert provider.weather_requests == []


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
    assert str(Coordinates(-0.00001, 0).latitude) == "0.0"
