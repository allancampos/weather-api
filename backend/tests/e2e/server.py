"""The real application for the browser tests, with a stand-in for OpenWeather.

Playwright starts this (see frontend/playwright.config.ts): uv run python -m tests.e2e.server

PostgreSQL, Redis, the migrations and all of app/ are real. The database is deleted and built again
at every start, so a run never sees what an earlier one left behind.
"""

import asyncio
import os
from contextlib import suppress

import uvicorn
from alembic.config import Config
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import make_url
from sqlalchemy.engine import URL

from alembic import command
from app import main
from app.cache.client import create_redis
from app.core.config import Settings
from tests.conftest import make_settings
from tests.e2e.world import SimulatedWorld
from tests.integration.conftest import BACKEND, run_on_server

PORT = 8100
DATABASE = "atmos_e2e"
# Database 0 belongs to development, and pytest counts down from 15.
REDIS_URL = os.environ.get("E2E_REDIS_URL", "redis://localhost:6379/1")


async def prepare(server: URL, settings: Settings) -> None:
    await run_on_server(server, f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)")
    await run_on_server(server, f"CREATE DATABASE {DATABASE}")
    redis = create_redis(settings)
    if left_behind := [key async for key in redis.scan_iter("atmos:*")]:
        await redis.delete(*left_behind)
    await redis.aclose()


def migrate(settings: Settings) -> None:
    os.environ["DATABASE_URL"] = settings.database_url.get_secret_value()
    os.environ["REDIS_URL"] = settings.redis_url.get_secret_value()
    os.environ["OPENWEATHER_API_KEY"] = settings.openweather_api_key.get_secret_value()
    os.environ["JWT_SECRET"] = settings.jwt_secret.get_secret_value()
    command.upgrade(Config(toml_file=BACKEND / "pyproject.toml"), "head")


def build(settings: Settings) -> FastAPI:
    # All tests share the budget for OpenWeather, and together they are busier than one minute
    # allows. The limits for each visitor stay as they are: every test has its own address.
    main.OPENWEATHER_CALLS_PER_MINUTE = 100_000
    world = SimulatedWorld()
    app = main.create_app(settings, openweather_transport=world.transport)

    # Outside /api, so the web server in front never passes it on. Only the tests reach it.
    @app.put("/e2e/outage", status_code=204, include_in_schema=False)
    async def set_outage(latitude: float, is_down: bool) -> None:
        """OpenWeather fails for every place at this latitude until told otherwise."""
        world.set_outage(latitude, is_down=is_down)

    return app


def run() -> None:
    settings = make_settings()
    server = make_url(settings.database_url.get_secret_value())
    url = server.set(database=DATABASE).render_as_string(hide_password=False)
    settings = settings.model_copy(
        update={
            "log_level": "WARNING",
            "database_url": SecretStr(url),
            "redis_url": SecretStr(REDIS_URL),
        }
    )
    asyncio.run(prepare(server, settings))
    migrate(settings)
    # Trusting X-Forwarded-For from this machine is Uvicorn's default. It is written out here
    # because the tests rely on it to be different visitors.
    with suppress(KeyboardInterrupt):
        uvicorn.run(
            build(settings), port=PORT, forwarded_allow_ips="127.0.0.1", log_level="warning"
        )


if __name__ == "__main__":
    run()
