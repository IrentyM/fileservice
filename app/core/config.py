from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    app_secret_key: SecretStr = SecretStr("development-only")
    database_url: str = "postgresql+psycopg://fileservice:fileservice@localhost/fileservice"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "amqp://fileservice:fileservice@localhost:5672//"
    celery_result_backend: str = "redis://localhost:6379/1"
    source_api_url: str = "http://91.199.149.128:18001"
    source_candidate_id: str = "fileservice-local-development"
    source_request_interval_seconds: float = 1.25
    storage_path: Path = Path("storage")
    download_lock_ttl_seconds: int = 3600
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
