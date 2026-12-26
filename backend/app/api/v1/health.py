from fastapi import APIRouter

from app.api.deps import HealthServiceDep, MetaDep
from app.schemas.common import Envelope, Problem
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="Check the API and the services it depends on",
    responses={503: {"model": Problem, "description": "PostgreSQL cannot be reached"}},
)
async def get_health(service: HealthServiceDep, meta: MetaDep) -> Envelope[HealthResponse]:
    """`degraded` means Redis is down: every feature still works, only slower."""
    report = await service.check()
    return Envelope(data=HealthResponse.model_validate(report), meta=meta)
