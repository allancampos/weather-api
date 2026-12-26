import os

import pytest

from app.core.config import Settings
from tests.openweather import API_KEY

JWT_SECRET = "a secret of at least 32 bytes, for tests"


@pytest.fixture
def settings() -> Settings:
    """Settings for tests. The servers are the ones in docker-compose.yml.

    Redis database 15 keeps the tests away from the running app, which uses database 0.
    """
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=os.environ.get(
            "TEST_DATABASE_URL", "postgresql+asyncpg://atmos:atmos@localhost:5432/atmos"
        ),
        redis_url=os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15"),
        openweather_api_key=API_KEY,
        jwt_secret=JWT_SECRET,
    )
