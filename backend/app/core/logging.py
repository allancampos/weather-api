"""One log format for our own code and for libraries that use the standard logging module."""

import logging
import re
import sys

import structlog

# PostgreSQL adds a line such as "DETAIL:  Failing row contains (...)" with every value of the row.
ROW_VALUES = re.compile(r"^DETAIL:.*\n?", re.MULTILINE)


def remove_row_values(
    _logger: object, _method: str, event: structlog.typing.EventDict
) -> structlog.typing.EventDict:
    if "exception" in event:
        event["exception"] = ROW_VALUES.sub("", event["exception"])
    return event


def configure_logging(*, level: str, json_output: bool) -> None:
    # These run for every message, whether it came from structlog or from a library.
    shared: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    final: list[structlog.typing.Processor] = (
        [
            structlog.processors.format_exc_info,
            remove_row_values,
            structlog.processors.JSONRenderer(),
        ]
        if json_output
        else [structlog.dev.ConsoleRenderer()]
    )

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, *final],
        )
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)

    # Uvicorn installs its own handlers. Send its messages through ours instead.
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
    # RequestContextMiddleware writes the access log, with the request ID.
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False
    # HTTPX logs the full URL of every request, and OpenWeather's API key is part of its URLs.
    logging.getLogger("httpx").setLevel(logging.WARNING)
