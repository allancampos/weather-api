from typing import Annotated, Any, Literal

from fastapi import APIRouter, Cookie, Depends, Header, Response, status

from app.api.deps import (
    AuthServiceDep,
    ClientAddressDep,
    MetaDep,
    limit_password_requests,
    refuse_other_websites,
)
from app.api.openapi import UNREADABLE_BODY
from app.domain.auth import Tokens
from app.domain.errors import InvalidRefreshToken
from app.schemas.auth import LoginRequest, RefreshTokenRequest, RegisterRequest, TokenResponse
from app.schemas.common import Envelope, Problem
from app.schemas.user import UserResponse

type Responses = dict[int | str, dict[str, Any]]

REFRESH_COOKIE = "atmos_refresh"
COOKIE_PATH = "/api/v1/auth"

COMMON_ERRORS: Responses = UNREADABLE_BODY | {
    403: {"model": Problem, "description": "Sent by a page on another website"},
    422: {"model": Problem, "description": "A value is missing or invalid"},
    503: {"model": Problem, "description": "PostgreSQL cannot be reached"},
}
TOO_MANY: Responses = {429: {"model": Problem, "description": "Too many attempts"}}

router = APIRouter(
    prefix="/auth",
    tags=["accounts"],
    responses=COMMON_ERRORS,
    dependencies=[Depends(refuse_other_websites)],
)

type ClientType = Annotated[
    Literal["web", "native"],
    Header(
        alias="X-Client-Type",
        description="`native` returns the refresh token in the body instead of a cookie",
    ),
]
type RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def token_response(tokens: Tokens, response: Response, *, in_cookie: bool) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    if in_cookie:
        response.set_cookie(
            REFRESH_COOKIE,
            tokens.refresh_token,
            max_age=round(tokens.refresh_lifetime.total_seconds()),
            path=COOKIE_PATH,  # Other endpoints never need it, so they never receive it.
            httponly=True,
            secure=True,
            samesite="strict",
        )
    return TokenResponse(
        access_token=tokens.access_token,
        expires_in=round(tokens.access_lifetime.total_seconds()),
        refresh_token=None if in_cookie else tokens.refresh_token,
    )


@router.post(
    "/register",
    summary="Create an account",
    status_code=status.HTTP_201_CREATED,
    responses=TOO_MANY | {409: {"model": Problem, "description": "The email has an account"}},
    dependencies=[Depends(limit_password_requests)],
)
async def register(
    body: RegisterRequest, service: AuthServiceDep, meta: MetaDep
) -> Envelope[UserResponse]:
    """This does not log in. Call `login` next."""
    user = await service.register(body.email, body.password)
    return Envelope(data=UserResponse.model_validate(user), meta=meta)


@router.post(
    "/login",
    summary="Start a session",
    responses=TOO_MANY | {401: {"model": Problem, "description": "Wrong email or password"}},
    dependencies=[Depends(limit_password_requests)],
)
async def log_in(
    body: LoginRequest,
    response: Response,
    service: AuthServiceDep,
    meta: MetaDep,
    address: ClientAddressDep,
    client_type: ClientType = "web",
) -> Envelope[TokenResponse]:
    """Send the access token as `Authorization: Bearer …` with every protected request."""
    tokens = await service.log_in(body.email, body.password, address=address)
    data = token_response(tokens, response, in_cookie=client_type == "web")
    return Envelope(data=data, meta=meta)


@router.post(
    "/refresh",
    summary="Get a new access token",
    responses={401: {"model": Problem, "description": "The session has ended"}},
)
async def refresh(
    response: Response,
    service: AuthServiceDep,
    meta: MetaDep,
    body: RefreshTokenRequest | None = None,
    cookie: RefreshCookie = None,
) -> Envelope[TokenResponse]:
    """The refresh token is replaced too, and the new one comes back the way the old one was sent.

    So a script on a page, which can use the cookie but not read it, never sees a refresh token.
    """
    refresh_token = body.refresh_token if body else cookie
    if refresh_token is None:
        raise InvalidRefreshToken
    tokens = await service.refresh(refresh_token)
    return Envelope(data=token_response(tokens, response, in_cookie=body is None), meta=meta)


@router.post("/logout", summary="End the session", status_code=status.HTTP_204_NO_CONTENT)
async def log_out(
    response: Response,
    service: AuthServiceDep,
    body: RefreshTokenRequest | None = None,
    cookie: RefreshCookie = None,
) -> None:
    """Works without a session too. The last access token stays valid until it expires."""
    if refresh_token := body.refresh_token if body else cookie:
        await service.log_out(refresh_token)
    if body is None:
        response.delete_cookie(
            REFRESH_COOKIE, path=COOKIE_PATH, httponly=True, secure=True, samesite="strict"
        )
