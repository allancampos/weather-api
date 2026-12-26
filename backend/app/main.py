"""Builds the application. Run with: uvicorn --factory app.main:create_app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.openapi import document_problem_media_type
from app.api.v1.router import router
from app.cache.client import create_redis
from app.core.config import Settings
from app.core.database import create_engine, create_session_factory
from app.core.logging import configure_logging
from app.providers.openweather.client import OpenWeatherClient, create_http_client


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
        app.state.weather_provider = OpenWeatherClient(openweather)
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
