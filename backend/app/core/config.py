from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Ludo Remote Dice Control API"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://ludo:ludo_dev_password@localhost:5432/ludo_db"
    redis_url: str = "redis://localhost:6379/0"
    rate_limit_enabled: bool = True

    jwt_player_secret_key: str = Field(
        default="dev-only-player-secret-change-in-production-32chars!",
        min_length=32,
    )
    jwt_admin_secret_key: str = Field(
        default="dev-only-admin-secret-change-in-production-32chars!!",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    jwt_player_issuer: str = "ludo-api"
    jwt_player_audience: str = "ludo-mobile"
    jwt_admin_issuer: str = "ludo-api"
    jwt_admin_audience: str = "ludo-admin"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
