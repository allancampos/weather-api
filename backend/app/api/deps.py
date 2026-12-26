"""What routes can ask for. FastAPI builds these for each request."""

from functools import partial
from typing import Annotated

from fastapi import Depends, Request

from app.cache.client import is_redis_reachable
from app.core.database import is_database_reachable
from app.schemas.common import Meta
from app.services.health import HealthService


def get_meta(request: Request) -> Meta:
    return Meta(request_id=request.state.request_id)


def get_health_service(request: Request) -> HealthService:
    state = request.app.state
    return HealthService(
        database=partial(is_database_reachable, state.engine),
        redis=partial(is_redis_reachable, state.redis),
    )


type MetaDep = Annotated[Meta, Depends(get_meta)]
type HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
