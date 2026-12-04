import os
from functools import lru_cache
from pathlib import Path
from pydantic import ConfigDict
from pydantic_settings import BaseSettings

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=str(ENV_FILE_PATH), extra="ignore")

    APP_NAME: str = "CAREBRIDGE AI"
    APP_TAGLINE: str = "From Medical Instructions to Everyday Understanding."
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = "sqlite:///./carebridge.db"
    JWT_SECRET: str = "carebridge-dev-only-override-in-env"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB max upload size
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3-flash-preview"
    GEMINI_TIMEOUT_SECONDS: float = 40.0
    OPENAI_API_KEY: str = ""
    LLM_PROVIDER: str = "auto"  # auto | gemini | openai | deterministic
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.ENVIRONMENT.lower() == "production" and "dev-only" in settings.JWT_SECRET:
        raise RuntimeError("Production environment requires a secure JWT_SECRET in backend/.env.")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    return settings

