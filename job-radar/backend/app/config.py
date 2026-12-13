from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _split(value: str | list[str]) -> list[str]:
    if isinstance(value, list):
        return [v.strip() for v in value if v and v.strip()]
    return [v.strip() for v in (value or "").split(",") if v.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./jobs.db"

    default_keywords: list[str] = ["Junior React Developer", "React Developer", "Frontend Developer"]
    exclude_terms: list[str] = ["senior", "lead", "principal", "manager", "head of"]
    enabled_sources: list[str] = ["jobberman", "myjobmag"]

    scrape_interval_minutes: int = 360
    scrape_on_startup: bool = True
    request_delay_seconds: float = 2.0
    request_timeout_seconds: float = 20.0
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 JobTenderScraper/1.0"
    )

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    email_from: str = ""
    email_to: str = ""

    max_alerts_per_run: int = 15

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Comma-separated strings in .env are accepted for every list field.
    @field_validator("default_keywords", "exclude_terms", "enabled_sources", "cors_origins", mode="before")
    @classmethod
    def _parse_lists(cls, v):
        return _split(v)

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_user and self.smtp_password and self.email_to)

    @property
    def email_sender(self) -> str:
        return self.email_from or self.smtp_user


@lru_cache
def get_settings() -> Settings:
    return Settings()
