"""A stand-in for OpenWeather that knows a few cities and gives every place its own weather.

Unlike FakeOpenWeather, which repeats fixed replies, this one looks at the request and the clock:
a browser shows "Today" and the position of the sun, which need times around now.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from tests import openweather
from tests.openweather import (
    DUBLIN,
    DUBLIN_OHIO,
    current_payload,
    forecast_payload,
    step_payload,
)

CITIES: list[dict[str, Any]] = [
    DUBLIN,
    DUBLIN_OHIO,
    {"name": "Oslo", "lat": 59.9133, "lon": 10.739, "country": "NO"},
    {"name": "Lima", "lat": -12.0621, "lon": -77.0365, "country": "PE"},
]


class SimulatedWorld:
    def __init__(self) -> None:
        self._outages: set[float] = set()

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def set_outage(self, latitude: float, *, is_down: bool) -> None:
        if is_down:
            self._outages.add(latitude)
        else:
            self._outages.discard(latitude)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        params = request.url.params
        path = request.url.path
        if path == openweather.SEARCH:
            wanted = params["q"].partition(",")[0].casefold()
            return ok([city for city in CITIES if city["name"].casefold() == wanted])

        latitude, longitude = float(params["lat"]), float(params["lon"])
        if latitude in self._outages:
            return httpx.Response(500)
        imperial = params.get("units") == "imperial"
        match path:
            case openweather.REVERSE:
                return ok([nearest_place(latitude, longitude)])
            case openweather.CURRENT:
                return ok(current_at(latitude, imperial=imperial))
            case openweather.FORECAST:
                return ok(forecast_at(latitude, imperial=imperial))
            case _:
                return httpx.Response(404)


def ok(body: object) -> httpx.Response:
    return httpx.Response(200, json=body)


def nearest_place(latitude: float, longitude: float) -> dict[str, Any]:
    for city in CITIES:
        if abs(city["lat"] - latitude) < 0.001 and abs(city["lon"] - longitude) < 0.001:
            return city
    return {"name": f"Town {latitude}", "lat": latitude, "lon": longitude, "country": "IE"}


def temperature_at(latitude: float, *, imperial: bool) -> float:
    """Warm at the equator, freezing near the poles, and the same at every run."""
    celsius = 30 - abs(latitude) / 2
    return round(celsius * 9 / 5 + 32 if imperial else celsius, 2)


def current_at(latitude: float, *, imperial: bool) -> dict[str, Any]:
    now = datetime.now(UTC)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    is_day = 8 <= now.hour < 17
    current = current_payload(
        dt=int(now.timestamp()),
        weather=[
            {
                "id": 500,
                "main": "Rain",
                "description": "light rain",
                "icon": "10d" if is_day else "10n",
            }
        ],
        sys={
            "country": "IE",
            "sunrise": int((midnight + timedelta(hours=8)).timestamp()),
            "sunset": int((midnight + timedelta(hours=17)).timestamp()),
        },
    )
    temperature = temperature_at(latitude, imperial=imperial)
    current["main"] |= {"temp": temperature, "feels_like": temperature - 2}
    return current


def forecast_at(latitude: float, *, imperial: bool) -> dict[str, Any]:
    now = datetime.now(UTC)
    # OpenWeather's steps are at 0, 3, 6 … o'clock UTC, and start with the next one.
    first = now.replace(hour=now.hour // 3 * 3, minute=0, second=0, microsecond=0)
    steps = [step_payload(first + timedelta(hours=3 * n)) for n in range(1, 41)]
    for index, step in enumerate(steps):
        temperature = temperature_at(latitude, imperial=imperial) + index % 8
        step["main"] |= {"temp": temperature, "feels_like": temperature}
    return forecast_payload(steps)
