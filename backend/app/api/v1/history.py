from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUserDep, HistoryServiceDep, MetaDep, limit_weather_requests
from app.api.openapi import UNREADABLE_BODY
from app.schemas.common import Envelope, Problem
from app.schemas.history import (
    HistoryEntryResponse,
    HistoryEnvelope,
    HistoryQuery,
    PageMeta,
    RecordSearchRequest,
    write_cursor,
)

type Responses = dict[int | str, dict[str, Any]]

COMMON_ERRORS: Responses = {
    401: {"model": Problem, "description": "A valid access token is needed"},
    422: {"model": Problem, "description": "A value is missing or invalid"},
    503: {"model": Problem, "description": "PostgreSQL cannot be reached"},
}

router = APIRouter(prefix="/weather/history", tags=["history"], responses=COMMON_ERRORS)


@router.get("", summary="Read your search history")
async def read_history(
    query: Annotated[HistoryQuery, Query()],
    user: CurrentUserDep,
    service: HistoryServiceDep,
    meta: MetaDep,
) -> HistoryEnvelope:
    """Newest first. For the next page, send `meta.next_cursor` as `cursor`."""
    page = await service.read(user.id, after=query.after, limit=query.limit)
    next_cursor = write_cursor(page.next_position) if page.next_position else None
    return HistoryEnvelope(
        data=[HistoryEntryResponse.from_model(entry) for entry in page.entries],
        meta=PageMeta(request_id=meta.request_id, next_cursor=next_cursor),
    )


@router.post(
    "",
    summary="Record a search",
    status_code=status.HTTP_201_CREATED,
    responses=UNREADABLE_BODY
    | {
        200: {
            "model": Envelope[HistoryEntryResponse],
            "description": "Picked less than 10 minutes ago, so that entry was updated",
        },
        429: {"model": Problem, "description": "Too many requests from this address"},
    },
    # Recording asks for the weather, so it counts as a weather request.
    dependencies=[Depends(limit_weather_requests)],
)
async def record_search(
    body: RecordSearchRequest,
    response: Response,
    user: CurrentUserDep,
    service: HistoryServiceDep,
    meta: MetaDep,
) -> Envelope[HistoryEntryResponse]:
    """Call this once, when the user picks a search result. The server adds the weather itself."""
    recorded = await service.record(user.id, query=body.query, place=body.place.to_domain())
    if not recorded.is_new:
        response.status_code = status.HTTP_200_OK
    return Envelope(data=HistoryEntryResponse.from_model(recorded.entry), meta=meta)
