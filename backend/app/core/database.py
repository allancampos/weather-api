"""The PostgreSQL engine and the sessions that use it."""

import asyncio

import structlog
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings

HEALTH_TIMEOUT_SECONDS = 2.0

logger = structlog.get_logger(__name__)


def create_engine(settings: Settings) -> AsyncEngine:
    """Build the connection pool. Nothing connects until the first query."""
    # pool_pre_ping replaces connections that died while idle, for example in a database restart.
    # hide_parameters keeps emails and password hashes out of error messages, and so out of logs.
    return create_async_engine(
        settings.database_url.get_secret_value(), pool_pre_ping=True, hide_parameters=True
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # By default a commit empties every loaded object, and reading one again would need a query
    # that an ordinary attribute cannot await.
    return async_sessionmaker(engine, expire_on_commit=False)


async def is_database_reachable(engine: AsyncEngine) -> bool:
    try:
        async with asyncio.timeout(HEALTH_TIMEOUT_SECONDS), engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    # OSError covers a refused connection and TimeoutError. SQLAlchemyError covers a failed login.
    except (OSError, SQLAlchemyError) as error:
        logger.warning("database_unreachable", error=type(error).__name__)
        return False
    return True
