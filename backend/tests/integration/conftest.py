"""A throwaway database, built by the real migrations, and a Redis without our keys."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import URL, make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from alembic import command
from app.cache.client import create_redis
from app.core.config import Settings
from tests.conftest import make_settings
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

BACKEND = Path(__file__).resolve().parents[2]


async def run_on_server(url: URL, statement: str) -> None:
    # CREATE and DROP DATABASE are refused inside a transaction, hence AUTOCOMMIT.
    engine = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with engine.connect() as connection:
        await connection.execute(text(statement))
    await engine.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(toml_file=BACKEND / "pyproject.toml")


@contextmanager
def new_database(settings: Settings, *, template: str = "template1") -> Iterator[Settings]:
    """A copy of the template, deleted afterwards. PostgreSQL's template1 has no tables."""
    server = make_url(settings.database_url.get_secret_value())
    name = f"atmos_test_{uuid4().hex}"
    url = server.set(database=name).render_as_string(hide_password=False)
    asyncio.run(run_on_server(server, f"CREATE DATABASE {name} TEMPLATE {template}"))
    try:
        yield settings.model_copy(update={"database_url": SecretStr(url)})
    finally:
        asyncio.run(run_on_server(server, f"DROP DATABASE {name} WITH (FORCE)"))


def set_environment(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> None:
    """Alembic reads its settings from the environment, as in production."""
    monkeypatch.setenv("DATABASE_URL", settings.database_url.get_secret_value())
    monkeypatch.setenv("REDIS_URL", settings.redis_url.get_secret_value())
    monkeypatch.setenv("OPENWEATHER_API_KEY", settings.openweather_api_key.get_secret_value())
    monkeypatch.setenv("JWT_SECRET", settings.jwt_secret.get_secret_value())


@pytest.fixture
def empty_database(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    """A new database with no tables."""
    with new_database(settings) as empty:
        set_environment(monkeypatch, empty)
        yield empty


@pytest.fixture(scope="session")
def migrated_template(alembic_config: Config) -> Iterator[str]:
    """The name of a database built by the real migrations.

    Copying it takes a fraction of the time that running the migrations for each test would.
    """
    with new_database(make_settings()) as template, pytest.MonkeyPatch.context() as monkeypatch:
        set_environment(monkeypatch, template)
        command.upgrade(alembic_config, "head")
        name = make_url(template.database_url.get_secret_value()).database
        assert name is not None
        yield name


@pytest.fixture
def migrated_database(
    settings: Settings, migrated_template: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Settings]:
    """A new database with every table and no rows."""
    with new_database(settings, template=migrated_template) as migrated:
        set_environment(monkeypatch, migrated)
        yield migrated


@pytest.fixture
async def session(migrated_database: Settings) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(migrated_database.database_url.get_secret_value())
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def redis(settings: Settings) -> AsyncIterator[Redis]:
    """Without the keys that an earlier test left behind."""
    redis = create_redis(settings)
    if left_behind := [key async for key in redis.scan_iter("atmos:*")]:
        await redis.delete(*left_behind)
    yield redis
    await redis.aclose()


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
