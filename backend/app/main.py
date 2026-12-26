"""Builds the application. Run with: uvicorn --factory app.main:create_app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.openapi import document_problem_media_type
from app.api.v1.router import router
from app.cache.client import create_redis
from app.core.config import Settings
from app.core.database import create_engine, create_session_factory
from app.core.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    """Tests pass their own settings. The server passes none, so they come from the environment."""
    settings = settings or Settings()
    configure_logging(level=settings.log_level, json_output=settings.app_env == "production")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = create_engine(settings)
        app.state.session_factory = create_session_factory(app.state.engine)
        app.state.redis = create_redis(settings)
        try:
            yield
        finally:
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
