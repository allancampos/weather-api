from typing import Any
from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import CurrentUserDep, FavouriteServiceDep, MetaDep
from app.api.openapi import UNREADABLE_BODY
from app.schemas.common import Envelope, Problem
from app.schemas.favourites import FavouriteResponse
from app.schemas.weather import PlaceRequest

type Responses = dict[int | str, dict[str, Any]]

COMMON_ERRORS: Responses = {
    401: {"model": Problem, "description": "A valid access token is needed"},
    503: {"model": Problem, "description": "PostgreSQL cannot be reached"},
}
INVALID: Responses = {422: {"model": Problem, "description": "A value is missing or invalid"}}

router = APIRouter(prefix="/weather/favourites", tags=["favourites"], responses=COMMON_ERRORS)


@router.get("", summary="List your favourite cities")
async def list_favourites(
    user: CurrentUserDep, service: FavouriteServiceDep, meta: MetaDep
) -> Envelope[list[FavouriteResponse]]:
    """In the order you added them. The weather is not included: ask `current` for it."""
    favourites = await service.list(user.id)
    return Envelope(
        data=[FavouriteResponse.model_validate(favourite) for favourite in favourites], meta=meta
    )


@router.post(
    "",
    summary="Save a favourite city",
    status_code=status.HTTP_201_CREATED,
    responses=UNREADABLE_BODY
    | INVALID
    | {409: {"model": Problem, "description": "Saved already, or you have ten favourites"}},
)
async def add_favourite(
    body: PlaceRequest, user: CurrentUserDep, service: FavouriteServiceDep, meta: MetaDep
) -> Envelope[FavouriteResponse]:
    """Send a result of `search` as it is."""
    favourite = await service.add(user.id, body.to_domain())
    return Envelope(data=FavouriteResponse.model_validate(favourite), meta=meta)


@router.delete(
    "/{city_id}",
    summary="Remove a favourite city",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=INVALID | {404: {"model": Problem, "description": "You have no such favourite"}},
)
async def remove_favourite(
    city_id: UUID, user: CurrentUserDep, service: FavouriteServiceDep
) -> None:
    """`city_id` is the `id` in your list of favourites."""
    await service.remove(user.id, city_id)
