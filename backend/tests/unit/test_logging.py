import json
import logging
from collections.abc import Iterator

import pytest
import structlog

from app.core.logging import configure_logging


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    structlog.reset_defaults()
    structlog.contextvars.clear_contextvars()


def test_production_logs_are_json_with_the_request_id(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_output=True)
    structlog.contextvars.bind_contextvars(request_id="abc")

    structlog.get_logger("app").info("cache_miss", city="Dublin")

    entry = json.loads(capsys.readouterr().out)
    assert entry["event"] == "cache_miss"
    assert entry["city"] == "Dublin"
    assert entry["request_id"] == "abc"
    assert entry["level"] == "info"
    assert entry["timestamp"].endswith("Z")


def test_library_logs_use_the_same_format(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_output=True)

    logging.getLogger("uvicorn.error").warning("from %s", "uvicorn")

    entry = json.loads(capsys.readouterr().out)
    assert (entry["event"], entry["level"]) == ("from uvicorn", "warning")


def test_messages_below_the_level_are_dropped(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="WARNING", json_output=True)

    structlog.get_logger("app").info("too_quiet")

    assert capsys.readouterr().out == ""


def test_development_logs_are_for_reading(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_output=False)

    structlog.get_logger("app").info("cache_miss", city="Dublin")

    line = capsys.readouterr().out
    assert "cache_miss" in line
    assert not line.startswith("{")
