import pytest
from pydantic import ValidationError

from app.core.config import Settings

DATABASE_URL = "postgresql+asyncpg://atmos:hunter2@localhost/atmos"
REDIS_URL = "redis://localhost:6379/0"
OPENWEATHER_API_KEY = "0123456789abcdef"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("APP_ENV", "LOG_LEVEL", "DATABASE_URL", "REDIS_URL", "OPENWEATHER_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def test_settings_come_from_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("REDIS_URL", REDIS_URL)
    monkeypatch.setenv("OPENWEATHER_API_KEY", OPENWEATHER_API_KEY)

    settings = Settings(_env_file=None)

    assert settings.app_env == "production"
    assert settings.database_url.get_secret_value() == DATABASE_URL


@pytest.mark.parametrize("missing", ["DATABASE_URL", "REDIS_URL", "OPENWEATHER_API_KEY"])
def test_missing_value_is_refused(monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("REDIS_URL", REDIS_URL)
    monkeypatch.setenv("OPENWEATHER_API_KEY", OPENWEATHER_API_KEY)
    monkeypatch.delenv(missing)

    with pytest.raises(ValidationError, match=missing.lower()):
        Settings(_env_file=None)


def test_database_url_must_name_the_async_driver() -> None:
    with pytest.raises(ValidationError, match=r"postgresql\+asyncpg://"):
        Settings(
            _env_file=None,
            database_url="postgresql://atmos:hunter2@localhost/atmos",
            redis_url=REDIS_URL,
            openweather_api_key=OPENWEATHER_API_KEY,
        )


def test_redis_url_must_use_a_redis_scheme() -> None:
    with pytest.raises(ValidationError, match="redis://"):
        Settings(
            _env_file=None,
            database_url=DATABASE_URL,
            redis_url="http://localhost",
            openweather_api_key=OPENWEATHER_API_KEY,
        )


def test_an_empty_api_key_is_refused() -> None:
    """The line copied from .env.example is empty until someone fills it in."""
    with pytest.raises(ValidationError, match="openweather_api_key"):
        Settings(
            _env_file=None, database_url=DATABASE_URL, redis_url=REDIS_URL, openweather_api_key=""
        )


def test_secrets_stay_out_of_reprs_and_error_messages() -> None:
    settings = Settings(
        _env_file=None,
        database_url=DATABASE_URL,
        redis_url=REDIS_URL,
        openweather_api_key=OPENWEATHER_API_KEY,
    )
    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None,
            database_url="postgresql://atmos:hunter2@localhost/atmos",
            redis_url=REDIS_URL,
            openweather_api_key=OPENWEATHER_API_KEY,
        )

    assert "hunter2" not in repr(settings)
    assert OPENWEATHER_API_KEY not in repr(settings)
    assert "hunter2" not in str(error.value)
