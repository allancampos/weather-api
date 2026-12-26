"""The weather endpoints from HTTP request to HTTP response, with only OpenWeather replaced."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.core.config import Settings
from app.main import create_app
from tests.openweather import (
    CURRENT,
    DUBLIN,
    DUBLIN_OHIO,
    FORECAST,
    REVERSE,
    SEARCH,
    FakeOpenWeather,
    current_payload,
    forecast_payload,
    step_payload,
)


@pytest.fixture
def openweather() -> FakeOpenWeather:
    fake = FakeOpenWeather()
    fake.reply_json(SEARCH, [DUBLIN, DUBLIN_OHIO])
    fake.reply_json(REVERSE, [DUBLIN])
    fake.reply_json(CURRENT, current_payload())
    start = datetime(2026, 12, 26, 21, tzinfo=UTC)
    fake.reply_json(
        FORECAST,
        forecast_payload([step_payload(start + timedelta(hours=3 * n)) for n in range(40)]),
    )
    return fake


@pytest.fixture
async def client(
    settings: Settings, openweather: FakeOpenWeather
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings, openweather_transport=openweather.transport)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test/api/v1/weather") as client,
    ):
        yield client


async def test_current_weather(client: httpx.AsyncClient) -> None:
    before = datetime.now(UTC)

    response = await client.get("/current", params={"city": "Dublin"})

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == {
        "location": {
            "name": "Dublin",
            "state": "Leinster",
            "country_code": "IE",
            "latitude": 53.3498,
            "longitude": -6.2603,
            "utc_offset_seconds": 0,
        },
        "observed_at": "2026-12-26T21:50:00Z",
        "condition": {"code": "rain", "description": "light rain", "icon": "rain-night"},
        "temperature": 8.4,
        "feels_like": 5.9,
        "humidity_percent": 87,
        "pressure_hpa": 1009,
        "visibility_m": 10000,
        "wind": {"speed": 5.1, "gust": 9.3, "direction_degrees": 230},
        "sunrise": "2026-12-26T08:39:00Z",
        "sunset": "2026-12-26T16:11:00Z",
    }
    assert body["meta"]["units"] == "metric"
    assert body["meta"]["request_id"] == response.headers["x-request-id"]
    assert before <= datetime.fromisoformat(body["meta"]["fetched_at"]) <= datetime.now(UTC)


async def test_current_weather_by_coordinates_in_fahrenheit(
    client: httpx.AsyncClient, openweather: FakeOpenWeather
) -> None:
    params = {"lat": "53.34981", "lon": "-6.26031", "units": "imperial"}

    response = await client.get("/current", params=params)

    assert response.status_code == 200
    assert response.json()["data"]["location"]["latitude"] == 53.3498
    assert response.json()["meta"]["units"] == "imperial"
    [call] = openweather.calls(CURRENT)
    assert call["units"] == "imperial"


async def test_forecast(client: httpx.AsyncClient) -> None:
    response = await client.get("/forecast", params={"city": "Dublin"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["location"]["name"] == "Dublin"
    assert [day["date"] for day in data["days"]] == [f"2026-12-{day}" for day in range(26, 31)]
    assert data["days"][0]["is_partial"] is True
    assert {key: value for key, value in data["days"][1].items() if key != "steps"} == {
        "date": "2026-12-27",
        "is_partial": False,
        "condition": {
            "code": "cloudy",
            "description": "overcast clouds",
            "icon": "cloudy-day",
        },
        "temperature_min": 6.0,
        "temperature_max": 6.0,
        "precipitation_chance_percent": 35,
    }
    assert len(data["days"][1]["steps"]) == 8
    assert data["days"][1]["steps"][0]["at"] == "2026-12-27T00:00:00Z"
    assert response.json()["meta"]["units"] == "metric"


async def test_search(client: httpx.AsyncClient) -> None:
    response = await client.get("/search", params={"city": "  Dublin "})

    assert response.status_code == 200
    assert response.json()["data"] == [
        {
            "name": "Dublin",
            "state": "Leinster",
            "country_code": "IE",
            "latitude": 53.3498,
            "longitude": -6.2603,
        },
        {
            "name": "Dublin",
            "state": "Ohio",
            "country_code": "US",
            "latitude": 40.0992,
            "longitude": -83.1141,
        },
    ]


async def test_search_without_a_match_is_an_empty_list(
    client: httpx.AsyncClient, openweather: FakeOpenWeather
) -> None:
    openweather.reply_json(SEARCH, [])

    response = await client.get("/search", params={"city": "Dublinn"})

    assert (response.status_code, response.json()["data"]) == (200, [])


@pytest.mark.parametrize("path", ["/current", "/forecast"])
async def test_unknown_city_is_404(
    client: httpx.AsyncClient, openweather: FakeOpenWeather, path: str
) -> None:
    openweather.reply_json(SEARCH, [])

    response = await client.get(path, params={"city": "Dublinn"})

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "city_not_found"
    assert response.json()["detail"] == "No place matches 'Dublinn'."


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/current", {}),
        ("/current", {"city": "   "}),
        ("/current", {"city": "x" * 101}),
        ("/current", {"lat": "53.3"}),
        ("/current", {"city": "Dublin", "lat": "53.3", "lon": "-6.2"}),
        ("/current", {"lat": "90.1", "lon": "0"}),
        ("/current", {"lat": "0", "lon": "-180.1"}),
        ("/current", {"lat": "nan", "lon": "0"}),
        ("/current", {"city": "Dublin", "units": "kelvin"}),
        ("/forecast", {}),
        ("/search", {}),
        ("/search", {"city": "   "}),
    ],
)
async def test_invalid_input_is_422_and_never_reaches_openweather(
    client: httpx.AsyncClient, openweather: FakeOpenWeather, path: str, params: dict[str, str]
) -> None:
    response = await client.get(path, params=params)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert openweather.requests == []


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (httpx.ReadTimeout("slow"), 504, "provider_timeout"),
        (httpx.Response(500), 502, "provider_unavailable"),
        (httpx.Response(200, text="not json"), 502, "provider_bad_response"),
        (httpx.Response(429), 503, "provider_quota_exceeded"),
        (httpx.Response(401), 503, "provider_misconfigured"),
    ],
    ids=lambda value: str(value),
)
async def test_provider_failures(
    client: httpx.AsyncClient,
    openweather: FakeOpenWeather,
    failure: httpx.Response | Exception,
    status: int,
    code: str,
) -> None:
    openweather.reply(CURRENT, failure)

    response = await client.get("/current", params={"city": "Dublin"})

    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == code
    assert response.headers.get("retry-after") == ("60" if "quota" in code else None)
