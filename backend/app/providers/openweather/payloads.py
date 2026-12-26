"""The parts of OpenWeather's JSON that we read, under OpenWeather's own names.

A reply that does not fit is refused here, so the rest of the code can trust what it gets.
Optional fields are the ones OpenWeather leaves out when it has no value.
https://openweathermap.org/current, /forecast5 and /api/geocoding-api
"""

from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter


class PlacePayload(BaseModel):
    name: str
    state: str | None = None
    country: str = Field(pattern=r"^[A-Z]{2}$")
    lat: float
    lon: float


PLACES = TypeAdapter(list[PlacePayload])


class ConditionPayload(BaseModel):
    id: int
    description: str
    icon: str


# The first condition is the main one.
type Conditions = Annotated[list[ConditionPayload], Field(min_length=1)]


class MeasurementsPayload(BaseModel):
    temp: float
    feels_like: float
    pressure: int
    humidity: int


class WindPayload(BaseModel):
    speed: float
    deg: int | None = None
    gust: float | None = None


class SunPayload(BaseModel):
    sunrise: AwareDatetime | None = None
    sunset: AwareDatetime | None = None


class CurrentPayload(BaseModel):
    dt: AwareDatetime  # Pydantic reads a number as seconds since 1970, in UTC.
    weather: Conditions
    main: MeasurementsPayload
    visibility: int | None = None
    wind: WindPayload
    sys: SunPayload
    timezone: int


class StepPayload(BaseModel):
    dt: AwareDatetime
    weather: Conditions
    main: MeasurementsPayload
    wind: WindPayload
    pop: float = Field(ge=0, le=1)


class CityPayload(BaseModel):
    timezone: int


class ForecastPayload(BaseModel):
    steps: list[StepPayload] = Field(alias="list")
    city: CityPayload
