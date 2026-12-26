"""The weather endpoints from HTTP request to HTTP response, with only OpenWeather replaced."""

import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from pydantic import SecretStr
from redis.asyncio import Redis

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
from tests.silent_server import silent_server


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


@asynccontextmanager
async def running_app(
    settings: Settings, openweather: FakeOpenWeather
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(settings, openweather_transport=openweather.transport)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test/api/v1/weather") as client,
    ):
        yield client


@pytest.fixture
async def client(
    settings: Settings, openweather: FakeOpenWeather, redis: Redis
) -> AsyncIterator[httpx.AsyncClient]:
    async with running_app(settings, openweather) as client:
        yield client


async def make_older(redis: Redis, age: timedelta) -> None:
    """Rewrite the stored weather as if it had been stored earlier."""
    async for key in redis.scan_iter("atmos:v1:[cf]*"):
        text = await redis.get(key)
        assert text is not None
        entry = json.loads(text)
        stored_at = datetime.fromisoformat(entry["stored_at"]) - age
        await redis.set(key, json.dumps(entry | {"stored_at": stored_at.isoformat()}), xx=True)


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
    assert body["meta"]["stale"] is False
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


@pytest.mark.parametrize("path", ["/current", "/forecast"])
async def test_a_repeated_request_is_answered_from_redis(
    client: httpx.AsyncClient, openweather: FakeOpenWeather, path: str
) -> None:
    first = await client.get(path, params={"city": "Dublin"})
    calls = len(openweather.requests)

    second = await client.get(path, params={"city": "dublin "})

    assert calls == 2
    assert len(openweather.requests) == 2
    assert second.json()["data"] == first.json()["data"]
    # The time OpenWeather was asked, not the time of this request.
    assert second.json()["meta"]["fetched_at"] == first.json()["meta"]["fetched_at"]
    assert second.json()["meta"]["request_id"] != first.json()["meta"]["request_id"]


async def test_the_cache_survives_a_restart(
    settings: Settings, openweather: FakeOpenWeather, redis: Redis
) -> None:
    for _ in range(2):
        async with running_app(settings, openweather) as client:
            assert (await client.get("/current", params={"city": "Dublin"})).status_code == 200

    assert len(openweather.requests) == 2


async def test_celsius_is_never_served_as_fahrenheit(
    client: httpx.AsyncClient, openweather: FakeOpenWeather
) -> None:
    await client.get("/current", params={"city": "Dublin"})

    await client.get("/current", params={"city": "Dublin", "units": "imperial"})

    assert [call["units"] for call in openweather.calls(CURRENT)] == ["metric", "imperial"]


@pytest.mark.parametrize(("path", "upstream"), [("/current", CURRENT), ("/forecast", FORECAST)])
async def test_older_weather_is_served_and_marked_when_openweather_fails(
    client: httpx.AsyncClient,
    openweather: FakeOpenWeather,
    redis: Redis,
    path: str,
    upstream: str,
) -> None:
    first = await client.get(path, params={"city": "Dublin"})
    await make_older(redis, timedelta(minutes=45))
    openweather.reply(upstream, httpx.ReadTimeout("slow"))

    response = await client.get(path, params={"city": "Dublin"})

    assert response.status_code == 200
    assert response.json()["meta"]["stale"] is True
    assert response.json()["data"] == first.json()["data"]
    assert response.json()["meta"]["fetched_at"] == first.json()["meta"]["fetched_at"]


@pytest.mark.parametrize("path", ["/current", "/forecast", "/search"])
async def test_everything_works_without_redis(
    settings: Settings, openweather: FakeOpenWeather, path: str
) -> None:
    no_redis = settings.model_copy(update={"redis_url": SecretStr("redis://localhost:1/0")})
    async with running_app(no_redis, openweather) as client:
        responses = [await client.get(path, params={"city": "Dublin"}) for _ in range(2)]

    assert [response.status_code for response in responses] == [200, 200]
    assert len(openweather.requests) == (2 if path == "/search" else 4)


async def test_a_frozen_redis_delays_only_the_first_request(
    settings: Settings, openweather: FakeOpenWeather
) -> None:
    async with silent_server() as port:
        frozen = settings.model_copy(update={"redis_url": SecretStr(f"redis://localhost:{port}/0")})
        async with running_app(frozen, openweather) as client:
            seconds = []
            for _ in range(2):
                started = time.monotonic()
                response = await client.get("/current", params={"city": "Dublin"})
                seconds.append(time.monotonic() - started)
                assert response.status_code == 200

    assert 0.2 < seconds[0] < 0.6
    assert seconds[1] < 0.1


@pytest.mark.parametrize("redis_url", [None, "redis://localhost:1/0"], ids=["redis", "no redis"])
async def test_a_visitor_is_limited_to_60_requests_a_minute(
    settings: Settings, openweather: FakeOpenWeather, redis: Redis, redis_url: str | None
) -> None:
    if redis_url is not None:
        settings = settings.model_copy(update={"redis_url": SecretStr(redis_url)})
    openweather.reply_json(SEARCH, [DUBLIN])
    async with running_app(settings, openweather) as client:
        # Invalid requests count too, and here they keep the calls to OpenWeather out of the test.
        for _ in range(60):
            assert (await client.get("/search")).status_code == 422

        response = await client.get("/search", params={"city": "Dublin"})

    assert response.status_code == 429
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "rate_limited"
    assert 1 <= int(response.headers["retry-after"]) <= 60
    assert openweather.requests == []


async def test_the_limit_is_per_address_and_only_for_weather(
    settings: Settings, openweather: FakeOpenWeather, redis: Redis
) -> None:
    app = create_app(settings, openweather_transport=openweather.transport)
    async with app.router.lifespan_context(app):

        async def get(address: str, path: str) -> int:
            transport = httpx.ASGITransport(app=app, client=(address, 1234))
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return (await client.get(f"/api/v1{path}")).status_code

        for _ in range(60):
            await get("192.0.2.1", "/weather/search")

        assert await get("192.0.2.1", "/weather/search?city=Dublin") == 429
        assert await get("192.0.2.2", "/weather/search?city=Dublin") == 200
        assert await get("192.0.2.1", "/health") == 200


async def test_the_app_stops_itself_before_openweathers_own_limit(
    client: httpx.AsyncClient, openweather: FakeOpenWeather, redis: Redis
) -> None:
    for number in range(50):
        await client.get("/search", params={"city": f"Place {number}"})
    assert len(openweather.requests) == 50

    response = await client.get("/search", params={"city": "One more"})

    assert response.status_code == 503
    assert response.json()["code"] == "provider_quota_exceeded"
    assert 1 <= int(response.headers["retry-after"]) <= 60
    assert len(openweather.requests) == 50
