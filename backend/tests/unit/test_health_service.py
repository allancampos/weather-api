import pytest

from app.domain.errors import DatabaseUnavailable
from app.services.health import HealthService


async def up() -> bool:
    return True


async def down() -> bool:
    return False


async def test_everything_up_is_ok() -> None:
    report = await HealthService(database=up, redis=up).check()

    assert (report.status, report.database, report.redis) == ("ok", "ok", "ok")


async def test_redis_down_is_only_degraded() -> None:
    report = await HealthService(database=up, redis=down).check()

    assert (report.status, report.database, report.redis) == ("degraded", "ok", "unavailable")


async def test_database_down_is_an_error() -> None:
    with pytest.raises(DatabaseUnavailable):
        await HealthService(database=down, redis=up).check()
