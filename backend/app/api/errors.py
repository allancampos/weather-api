"""Turns every failure into one response format: application/problem+json (RFC 9457)."""

from collections.abc import Mapping
from dataclasses import dataclass
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.domain.errors import (
    AlreadyFavourite,
    CityNotFound,
    CrossOriginRequest,
    DatabaseUnavailable,
    DomainError,
    EmailTaken,
    FavouriteLimitReached,
    FavouriteNotFound,
    InvalidCredentials,
    InvalidRefreshToken,
    NotAuthenticated,
    ProviderBadResponse,
    ProviderMisconfigured,
    ProviderQuotaExceeded,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
)
from app.schemas.common import InvalidField, Problem

PROBLEM_MEDIA_TYPE = "application/problem+json"


@dataclass(frozen=True, slots=True)
class HttpError:
    status: HTTPStatus
    code: str
    title: str
    # Leave this out only when the error's own message was written for clients, because the client
    # then gets that message. Fixed text cannot leak anything.
    detail: str = ""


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
    RateLimited: HttpError(
        HTTPStatus.TOO_MANY_REQUESTS,
        "rate_limited",
        "Too many requests",
        "You have sent too many requests. Wait for the time in Retry-After, then try again.",
    ),
    EmailTaken: HttpError(
        HTTPStatus.CONFLICT,
        "email_taken",
        "Email already used",
        "An account with this email address exists already. Log in instead.",
    ),
    InvalidCredentials: HttpError(
        HTTPStatus.UNAUTHORIZED,
        "invalid_credentials",
        "Login failed",
        "The email address or the password is wrong.",
    ),
    InvalidRefreshToken: HttpError(
        HTTPStatus.UNAUTHORIZED,
        "invalid_refresh_token",
        "Session ended",
        "This session has ended. Log in again.",
    ),
    NotAuthenticated: HttpError(
        HTTPStatus.UNAUTHORIZED,
        "not_authenticated",
        "Login needed",
        "Send a valid access token. If yours has expired, get a new one from /auth/refresh.",
    ),
    CrossOriginRequest: HttpError(
        HTTPStatus.FORBIDDEN,
        "cross_origin_request",
        "Request refused",
        "Requests from other websites are not allowed here.",
    ),
    AlreadyFavourite: HttpError(
        HTTPStatus.CONFLICT,
        "already_favourite",
        "Already a favourite",
        "This place is one of your favourites already.",
    ),
    FavouriteLimitReached: HttpError(
        HTTPStatus.CONFLICT,
        "favourite_limit_reached",
        "Too many favourites",
        "You have the highest number of favourites. Remove one first.",
    ),
    FavouriteNotFound: HttpError(
        HTTPStatus.NOT_FOUND,
        "favourite_not_found",
        "Favourite not found",
        "You have no favourite with this ID.",
    ),
    CityNotFound: HttpError(HTTPStatus.NOT_FOUND, "city_not_found", "City not found"),
    ProviderTimeout: HttpError(
        HTTPStatus.GATEWAY_TIMEOUT,
        "provider_timeout",
        "Weather service timed out",
        "The weather service took too long to answer. Try again.",
    ),
    ProviderUnavailable: HttpError(
        HTTPStatus.BAD_GATEWAY,
        "provider_unavailable",
        "Weather service unavailable",
        "The weather service cannot be reached. Try again in a moment.",
    ),
    ProviderBadResponse: HttpError(
        HTTPStatus.BAD_GATEWAY,
        "provider_bad_response",
        "Unexpected weather service response",
        "The weather service sent a response that could not be read.",
    ),
    ProviderQuotaExceeded: HttpError(
        HTTPStatus.SERVICE_UNAVAILABLE,
        "provider_quota_exceeded",
        "Too many weather requests",
        "The limit for weather requests has been reached. Try again in a minute.",
    ),
    ProviderMisconfigured: HttpError(
        HTTPStatus.SERVICE_UNAVAILABLE,
        "provider_misconfigured",
        "Weather service not configured",
        "Weather is not available because of a problem with our configuration.",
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
    headers = {}
    if error.retry_after_seconds is not None:
        headers["Retry-After"] = str(error.retry_after_seconds)
    if mapped.status is HTTPStatus.UNAUTHORIZED:
        headers["WWW-Authenticate"] = "Bearer"  # HTTP requires every 401 to say what is expected.
    return problem_response(
        status=mapped.status,
        code=mapped.code,
        title=mapped.title,
        detail=mapped.detail or str(error),
        request_id=request.state.request_id,
        headers=headers,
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
