import asyncio

import pytest

from app.core.single_flight import SingleFlight


class Work:
    """Counts how often it runs, and finishes when told to."""

    def __init__(self, *, error: Exception | None = None) -> None:
        self.runs = 0
        self.finish = asyncio.Event()
        self._error = error

    async def __call__(self) -> int:
        self.runs += 1
        await self.finish.wait()
        if self._error is not None:
            raise self._error
        return self.runs


async def test_simultaneous_callers_share_one_run() -> None:
    flights, work = SingleFlight(), Work()
    callers = [asyncio.create_task(flights.run("dublin", work)) for _ in range(10)]
    await asyncio.sleep(0)

    work.finish.set()

    assert await asyncio.gather(*callers) == [1] * 10


async def test_different_keys_run_separately() -> None:
    flights, dublin, cork = SingleFlight(), Work(), Work()
    dublin.finish.set()
    cork.finish.set()

    await asyncio.gather(flights.run("dublin", dublin), flights.run("cork", cork))

    assert (dublin.runs, cork.runs) == (1, 1)


async def test_a_later_caller_starts_again() -> None:
    flights, work = SingleFlight(), Work()
    work.finish.set()

    assert [await flights.run("dublin", work), await flights.run("dublin", work)] == [1, 2]


async def test_a_failure_reaches_every_caller_and_is_not_remembered() -> None:
    flights, work = SingleFlight(), Work(error=ValueError("failed"))
    callers = [asyncio.create_task(flights.run("dublin", work)) for _ in range(3)]
    await asyncio.sleep(0)
    work.finish.set()

    results = await asyncio.gather(*callers, return_exceptions=True)

    assert [str(result) for result in results] == ["failed"] * 3
    with pytest.raises(ValueError, match="failed"):
        await flights.run("dublin", work)
    assert work.runs == 2


async def test_one_caller_giving_up_does_not_stop_the_others() -> None:
    flights, work = SingleFlight(), Work()
    first, second = (asyncio.create_task(flights.run("dublin", work)) for _ in range(2))
    await asyncio.sleep(0)

    first.cancel()
    await asyncio.sleep(0)
    work.finish.set()

    assert await second == 1
    assert first.cancelled()
