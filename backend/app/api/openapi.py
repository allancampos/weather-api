from typing import Any

from fastapi import FastAPI

from app.api.errors import PROBLEM_MEDIA_TYPE


def document_problem_media_type(app: FastAPI) -> None:
    """Correct the media type of documented errors.

    FastAPI documents every model as application/json. Clients generate their types from this
    document, so it has to match what the error handlers really send.
    """
    generate = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:  # FastAPI builds the document once and keeps it here.
            return app.openapi_schema
        schema = generate()
        for path in schema["paths"].values():
            for operation in path.values():
                for status, response in operation["responses"].items():
                    content = response.get("content", {})
                    if status.startswith(("4", "5")) and "application/json" in content:
                        content[PROBLEM_MEDIA_TYPE] = content.pop("application/json")
        return schema

    app.openapi = openapi  # type: ignore[method-assign]
