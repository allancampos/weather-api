"""Password hashes and tokens, without HTTP or a database."""

import asyncio
import base64
import hashlib
import json
import threading
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid7

import jwt
import pytest
from argon2 import PasswordHasher as Argon2
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.security import (
    ACCESS_TOKEN_LIFETIME,
    AccessTokens,
    PasswordHasher,
    create_refresh_token,
    hash_refresh_token,
)
from app.domain.errors import NotAuthenticated

SECRET = "a secret of at least 32 bytes, for tests"
PASSWORD = "correct horse battery"


@pytest.fixture(scope="module")
def hasher() -> PasswordHasher:
    return PasswordHasher()


async def test_a_password_matches_only_its_own_hash(hasher: PasswordHasher) -> None:
    stored = await hasher.hash(PASSWORD)

    assert (await hasher.verify(PASSWORD, stored)).matches
    assert not (await hasher.verify(PASSWORD.upper(), stored)).matches


async def test_hashes_are_argon2id_with_a_new_salt_each_time(hasher: PasswordHasher) -> None:
    first, second = await hasher.hash(PASSWORD), await hasher.hash(PASSWORD)

    assert first.startswith("$argon2id$")
    assert first != second


async def test_the_same_letters_typed_on_another_keyboard_match(hasher: PasswordHasher) -> None:
    """é is one code point on some systems, and e plus an accent on others."""
    stored = await hasher.hash("caf\u00e9 caf\u00e9 caf\u00e9")

    assert (await hasher.verify("cafe\u0301 cafe\u0301 cafe\u0301", stored)).matches


async def test_a_hash_made_with_older_settings_is_replaced(hasher: PasswordHasher) -> None:
    weak = Argon2(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)

    check = await hasher.verify(PASSWORD, weak)

    assert check.matches
    assert check.new_hash is not None
    assert (await hasher.verify(PASSWORD, check.new_hash)).new_hash is None


async def test_without_a_user_nothing_matches_but_the_work_is_done(hasher: PasswordHasher) -> None:
    """Otherwise a quick reply would reveal that an email has no account."""
    stored = await hasher.hash(PASSWORD)
    await hasher.verify("warm up", None)

    async def fastest(password_hash: str | None) -> float:
        times = []
        for _ in range(5):
            started = time.perf_counter()
            assert not (await hasher.verify("wrong", password_hash)).matches
            times.append(time.perf_counter() - started)
        return min(times)

    known, unknown = await fastest(stored), await fastest(None)
    assert 0.5 < unknown / known < 2


async def test_a_rush_of_logins_cannot_use_up_the_memory(
    hasher: PasswordHasher, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each hash needs 64 MB while it runs, so only two run at once and the rest wait."""
    lock = threading.Lock()
    running = most_running = 0

    def slow_hash(_hasher: Argon2Hasher, _password: str, **_options: object) -> str:
        nonlocal running, most_running
        with lock:
            running += 1
            most_running = max(most_running, running)
        time.sleep(0.02)
        with lock:
            running -= 1
        return "a hash"

    monkeypatch.setattr(Argon2Hasher, "hash", slow_hash)

    await asyncio.gather(*(hasher.hash(PASSWORD) for _ in range(6)))

    assert most_running == 2


async def test_hashing_does_not_block_other_requests(hasher: PasswordHasher) -> None:
    hashing = asyncio.create_task(hasher.hash(PASSWORD))
    turns = 0
    while not hashing.done():
        await asyncio.sleep(0.001)
        turns += 1

    assert turns > 3


def test_an_access_token_names_its_user() -> None:
    tokens = AccessTokens(SECRET)
    user_id = uuid7()

    assert tokens.read(tokens.create(user_id)) == user_id


def test_an_access_token_lasts_15_minutes_and_holds_nothing_private() -> None:
    token = AccessTokens(SECRET).create(uuid7())

    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
    assert set(claims) == {"sub", "iat", "exp"}
    assert claims["exp"] - claims["iat"] == 15 * 60 == ACCESS_TOKEN_LIFETIME.total_seconds()


def forged(**changes: object) -> dict[str, object]:
    now = datetime.now(UTC)
    claims = {"sub": str(uuid7()), "iat": now, "exp": now + timedelta(minutes=5)} | changes
    return {name: value for name, value in claims.items() if value is not None}


def unsigned() -> str:
    def part(value: dict[str, object]) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    return f"{part({'alg': 'none'})}.{part({'sub': str(uuid7()), 'iat': 0, 'exp': 2**40})}."


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("not-a-token", id="not a JWT"),
        pytest.param(unsigned(), id="unsigned"),
        pytest.param(jwt.encode(forged(), "another secret of 32 bytes or more"), id="other secret"),
        pytest.param(jwt.encode(forged(), SECRET * 2, algorithm="HS512"), id="other algorithm"),
        pytest.param(jwt.encode(forged(exp=datetime(2020, 1, 1, tzinfo=UTC)), SECRET), id="old"),
        pytest.param(jwt.encode(forged(exp=None), SECRET), id="no expiry"),
        pytest.param(jwt.encode(forged(sub=None), SECRET), id="no user"),
        pytest.param(jwt.encode(forged(sub="42"), SECRET), id="user is not a UUID"),
    ],
)
def test_other_access_tokens_are_refused(token: str) -> None:
    with pytest.raises(NotAuthenticated):
        AccessTokens(SECRET).read(token)


def test_refresh_tokens_are_random_and_stored_as_a_hash() -> None:
    first, second = create_refresh_token(), create_refresh_token()

    assert first != second
    assert len(base64.urlsafe_b64decode(first + "=")) == 32
    assert hash_refresh_token(first) == hashlib.sha256(first.encode()).digest()
