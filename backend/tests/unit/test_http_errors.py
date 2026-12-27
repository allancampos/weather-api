"""Error format and request tracking, checked over HTTP with throwaway routes."""

from collections.abc import AsyncIterator
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from structlog.testing import capture_logs

from app.api.errors import DOMAIN_ERRORS
from app.core.config import Settings
from app.domain.errors import DomainError
from app.main import create_app


class Credentials(BaseModel):
    username: str
    age: int


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    @app.get("/unmapped")
    async def unmapped() -> None:
        raise DomainError("no status chosen for this one")

    @app.post("/credentials")
    async def credentials(body: Credentials) -> None: ...

    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_unknown_path_is_a_problem_document(client: httpx.AsyncClient) -> None:
    response = await client.get("/nowhere")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Not Found",
        "code": "not_found",
        "request_id": response.headers["x-request-id"],
    }


async def test_wrong_method_keeps_the_allow_header(client: httpx.AsyncClient) -> None:
    response = await client.post("/boom")

    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"
    assert response.headers["allow"] == "GET"


async def test_invalid_input_names_each_field_without_echoing_values(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post("/credentials", json={"age": "hunter2"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert [error["location"] for error in body["errors"]] == [
        ["body", "username"],
        ["body", "age"],
    ]
    assert "hunter2" not in response.text


async def test_a_body_that_is_not_text_is_a_400(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/credentials", content=b'"\xff"', headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 400
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "bad_request"


async def test_unexpected_error_hides_its_cause_from_the_client(client: httpx.AsyncClient) -> None:
    with capture_logs() as logs:
        response = await client.get("/boom")

    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert response.json()["request_id"] == response.headers["x-request-id"]
    assert "secret" not in response.text
    [error] = [log for log in logs if log["log_level"] == "error"]
    assert error["event"] == "unhandled_exception"
    assert error["exc_info"]


async def test_a_failure_halfway_through_a_response_breaks_it_off(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    """The client has a 200 already. A second answer inside the first would look like data."""

    async def rows() -> AsyncIterator[str]:
        yield "first row"
        raise RuntimeError("the source broke")

    @app.get("/export")
    async def export() -> StreamingResponse:
        return StreamingResponse(rows())

    with capture_logs() as logs, pytest.raises(RuntimeError, match="the source broke"):
        await client.get("/export")

    assert [(log["event"], log.get("status")) for log in logs] == [
        ("unhandled_exception", None),
        ("request", 200),
    ]


def test_every_expected_error_has_an_answer() -> None:
    """Otherwise a new kind of error is a 500 until someone meets it."""

    def kinds(error: type[DomainError]) -> set[type[DomainError]]:
        """The most specific classes. The ones above them only group these."""
        below = [kind for kind in error.__subclasses__() if kind.__module__ == error.__module__]
        return set().union(*map(kinds, below)) if below else {error}

    assert kinds(DomainError) == set(DOMAIN_ERRORS)


async def test_domain_error_without_a_mapping_is_a_500(client: httpx.AsyncClient) -> None:
    response = await client.get("/unmapped")

    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"


async def test_each_request_gets_its_own_time_ordered_id(client: httpx.AsyncClient) -> None:
    first = await client.get("/nowhere")
    second = await client.get("/nowhere", headers={"X-Request-ID": "chosen-by-caller"})

    ids = [UUID(response.headers["x-request-id"]) for response in (first, second)]
    assert [request_id.version for request_id in ids] == [7, 7]
    assert ids[0] < ids[1]


async def test_request_log_leaves_out_the_query_string(client: httpx.AsyncClient) -> None:
    with capture_logs() as logs:
        await client.get("/nowhere?city=Dublin")

    [entry] = [log for log in logs if log["event"] == "request"]
    assert (entry["method"], entry["path"], entry["status"]) == ("GET", "/nowhere", 404)
    assert entry["duration_ms"] >= 0
    assert "Dublin" not in str(entry)
