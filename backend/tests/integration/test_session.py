"""One request is one transaction: everything is saved, or nothing is."""

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.core.config import Settings
from app.main import create_app
from app.models import User


async def post_user(settings: Settings, email: str, *, then_fail: bool = False) -> httpx.Response:
    """Call a route, defined only here, that saves a user the way real routes will."""
    app = create_app(settings)

    @app.post("/users", status_code=201)
    async def create_user(session: SessionDep) -> None:
        session.add(User(email=email, password_hash="not-a-real-hash"))
        if then_fail:
            await session.flush()
            raise HTTPException(409)

    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        return await client.post("/users")


async def saved_emails(session: AsyncSession) -> list[str]:
    return list(await session.scalars(select(User.email)))


async def test_a_successful_request_is_saved(
    migrated_database: Settings, session: AsyncSession
) -> None:
    response = await post_user(migrated_database, "ada@example.com")

    assert response.status_code == 201
    assert await saved_emails(session) == ["ada@example.com"]


async def test_a_failed_request_saves_nothing(
    migrated_database: Settings, session: AsyncSession
) -> None:
    response = await post_user(migrated_database, "ada@example.com", then_fail=True)

    assert response.status_code == 409
    assert await saved_emails(session) == []


async def test_a_failed_commit_is_not_reported_as_success(
    migrated_database: Settings, session: AsyncSession
) -> None:
    """The commit runs before the response is sent, so the client never sees a false 201."""
    response = await post_user(migrated_database, "NOT-LOWERCASE@example.com")

    assert response.status_code == 500
    assert await saved_emails(session) == []


async def test_a_database_error_does_not_put_row_values_in_production_logs(
    migrated_database: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    production = migrated_database.model_copy(update={"app_env": "production"})

    await post_user(production, "NOT-LOWERCASE@example.com")

    logs = capsys.readouterr().out
    assert "ck_users_email_lowercase" in logs
    assert "NOT-LOWERCASE" not in logs
    assert "not-a-real-hash" not in logs
