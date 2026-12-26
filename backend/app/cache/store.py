"""Stores values in Redis. When Redis is down, everything is simply not in the cache."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import structlog
from pydantic import ValidationError

from app.cache.client import OptionalRedis
from app.cache.entries import NO_PLACE, Entry

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Cached[T]:
    value: T
    is_fresh: bool


class Cache(Protocol):
    """What services need from a cache. Neither method fails: a broken cache is an empty one."""

    async def get[T](self, entry: Entry[T]) -> Cached[T] | None: ...

    async def set[T](self, entry: Entry[T], value: T) -> None: ...


def utc_now() -> datetime:
    return datetime.now(UTC)


class RedisCache:
    """A Cache."""

    def __init__(self, redis: OptionalRedis, *, clock: Callable[[], datetime] = utc_now) -> None:
        self._redis = redis
        self._clock = clock

    async def get[T](self, entry: Entry[T]) -> Cached[T] | None:
        text = await self._redis.attempt(lambda redis: redis.get(entry.key))
        if text is None:
            return None
        try:
            stored = entry.model.model_validate_json(text)
        except ValidationError:
            # Probably written by another version of the code. The next set() replaces it.
            logger.warning("cache_entry_unreadable", kind=entry.kind)
            return None
        age = self._clock() - stored.stored_at
        return Cached(stored.value, is_fresh=age < entry.lifetime.fresh_for)

    async def set[T](self, entry: Entry[T], value: T) -> None:
        found_nothing = value is None or value == []
        lifetime = NO_PLACE if found_nothing else entry.lifetime
        text = entry.model(stored_at=self._clock(), value=value).model_dump_json()
        # One command stores the value and its expiry, so no entry can be left without one.
        await self._redis.attempt(lambda redis: redis.set(entry.key, text, ex=lifetime.kept_for))
