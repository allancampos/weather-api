"""A stand-in for OpenWeather at the network edge. Our client, mapper and errors run for real.

The replies follow the fields documented at openweathermap.org. They are written by hand, not
recorded.
"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx

API_KEY = "test-openweather-key"
SEARCH = "/geo/1.0/direct"
REVERSE = "/geo/1.0/reverse"
CURRENT = "/data/2.5/weather"
FORECAST = "/data/2.5/forecast"

DUBLIN = {
    "name": "Dublin",
    "local_names": {"en": "Dublin", "ga": "Baile Átha Cliath"},
    "lat": 53.3497645,
    "lon": -6.2602732,
    "country": "IE",
    "state": "Leinster",
}
DUBLIN_OHIO = {"name": "Dublin", "lat": 40.0992, "lon": -83.1141, "country": "US", "state": "Ohio"}

type Reply = httpx.Response | Exception


def timestamp(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())


def current_payload(**changes: object) -> dict[str, Any]:
    """Rain in Dublin on a December evening."""
    return {
        "coord": {"lon": -6.2603, "lat": 53.3498},
        "weather": [{"id": 500, "main": "Rain", "description": "light rain", "icon": "10n"}],
        "base": "stations",
        "main": {
            "temp": 8.4,
            "feels_like": 5.9,
            "temp_min": 7.8,
            "temp_max": 9.1,
            "pressure": 1009,
            "humidity": 87,
            "sea_level": 1009,
            "grnd_level": 1004,
        },
        "visibility": 10000,
        "wind": {"speed": 5.1, "deg": 230, "gust": 9.3},
        "rain": {"1h": 0.4},
        "clouds": {"all": 75},
        "dt": timestamp("2026-12-26T21:50:00"),
        "sys": {
            "country": "IE",
            "sunrise": timestamp("2026-12-26T08:39:00"),
            "sunset": timestamp("2026-12-26T16:11:00"),
        },
        "timezone": 0,
        "id": 2964574,
        "name": "Dublin",
        "cod": 200,
    } | changes


def step_payload(at: datetime, **changes: object) -> dict[str, Any]:
    return {
        "dt": int(at.timestamp()),
        "main": {
            "temp": 6.0,
            "feels_like": 3.0,
            "temp_min": 6.0,
            "temp_max": 6.0,
            "pressure": 1012,
            "humidity": 80,
            "temp_kf": 0,
        },
        "weather": [{"id": 804, "main": "Clouds", "description": "overcast clouds", "icon": "04d"}],
        "clouds": {"all": 90},
        "wind": {"speed": 4.0, "deg": 200, "gust": 7.0},
        "visibility": 10000,
        "pop": 0.35,
        "sys": {"pod": "d"},
        "dt_txt": at.strftime("%Y-%m-%d %H:%M:%S"),
    } | changes


def forecast_payload(steps: list[dict[str, Any]], *, timezone: int = 0) -> dict[str, Any]:
    return {
        "cod": "200",
        "message": 0,
        "cnt": len(steps),
        "list": steps,
        "city": {
            "id": 2964574,
            "name": "Dublin",
            "coord": {"lat": 53.3498, "lon": -6.2603},
            "country": "IE",
            "timezone": timezone,
            "sunrise": timestamp("2026-12-26T08:39:00"),
            "sunset": timestamp("2026-12-26T16:11:00"),
        },
    }


class FakeOpenWeather:
    """Answers each path with the replies queued for it. The last reply repeats."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        # Called while the application waits for a reply.
        self.on_request: Callable[[], None] = lambda: None
        self._replies: dict[str, list[Reply]] = {}

    def reply(self, path: str, *replies: Reply) -> None:
        self._replies[path] = list(replies)

    def reply_json(self, path: str, body: object) -> None:
        self.reply(path, httpx.Response(200, json=body))

    def calls(self, path: str) -> list[dict[str, str]]:
        """The query parameters of each request made to this path."""
        return [dict(r.url.params) for r in self.requests if r.url.path == path]

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.on_request()
        replies = self._replies[request.url.path]
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply
