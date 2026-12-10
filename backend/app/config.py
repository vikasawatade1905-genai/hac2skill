"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings with safe defaults for offline demo mode."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    DATABASE_URL: str = "sqlite:///./emergency_response.db"
    APP_MODE: str = "demo"
    AUTO_DISPATCH: bool = True
    WEATHER_REFRESH_SECONDS: int = 60
    VEHICLE_UPDATE_SECONDS: float = 2.0
    SIM_SPEED: float = 1.0
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> List[str]:
        """Return configured CORS origins as a trimmed list."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def ai_enabled(self) -> bool:
        """Return True when a non-empty Gemini API key is configured."""
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

    @property
    def is_serverless(self) -> bool:
        """Detect serverless runtime environments (e.g. Vercel or AWS Lambda)."""
        return bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))

    @property
    def sqlite_path(self) -> str:
        """Resolve SQLite file path, mapping relative paths to /tmp in serverless runtimes."""
        url = self.DATABASE_URL
        if url.startswith("sqlite:///"):
            path = url[len("sqlite:///") :]
        else:
            path = url
        # Vercel /var/task is read-only; redirect default relative DB to /tmp
        if self.is_serverless and not os.path.isabs(path):
            return os.path.join("/tmp", os.path.basename(path))
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
