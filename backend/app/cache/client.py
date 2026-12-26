"""The Redis connection, and how the application copes without it."""

import time
from collections.abc import Awaitable, Callable

import structlog
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import MaxConnectionsError, RedisError, ResponseError

from app.core.config import Settings

# Redis is an optimisation, so a slow Redis must never make a request slower than having none.
TIMEOUT_SECONDS = 0.25
# Otherwise every command during an outage would wait for that timeout.
PAUSE_SECONDS = 30.0

logger = structlog.get_logger(__name__)


def create_redis(settings: Settings) -> Redis:
    """Build the client. Nothing connects until the first command."""
    return Redis.from_url(
        settings.redis_url.get_secret_value(),
        decode_responses=True,
        socket_connect_timeout=TIMEOUT_SECONDS,
        socket_timeout=TIMEOUT_SECONDS,
        # The default retries with growing pauses, which would defeat the timeout above.
        retry=Retry(NoBackoff(), retries=0),
    )


async def is_redis_reachable(redis: Redis) -> bool:
    try:
        await redis.ping()
    except (OSError, RedisError) as error:
        logger.warning("redis_unreachable", error=type(error).__name__)
        return False
    return True


class OptionalRedis:
    """Redis for callers that can do without it. After a failure it is left alone for a while."""

    def __init__(self, redis: Redis, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._redis = redis
        self._clock = clock
        self._paused_until = 0.0

    async def attempt[T](self, command: Callable[[Redis], Awaitable[T]]) -> T | None:
        """The command's result, or None when Redis could not give one."""
        if self._clock() < self._paused_until:
            return None
        try:
            return await command(self._redis)
        except (ResponseError, MaxConnectionsError) as error:
            # Redis refused one command, or we are briefly out of connections. It is not down.
            logger.warning("redis_command_failed", error=type(error).__name__)
        except (OSError, RedisError) as error:
            self._paused_until = self._clock() + PAUSE_SECONDS
            logger.warning("redis_paused", error=type(error).__name__, seconds=PAUSE_SECONDS)
        return None
