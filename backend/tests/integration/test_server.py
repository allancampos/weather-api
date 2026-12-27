"""The application behind a real Uvicorn, reached over a real network connection.

The other tests call the application directly, which skips the way a server starts and stops it.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from redis.asyncio import Redis

from app.core.config import Settings
from app.main import create_app
from tests.accounts import CREDENTIALS, NATIVE, bearer
from tests.openweather import FakeOpenWeather


@asynccontextmanager
async def serving(app: FastAPI | str) -> AsyncIterator[httpx.AsyncClient]:
    """Run the server on a free port, and stop it the way a deployment does."""
    config = uvicorn.Config(app, factory=isinstance(app, str), port=0, log_config=None)
    server = uvicorn.Server(config)
    running = asyncio.create_task(server.serve())
    async with asyncio.timeout(10):
        while not server.started:
            assert not running.done(), "the server stopped while starting"
            await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}/api/v1") as client:
            yield client
    finally:
        server.should_exit = True
        await running


@pytest.mark.usefixtures("migrated_database", "redis")
async def test_the_command_in_the_readme_starts_a_healthy_server() -> None:
    """Settings come from the environment here, as in production."""
    async with serving("app.main:create_app") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json()["data"] == {"status": "ok", "database": "ok", "redis": "ok"}


async def test_a_whole_visit(
    migrated_database: Settings, redis: Redis, openweather: FakeOpenWeather
) -> None:
    """What a mobile app does, each step using the replies to the earlier ones."""

    async def data(request: Awaitable[httpx.Response]) -> Any:  # noqa: ANN401
        response = await request
        assert response.is_success, response.text
        return response.json()["data"]

    app = create_app(migrated_database, openweather_transport=openweather.transport)
    async with serving(app) as client:
        await data(client.post("/auth/register", json=CREDENTIALS))
        login = await client.post("/auth/login", json=CREDENTIALS, headers=NATIVE)
        user = bearer(login)

        [_, ohio] = await data(client.get("/weather/search", params={"city": "dublin"}))
        where = {"lat": ohio["latitude"], "lon": ohio["longitude"]}
        weather = await data(client.get("/weather/current", params=where))
        await data(
            client.post("/weather/history", headers=user, json={"query": "dublin", "place": ohio})
        )
        favourite = await data(client.post("/weather/favourites", headers=user, json=ohio))

        [visited] = await data(client.get("/weather/history", headers=user))
        assert visited["place"] == ohio
        assert visited["temperature_celsius"] == weather["temperature"]
        assert await data(client.get("/weather/favourites", headers=user)) == [favourite]

        old_token = {"refresh_token": login.json()["data"]["refresh_token"]}
        refreshed = await client.post("/auth/refresh", json=old_token)
        assert (await data(client.get("/users/me", headers=bearer(refreshed))))["email"] == (
            CREDENTIALS["email"]
        )
        new_token = {"refresh_token": refreshed.json()["data"]["refresh_token"]}
        assert (await client.post("/auth/logout", json=new_token)).status_code == 204
        assert (await client.post("/auth/refresh", json=new_token)).status_code == 401
