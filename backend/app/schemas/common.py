"""Shapes shared by every endpoint."""

from pydantic import BaseModel


class Meta(BaseModel):
    request_id: str


class Envelope[DataT](BaseModel):
    """Every successful response with a body: the result in `data`, facts about it in `meta`."""

    data: DataT
    meta: Meta


class InvalidField(BaseModel):
    location: list[str | int]
    message: str


class Problem(BaseModel):
    """Every error response, following RFC 9457. Clients should branch on `code`."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    code: str
    request_id: str
    errors: list[InvalidField] | None = None
