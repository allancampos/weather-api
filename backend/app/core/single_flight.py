import asyncio
from collections.abc import Callable, Coroutine
from typing import Any


class SingleFlight:
    """Lets simultaneous callers with the same key share one run of the same work.

    It works within one process. Two processes can still do the same work at the same time.
    """

    def __init__(self) -> None:
        self._running: dict[str, asyncio.Task[Any]] = {}

    async def run[T](self, key: str, work: Callable[[], Coroutine[Any, Any, T]]) -> T:
        # There is no await between looking for a task and adding one, so no other caller can get
        # in between.
        task = self._running.get(key)
        if task is None:
            task = asyncio.create_task(work())
            self._running[key] = task
            task.add_done_callback(lambda _: self._running.pop(key))
        # Without shield, one caller that gives up would cancel the work for all the others.
        result: T = await asyncio.shield(task)
        return result
