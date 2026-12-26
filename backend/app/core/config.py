"""Application settings, read once from the environment at startup."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Required values have no default, so a missing one stops the app from starting.

    Real environment variables win over the .env file, which exists only for local development.
    """

    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        extra="ignore",
        frozen=True,
        # A validation error would otherwise print the rejected URL, password included.
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr
    redis_url: SecretStr
    openweather_api_key: SecretStr = Field(min_length=1)
    jwt_secret: SecretStr

    @field_validator("database_url")
    @classmethod
    def require_async_driver(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+asyncpg://"):
            raise ValueError("must start with postgresql+asyncpg://")
        return value

    @field_validator("redis_url")
    @classmethod
    def require_redis_scheme(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith(("redis://", "rediss://")):
            raise ValueError("must start with redis:// or rediss://")
        return value

    @field_validator("jwt_secret")
    @classmethod
    def require_long_secret(cls, value: SecretStr) -> SecretStr:
        # Anyone with a login token can try secrets against it on their own computer.
        if len(value.get_secret_value().encode()) < 32:
            raise ValueError("must be at least 32 bytes long")
        return value
