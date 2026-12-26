"""What routes can ask for. FastAPI builds these for each request."""

from collections.abc import AsyncIterator
from functools import partial
from typing import Annotated

import structlog
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.client import is_redis_reachable
from app.core.database import is_database_reachable
from app.domain.errors import (
    CrossOriginRequest,
    DatabaseUnavailable,
    NotAuthenticated,
    RateLimited,
)
from app.models import User
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.schemas.common import Meta
from app.services.auth import AuthService
from app.services.health import HealthService
from app.services.weather import WeatherService

logger = structlog.get_logger(__name__)

# auto_error=False: a missing token is reported by us, in the same format as an invalid one.
access_token_header = HTTPBearer(auto_error=False, scheme_name="AccessToken")


def get_meta(request: Request) -> Meta:
    return Meta(request_id=request.state.request_id)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One transaction per request: commit when the route returns, roll back when it raises."""
    try:
        async with request.app.state.session_factory.begin() as session:
            yield session
    # OSError: nothing answers. The others: the connection broke, or none became free in time.
    except (OSError, InterfaceError, OperationalError, PoolTimeout) as error:
        logger.warning("database_unavailable", error=type(error).__name__)
        raise DatabaseUnavailable from error


def get_health_service(request: Request) -> HealthService:
    state = request.app.state
    return HealthService(
        database=partial(is_database_reachable, state.engine),
        redis=partial(is_redis_reachable, state.redis),
    )


def get_weather_service(request: Request) -> WeatherService:
    service: WeatherService = request.app.state.weather_service
    return service


def get_client_address(request: Request) -> str:
    """Behind a proxy, Uvicorn must be told to trust it, or all visitors share one address."""
    return request.client.host if request.client else "unknown"


type ClientAddressDep = Annotated[str, Depends(get_client_address)]


async def limit_weather_requests(request: Request, address: ClientAddressDep) -> None:
    if wait := await request.app.state.weather_limiter.take(address):
        raise RateLimited(wait)


async def limit_password_requests(request: Request, address: ClientAddressDep) -> None:
    """The login limit counts each email separately. This one stops a search through many."""
    if wait := await request.app.state.password_limiter.take(address):
        raise RateLimited(wait)


def refuse_other_websites(request: Request) -> None:
    """Browsers say which site a POST comes from, and a page cannot change that.

    The SameSite cookie already stops such requests, so this is a second defence. Apps and
    command-line tools send no Origin. A proxy in front of us must pass on the original Host.
    """
    origin = request.headers.get("Origin")
    if origin is not None and origin.partition("://")[2] != request.headers.get("Host"):
        raise CrossOriginRequest


type MetaDep = Annotated[Meta, Depends(get_meta)]
type HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
type WeatherServiceDep = Annotated[WeatherService, Depends(get_weather_service)]
# scope="function" commits before the response is sent. The default commits afterwards, so a
# failed commit would reach the client as a success.
type SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]


def get_auth_service(request: Request, session: SessionDep) -> AuthService:
    state = request.app.state
    return AuthService(
        UserRepository(session),
        RefreshTokenRepository(session),
        passwords=state.password_hasher,
        access_tokens=state.access_tokens,
        login_limiter=state.login_limiter,
        save_now=session.commit,
    )


type AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    service: AuthServiceDep,
    header: Annotated[HTTPAuthorizationCredentials | None, Depends(access_token_header)],
) -> User:
    """Any route that asks for this is protected: without a valid token it never runs."""
    if header is None:
        raise NotAuthenticated
    return await service.get_user(header.credentials)


type CurrentUserDep = Annotated[User, Depends(get_current_user)]
