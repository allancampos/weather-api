"""Search history, from HTTP request to HTTP response, with a real database and Redis."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.main import create_app
from app.models import User, WeatherSearchHistory
from app.repositories.history import HistoryRepository
from app.repositories.users import UserRepository
from app.schemas.weather import PlaceRequest
from tests.accounts import join
from tests.openweather import CURRENT, REVERSE, FakeOpenWeather, current_payload

HISTORY = "/api/v1/weather/history"
PLACE: dict[str, Any] = {
    "name": "Dublin",
    "state": "Leinster",
    "country_code": "IE",
    "latitude": 53.3498,
    "longitude": -6.2603,
}
PICK = {"query": "dublin", "place": PLACE}


def pick(number: int) -> dict[str, Any]:
    return {"query": f"city {number}", "place": PLACE | {"latitude": number}}


def assert_problem(response: httpx.Response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.headers["content-type"] == "application/problem+json"


@pytest.fixture
async def app(
    migrated_database: Settings, redis: Redis, openweather: FakeOpenWeather
) -> AsyncIterator[FastAPI]:
    app = create_app(migrated_database, openweather_transport=openweather.transport)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
        yield client


@pytest.fixture
async def ada(client: httpx.AsyncClient) -> dict[str, str]:
    return await join(client)


async def make_older(session: AsyncSession, age: timedelta) -> None:
    """As if every search had happened earlier."""
    await session.execute(
        update(WeatherSearchHistory).values(searched_at=WeatherSearchHistory.searched_at - age)
    )
    await session.commit()


async def queries(client: httpx.AsyncClient, user: dict[str, str]) -> list[str]:
    response = await client.get(HISTORY, headers=user)
    assert response.status_code == 200
    return [entry["query"] for entry in response.json()["data"]]


# Recording a search


async def test_a_picked_place_is_recorded_with_its_weather(
    client: httpx.AsyncClient, ada: dict[str, str], openweather: FakeOpenWeather
) -> None:
    before = datetime.now(UTC)

    response = await client.post(HISTORY, headers=ada, json=PICK)

    assert response.status_code == 201
    entry = response.json()["data"]
    assert (await client.get(HISTORY, headers=ada)).json()["data"] == [entry]
    assert UUID(entry.pop("id")).version == 7
    assert before <= datetime.fromisoformat(entry.pop("searched_at")) <= datetime.now(UTC)
    assert entry == PICK | {"temperature_celsius": 8.4, "condition_code": "rain"}
    # The client sent the place, so nobody has to look up its name.
    assert openweather.calls(REVERSE) == []


async def test_the_first_answer_has_the_temperature_that_is_stored(
    client: httpx.AsyncClient, ada: dict[str, str], openweather: FakeOpenWeather
) -> None:
    """OpenWeather sends two decimals, and the column has one."""
    measured = current_payload()
    measured["main"]["temp"] = 8.44
    openweather.reply_json(CURRENT, measured)

    recorded = await client.post(HISTORY, headers=ada, json=PICK)
    read_later = await client.get(HISTORY, headers=ada)

    assert recorded.json()["data"]["temperature_celsius"] == 8.4
    assert read_later.json()["data"][0]["temperature_celsius"] == 8.4


async def test_weather_on_the_screen_is_reused(
    client: httpx.AsyncClient, ada: dict[str, str], openweather: FakeOpenWeather
) -> None:
    coordinates = {"lat": PLACE["latitude"], "lon": PLACE["longitude"]}
    await client.get("/api/v1/weather/current", params=coordinates)

    response = await client.post(HISTORY, headers=ada, json=PICK)

    assert response.json()["data"]["temperature_celsius"] == 8.4
    assert len(openweather.calls(CURRENT)) == 1


@pytest.mark.parametrize(
    "failure", [httpx.ConnectTimeout("slow"), httpx.Response(500), httpx.Response(401)]
)
async def test_a_search_is_recorded_when_no_weather_is_available(
    client: httpx.AsyncClient,
    ada: dict[str, str],
    openweather: FakeOpenWeather,
    failure: httpx.Response | Exception,
) -> None:
    openweather.reply(CURRENT, failure)

    response = await client.post(HISTORY, headers=ada, json=PICK)

    assert response.status_code == 201
    entry = response.json()["data"]
    assert (entry["temperature_celsius"], entry["condition_code"]) == (None, None)


async def test_no_database_connection_is_held_while_waiting_for_weather(
    app: FastAPI, client: httpx.AsyncClient, ada: dict[str, str], openweather: FakeOpenWeather
) -> None:
    """Otherwise a slow OpenWeather could use up the pool, and block logins for example."""
    held = []
    openweather.on_request = lambda: held.append(app.state.engine.pool.checkedout())

    response = await client.post(HISTORY, headers=ada, json=PICK)

    assert response.status_code == 201
    assert held == [0]


# Repeating a search


async def test_the_same_place_within_ten_minutes_updates_the_entry(
    client: httpx.AsyncClient,
    ada: dict[str, str],
    openweather: FakeOpenWeather,
    session: AsyncSession,
    redis: Redis,
) -> None:
    first = (await client.post(HISTORY, headers=ada, json=PICK)).json()["data"]
    await make_older(session, timedelta(minutes=9))
    await client.post(HISTORY, headers=ada, json=pick(1))
    await redis.flushdb()
    snow = [{"id": 600, "main": "Snow", "description": "light snow", "icon": "13n"}]
    main = current_payload()["main"] | {"temp": -1.5}
    openweather.reply_json(CURRENT, current_payload(weather=snow, main=main))

    response = await client.post(HISTORY, headers=ada, json=PICK | {"query": "dublin,ie"})

    assert response.status_code == 200
    entry = response.json()["data"]
    assert entry["id"] == first["id"]
    assert entry["searched_at"] > first["searched_at"]
    assert (entry["temperature_celsius"], entry["condition_code"]) == (-1.5, "snow")
    assert await queries(client, ada) == ["dublin,ie", "city 1"]


async def test_the_same_place_after_ten_minutes_is_a_new_entry(
    client: httpx.AsyncClient, ada: dict[str, str], session: AsyncSession
) -> None:
    await client.post(HISTORY, headers=ada, json=PICK)
    await make_older(session, timedelta(minutes=10))

    response = await client.post(HISTORY, headers=ada, json=PICK)

    assert response.status_code == 201
    assert len(await queries(client, ada)) == 2


async def test_simultaneous_requests_make_one_entry(
    client: httpx.AsyncClient, ada: dict[str, str], session: AsyncSession
) -> None:
    """The test itself is the first request. The second must wait for it, and then see its entry."""
    [user] = await session.scalars(select(User))
    await UserRepository(session).lock(user.id)
    second = asyncio.create_task(client.post(HISTORY, headers=ada, json=PICK))
    await asyncio.wait({second}, timeout=0.5)
    assert not second.done()
    dublin = PlaceRequest.model_validate(PLACE).to_domain()
    first = await HistoryRepository(session).save(
        None,
        user_id=user.id,
        query="first",
        place=dublin,
        weather=None,
        searched_at=datetime.now(UTC),
    )
    await session.commit()

    response = await second

    assert response.status_code == 200
    assert response.json()["data"]["id"] == str(first.id)
    assert await queries(client, ada) == ["dublin"]


async def test_users_do_not_share_history(client: httpx.AsyncClient, ada: dict[str, str]) -> None:
    grace = await join(client, "grace@example.com")
    await client.post(HISTORY, headers=ada, json=PICK)

    assert await queries(client, grace) == []
    response = await client.post(HISTORY, headers=grace, json=PICK | {"query": "Dublin"})
    assert response.status_code == 201
    assert await queries(client, ada) == ["dublin"]
    assert await queries(client, grace) == ["Dublin"]


# Reading page by page


async def test_history_is_read_in_pages_newest_first(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    for number in range(5):
        await client.post(HISTORY, headers=ada, json=pick(number))

    pages, cursor = [], None
    while True:
        params: dict[str, Any] = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        body = (await client.get(HISTORY, headers=ada, params=params)).json()
        pages.append([entry["query"] for entry in body["data"]])
        cursor = body["meta"]["next_cursor"]
        if cursor is None:
            break
        # A search made while someone reads does not shift the next page.
        await client.post(HISTORY, headers=ada, json=pick(50 + len(pages)))

    assert pages == [["city 4", "city 3"], ["city 2", "city 1"], ["city 0"]]


async def test_entries_of_the_same_moment_are_neither_skipped_nor_repeated(
    client: httpx.AsyncClient, ada: dict[str, str], session: AsyncSession
) -> None:
    for number in range(3):
        await client.post(HISTORY, headers=ada, json=pick(number))
    moment = datetime(2026, 12, 26, 12, 0, 0, 123456, tzinfo=UTC)
    await session.execute(update(WeatherSearchHistory).values(searched_at=moment))
    await session.commit()

    first = (await client.get(HISTORY, headers=ada, params={"limit": 1})).json()
    params = {"cursor": first["meta"]["next_cursor"]}
    rest = (await client.get(HISTORY, headers=ada, params=params)).json()

    assert [entry["query"] for entry in first["data"] + rest["data"]] == [
        "city 2",
        "city 1",
        "city 0",
    ]


async def test_a_full_last_page_has_no_next_page(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    for number in range(2):
        await client.post(HISTORY, headers=ada, json=pick(number))

    response = await client.get(HISTORY, headers=ada, params={"limit": 2})

    assert len(response.json()["data"]) == 2
    assert response.json()["meta"]["next_cursor"] is None


async def test_a_cursor_does_not_open_the_history_of_someone_else(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    for number in range(2):
        await client.post(HISTORY, headers=ada, json=pick(number))
    page = await client.get(HISTORY, headers=ada, params={"limit": 1})
    grace = await join(client, "grace@example.com")

    params = {"cursor": page.json()["meta"]["next_cursor"]}
    response = await client.get(HISTORY, headers=grace, params=params)

    assert response.json()["data"] == []


# Refused requests


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"cursor": ""},
        {"cursor": "nonsense"},
        {"cursor": "é" * 32},
        {"cursor": "f" + "_" * 31},  # The right length, but a year far beyond 9999.
    ],
)
async def test_an_impossible_page_is_refused(
    client: httpx.AsyncClient, ada: dict[str, str], params: dict[str, Any]
) -> None:
    response = await client.get(HISTORY, headers=ada, params=params)

    assert_problem(response, 422, "validation_error")
    assert response.json()["errors"][0]["location"] == ["query", *params]


@pytest.mark.parametrize(
    ("body", "location"),
    [
        (PICK | {"query": " "}, ["body", "query"]),
        (PICK | {"query": "x" * 101}, ["body", "query"]),
        (PICK | {"query": "dub\x00lin"}, ["body", "query"]),
        (PICK | {"place": PLACE | {"latitude": 91}}, ["body", "place", "latitude"]),
        ({"query": "dublin"}, ["body", "place"]),
    ],
)
async def test_an_impossible_search_is_refused(
    client: httpx.AsyncClient, ada: dict[str, str], body: dict[str, Any], location: list[str]
) -> None:
    response = await client.post(HISTORY, headers=ada, json=body)

    assert_problem(response, 422, "validation_error")
    assert [error["location"] for error in response.json()["errors"]] == [location]


async def test_recording_counts_towards_the_weather_limit(
    app: FastAPI, client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    """Each recorded search can cost a call to OpenWeather."""
    for _ in range(60):
        await app.state.weather_limiter.take("127.0.0.1")

    assert_problem(await client.post(HISTORY, headers=ada, json=PICK), 429, "rate_limited")
    assert await queries(client, ada) == []


@pytest.mark.parametrize("method", ["GET", "POST"])
async def test_a_login_is_needed(client: httpx.AsyncClient, method: str) -> None:
    assert_problem(await client.request(method, HISTORY), 401, "not_authenticated")
