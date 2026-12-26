"""Alembic runs this file for every command. It connects the migrations to our settings."""

import asyncio

from sqlalchemy import Connection

from alembic import context
from app.core.config import Settings
from app.core.database import create_engine
from app.core.logging import configure_logging
from app.models import Base

settings = Settings()


def run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_server_default=True
    )
    with context.begin_transaction():
        context.run_migrations()


async def connect_and_run() -> None:
    engine = create_engine(settings)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


def print_sql() -> None:
    """For --sql: write the statements to the terminal without connecting."""
    context.configure(
        url=settings.database_url.get_secret_value(),
        target_metadata=Base.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    # No logging here: our logs share the terminal, and would end up in the middle of the SQL.
    print_sql()
else:
    configure_logging(level=settings.log_level, json_output=settings.app_env == "production")
    asyncio.run(connect_and_run())
