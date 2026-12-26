"""The same limit, counted in Redis and, when Redis is down, in this process."""

import asyncio
from collections.abc import AsyncIterator

import pytest
from pydantic import SecretStr
from redis.asyncio import Redis

from app.cache.client import OptionalRedis, create_redis
from app.core.config import Settings
from app.core.rate_limit import RateLimiter


@pytest.fixture(params=["redis up", "redis down"])
async def counter(
    request: pytest.FixtureRequest, settings: Settings, redis: Redis
) -> AsyncIterator[OptionalRedis]:
    if request.param == "redis up":
        yield OptionalRedis(redis)
        return
    url = SecretStr("redis://localhost:1/0")
    broken = create_redis(settings.model_copy(update={"redis_url": url}))
    yield OptionalRedis(broken)
    await broken.aclose()


async def test_calls_over_the_limit_are_told_how_long_to_wait(counter: OptionalRedis) -> None:
    limiter = RateLimiter(counter, name="test", limit=3, window_seconds=60)

    waits = [await limiter.take("ada") for _ in range(5)]

    assert waits[:3] == [0, 0, 0]
    assert all(59 < wait <= 60 for wait in waits[3:])


async def test_each_subject_has_its_own_allowance(counter: OptionalRedis) -> None:
    limiter = RateLimiter(counter, name="test", limit=1, window_seconds=60)

    assert await limiter.take("ada") == 0
    assert await limiter.take("grace") == 0
    assert await limiter.take("ada") > 0


async def test_the_window_slides(counter: OptionalRedis) -> None:
    """Each call is given back one window after it was made, not at a fixed minute."""
    limiter = RateLimiter(counter, name="test", limit=2, window_seconds=0.6)

    assert await limiter.take("ada") == 0
    await asyncio.sleep(0.4)
    assert await limiter.take("ada") == 0
    await asyncio.sleep(0.3)  # Only the first call is more than 0.6 seconds old.

    assert await limiter.take("ada") == 0
    assert await limiter.take("ada") > 0


async def test_refused_calls_do_not_extend_the_wait(counter: OptionalRedis) -> None:
    limiter = RateLimiter(counter, name="test", limit=1, window_seconds=0.5)
    await limiter.take("ada")
    for _ in range(5):
        await limiter.take("ada")
        await asyncio.sleep(0.05)
    await asyncio.sleep(0.3)

    assert await limiter.take("ada") == 0


async def test_simultaneous_calls_cannot_slip_past_the_limit(counter: OptionalRedis) -> None:
    limiter = RateLimiter(counter, name="test", limit=10, window_seconds=60)

    waits = await asyncio.gather(*(limiter.take("ada") for _ in range(50)))

    assert waits.count(0) == 10


async def test_two_processes_share_one_allowance_through_redis(redis: Redis) -> None:
    first, second = (
        RateLimiter(OptionalRedis(redis), name="test", limit=1, window_seconds=60) for _ in range(2)
    )

    assert await first.take("ada") == 0
    assert await second.take("ada") > 0


async def test_counters_leave_redis_after_the_window(redis: Redis) -> None:
    await RateLimiter(OptionalRedis(redis), name="test", limit=5, window_seconds=60).take("ada")

    assert 59_000 < await redis.pttl("atmos:v1:limit:test:ada") <= 60_000


async def test_local_counters_do_not_pile_up(settings: Settings) -> None:
    """Without this, a long Redis outage would keep a counter for every address ever seen."""
    url = SecretStr("redis://localhost:1/0")
    broken = create_redis(settings.model_copy(update={"redis_url": url}))
    limiter = RateLimiter(OptionalRedis(broken), name="test", limit=5, window_seconds=0.1)
    for number in range(100):
        await limiter.take(f"visitor {number}")
    await asyncio.sleep(0.25)

    await limiter.take("someone else")

    assert set(limiter._local) == {"someone else"}
    await broken.aclose()
