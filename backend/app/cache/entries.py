"""What is cached: the key, the type and the lifetime of each kind of entry."""

import unicodedata
from dataclasses import dataclass
from datetime import timedelta

from pydantic import AwareDatetime, BaseModel

from app.domain.weather import Coordinates, CurrentWeather, Forecast, Place, Units

# Raise the version when the meaning of a stored value changes. Entries under the old version are
# then never read again, and Redis deletes them when their time is up.
PREFIX = "atmos:v1"


@dataclass(frozen=True, slots=True)
class Lifetime:
    fresh_for: timedelta
    # Redis deletes the entry after this. In between, it is a backup for when OpenWeather fails.
    kept_for: timedelta


# OpenWeather updates its data about every 10 minutes: https://openweathermap.org/appid
CURRENT = Lifetime(fresh_for=timedelta(minutes=10), kept_for=timedelta(hours=1))
FORECAST = Lifetime(fresh_for=timedelta(minutes=30), kept_for=timedelta(hours=3))
# Cities do not move.
PLACE = Lifetime(fresh_for=timedelta(days=30), kept_for=timedelta(days=30))
# Short, because the place may be added, or the empty answer may have been a mistake.
NO_PLACE = Lifetime(fresh_for=timedelta(minutes=10), kept_for=timedelta(minutes=10))


class Stored[T](BaseModel):
    """The JSON in Redis."""

    stored_at: AwareDatetime
    value: T


@dataclass(frozen=True, slots=True)
class Entry[T]:
    """Where one value lives in the cache, and how to read it back."""

    kind: str
    key: str
    model: type[Stored[T]]
    lifetime: Lifetime


def current_entry(coordinates: Coordinates, units: Units) -> Entry[CurrentWeather]:
    key = f"{PREFIX}:current:{position(coordinates)}:{units}"
    return Entry("current", key, Stored[CurrentWeather], CURRENT)


def forecast_entry(coordinates: Coordinates, units: Units) -> Entry[Forecast]:
    key = f"{PREFIX}:forecast:{position(coordinates)}:{units}"
    return Entry("forecast", key, Stored[Forecast], FORECAST)


def search_entry(text: str) -> Entry[list[Place]]:
    return Entry("search", f"{PREFIX}:geo:search:{normalise(text)}", Stored[list[Place]], PLACE)


def place_name_entry(coordinates: Coordinates) -> Entry[Place | None]:
    key = f"{PREFIX}:geo:reverse:{position(coordinates)}"
    return Entry("place_name", key, Stored[Place | None], PLACE)


def position(coordinates: Coordinates) -> str:
    return f"{coordinates.latitude}:{coordinates.longitude}"


def normalise(text: str) -> str:
    """One spelling for searches that differ only in capitals or spacing.

    NFC does the same for accents, which Unicode can write in two ways that look alike.
    """
    parts = unicodedata.normalize("NFC", text).casefold().split(",")
    return ",".join(" ".join(part.split()) for part in parts)
