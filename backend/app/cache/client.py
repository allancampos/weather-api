"""The Redis connection. Weather caching is built on top of it in a later phase."""

import structlog
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError

from app.core.config import Settings

# Redis is an optimisation, so a slow Redis must never make a request slower than having none.
TIMEOUT_SECONDS = 0.25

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
