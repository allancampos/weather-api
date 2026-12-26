import os

import pytest

from app.core.config import Settings


@pytest.fixture
def settings() -> Settings:
    """Settings for tests. The defaults match docker-compose.yml."""
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=os.environ.get(
            "TEST_DATABASE_URL", "postgresql+asyncpg://atmos:atmos@localhost:5432/atmos"
        ),
        redis_url=os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/0"),
    )
