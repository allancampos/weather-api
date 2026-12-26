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
