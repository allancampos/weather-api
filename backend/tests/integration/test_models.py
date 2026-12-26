"""The rules that PostgreSQL itself enforces, whatever the application code does."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Base, FavouriteCity, RefreshToken, User, WeatherSearchHistory

DUBLIN: dict[str, Any] = {
    "name": "Dublin",
    "state": "Leinster",
    "country_code": "IE",
    "latitude": Decimal("53.3498"),
    "longitude": Decimal("-6.2603"),
}


async def add_user(session: AsyncSession, email: str = "ada@example.com") -> User:
    user = User(email=email, password_hash="not-a-real-hash")
    session.add(user)
    await session.flush()
    return user


def favourite(user: User, **changes: object) -> FavouriteCity:
    return FavouriteCity(**{"user_id": user.id, **DUBLIN, **changes})


def search(user: User, **changes: object) -> WeatherSearchHistory:
    weather = {"temperature_celsius": Decimal("8.4"), "condition_code": "rain"}
    return WeatherSearchHistory(
        **{"user_id": user.id, "query": "dublin", **DUBLIN, **weather, **changes}
    )


def refresh_token(user: User, **changes: object) -> RefreshToken:
    values = {
        "user_id": user.id,
        "family_id": uuid7(),
        "token_hash": b"\x01" * 32,
        "expires_at": datetime.now(UTC) + timedelta(days=14),
    }
    return RefreshToken(**{**values, **changes})


async def assert_refused(session: AsyncSession, row: Base, constraint: str) -> None:
    session.add(row)
    with pytest.raises(IntegrityError, match=constraint):
        await session.flush()


async def test_a_new_user_gets_a_time_ordered_id_and_a_utc_timestamp(session: AsyncSession) -> None:
    first = await add_user(session)
    second = await add_user(session, "grace@example.com")

    assert isinstance(first.id, UUID)
    assert first.id.version == 7
    assert first.id < second.id
    assert first.created_at.utcoffset() == timedelta(0)


async def test_an_email_belongs_to_one_account(session: AsyncSession) -> None:
    await add_user(session)

    await assert_refused(
        session, User(email="ada@example.com", password_hash="other"), "uq_users_email"
    )


async def test_an_email_must_be_stored_lowercase(session: AsyncSession) -> None:
    await assert_refused(
        session, User(email="Ada@example.com", password_hash="hash"), "ck_users_email_lowercase"
    )


async def test_a_city_is_a_favourite_only_once_per_user(session: AsyncSession) -> None:
    ada = await add_user(session)
    grace = await add_user(session, "grace@example.com")
    session.add_all([favourite(ada), favourite(grace)])
    await session.flush()

    await assert_refused(
        session,
        favourite(ada, name="Baile Átha Cliath"),
        "uq_favourite_cities_user_id_latitude_longitude",
    )


@pytest.mark.parametrize("make", [favourite, search])
@pytest.mark.parametrize(
    ("changes", "constraint"),
    [
        ({"latitude": Decimal("90.0001")}, "latitude_range"),
        ({"longitude": Decimal("-180.0001")}, "longitude_range"),
        ({"country_code": "ie"}, "country_code_format"),
        ({"country_code": "IRL"}, "country_code_format"),
    ],
)
async def test_an_impossible_place_is_refused(
    session: AsyncSession, make: Callable[..., Base], changes: dict[str, Any], constraint: str
) -> None:
    user = await add_user(session)

    await assert_refused(session, make(user, **changes), constraint)


async def test_a_place_without_a_state_is_accepted(session: AsyncSession) -> None:
    user = await add_user(session)
    session.add_all([favourite(user, state=None), search(user, state=None)])

    await session.flush()


async def test_a_search_can_be_stored_without_weather(session: AsyncSession) -> None:
    user = await add_user(session)
    session.add(search(user, temperature_celsius=None, condition_code=None))

    await session.flush()


async def test_a_search_cannot_store_half_the_weather(session: AsyncSession) -> None:
    user = await add_user(session)

    await assert_refused(session, search(user, condition_code=None), "weather_complete")


async def test_a_token_hash_is_unique(session: AsyncSession) -> None:
    user = await add_user(session)
    session.add(refresh_token(user))
    await session.flush()

    await assert_refused(session, refresh_token(user), "uq_refresh_tokens_token_hash")


async def test_only_a_sha256_digest_fits_in_token_hash(session: AsyncSession) -> None:
    """Guards against storing the token itself by mistake."""
    user = await add_user(session)

    await assert_refused(
        session, refresh_token(user, token_hash=b"the-token-itself"), "token_hash_length"
    )


async def test_deleting_a_user_deletes_everything_they_own(session: AsyncSession) -> None:
    ada = await add_user(session)
    grace = await add_user(session, "grace@example.com")
    for user, digest in ((ada, b"\x01" * 32), (grace, b"\x02" * 32)):
        session.add_all([favourite(user), search(user), refresh_token(user, token_hash=digest)])
    await session.flush()

    await session.delete(ada)
    await session.flush()

    for model in (FavouriteCity, WeatherSearchHistory, RefreshToken):
        owners = (await session.scalars(select(model.user_id))).all()
        assert owners == [grace.id]


async def test_a_relationship_must_be_loaded_explicitly(session: AsyncSession) -> None:
    user = await add_user(session)
    session.add(favourite(user))
    await session.commit()
    session.expunge_all()

    loaded = (await session.scalars(select(User))).one()
    with pytest.raises(InvalidRequestError, match="lazy='raise'"):
        _ = loaded.favourites

    count = await session.scalar(select(func.count()).select_from(FavouriteCity))
    assert count == 1


async def test_history_is_read_newest_first_without_sorting(session: AsyncSession) -> None:
    page = (
        "SELECT * FROM weather_search_history "
        "WHERE user_id = '00000000-0000-7000-8000-000000000000' "
        "ORDER BY searched_at DESC, id DESC LIMIT 20"
    )
    # On an empty table PostgreSQL would read everything, because that is cheaper than any index.
    await session.execute(text("SET LOCAL enable_seqscan = off"))
    await session.execute(text("SET LOCAL enable_bitmapscan = off"))

    plan = "\n".join(await session.scalars(text(f"EXPLAIN {page}")))

    assert "ix_weather_search_history_user_id_searched_at_id" in plan
    assert "Sort" not in plan
