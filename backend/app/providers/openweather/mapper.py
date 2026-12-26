"""Turns OpenWeather's payloads into our own types. A change at OpenWeather stops here."""

from datetime import datetime

from app.domain.weather import (
    Condition,
    ConditionCode,
    Coordinates,
    CurrentWeather,
    Forecast,
    ForecastStep,
    Place,
    Wind,
)
from app.providers.openweather.payloads import (
    ConditionPayload,
    CurrentPayload,
    ForecastPayload,
    PlacePayload,
    StepPayload,
    WindPayload,
)

# https://openweathermap.org/weather-conditions
# The first digit of an ID is its group. These groups share one code...
CONDITION_GROUPS: dict[int, ConditionCode] = {
    2: "thunderstorm",
    3: "drizzle",
    5: "rain",
    6: "snow",
}
# ...and these IDs have a code of their own.
CONDITIONS: dict[int, ConditionCode] = {
    511: "sleet",  # freezing rain
    611: "sleet",
    612: "sleet",
    613: "sleet",
    615: "sleet",  # rain and snow
    616: "sleet",
    701: "fog",  # mist
    711: "haze",  # smoke
    721: "haze",
    731: "dust",
    741: "fog",
    751: "dust",  # sand
    761: "dust",
    762: "dust",  # volcanic ash
    771: "squall",
    781: "tornado",
    800: "clear",
    801: "partly_cloudy",
    802: "partly_cloudy",
    803: "cloudy",
    804: "cloudy",
}


def to_place(payload: PlacePayload) -> Place:
    return Place(
        name=payload.name,
        state=payload.state,
        country_code=payload.country,
        coordinates=Coordinates(payload.lat, payload.lon),
    )


def to_condition(payload: ConditionPayload) -> Condition:
    code = CONDITIONS.get(payload.id) or CONDITION_GROUPS.get(payload.id // 100)
    if code is None:
        raise ValueError(f"unknown condition id {payload.id}")
    # Icon names end in d for day or n for night.
    return Condition(code, payload.description, is_day=payload.icon.endswith("d"))


def to_wind(payload: WindPayload) -> Wind:
    return Wind(speed=payload.speed, gust=payload.gust, direction_degrees=payload.deg)


def to_sun_time(value: datetime | None) -> datetime | None:
    """Treat 0, which would mean 1970, the same as a missing time."""
    return value if value is not None and value.timestamp() > 0 else None


def to_current(payload: CurrentPayload, *, fetched_at: datetime) -> CurrentWeather:
    return CurrentWeather(
        observed_at=payload.dt,
        condition=to_condition(payload.weather[0]),
        temperature=payload.main.temp,
        feels_like=payload.main.feels_like,
        humidity_percent=payload.main.humidity,
        pressure_hpa=payload.main.pressure,
        visibility_m=payload.visibility,
        wind=to_wind(payload.wind),
        sunrise=to_sun_time(payload.sys.sunrise),
        sunset=to_sun_time(payload.sys.sunset),
        utc_offset_seconds=payload.timezone,
        fetched_at=fetched_at,
    )


def to_step(payload: StepPayload) -> ForecastStep:
    return ForecastStep(
        at=payload.dt,
        condition=to_condition(payload.weather[0]),
        temperature=payload.main.temp,
        feels_like=payload.main.feels_like,
        humidity_percent=payload.main.humidity,
        precipitation_chance_percent=round(payload.pop * 100),
        wind=to_wind(payload.wind),
    )


def to_forecast(payload: ForecastPayload, *, fetched_at: datetime) -> Forecast:
    return Forecast(
        steps=[to_step(step) for step in payload.steps],
        utc_offset_seconds=payload.city.timezone,
        fetched_at=fetched_at,
    )
