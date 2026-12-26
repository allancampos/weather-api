import pytest
from pydantic import ValidationError

from app.core.config import Settings

DATABASE_URL = "postgresql+asyncpg://atmos:hunter2@localhost/atmos"
REDIS_URL = "redis://localhost:6379/0"
OPENWEATHER_API_KEY = "0123456789abcdef"
JWT_SECRET = "a secret of at least 32 bytes, for tests"
NAMES = (
    "APP_ENV",
    "LOG_LEVEL",
    "DATABASE_URL",
    "REDIS_URL",
    "OPENWEATHER_API_KEY",
    "JWT_SECRET",
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in NAMES:
        monkeypatch.delenv(name, raising=False)


def test_settings_come_from_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("REDIS_URL", REDIS_URL)
    monkeypatch.setenv("OPENWEATHER_API_KEY", OPENWEATHER_API_KEY)
    monkeypatch.setenv("JWT_SECRET", JWT_SECRET)

    settings = Settings(_env_file=None)

    assert settings.app_env == "production"
    assert settings.database_url.get_secret_value() == DATABASE_URL


@pytest.mark.parametrize(
    "missing", ["DATABASE_URL", "REDIS_URL", "OPENWEATHER_API_KEY", "JWT_SECRET"]
)
def test_missing_value_is_refused(monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("REDIS_URL", REDIS_URL)
    monkeypatch.setenv("OPENWEATHER_API_KEY", OPENWEATHER_API_KEY)
    monkeypatch.setenv("JWT_SECRET", JWT_SECRET)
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
            jwt_secret=JWT_SECRET,
        )


def test_redis_url_must_use_a_redis_scheme() -> None:
    with pytest.raises(ValidationError, match="redis://"):
        Settings(
            _env_file=None,
            database_url=DATABASE_URL,
            redis_url="http://localhost",
            openweather_api_key=OPENWEATHER_API_KEY,
            jwt_secret=JWT_SECRET,
        )


def test_an_empty_api_key_is_refused() -> None:
    """The line copied from .env.example is empty until someone fills it in."""
    with pytest.raises(ValidationError, match="openweather_api_key"):
        Settings(
            _env_file=None,
            database_url=DATABASE_URL,
            redis_url=REDIS_URL,
            openweather_api_key="",
            jwt_secret=JWT_SECRET,
        )


@pytest.mark.parametrize("secret", ["", "x" * 31])
def test_a_jwt_secret_that_could_be_guessed_is_refused(secret: str) -> None:
    with pytest.raises(ValidationError, match="jwt_secret"):
        Settings(
            _env_file=None,
            database_url=DATABASE_URL,
            redis_url=REDIS_URL,
            openweather_api_key=OPENWEATHER_API_KEY,
            jwt_secret=secret,
        )


def test_the_jwt_secret_is_measured_in_bytes() -> None:
    """HS256 needs 32 bytes. These 16 characters take two bytes each."""
    settings = Settings(
        _env_file=None,
        database_url=DATABASE_URL,
        redis_url=REDIS_URL,
        openweather_api_key=OPENWEATHER_API_KEY,
        jwt_secret="é" * 16,
    )

    assert settings.jwt_secret.get_secret_value() == "é" * 16


def test_secrets_stay_out_of_reprs_and_error_messages() -> None:
    settings = Settings(
        _env_file=None,
        database_url=DATABASE_URL,
        redis_url=REDIS_URL,
        openweather_api_key=OPENWEATHER_API_KEY,
        jwt_secret=JWT_SECRET,
    )
    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None,
            database_url="postgresql://atmos:hunter2@localhost/atmos",
            redis_url=REDIS_URL,
            openweather_api_key=OPENWEATHER_API_KEY,
            jwt_secret=JWT_SECRET,
        )

    assert "hunter2" not in repr(settings)
    assert OPENWEATHER_API_KEY not in repr(settings)
    assert JWT_SECRET not in repr(settings)
    assert "hunter2" not in str(error.value)
