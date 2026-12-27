from app.core.config import Settings
from app.main import create_app


def test_errors_are_documented_as_problem_documents(settings: Settings) -> None:
    schema = create_app(settings).openapi()

    responses = schema["paths"]["/api/v1/health"]["get"]["responses"]
    assert set(responses) == {"200", "503"}
    assert responses["503"]["content"] == {
        "application/problem+json": {"schema": {"$ref": "#/components/schemas/Problem"}}
    }
    assert "Problem" in schema["components"]["schemas"]


def test_every_answer_is_documented_with_the_type_it_is_sent_as(settings: Settings) -> None:
    """The frontend's types are generated from this document."""
    app = create_app(settings)
    app.openapi()  # The documentation page asks more than once.
    wrong = [
        (method, path, status, content)
        for path, operations in app.openapi()["paths"].items()
        for method, operation in operations.items()
        for status, response in operation["responses"].items()
        for content in response.get("content", {})
        if content != ("application/json" if status < "300" else "application/problem+json")
    ]

    assert wrong == []


def test_weather_documents_every_error_it_can_return(settings: Settings) -> None:
    schema = create_app(settings).openapi()

    search = schema["paths"]["/api/v1/weather/search"]["get"]["responses"]
    assert set(search) == {"200", "422", "429", "502", "503", "504"}
    for path in ("current", "forecast"):
        responses = schema["paths"][f"/api/v1/weather/{path}"]["get"]["responses"]
        assert set(responses) == {"200", "404", "422", "429", "502", "503", "504"}
    # Our own format replaces FastAPI's default description of a 422.
    assert "HTTPValidationError" not in schema["components"]["schemas"]


def test_accounts_document_every_error_they_can_return(settings: Settings) -> None:
    schema = create_app(settings).openapi()

    def statuses(method: str, path: str) -> set[str]:
        return set(schema["paths"][f"/api/v1{path}"][method]["responses"])

    assert statuses("post", "/auth/register") == {"201", "400", "403", "409", "422", "429", "503"}
    assert statuses("post", "/auth/login") == {"200", "400", "401", "403", "422", "429", "503"}
    assert statuses("post", "/auth/refresh") == {"200", "400", "401", "403", "422", "503"}
    assert statuses("post", "/auth/logout") == {"204", "400", "403", "422", "503"}
    assert statuses("get", "/users/me") == {"200", "401", "503"}


def test_the_documentation_page_knows_which_endpoints_need_a_login(settings: Settings) -> None:
    schema = create_app(settings).openapi()

    assert schema["components"]["securitySchemes"]["AccessToken"]["scheme"] == "bearer"
    assert schema["paths"]["/api/v1/users/me"]["get"]["security"] == [{"AccessToken": []}]
    assert "security" not in schema["paths"]["/api/v1/weather/current"]["get"]


def test_favourites_and_history_document_every_answer_they_can_give(settings: Settings) -> None:
    schema = create_app(settings).openapi()

    def statuses(method: str, path: str) -> set[str]:
        operation = schema["paths"][f"/api/v1/weather{path}"][method]
        assert operation["security"] == [{"AccessToken": []}]
        return set(operation["responses"])

    assert statuses("get", "/favourites") == {"200", "401", "503"}
    assert statuses("post", "/favourites") == {"201", "400", "401", "409", "422", "503"}
    assert statuses("delete", "/favourites/{city_id}") == {"204", "401", "404", "422", "503"}
    assert statuses("get", "/history") == {"200", "401", "422", "503"}
    assert statuses("post", "/history") == {"200", "201", "400", "401", "422", "429", "503"}
