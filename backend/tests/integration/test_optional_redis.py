"""Redis may fail at any time, and callers must not notice more than a missing answer."""

import asyncio
from collections.abc import AsyncIterator, Awaitable

import pytest
from pydantic import SecretStr
from redis.asyncio import Redis
from redis.exceptions import MaxConnectionsError
from structlog.testing import capture_logs

from app.cache.client import PAUSE_SECONDS, OptionalRedis, create_redis
from app.core.config import Settings


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
async def broken_redis(settings: Settings) -> AsyncIterator[Redis]:
    url = SecretStr("redis://localhost:1/0")
    redis = create_redis(settings.model_copy(update={"redis_url": url}))
    yield redis
    await redis.aclose()


async def test_a_working_redis_answers(redis: Redis) -> None:
    assert await OptionalRedis(redis).attempt(lambda r: r.ping()) is True


async def test_after_a_failure_redis_is_left_alone_for_a_while(
    broken_redis: Redis, clock: Clock
) -> None:
    optional = OptionalRedis(broken_redis, clock=clock)
    attempts = 0

    def ping(redis: Redis) -> Awaitable[bool]:
        nonlocal attempts
        attempts += 1
        return redis.ping()

    with capture_logs() as logs:
        assert await optional.attempt(ping) is None
        clock.now += PAUSE_SECONDS - 1
        assert await optional.attempt(ping) is None
    assert attempts == 1
    assert [log["event"] for log in logs] == ["redis_paused"]

    clock.now += 1
    await optional.attempt(ping)
    assert attempts == 2


async def test_redis_is_used_again_after_the_pause(redis: Redis, clock: Clock) -> None:
    optional = OptionalRedis(redis, clock=clock)

    async def fail(_: Redis) -> bool:
        raise TimeoutError

    assert await optional.attempt(fail) is None
    assert await optional.attempt(lambda r: r.ping()) is None
    clock.now += PAUSE_SECONDS

    assert await optional.attempt(lambda r: r.ping()) is True


async def test_one_refused_command_does_not_pause_the_rest(redis: Redis) -> None:
    """Redis is working: it answered, and the answer was no."""
    optional = OptionalRedis(redis)

    assert await optional.attempt(lambda r: r.config_set("no-such-setting", "1")) is None

    assert await optional.attempt(lambda r: r.ping()) is True


async def test_a_busy_connection_pool_does_not_pause_the_rest(redis: Redis) -> None:
    optional = OptionalRedis(redis)

    async def no_connection_left(_: Redis) -> bool:
        raise MaxConnectionsError

    assert await optional.attempt(no_connection_left) is None

    assert await optional.attempt(lambda r: r.ping()) is True


async def test_our_own_mistakes_are_not_hidden(redis: Redis) -> None:
    async def mistake(_: Redis) -> bool:
        raise KeyError("typo")

    with pytest.raises(KeyError):
        await OptionalRedis(redis).attempt(mistake)


async def test_a_cancelled_request_does_not_pause_redis(redis: Redis) -> None:
    optional = OptionalRedis(redis)
    request = asyncio.create_task(optional.attempt(lambda _: asyncio.sleep(60)))
    await asyncio.sleep(0)
    request.cancel()
    await asyncio.gather(request, return_exceptions=True)

    assert await optional.attempt(lambda r: r.ping()) is True
