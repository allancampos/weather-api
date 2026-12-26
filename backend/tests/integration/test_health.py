"""GET /health against real PostgreSQL and Redis, and with each of them failing."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import make_url

from app.core.config import Settings
from app.main import create_app

CLOSED_PORT = 1


async def get_health(settings: Settings, **overrides: str) -> httpx.Response:
    changes: dict[str, Any] = {name: SecretStr(value) for name, value in overrides.items()}
    app = create_app(settings.model_copy(update=changes))
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        return await client.get("/api/v1/health")


@asynccontextmanager
async def silent_server() -> AsyncIterator[int]:
    """Accept connections and never answer, like a frozen service."""

    async def hold(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read()
        writer.close()

    server = await asyncio.start_server(hold, "127.0.0.1", 0)
    try:
        yield server.sockets[0].getsockname()[1]
    finally:
        server.close()


async def test_healthy(settings: Settings) -> None:
    response = await get_health(settings)

    assert response.status_code == 200
    assert response.json() == {
        "data": {"status": "ok", "database": "ok", "redis": "ok"},
        "meta": {"request_id": response.headers["x-request-id"]},
    }


async def test_redis_down_is_degraded_but_still_200(settings: Settings) -> None:
    response = await get_health(settings, redis_url=f"redis://localhost:{CLOSED_PORT}/0")

    assert response.status_code == 200
    assert response.json()["data"] == {
        "status": "degraded",
        "database": "ok",
        "redis": "unavailable",
    }


@pytest.mark.parametrize(
    "wrong_part",
    [
        pytest.param({"port": CLOSED_PORT}, id="refused"),
        pytest.param({"password": "wrong"}, id="bad-password"),
        pytest.param({"database": "missing"}, id="no-such-database"),
    ],
)
async def test_database_down_is_503(settings: Settings, wrong_part: dict[str, Any]) -> None:
    url = make_url(settings.database_url.get_secret_value()).set(**wrong_part)
    database_url = url.render_as_string(hide_password=False)

    response = await get_health(settings, database_url=database_url)

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "database_unavailable"


async def test_frozen_services_do_not_hang_the_check(settings: Settings) -> None:
    async with silent_server() as port:
        started = time.monotonic()
        response = await get_health(
            settings,
            database_url=f"postgresql+asyncpg://atmos:atmos@localhost:{port}/atmos",
            redis_url=f"redis://localhost:{port}/0",
        )
        elapsed = time.monotonic() - started

    assert response.status_code == 503
    assert elapsed < 4
