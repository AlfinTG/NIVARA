from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "sqlite:///./nivara.db"

    # Authentication & Security
    JWT_SECRET: str
    JWT_EXPIRE_MINUTES: int = 60
    SALT_SECRET: str

    # External APIs & Toggles
    GEMINI_API_KEY: str | None = None
    LLM_ENABLED: bool = False
    LLM_MODEL_NAME: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: int = Field(default=20, ge=1, le=120)
    LOW_CONFIDENCE_THRESHOLD: float = Field(default=0.5, ge=0.0, le=1.0)
    INTERVENTION_WINDOW_WEEKS: int = Field(default=8, ge=1)

    # Embeddings & Clustering
    EMBEDDING_MODEL_NAME: str = "intfloat/multilingual-e5-small"
    EMBEDDING_CACHE_DIR: str = ".embedding_cache"
    CLUSTER_DISTANCE_THRESHOLD: float = Field(default=0.35, gt=0.0, le=2.0)
    RANDOM_SEED: int = Field(default=42, ge=0)

    # Networking & Ingest Limits
    ALLOWED_ORIGINS: str = "http://localhost:5173"
    MAX_UPLOAD_MB: int = 10
    MAX_ROWS: int = 10000
    MAX_TEXT_LENGTH: int = 5000
    REPEAT_WINDOW_DAYS: int = 30
    LOCATION_DOMINANCE_THRESHOLD: float = 0.6
    VITE_API_BASE_URL: str = "http://localhost:8000"

    # Demo / Seed script only
    DEMO_USER_PASSWORD: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
