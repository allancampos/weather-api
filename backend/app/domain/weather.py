"""Weather in our own terms. Nothing here knows which provider the data came from.

Temperatures and wind speeds are in the units that were asked for. The rest never changes unit.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

type Units = Literal["metric", "imperial"]

type ConditionCode = Literal[
    "clear",
    "partly_cloudy",
    "cloudy",
    "fog",
    "haze",
    "dust",
    "drizzle",
    "rain",
    "sleet",
    "snow",
    "thunderstorm",
    "squall",
    "tornado",
]


@dataclass(frozen=True, slots=True)
class Coordinates:
    """Rounded to four decimals, about 11 metres, so one place always has one value."""

    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        # A frozen dataclass blocks ordinary assignment. Adding 0.0 turns -0.0 into 0.0.
        object.__setattr__(self, "latitude", round(self.latitude, 4) + 0.0)
        object.__setattr__(self, "longitude", round(self.longitude, 4) + 0.0)

    def __str__(self) -> str:
        return f"{self.latitude}, {self.longitude}"


@dataclass(frozen=True, slots=True)
class Place:
    name: str
    state: str | None
    country_code: str
    coordinates: Coordinates


@dataclass(frozen=True, slots=True)
class Condition:
    code: ConditionCode
    description: str
    is_day: bool


@dataclass(frozen=True, slots=True)
class Wind:
    speed: float
    gust: float | None
    direction_degrees: int | None


@dataclass(frozen=True, slots=True)
class CurrentWeather:
    observed_at: datetime
    condition: Condition
    temperature: float
    feels_like: float
    humidity_percent: int
    pressure_hpa: int
    visibility_m: int | None
    wind: Wind
    # None near the poles, on days when the sun does not rise or set.
    sunrise: datetime | None
    sunset: datetime | None
    utc_offset_seconds: int
    fetched_at: datetime


@dataclass(frozen=True, slots=True)
class ForecastStep:
    """The weather expected at one moment. Steps are three hours apart."""

    at: datetime
    condition: Condition
    temperature: float
    feels_like: float
    humidity_percent: int
    precipitation_chance_percent: int
    wind: Wind


@dataclass(frozen=True, slots=True)
class Forecast:
    steps: Sequence[ForecastStep]
    utc_offset_seconds: int
    fetched_at: datetime


@dataclass(frozen=True, slots=True)
class ForecastDay:
    date: date
    is_partial: bool
    condition: Condition
    temperature_min: float
    temperature_max: float
    precipitation_chance_percent: int
    steps: Sequence[ForecastStep]


@dataclass(frozen=True, slots=True)
class DailyForecast:
    days: Sequence[ForecastDay]
    utc_offset_seconds: int
    fetched_at: datetime


@dataclass(frozen=True, slots=True)
class WeatherReport[WeatherT: (CurrentWeather, DailyForecast)]:
    place: Place
    weather: WeatherT
    # True when the provider failed and this is the last weather we got from it.
    is_stale: bool
