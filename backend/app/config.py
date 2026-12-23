"""Reglages lus dans backend/.env ou dans l'environnement."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8-sig",
                                      extra="ignore")

    database_url: str = "sqlite:///./supervision.db"
    read_key: str = ""
    admin_key: str = ""
    cors_origins: str = "http://127.0.0.1:5500"
    discord_webhook_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    raw_retention_days: int = 7
    hourly_retention_days: int = 90

    @property
    def cors_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
