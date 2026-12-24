"""Lostdesk's settings, read from the environment (chapter 19)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LOSTDESK_")

    database_url: str = "sqlite:///lostdesk.db"
    secret_key: str = "lostdesk-course-secret-not-for-production-7d1f0c2a9b"  # a real service sets its own


settings = Settings()
