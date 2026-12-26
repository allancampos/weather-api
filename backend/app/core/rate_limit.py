"""Allows a number of calls in any period of a given length."""

import time
from collections import deque

from app.cache.client import OptionalRedis

# Redis runs a script as one step, so two requests cannot both take the last place. The list holds
# the time of each allowed call, oldest first. The answer is how long to wait, in milliseconds.
TAKE = """
local time = redis.call('TIME')
local now = time[1] * 1000 + math.floor(time[2] / 1000)
local limit, window = tonumber(ARGV[1]), tonumber(ARGV[2])
local oldest = redis.call('LINDEX', KEYS[1], 0)
while oldest and tonumber(oldest) <= now - window do
    redis.call('LPOP', KEYS[1])
    oldest = redis.call('LINDEX', KEYS[1], 0)
end
if redis.call('LLEN', KEYS[1]) < limit then
    redis.call('RPUSH', KEYS[1], now)
    redis.call('PEXPIRE', KEYS[1], window)
    return 0
end
return oldest + window - now
"""


class RateLimiter:
    """Counts in Redis, so that all processes share one count.

    While Redis is down each process counts for itself, which allows more calls in total but
    never an unlimited number.
    """

    def __init__(
        self, redis: OptionalRedis, *, name: str, limit: int, window_seconds: float = 60
    ) -> None:
        self._redis = redis
        self._name = name
        self._limit = limit
        self._window = window_seconds
        self._local: dict[str, deque[float]] = {}
        self._cleaned_at = time.monotonic()

    async def take(self, subject: str) -> float:
        """Use one call. Returns 0 when it is allowed, or else the seconds until one will be."""
        key = f"atmos:v1:limit:{self._name}:{subject}"
        window_ms = round(self._window * 1000)
        wait_ms = await self._redis.attempt(
            lambda redis: redis.register_script(TAKE)(keys=[key], args=[self._limit, window_ms])
        )
        return self._take_locally(subject) if wait_ms is None else int(wait_ms) / 1000

    def _take_locally(self, subject: str) -> float:
        now = time.monotonic()
        self._forget_old_subjects(now)
        calls = self._local.setdefault(subject, deque())
        while calls and calls[0] <= now - self._window:
            calls.popleft()
        if len(calls) < self._limit:
            calls.append(now)
            return 0
        return calls[0] + self._window - now

    def _forget_old_subjects(self, now: float) -> None:
        if now - self._cleaned_at < self._window:
            return
        self._cleaned_at = now
        self._local = {
            subject: calls
            for subject, calls in self._local.items()
            if calls[-1] > now - self._window
        }
