from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = "architecture"
    postgres_password: SecretStr = Field(min_length=1)
    postgres_db: str = "architecture"
    auth_session_minutes: int = Field(default=480, ge=1, le=1440)
    auth_attempts_per_minute: int = Field(default=10, ge=1, le=100)
    generation_workers: int = Field(default=1, ge=1, le=4)
    generation_attempts_per_minute: int = Field(default=5, ge=1, le=30)

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )
