from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "School Management System"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    DATA_DIR: Path = Path("data")
    API_SECRET: str = ""
    CORS_ORIGINS: list[str] = [
        "http://localhost:1420",
        "http://127.0.0.1:1420",
        "tauri://localhost",
        "http://tauri.localhost",
    ]
    SCHOOL_TZ: str = "Asia/Karachi"
    DEPLOYMENT_MODE: Literal["A", "B"] = "A"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()  # type: ignore[call-arg]  # loaded from env/.env at runtime
