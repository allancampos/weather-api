import asyncio
from collections.abc import Awaitable, Callable

from app.domain.errors import DatabaseUnavailable
from app.domain.health import HealthReport

type Probe = Callable[[], Awaitable[bool]]


class HealthService:
    """Decides what the state of each dependency means for the application as a whole."""

    def __init__(self, *, database: Probe, redis: Probe) -> None:
        self._database = database
        self._redis = redis

    async def check(self) -> HealthReport:
        database_up, redis_up = await asyncio.gather(self._database(), self._redis())
        if not database_up:
            raise DatabaseUnavailable
        return HealthReport(
            status="ok" if redis_up else "degraded",
            database="ok",
            redis="ok" if redis_up else "unavailable",
        )
