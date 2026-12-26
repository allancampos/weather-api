"""Turns every failure into one response format: application/problem+json (RFC 9457)."""

from collections.abc import Mapping
from dataclasses import dataclass
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.domain.errors import DatabaseUnavailable, DomainError
from app.schemas.common import InvalidField, Problem

PROBLEM_MEDIA_TYPE = "application/problem+json"


@dataclass(frozen=True, slots=True)
class HttpError:
    status: HTTPStatus
    code: str
    title: str
    detail: str


INTERNAL_ERROR = HttpError(
    HTTPStatus.INTERNAL_SERVER_ERROR,
    "internal_error",
    "Internal server error",
    "Something went wrong on our side. Quote the request_id if you report it.",
)

# The only place that connects domain errors to HTTP. An error missing here becomes a 500.
DOMAIN_ERRORS: dict[type[DomainError], HttpError] = {
    DatabaseUnavailable: HttpError(
        HTTPStatus.SERVICE_UNAVAILABLE,
        "database_unavailable",
        "Service unavailable",
        "The database cannot be reached.",
    ),
}


def problem_response(
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    request_id: str,
    errors: list[InvalidField] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    problem = Problem(
        title=title,
        status=status,
        detail=detail,
        code=code,
        request_id=request_id,
        errors=errors,
    )
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=status,
        headers=headers,
        media_type=PROBLEM_MEDIA_TYPE,
    )


def internal_error_response(request_id: str) -> JSONResponse:
    return problem_response(
        status=INTERNAL_ERROR.status,
        code=INTERNAL_ERROR.code,
        title=INTERNAL_ERROR.title,
        detail=INTERNAL_ERROR.detail,
        request_id=request_id,
    )


async def handle_domain_error(request: Request, error: DomainError) -> JSONResponse:
    mapped = DOMAIN_ERRORS.get(type(error))
    if mapped is None:
        raise error
    return problem_response(
        status=mapped.status,
        code=mapped.code,
        title=mapped.title,
        detail=mapped.detail,
        request_id=request.state.request_id,
    )


async def handle_http_exception(request: Request, error: HTTPException) -> JSONResponse:
    """Errors raised by the framework itself, such as an unknown path."""
    status = HTTPStatus(error.status_code)
    return problem_response(
        status=status,
        code=status.name.lower(),
        title=status.phrase,
        detail=error.detail,
        request_id=request.state.request_id,
        headers=error.headers,
    )


async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    # The rejected values are left out on purpose: one of them could be a password.
    fields = [
        InvalidField(location=list(item["loc"]), message=item["msg"]) for item in error.errors()
    ]
    return problem_response(
        status=HTTPStatus.UNPROCESSABLE_CONTENT,
        code="validation_error",
        title="Invalid request",
        detail="One or more values are missing or invalid.",
        request_id=request.state.request_id,
        errors=fields,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.exception_handler(DomainError)(handle_domain_error)
    app.exception_handler(HTTPException)(handle_http_exception)
    app.exception_handler(RequestValidationError)(handle_validation_error)
