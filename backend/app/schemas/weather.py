"""The public shape of weather. Clients depend on it, so it changes only on purpose."""

from datetime import date as Date  # A field below is called `date`.
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.domain.weather import (
    Condition,
    ConditionCode,
    Coordinates,
    CurrentWeather,
    DailyForecast,
    ForecastDay,
    ForecastStep,
    Place,
    Units,
)
from app.schemas.common import Envelope, Meta

STORABLE = r"^[^\x00]*$"

type CityName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    Field(description="A city, optionally with a country: `Dublin` or `Dublin,IE`"),
]


# PostgreSQL cannot store the character with code 0.
type PlaceName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=STORABLE)
]
type StateName = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=200, pattern=STORABLE)
]


class SearchQuery(BaseModel):
    city: CityName


class WeatherQuery(BaseModel):
    """Either `city`, which uses the best match, or `lat` and `lon` from a search result."""

    city: CityName | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    units: Units = Field(
        "metric",
        description="`metric`: °C and metres per second. `imperial`: °F and miles per hour",
    )

    @model_validator(mode="after")
    def require_one_place(self) -> Self:
        coordinates_missing = [self.lat, self.lon].count(None)
        if coordinates_missing != (0 if self.city is None else 2):
            raise ValueError("send either city, or both lat and lon")
        return self

    @property
    def where(self) -> str | Coordinates:
        if self.city is not None:
            return self.city
        assert self.lat is not None and self.lon is not None  # noqa: S101 (validated above)
        return Coordinates(self.lat, self.lon)


class PlaceResponse(BaseModel):
    name: str
    state: str | None
    country_code: str
    latitude: float
    longitude: float

    @classmethod
    def from_domain(cls, place: Place) -> Self:
        return cls(
            name=place.name,
            state=place.state,
            country_code=place.country_code,
            latitude=place.coordinates.latitude,
            longitude=place.coordinates.longitude,
        )


class PlaceRequest(BaseModel):
    """A place exactly as `search` returned it."""

    name: PlaceName
    state: StateName | None
    country_code: str = Field(pattern=r"^[A-Z]{2}$")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    def to_domain(self) -> Place:
        return Place(
            name=self.name,
            state=self.state,
            country_code=self.country_code,
            coordinates=Coordinates(self.latitude, self.longitude),
        )


class LocationResponse(PlaceResponse):
    utc_offset_seconds: int = Field(description="Add this to a UTC time to get the city's own time")

    @classmethod
    def with_offset(cls, place: Place, utc_offset_seconds: int) -> Self:
        shared = PlaceResponse.from_domain(place)
        return cls(**shared.model_dump(), utc_offset_seconds=utc_offset_seconds)


class ConditionResponse(BaseModel):
    code: ConditionCode
    description: str
    icon: str = Field(
        description="The code and `day` or `night`, for example `partly-cloudy-night`"
    )

    @classmethod
    def from_domain(cls, condition: Condition) -> Self:
        time_of_day = "day" if condition.is_day else "night"
        return cls(
            code=condition.code,
            description=condition.description,
            icon=f"{condition.code.replace('_', '-')}-{time_of_day}",
        )


class WindResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    speed: float
    gust: float | None
    direction_degrees: int | None = Field(description="Where the wind comes from. 0 is north")


class CurrentWeatherResponse(BaseModel):
    location: LocationResponse
    observed_at: datetime
    condition: ConditionResponse
    temperature: float
    feels_like: float
    humidity_percent: int
    pressure_hpa: int
    visibility_m: int | None = Field(description="Never more than 10,000")
    wind: WindResponse
    sunrise: datetime | None = Field(description="Null when the sun does not rise that day")
    sunset: datetime | None = Field(description="Null when the sun does not set that day")

    @classmethod
    def from_domain(cls, place: Place, weather: CurrentWeather) -> Self:
        return cls(
            location=LocationResponse.with_offset(place, weather.utc_offset_seconds),
            observed_at=weather.observed_at,
            condition=ConditionResponse.from_domain(weather.condition),
            temperature=weather.temperature,
            feels_like=weather.feels_like,
            humidity_percent=weather.humidity_percent,
            pressure_hpa=weather.pressure_hpa,
            visibility_m=weather.visibility_m,
            wind=WindResponse.model_validate(weather.wind),
            sunrise=weather.sunrise,
            sunset=weather.sunset,
        )


class ForecastStepResponse(BaseModel):
    at: datetime
    condition: ConditionResponse
    temperature: float
    feels_like: float
    humidity_percent: int
    precipitation_chance_percent: int
    wind: WindResponse

    @classmethod
    def from_domain(cls, step: ForecastStep) -> Self:
        return cls(
            at=step.at,
            condition=ConditionResponse.from_domain(step.condition),
            temperature=step.temperature,
            feels_like=step.feels_like,
            humidity_percent=step.humidity_percent,
            precipitation_chance_percent=step.precipitation_chance_percent,
            wind=WindResponse.model_validate(step.wind),
        )


class ForecastDayResponse(BaseModel):
    date: Date = Field(description="The date in the city, which can differ from the date in UTC")
    is_partial: bool = Field(description="True when only part of the day is left to forecast")
    condition: ConditionResponse
    temperature_min: float
    temperature_max: float
    precipitation_chance_percent: int
    steps: list[ForecastStepResponse]

    @classmethod
    def from_domain(cls, day: ForecastDay) -> Self:
        return cls(
            date=day.date,
            is_partial=day.is_partial,
            condition=ConditionResponse.from_domain(day.condition),
            temperature_min=day.temperature_min,
            temperature_max=day.temperature_max,
            precipitation_chance_percent=day.precipitation_chance_percent,
            steps=[ForecastStepResponse.from_domain(step) for step in day.steps],
        )


class ForecastResponse(BaseModel):
    location: LocationResponse
    days: list[ForecastDayResponse]

    @classmethod
    def from_domain(cls, place: Place, forecast: DailyForecast) -> Self:
        return cls(
            location=LocationResponse.with_offset(place, forecast.utc_offset_seconds),
            days=[ForecastDayResponse.from_domain(day) for day in forecast.days],
        )


class WeatherMeta(Meta):
    units: Units
    fetched_at: datetime = Field(description="When we got this from the weather service")
    stale: bool = Field(
        description="True when the weather service failed and this is the last weather we have"
    )


class WeatherEnvelope[DataT](Envelope[DataT]):
    meta: WeatherMeta
