"""Accounts and sessions, from HTTP request to HTTP response, with a real database and Redis."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from http.cookies import Morsel, SimpleCookie
from uuid import UUID

import httpx
import jwt
import pytest
from argon2 import PasswordHasher as Argon2
from fastapi import FastAPI
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from structlog.testing import capture_logs

from app.core.config import Settings
from app.core.security import PasswordCheck, PasswordHasher, hash_refresh_token
from app.main import create_app
from app.models import RefreshToken, User
from tests.accounts import CREDENTIALS, EMAIL, NATIVE, PASSWORD, bearer

COOKIE = "atmos_refresh"
REGISTER, LOGIN = "/api/v1/auth/register", "/api/v1/auth/login"
REFRESH, LOGOUT = "/api/v1/auth/refresh", "/api/v1/auth/logout"
ME = "/api/v1/users/me"


@pytest.fixture
async def app(migrated_database: Settings, redis: Redis) -> AsyncIterator[FastAPI]:
    app = create_app(migrated_database)
    async with app.router.lifespan_context(app):
        yield app


def new_client(app: FastAPI) -> httpx.AsyncClient:
    """A browser: it keeps cookies. https, because the cookie is not sent without it."""
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test")


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with new_client(app) as client:
        yield client


@pytest.fixture
async def registered(client: httpx.AsyncClient) -> httpx.AsyncClient:
    assert (await client.post(REGISTER, json=CREDENTIALS)).status_code == 201
    return client


async def log_in_natively(client: httpx.AsyncClient) -> str:
    response = await client.post(LOGIN, json=CREDENTIALS, headers=NATIVE)
    token: str = response.json()["data"]["refresh_token"]
    return token


async def test_no_database_connection_is_held_while_a_password_is_checked(
    app: FastAPI, registered: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checking is slow on purpose. Many logins at once would otherwise use up the pool."""
    held: list[int] = []
    hasher: PasswordHasher = app.state.password_hasher
    verify = hasher.verify

    async def watch(password: str, password_hash: str | None) -> PasswordCheck:
        held.append(app.state.engine.pool.checkedout())
        return await verify(password, password_hash)

    monkeypatch.setattr(hasher, "verify", watch)
    assert (await registered.post(LOGIN, json=CREDENTIALS)).status_code == 200
    assert held == [0]


async def refresh_natively(client: httpx.AsyncClient, token: str) -> httpx.Response:
    return await client.post(REFRESH, json={"refresh_token": token})


async def make_older(session: AsyncSession, age: timedelta) -> None:
    """As if every token had been created and replaced earlier."""
    await session.execute(
        update(RefreshToken).values(
            expires_at=RefreshToken.expires_at - age, replaced_at=RefreshToken.replaced_at - age
        )
    )
    await session.commit()


def cookie_of(response: httpx.Response) -> Morsel[str]:
    return SimpleCookie(response.headers["set-cookie"])[COOKIE]


def assert_problem(response: httpx.Response, status: int, code: str) -> None:
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.headers["content-type"] == "application/problem+json"


# Registration


async def test_registering_returns_the_new_user(client: httpx.AsyncClient) -> None:
    response = await client.post(REGISTER, json=CREDENTIALS)

    assert response.status_code == 201
    user = response.json()["data"]
    assert set(user) == {"id", "email", "created_at"}
    assert UUID(user["id"]).version == 7
    assert user["email"] == EMAIL
    assert "set-cookie" not in response.headers


async def test_only_a_hash_of_the_password_is_stored(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    [user] = await session.scalars(select(User))

    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


async def test_an_email_can_be_used_once_whatever_its_capitals(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    response = await registered.post(REGISTER, json=CREDENTIALS | {"email": "ADA@Example.com"})

    assert_problem(response, 409, "email_taken")
    assert await session.scalar(select(func.count()).select_from(User)) == 1


async def test_only_a_401_asks_the_client_to_log_in(registered: httpx.AsyncClient) -> None:
    taken = await registered.post(REGISTER, json=CREDENTIALS)
    no_token = await registered.get(ME)

    assert (taken.status_code, taken.headers.get("www-authenticate")) == (409, None)
    assert (no_token.status_code, no_token.headers.get("www-authenticate")) == (401, "Bearer")


async def test_two_simultaneous_registrations_make_one_account(client: httpx.AsyncClient) -> None:
    responses = await asyncio.gather(*(client.post(REGISTER, json=CREDENTIALS) for _ in range(2)))

    assert sorted(response.status_code for response in responses) == [201, 409]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"email": "not an email"}, "email"),
        ({"password": "x" * 11}, "password"),
        ({"password": "x" * 129}, "password"),
    ],
)
async def test_invalid_registrations_are_refused(
    client: httpx.AsyncClient, changes: dict[str, str], field: str
) -> None:
    response = await client.post(REGISTER, json=CREDENTIALS | changes)

    assert_problem(response, 422, "validation_error")
    assert [error["location"] for error in response.json()["errors"]] == [["body", field]]
    assert changes.get("password", PASSWORD) not in response.text


@pytest.mark.parametrize("length", [12, 128])
async def test_password_lengths_at_the_limits_are_accepted(
    client: httpx.AsyncClient, length: int
) -> None:
    credentials = {"email": EMAIL, "password": "x" * length}

    assert (await client.post(REGISTER, json=credentials)).status_code == 201
    assert (await client.post(LOGIN, json=credentials)).status_code == 200


# Login


async def test_a_browser_gets_the_refresh_token_in_a_cookie_only(
    registered: httpx.AsyncClient,
) -> None:
    response = await registered.post(LOGIN, json=CREDENTIALS)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data == {
        "access_token": data["access_token"],
        "token_type": "Bearer",
        "expires_in": 900,
        "refresh_token": None,
    }
    assert response.headers["cache-control"] == "no-store"
    cookie = cookie_of(response)
    assert cookie.value not in response.text
    assert cookie["httponly"] and cookie["secure"]
    assert cookie["samesite"].lower() == "strict"
    assert cookie["path"] == "/api/v1/auth"
    assert cookie["max-age"] == str(14 * 24 * 60 * 60)
    assert cookie["domain"] == ""


async def test_a_native_app_gets_the_refresh_token_in_the_body_only(
    registered: httpx.AsyncClient,
) -> None:
    response = await registered.post(LOGIN, json=CREDENTIALS, headers=NATIVE)

    assert response.json()["data"]["refresh_token"]
    assert "set-cookie" not in response.headers


async def test_only_a_hash_of_the_refresh_token_is_stored(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    token = await log_in_natively(registered)

    [stored] = await session.scalars(select(RefreshToken))
    assert stored.token_hash == hash_refresh_token(token)
    assert abs(stored.expires_at - datetime.now(UTC) - timedelta(days=14)) < timedelta(minutes=1)


async def test_capitals_in_the_email_do_not_matter(registered: httpx.AsyncClient) -> None:
    response = await registered.post(LOGIN, json=CREDENTIALS | {"email": "ADA@example.COM"})

    assert response.status_code == 200


async def test_a_wrong_password_and_an_unknown_email_look_the_same(
    registered: httpx.AsyncClient,
) -> None:
    wrong = await registered.post(LOGIN, json=CREDENTIALS | {"password": "wrong password"})
    unknown = await registered.post(LOGIN, json=CREDENTIALS | {"email": "grace@example.com"})

    for response in (wrong, unknown):
        assert_problem(response, 401, "invalid_credentials")
        assert response.headers["www-authenticate"] == "Bearer"
        assert "set-cookie" not in response.headers
    assert wrong.json()["detail"] == unknown.json()["detail"]


async def test_login_replaces_a_hash_made_with_older_settings(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    weak = Argon2(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
    await session.execute(update(User).values(password_hash=weak))
    await session.commit()

    assert (await registered.post(LOGIN, json=CREDENTIALS)).status_code == 200

    stored = await session.scalar(select(User.password_hash))
    assert stored is not None
    assert "m=65536,t=3,p=4" in stored
    assert (await registered.post(LOGIN, json=CREDENTIALS)).status_code == 200


async def test_login_removes_the_expired_tokens_of_this_user(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    grace = CREDENTIALS | {"email": "grace@example.com"}
    await registered.post(REGISTER, json=grace)
    hers = (await registered.post(LOGIN, json=grace, headers=NATIVE)).json()["data"]
    await log_in_natively(registered)
    await make_older(session, timedelta(days=15))

    current = [await log_in_natively(registered) for _ in range(2)]

    kept = set(await session.scalars(select(RefreshToken.token_hash)))
    assert kept == {hash_refresh_token(token) for token in [*current, hers["refresh_token"]]}


# The current user


async def test_the_access_token_opens_protected_endpoints(registered: httpx.AsyncClient) -> None:
    login = await registered.post(LOGIN, json=CREDENTIALS)

    response = await registered.get(ME, headers=bearer(login))

    assert response.status_code == 200
    assert response.json()["data"]["email"] == EMAIL
    assert set(response.json()["data"]) == {"id", "email", "created_at"}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer not-a-token"},
        {"Authorization": "Bearer"},
        {"Authorization": "Basic YWRhOnNlY3JldA=="},
    ],
)
async def test_without_a_valid_access_token_there_is_no_user(
    registered: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    await registered.post(LOGIN, json=CREDENTIALS)  # The cookie alone must not be enough.

    response = await registered.get(ME, headers=headers)

    assert_problem(response, 401, "not_authenticated")
    assert response.headers["www-authenticate"] == "Bearer"


async def test_an_expired_access_token_is_refused(
    registered: httpx.AsyncClient, session: AsyncSession, settings: Settings
) -> None:
    user_id = await session.scalar(select(User.id))
    expired = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) - timedelta(seconds=1)},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )

    response = await registered.get(ME, headers={"Authorization": f"Bearer {expired}"})

    assert_problem(response, 401, "not_authenticated")


async def test_the_token_of_a_deleted_user_is_refused(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    login = await registered.post(LOGIN, json=CREDENTIALS)
    await session.delete((await session.scalars(select(User))).one())
    await session.commit()

    assert_problem(await registered.get(ME, headers=bearer(login)), 401, "not_authenticated")


# Refresh


async def test_a_browser_refreshes_with_its_cookie(registered: httpx.AsyncClient) -> None:
    before = cookie_of(await registered.post(LOGIN, json=CREDENTIALS)).value

    response = await registered.post(REFRESH)

    assert response.status_code == 200
    assert response.json()["data"]["refresh_token"] is None
    assert response.headers["cache-control"] == "no-store"
    assert cookie_of(response).value != before
    assert (await registered.get(ME, headers=bearer(response))).status_code == 200
    assert (await registered.post(REFRESH)).status_code == 200


async def test_a_native_app_refreshes_with_the_body(registered: httpx.AsyncClient) -> None:
    before = await log_in_natively(registered)

    response = await refresh_natively(registered, before)

    after = response.json()["data"]["refresh_token"]
    assert after and after != before
    assert "set-cookie" not in response.headers
    assert (await refresh_natively(registered, after)).status_code == 200


async def test_a_script_cannot_trade_the_cookie_for_a_readable_token(
    registered: httpx.AsyncClient,
) -> None:
    await registered.post(LOGIN, json=CREDENTIALS)

    response = await registered.post(REFRESH, headers=NATIVE)

    assert response.status_code == 200
    assert response.json()["data"]["refresh_token"] is None


async def test_refreshing_needs_a_known_token(registered: httpx.AsyncClient) -> None:
    assert_problem(await registered.post(REFRESH), 401, "invalid_refresh_token")
    assert_problem(await refresh_natively(registered, "made up"), 401, "invalid_refresh_token")


async def test_a_session_ends_after_14_days_without_use(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    token = await log_in_natively(registered)
    await make_older(session, timedelta(days=14))

    assert_problem(await refresh_natively(registered, token), 401, "invalid_refresh_token")


async def test_each_refresh_gives_another_14_days(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    token = await log_in_natively(registered)
    await make_older(session, timedelta(days=13))
    token = (await refresh_natively(registered, token)).json()["data"]["refresh_token"]
    await make_older(session, timedelta(days=13))

    assert (await refresh_natively(registered, token)).status_code == 200


async def test_a_replaced_token_works_for_a_few_more_seconds(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Two open tabs can send the same token at almost the same moment."""
    token = await log_in_natively(registered)
    await refresh_natively(registered, token)
    await make_older(session, timedelta(seconds=8))

    second = await refresh_natively(registered, token)

    assert second.status_code == 200
    assert second.json()["data"]["refresh_token"] != token


async def test_using_a_replaced_token_does_not_extend_those_seconds(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    token = await log_in_natively(registered)
    await refresh_natively(registered, token)
    await make_older(session, timedelta(seconds=6))
    await refresh_natively(registered, token)
    await make_older(session, timedelta(seconds=6))

    assert (await refresh_natively(registered, token)).status_code == 401


async def test_a_stolen_token_ends_its_session_and_no_other(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    stolen = await log_in_natively(registered)
    other_device = await log_in_natively(registered)
    current = (await refresh_natively(registered, stolen)).json()["data"]["refresh_token"]
    await make_older(session, timedelta(seconds=11))

    with capture_logs() as logs:
        reused = await refresh_natively(registered, stolen)

    assert_problem(reused, 401, "invalid_refresh_token")
    assert_problem(await refresh_natively(registered, current), 401, "invalid_refresh_token")
    assert (await refresh_natively(registered, other_device)).status_code == 200
    [warning] = [log for log in logs if log["event"] == "refresh_token_reused"]
    assert warning["log_level"] == "warning"
    assert stolen not in str(logs)


async def test_simultaneous_refreshes_all_succeed(registered: httpx.AsyncClient) -> None:
    token = await log_in_natively(registered)

    responses = await asyncio.gather(*(refresh_natively(registered, token) for _ in range(5)))

    assert {response.status_code for response in responses} == {200}


# Logout


async def test_logging_out_ends_the_session_and_clears_the_cookie(
    registered: httpx.AsyncClient,
) -> None:
    token = cookie_of(await registered.post(LOGIN, json=CREDENTIALS)).value

    response = await registered.post(LOGOUT)

    assert response.status_code == 204
    assert response.content == b""
    cookie = cookie_of(response)
    assert (cookie.value, cookie["max-age"], cookie["path"]) == ("", "0", "/api/v1/auth")
    # A browser ignores a reply that would replace a Secure cookie with one that is not.
    assert (cookie["secure"], cookie["httponly"], cookie["samesite"]) == (True, True, "strict")
    assert not registered.cookies
    assert_problem(await refresh_natively(registered, token), 401, "invalid_refresh_token")


async def test_a_native_app_logs_out_with_the_body(registered: httpx.AsyncClient) -> None:
    token = await log_in_natively(registered)
    other_device = await log_in_natively(registered)

    response = await registered.post(LOGOUT, json={"refresh_token": token})

    assert response.status_code == 204
    assert "set-cookie" not in response.headers
    assert (await refresh_natively(registered, token)).status_code == 401
    assert (await refresh_natively(registered, other_device)).status_code == 200


async def test_logging_out_also_ends_the_tokens_that_replaced_this_one(
    registered: httpx.AsyncClient,
) -> None:
    token = await log_in_natively(registered)
    newer = (await refresh_natively(registered, token)).json()["data"]["refresh_token"]

    await registered.post(LOGOUT, json={"refresh_token": token})

    assert (await refresh_natively(registered, newer)).status_code == 401


async def test_logging_out_twice_is_fine(registered: httpx.AsyncClient) -> None:
    await registered.post(LOGIN, json=CREDENTIALS)

    assert [(await registered.post(LOGOUT)).status_code for _ in range(2)] == [204, 204]
    unknown = await registered.post(LOGOUT, json={"refresh_token": "made up"})
    assert unknown.status_code == 204


async def test_no_token_survives_a_logout_during_a_refresh(
    registered: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Whichever comes first, the session is over afterwards."""
    for _ in range(4):
        token = await log_in_natively(registered)
        await asyncio.gather(
            *(refresh_natively(registered, token) for _ in range(3)),
            registered.post(LOGOUT, json={"refresh_token": token}),
        )

        alive = select(func.count()).where(RefreshToken.revoked_at.is_(None))
        assert await session.scalar(alive) == 0
        await session.rollback()


# Requests from other websites


@pytest.mark.parametrize("path", [LOGIN, REFRESH, LOGOUT, REGISTER])
@pytest.mark.parametrize("origin", ["https://evil.example", "https://test.evil.example", "null"])
async def test_other_websites_cannot_use_the_session(
    registered: httpx.AsyncClient, path: str, origin: str
) -> None:
    await registered.post(LOGIN, json=CREDENTIALS)

    response = await registered.post(path, json=CREDENTIALS, headers={"Origin": origin})

    assert_problem(response, 403, "cross_origin_request")
    assert (await registered.post(REFRESH)).status_code == 200


async def test_our_own_website_can_use_the_session(registered: httpx.AsyncClient) -> None:
    own = {"Origin": "https://test"}

    assert (await registered.post(LOGIN, json=CREDENTIALS, headers=own)).status_code == 200
    assert (await registered.post(REFRESH, headers=own)).status_code == 200


# Limits


async def test_five_login_attempts_a_minute_for_each_email(registered: httpx.AsyncClient) -> None:
    wrong = CREDENTIALS | {"password": "wrong password"}
    for _ in range(5):
        assert (await registered.post(LOGIN, json=wrong)).status_code == 401

    refused = await registered.post(LOGIN, json=CREDENTIALS)
    other = await registered.post(LOGIN, json=wrong | {"email": "grace@example.com"})

    assert_problem(refused, 429, "rate_limited")
    assert 0 < int(refused.headers["retry-after"]) <= 60
    assert other.status_code == 401


async def test_trying_many_emails_from_one_address_is_limited(client: httpx.AsyncClient) -> None:
    """Registration counts too, because it hashes a password and reveals which emails exist."""
    for number in range(10):
        email = {"email": f"user{number}@example.com"}
        assert (await client.post(REGISTER, json=CREDENTIALS | email)).status_code == 201
        assert (await client.post(LOGIN, json=CREDENTIALS | email)).status_code == 200

    for path in (REGISTER, LOGIN):
        assert_problem(await client.post(path, json=CREDENTIALS), 429, "rate_limited")
    assert (await client.post(REFRESH)).status_code == 200


# Outages


async def test_accounts_work_without_redis(migrated_database: Settings) -> None:
    without_redis = migrated_database.model_copy(
        update={"redis_url": SecretStr("redis://localhost:1/0")}
    )
    app = create_app(without_redis)
    async with app.router.lifespan_context(app), new_client(app) as client:
        assert (await client.post(REGISTER, json=CREDENTIALS)).status_code == 201
        assert (await client.post(LOGIN, json=CREDENTIALS)).status_code == 200


async def test_a_database_outage_is_a_503(settings: Settings, redis: Redis) -> None:
    without_database = settings.model_copy(
        update={"database_url": SecretStr("postgresql+asyncpg://atmos:atmos@localhost:1/atmos")}
    )
    app = create_app(without_database)
    async with app.router.lifespan_context(app), new_client(app) as client:
        response = await client.post(LOGIN, json=CREDENTIALS)

    assert_problem(response, 503, "database_unavailable")
