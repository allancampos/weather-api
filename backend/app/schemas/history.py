"""What clients send and get for the search history, and how a cursor is written."""

from base64 import b64decode, urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.domain.history import HistoryPosition
from app.domain.weather import ConditionCode
from app.models import WeatherSearchHistory
from app.schemas.common import Envelope, Meta
from app.schemas.weather import STORABLE, PlaceRequest, PlaceResponse

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
TIME_BYTES, ID_BYTES = 8, 16


def write_cursor(position: HistoryPosition) -> str:
    """Unreadable on purpose, so that clients do not depend on what is inside.

    It is not a secret: reading the history always needs the user's own access token.
    """
    # Whole microseconds, which is what PostgreSQL stores. A float would lose some of them.
    time = (position.searched_at - EPOCH) // timedelta(microseconds=1)
    return urlsafe_b64encode(time.to_bytes(TIME_BYTES, signed=True) + position.id.bytes).decode()


def read_cursor(cursor: str) -> HistoryPosition:
    try:
        content = b64decode(cursor, altchars=b"-_", validate=True)
        time, id_ = content[:TIME_BYTES], content[TIME_BYTES:]
        return HistoryPosition(
            searched_at=EPOCH + timedelta(microseconds=int.from_bytes(time, signed=True)),
            id=UUID(bytes=id_),
        )
    except (ValueError, OverflowError) as error:
        raise ValueError("use a next_cursor from an earlier response") from error


def check_cursor(cursor: str) -> str:
    read_cursor(cursor)
    return cursor


class HistoryQuery(BaseModel):
    limit: int = Field(20, ge=1, le=100)
    cursor: Annotated[str, AfterValidator(check_cursor)] | None = Field(
        None, description="`next_cursor` of the page before. Leave it out for the first page"
    )

    @property
    def after(self) -> HistoryPosition | None:
        return None if self.cursor is None else read_cursor(self.cursor)


class RecordSearchRequest(BaseModel):
    query: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=STORABLE),
        Field(description="What the user typed"),
    ]
    place: PlaceRequest = Field(description="The search result that the user picked")


class HistoryEntryResponse(BaseModel):
    id: UUID
    query: str
    place: PlaceResponse
    temperature_celsius: float | None = Field(
        description="At the time of the search. Null when no weather was available"
    )
    condition_code: ConditionCode | None
    searched_at: datetime

    @classmethod
    def from_model(cls, entry: WeatherSearchHistory) -> Self:
        return cls.model_validate(
            {
                "id": entry.id,
                "query": entry.query,
                "place": PlaceResponse.model_validate(entry, from_attributes=True),
                "temperature_celsius": entry.temperature_celsius,
                "condition_code": entry.condition_code,
                "searched_at": entry.searched_at,
            }
        )


class PageMeta(Meta):
    next_cursor: str | None = Field(description="Send this as `cursor`. Null on the last page")


class HistoryEnvelope(Envelope[list[HistoryEntryResponse]]):
    meta: PageMeta
