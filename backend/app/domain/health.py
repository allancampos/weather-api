from dataclasses import dataclass
from typing import Literal

type ServiceState = Literal["ok", "unavailable"]


@dataclass(frozen=True, slots=True)
class HealthReport:
    status: Literal["ok", "degraded"]
    database: ServiceState
    redis: ServiceState
