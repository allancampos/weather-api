from typing import Any

from fastapi import FastAPI

from app.api.errors import PROBLEM_MEDIA_TYPE
from app.schemas.common import Problem

# For every endpoint that reads a body. Text that is not valid JSON is a 422 instead.
UNREADABLE_BODY: dict[int | str, dict[str, Any]] = {
    400: {"model": Problem, "description": "The body cannot be read as text"}
}


def document_problem_media_type(app: FastAPI) -> None:
    """Correct the media type of documented errors.

    FastAPI documents every model as application/json. Clients generate their types from this
    document, so it has to match what the error handlers really send.
    """
    generate = app.openapi

    def openapi() -> dict[str, Any]:
        schema = generate()  # FastAPI builds this once, and returns the same object every time.
        for path in schema["paths"].values():
            for operation in path.values():
                for status, response in operation["responses"].items():
                    content = response.get("content", {})
                    if status.startswith(("4", "5")) and "application/json" in content:
                        content[PROBLEM_MEDIA_TYPE] = content.pop("application/json")
        return schema

    app.openapi = openapi  # type: ignore[method-assign]
