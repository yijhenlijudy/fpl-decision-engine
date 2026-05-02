from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    fpl_base_url: str = Field(
        default="https://fantasy.premierleague.com/api",
        alias="FPL_BASE_URL",
    )
    sqlite_db_path: str = Field(
        default="backend/data/fpl_mvp.db",
        alias="SQLITE_DB_PATH",
    )
    http_timeout_seconds: int = Field(default=20, alias="HTTP_TIMEOUT_SECONDS")
    http_retry_attempts: int = Field(default=3, alias="HTTP_RETRY_ATTEMPTS")
    player_summary_concurrency: int = Field(default=8, alias="PLAYER_SUMMARY_CONCURRENCY")
    frontend_origin: str = Field(default="http://localhost:3000", alias="FRONTEND_ORIGIN")
    frontend_origins: str | None = Field(default=None, alias="FRONTEND_ORIGINS")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-5.4", alias="OPENAI_MODEL")

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def sqlite_db_abspath(self) -> Path:
        db_path = Path(self.sqlite_db_path)
        if db_path.is_absolute():
            return db_path
        return self.project_root / db_path

    @property
    def sqlalchemy_database_url(self) -> str:
        return f"sqlite:///{self.sqlite_db_abspath}"

    @property
    def cors_allowed_origins(self) -> list[str]:
        raw_values = self.frontend_origins or self.frontend_origin
        values = [value.strip() for value in raw_values.split(",") if value.strip()]
        defaults = ["http://localhost:3000", "http://127.0.0.1:3000"]
        for value in defaults:
            if value not in values:
                values.append(value)
        return values


@lru_cache
def get_settings() -> Settings:
    return Settings()
