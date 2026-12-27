"""Favourite cities, from HTTP request to HTTP response, with a real database."""

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

import httpx
import pytest
from redis.asyncio import Redis

from app.core.config import Settings
from app.main import create_app
from tests.accounts import join
from tests.openweather import FakeOpenWeather

FAVOURITES = "/api/v1/weather/favourites"
DUBLIN = {
    "name": "Dublin",
    "state": "Leinster",
    "country_code": "IE",
    "latitude": 53.3498,
    "longitude": -6.2603,
}


def city(number: int) -> dict[str, Any]:
    return DUBLIN | {"name": f"City {number}", "latitude": number}


def assert_problem(response: httpx.Response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.headers["content-type"] == "application/problem+json"


@pytest.fixture
async def client(
    migrated_database: Settings, redis: Redis, openweather: FakeOpenWeather
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(migrated_database, openweather_transport=openweather.transport)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="https://test") as client,
    ):
        yield client


@pytest.fixture
async def ada(client: httpx.AsyncClient) -> dict[str, str]:
    return await join(client)


async def names(client: httpx.AsyncClient, user: dict[str, str]) -> list[str]:
    response = await client.get(FAVOURITES, headers=user)
    assert response.status_code == 200
    return [favourite["name"] for favourite in response.json()["data"]]


async def test_a_search_result_can_be_saved_as_it_is(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    search = await client.get("/api/v1/weather/search", params={"city": "Dublin"})
    place = search.json()["data"][0]

    response = await client.post(FAVOURITES, headers=ada, json=place)

    assert response.status_code == 201
    saved = response.json()["data"]
    assert UUID(saved.pop("id")).version == 7
    assert datetime.fromisoformat(saved.pop("created_at")).tzinfo is not None
    assert saved == place == DUBLIN


async def test_favourites_are_listed_in_the_order_they_were_added(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    assert await names(client, ada) == []
    saved = [
        (await client.post(FAVOURITES, headers=ada, json=city(number))).json()["data"]
        for number in (3, 1, 2)
    ]

    response = await client.get(FAVOURITES, headers=ada)

    assert response.json()["data"] == saved
    assert response.json()["meta"] == {"request_id": response.headers["x-request-id"]}


async def test_a_place_without_a_state_can_be_saved(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    response = await client.post(FAVOURITES, headers=ada, json=DUBLIN | {"state": None})

    assert response.status_code == 201
    assert response.json()["data"]["state"] is None


@pytest.mark.parametrize("latitude", [53.3498, 53.34981])
async def test_a_city_can_be_saved_only_once(
    client: httpx.AsyncClient, ada: dict[str, str], latitude: float
) -> None:
    await client.post(FAVOURITES, headers=ada, json=DUBLIN)

    again = DUBLIN | {"name": "Baile Átha Cliath", "latitude": latitude}
    response = await client.post(FAVOURITES, headers=ada, json=again)

    assert_problem(response, 409, "already_favourite")
    assert await names(client, ada) == ["Dublin"]


async def test_two_simultaneous_requests_save_a_city_once(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    responses = await asyncio.gather(
        *(client.post(FAVOURITES, headers=ada, json=DUBLIN) for _ in range(2))
    )

    assert sorted(response.status_code for response in responses) == [201, 409]


async def test_an_eleventh_favourite_is_refused(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    for number in range(10):
        response = await client.post(FAVOURITES, headers=ada, json=city(number))
        assert response.status_code == 201

    response = await client.post(FAVOURITES, headers=ada, json=city(10))

    assert_problem(response, 409, "favourite_limit_reached")
    assert len(await names(client, ada)) == 10
    # The more helpful of the two reasons.
    again = await client.post(FAVOURITES, headers=ada, json=city(0))
    assert_problem(again, 409, "already_favourite")


async def test_simultaneous_requests_cannot_pass_the_limit(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    for number in range(8):
        await client.post(FAVOURITES, headers=ada, json=city(number))

    responses = await asyncio.gather(
        *(client.post(FAVOURITES, headers=ada, json=city(number)) for number in range(10, 16))
    )

    assert sorted(response.status_code for response in responses) == [201] * 2 + [409] * 4
    assert len(await names(client, ada)) == 10


async def test_a_removed_favourite_is_gone_and_can_be_saved_again(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    saved = await client.post(FAVOURITES, headers=ada, json=DUBLIN)
    await client.post(FAVOURITES, headers=ada, json=city(1))
    url = f"{FAVOURITES}/{saved.json()['data']['id']}"

    response = await client.delete(url, headers=ada)

    assert (response.status_code, response.content) == (204, b"")
    assert await names(client, ada) == ["City 1"]
    assert_problem(await client.delete(url, headers=ada), 404, "favourite_not_found")
    assert (await client.post(FAVOURITES, headers=ada, json=DUBLIN)).status_code == 201


async def test_users_do_not_share_favourites(
    client: httpx.AsyncClient, ada: dict[str, str]
) -> None:
    grace = await join(client, "grace@example.com")
    adas = (await client.post(FAVOURITES, headers=ada, json=DUBLIN)).json()["data"]

    assert await names(client, grace) == []
    assert (await client.post(FAVOURITES, headers=grace, json=DUBLIN)).status_code == 201
    # The same answer as for an id that does not exist, so ids reveal nothing.
    theft = await client.delete(f"{FAVOURITES}/{adas['id']}", headers=grace)
    unknown = await client.delete(f"{FAVOURITES}/{uuid7()}", headers=grace)
    assert_problem(theft, 404, "favourite_not_found")
    assert theft.json()["detail"] == unknown.json()["detail"]
    assert await names(client, ada) == ["Dublin"]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"name": "  "}, "name"),
        ({"name": "x" * 201}, "name"),
        ({"name": "Dub\x00lin"}, "name"),  # PostgreSQL cannot store this character.
        ({"state": "Lein\x00ster"}, "state"),
        ({"country_code": "ie"}, "country_code"),
        ({"country_code": "IE\n"}, "country_code"),
        ({"latitude": 90.1}, "latitude"),
        ({"longitude": -180.1}, "longitude"),
        ({"longitude": None}, "longitude"),
    ],
)
async def test_an_impossible_place_is_refused(
    client: httpx.AsyncClient, ada: dict[str, str], changes: dict[str, Any], field: str
) -> None:
    response = await client.post(FAVOURITES, headers=ada, json=DUBLIN | changes)

    assert_problem(response, 422, "validation_error")
    assert [error["location"] for error in response.json()["errors"]] == [["body", field]]


async def test_not_a_number_is_refused(client: httpx.AsyncClient, ada: dict[str, str]) -> None:
    """Python's JSON reader accepts NaN, although the JSON standard does not."""
    body = json.dumps(DUBLIN | {"latitude": float("nan")})
    assert "NaN" in body

    response = await client.post(FAVOURITES, headers=ada, content=body)

    assert_problem(response, 422, "validation_error")


async def test_an_id_must_be_a_uuid(client: httpx.AsyncClient, ada: dict[str, str]) -> None:
    response = await client.delete(f"{FAVOURITES}/42", headers=ada)

    assert_problem(response, 422, "validation_error")


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", ""), ("POST", ""), ("DELETE", "/019b5d6c-0000-7000-8000-000000000000")],
)
async def test_a_login_is_needed(client: httpx.AsyncClient, method: str, path: str) -> None:
    response = await client.request(method, FAVOURITES + path)

    assert_problem(response, 401, "not_authenticated")
