import time
from uuid import uuid7

import structlog
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import internal_error_response

logger = structlog.get_logger(__name__)


class RequestContextMiddleware:
    """Gives each request an ID, logs its outcome and catches anything left unhandled.

    The ID appears in the response body, in the X-Request-ID header and on every log line
    written during the request, so one failed response can be matched to its logs.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        # Always our own ID: a value chosen by the caller could forge or confuse log entries.
        request_id = str(uuid7())
        scope.setdefault("state", {})["request_id"] = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        started = time.perf_counter()
        status: int | None = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self._app(scope, receive, send_with_id)
        except Exception:
            logger.exception("unhandled_exception")
            if status is not None:
                raise  # Part of the response is already sent, so it cannot become a 500.
            await internal_error_response(request_id)(scope, receive, send_with_id)
        finally:
            # The query string is left out because it says where the user is looking.
            logger.info(
                "request",
                method=scope["method"],
                path=scope["path"],
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
