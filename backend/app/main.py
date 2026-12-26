"""Builds the application. Run with: uvicorn --factory app.main:create_app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

import httpx
from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.openapi import document_problem_media_type
from app.api.v1.router import router
from app.cache.client import OptionalRedis, create_redis
from app.cache.store import RedisCache
from app.core.config import Settings
from app.core.database import create_engine, create_session_factory
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimiter
from app.core.security import AccessTokens, PasswordHasher
from app.providers.openweather.client import OpenWeatherClient, create_http_client
from app.services.weather import WeatherService

WEATHER_REQUESTS_PER_MINUTE = 60  # for each address
LOGINS_PER_MINUTE = 5  # for each email, from one address
PASSWORD_REQUESTS_PER_MINUTE = 20  # logins and registrations together, for each address
# The free plan allows 60. The rest is a margin for calls that OpenWeather counts differently.
OPENWEATHER_CALLS_PER_MINUTE = 50


def create_app(
    settings: Settings | None = None,
    *,
    openweather_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Tests pass their own settings, and a transport that answers in place of OpenWeather.

    The server passes neither, so settings come from the environment and requests are real.
    """
    settings = settings or Settings()
    configure_logging(level=settings.log_level, json_output=settings.app_env == "production")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = create_engine(settings)
        app.state.session_factory = create_session_factory(app.state.engine)
        app.state.redis = create_redis(settings)
        openweather = create_http_client(
            settings.openweather_api_key, transport=openweather_transport
        )
        optional_redis = OptionalRedis(app.state.redis)
        budget = RateLimiter(optional_redis, name="openweather", limit=OPENWEATHER_CALLS_PER_MINUTE)
        app.state.weather_limiter = RateLimiter(
            optional_redis, name="weather", limit=WEATHER_REQUESTS_PER_MINUTE
        )
        app.state.login_limiter = RateLimiter(optional_redis, name="login", limit=LOGINS_PER_MINUTE)
        app.state.password_limiter = RateLimiter(
            optional_redis, name="password", limit=PASSWORD_REQUESTS_PER_MINUTE
        )
        app.state.password_hasher = PasswordHasher()
        app.state.access_tokens = AccessTokens(settings.jwt_secret.get_secret_value())
        app.state.weather_service = WeatherService(
            OpenWeatherClient(openweather, take_from_budget=partial(budget.take, "all")),
            RedisCache(optional_redis),
        )
        try:
            yield
        finally:
            await openweather.aclose()
            await app.state.redis.aclose()
            await app.state.engine.dispose()

    app = FastAPI(
        title="ATMOS API",
        version="0.1.0",
        lifespan=lifespan,
        # Under /api so that one proxy rule covers the API and its documentation.
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url=None,
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    app.include_router(router)
    document_problem_media_type(app)
    return app
