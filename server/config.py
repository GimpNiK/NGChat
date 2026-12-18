from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal
from datetime import timedelta

class Settings(BaseSettings):
    ENVIRONMENT: Literal["DEV", "PROD", "TEST"] = "DEV"
    PROJECT_NAME: str = "TulSU NGChat"

    
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    DB_URL: str = ""
    DB_CASHE_URL: str = ""
    FRONTEND_URL: str = ""
    
    MODE_IS_DEBUG:bool = True

    CODE_TTL_SEC:int = 600          # 10 минут
    REFRESH_TTL_DAYS:int = 30

    S3_URL: str = "http://127.0.0.1:9000"
    S3_LOGIN: str = "minioadmin"
    S3_PASSWORD: str = "minioadmin"
    S3_DATABASE: str = "tulsu-ngchat"


    MULTIPART_THRESHOLD: int = 10_000_000
    MULTIPART_CHUNK_SIZE: int = 5_000_000
    URL_EXPIRY_SEC: int = 900

    MESSAGE_DELETE_WINDOW: timedelta = timedelta(days=3)
    WS_SOCKET_TTL_SEC: int = 120

    CLEANUP_INTERVAL_LOCAL_SOCKETS_SEC:int = 60*60

    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

settings = Settings()