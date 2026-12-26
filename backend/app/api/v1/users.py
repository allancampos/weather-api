from fastapi import APIRouter

from app.api.deps import CurrentUserDep, MetaDep
from app.schemas.common import Envelope, Problem
from app.schemas.user import UserResponse

router = APIRouter(
    prefix="/users",
    tags=["accounts"],
    responses={
        401: {"model": Problem, "description": "A valid access token is needed"},
        503: {"model": Problem, "description": "PostgreSQL cannot be reached"},
    },
)


@router.get("/me", summary="Get your own profile")
async def get_me(user: CurrentUserDep, meta: MetaDep) -> Envelope[UserResponse]:
    return Envelope(data=UserResponse.model_validate(user), meta=meta)
