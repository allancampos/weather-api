"""What routes can ask for. FastAPI builds these for each request."""

from collections.abc import AsyncIterator
from functools import partial
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import is_redis_reachable
from app.core.database import is_database_reachable
from app.domain.errors import RateLimited
from app.schemas.common import Meta
from app.services.health import HealthService
from app.services.weather import WeatherService


def get_meta(request: Request) -> Meta:
    return Meta(request_id=request.state.request_id)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One transaction per request: commit when the route returns, roll back when it raises."""
    async with request.app.state.session_factory.begin() as session:
        yield session


def get_health_service(request: Request) -> HealthService:
    state = request.app.state
    return HealthService(
        database=partial(is_database_reachable, state.engine),
        redis=partial(is_redis_reachable, state.redis),
    )


def get_weather_service(request: Request) -> WeatherService:
    service: WeatherService = request.app.state.weather_service
    return service


async def limit_weather_requests(request: Request) -> None:
    """Behind a proxy, Uvicorn must be told to trust it, or all visitors share one address."""
    address = request.client.host if request.client else "unknown"
    if wait := await request.app.state.weather_limiter.take(address):
        raise RateLimited(wait)


type MetaDep = Annotated[Meta, Depends(get_meta)]
type HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
type WeatherServiceDep = Annotated[WeatherService, Depends(get_weather_service)]
# scope="function" commits before the response is sent. The default commits afterwards, so a
# failed commit would reach the client as a success.
type SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
