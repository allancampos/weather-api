"""The migrations, run by the same Alembic setup that a deployment uses."""

import asyncio
from collections.abc import Callable

import pytest
from alembic.config import Config
from sqlalchemy import CheckConstraint, Inspector, inspect
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import command
from app.core.config import Settings
from app.models import Base

TABLES = {"users", "favourite_cities", "weather_search_history", "refresh_tokens"}


def inspect_database[ResultT](settings: Settings, read: Callable[[Inspector], ResultT]) -> ResultT:
    async def connect_and_read() -> ResultT:
        engine = create_async_engine(settings.database_url.get_secret_value())
        async with engine.connect() as connection:
            result = await connection.run_sync(lambda sync: read(inspect(sync)))
        await engine.dispose()
        return result

    return asyncio.run(connect_and_read())


def table_names(settings: Settings) -> set[str]:
    return inspect_database(settings, lambda database: set(database.get_table_names()))


def test_upgrade_creates_every_table(migrated_database: Settings) -> None:
    assert table_names(migrated_database) == TABLES | {"alembic_version"}


@pytest.mark.usefixtures("migrated_database")
def test_migrations_match_the_models(alembic_config: Config) -> None:
    """Fails when a model changes and nobody writes the migration for it."""
    command.check(alembic_config)


def test_check_constraints_match_the_models(migrated_database: Settings) -> None:
    """Alembic compares no check constraints, so the test above cannot notice a missing one."""
    in_models = {
        str(constraint.name)
        for table in Base.metadata.tables.values()
        for owner in (table, *table.columns)
        for constraint in owner.constraints
        if isinstance(constraint, CheckConstraint)
    }

    in_database = inspect_database(
        migrated_database,
        lambda database: {
            check["name"] for table in TABLES for check in database.get_check_constraints(table)
        },
    )

    assert in_database == in_models


def test_downgrade_removes_every_table(migrated_database: Settings, alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")

    assert table_names(migrated_database) == {"alembic_version"}


@pytest.mark.usefixtures("empty_database")
def test_offline_mode_prints_only_sql(
    alembic_config: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    command.upgrade(alembic_config, "head", sql=True)

    output = capsys.readouterr().out
    assert output.startswith("BEGIN;")
    assert "CREATE TABLE users" in output
