from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domain.health import ServiceState


class HealthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["ok", "degraded"]
    database: ServiceState
    redis: ServiceState
