import os

import pytest

from app.core.config import Settings
from tests.openweather import API_KEY

JWT_SECRET = "a secret of at least 32 bytes, for tests"


def redis_url_for_tests() -> str:
    """Redis database 15 keeps the tests away from the running app, which uses database 0.

    With `pytest -n 4` there are four processes, named gw0 to gw3. They use databases 15 to 12,
    because each one deletes the keys that its previous test left behind.
    """
    if url := os.environ.get("TEST_REDIS_URL"):
        assert "PYTEST_XDIST_WORKER" not in os.environ, "TEST_REDIS_URL works without -n only"
        return url
    process = int(os.environ.get("PYTEST_XDIST_WORKER", "gw0").removeprefix("gw"))
    database = 15 - process
    assert database > 0, "Redis has 16 databases, so use at most 15 processes"
    return f"redis://localhost:6379/{database}"


def make_settings() -> Settings:
    """Settings for tests. The servers are the ones in docker-compose.yml."""
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=os.environ.get(
            "TEST_DATABASE_URL", "postgresql+asyncpg://atmos:atmos@localhost:5432/atmos"
        ),
        redis_url=redis_url_for_tests(),
        openweather_api_key=API_KEY,
        jwt_secret=JWT_SECRET,
    )


@pytest.fixture
def settings() -> Settings:
    return make_settings()
