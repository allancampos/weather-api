"""Which endpoints are open to everyone. A new endpoint needs a login unless it is listed here."""

import httpx
from redis.asyncio import Redis

from app.core.config import Settings
from app.main import create_app

PUBLIC = {
    "GET /api/v1/health",
    "GET /api/v1/weather/search",
    "GET /api/v1/weather/current",
    "GET /api/v1/weather/forecast",
    "POST /api/v1/auth/register",
    "POST /api/v1/auth/login",
    "POST /api/v1/auth/refresh",
    "POST /api/v1/auth/logout",
}


async def test_every_other_endpoint_needs_a_login(settings: Settings, redis: Redis) -> None:
    app = create_app(settings)
    endpoints = {
        f"{method.upper()} {path}"
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }
    assert endpoints > PUBLIC

    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="https://test") as client,
    ):
        answers = {
            endpoint: (await client.request(*endpoint.split(" "))).status_code
            for endpoint in endpoints - PUBLIC
        }

    assert answers == dict.fromkeys(endpoints - PUBLIC, 401)
