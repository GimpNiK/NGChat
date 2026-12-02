from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

class Settings(BaseSettings):
    ENVIRONMENT: Literal["DEV", "PROD", "TEST"] = "DEV"
    PROJECT_NAME: str = "TulSU NGChat"

    # Задаем пустые строки как дефолт, чтобы IDE успокоилась
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    DB_URL: str = ""
    REDIS_URL: str = ""
    FRONTEND_URL: str = ""

    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

settings = Settings()