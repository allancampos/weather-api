from datetime import UTC, datetime

import pytest

from app.domain.weather import Condition, ConditionCode, Coordinates, Place
from app.providers.openweather.mapper import to_condition, to_current, to_forecast, to_place
from app.providers.openweather.payloads import (
    ConditionPayload,
    CurrentPayload,
    ForecastPayload,
    PlacePayload,
)
from tests.openweather import DUBLIN, current_payload, forecast_payload, step_payload

NOW = datetime(2026, 12, 26, 21, 55, tzinfo=UTC)


def current(**changes: object) -> CurrentPayload:
    return CurrentPayload.model_validate(current_payload(**changes))


def test_place_uses_our_names_and_rounds_coordinates() -> None:
    assert to_place(PlacePayload.model_validate(DUBLIN)) == Place(
        name="Dublin",
        state="Leinster",
        country_code="IE",
        coordinates=Coordinates(53.3498, -6.2603),
    )


def test_place_without_a_state() -> None:
    payload = {key: value for key, value in DUBLIN.items() if key != "state"}

    assert to_place(PlacePayload.model_validate(payload)).state is None


def test_current_weather_keeps_values_and_converts_times() -> None:
    weather = to_current(current(), fetched_at=NOW)

    assert weather.temperature == 8.4
    assert weather.feels_like == 5.9
    assert weather.humidity_percent == 87
    assert weather.pressure_hpa == 1009
    assert weather.visibility_m == 10000
    assert (weather.wind.speed, weather.wind.gust, weather.wind.direction_degrees) == (
        5.1,
        9.3,
        230,
    )
    assert weather.observed_at == datetime(2026, 12, 26, 21, 50, tzinfo=UTC)
    assert weather.sunrise == datetime(2026, 12, 26, 8, 39, tzinfo=UTC)
    assert weather.sunset == datetime(2026, 12, 26, 16, 11, tzinfo=UTC)
    assert weather.fetched_at == NOW


def test_measurements_that_openweather_leaves_out_become_none() -> None:
    payload = current_payload(wind={"speed": 0.5}, sys={})
    del payload["visibility"]

    weather = to_current(CurrentPayload.model_validate(payload), fetched_at=NOW)

    assert weather.visibility_m is None
    assert weather.wind.gust is None
    assert weather.wind.direction_degrees is None
    assert (weather.sunrise, weather.sunset) == (None, None)


def test_a_zero_sunrise_means_the_sun_does_not_rise() -> None:
    weather = to_current(current(sys={"sunrise": 0, "sunset": 0}), fetched_at=NOW)

    assert (weather.sunrise, weather.sunset) == (None, None)


@pytest.mark.parametrize(
    ("condition_id", "code"),
    [
        (200, "thunderstorm"),
        (321, "drizzle"),
        (500, "rain"),
        (511, "sleet"),
        (531, "rain"),
        (600, "snow"),
        (616, "sleet"),
        (622, "snow"),
        (701, "fog"),
        (711, "haze"),
        (741, "fog"),
        (762, "dust"),
        (771, "squall"),
        (781, "tornado"),
        (800, "clear"),
        (802, "partly_cloudy"),
        (803, "cloudy"),
    ],
)
def test_condition_ids_become_our_codes(condition_id: int, code: ConditionCode) -> None:
    payload = ConditionPayload(id=condition_id, description="any", icon="01d")

    assert to_condition(payload) == Condition(code=code, description="any", is_day=True)


def test_an_unknown_condition_is_an_error_not_a_guess() -> None:
    with pytest.raises(ValueError, match="999"):
        to_condition(ConditionPayload(id=999, description="?", icon="01d"))


def test_night_comes_from_the_icon() -> None:
    payload = ConditionPayload(id=800, description="clear sky", icon="01n")

    assert to_condition(payload).is_day is False


def test_the_first_condition_is_the_main_one() -> None:
    rain, fog = (
        {"id": 500, "description": "light rain", "icon": "10d"},
        {"id": 741, "description": "fog", "icon": "50d"},
    )

    assert to_current(current(weather=[rain, fog]), fetched_at=NOW).condition.code == "rain"


@pytest.mark.parametrize(("chance", "percent"), [(0, 0), (0.29, 29), (1, 100)])
def test_the_chance_of_rain_is_a_whole_percentage(chance: float, percent: int) -> None:
    payload = ForecastPayload.model_validate(forecast_payload([step_payload(NOW, pop=chance)]))

    [step] = to_forecast(payload, fetched_at=NOW).steps

    assert step.precipitation_chance_percent == percent


def test_forecast_steps_and_offset() -> None:
    at = datetime(2026, 12, 27, 12, tzinfo=UTC)
    payload = ForecastPayload.model_validate(
        forecast_payload([step_payload(at, pop=0.35)], timezone=-18000)
    )

    forecast = to_forecast(payload, fetched_at=NOW)

    assert forecast.utc_offset_seconds == -18000
    [step] = forecast.steps
    assert (step.at, step.temperature, step.feels_like) == (at, 6.0, 3.0)
    assert (step.humidity_percent, step.precipitation_chance_percent) == (80, 35)
    assert step.condition.code == "cloudy"
