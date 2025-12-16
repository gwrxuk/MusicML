"""Application configuration settings."""

from functools import lru_cache
from typing import Optional

from pydantic import Field, PostgresDsn, RedisDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "VideoLens AI"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = Field(default="development", alias="ENVIRONMENT")

    # API
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    # Security
    secret_key: str = Field(default="your-secret-key-change-in-production")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Database
    database_url: PostgresDsn = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/videolens"
    )
    database_pool_size: int = 20
    database_max_overflow: int = 10

    # Redis
    redis_url: RedisDsn = Field(default="redis://localhost:6379/0")

    # Celery
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Qdrant (Vector Database)
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "video_embeddings"
    qdrant_vector_size: int = 768

    # Elasticsearch
    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_index_prefix: str = "videolens"

    # Object Storage (S3/MinIO)
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket_videos: str = "videos"
    s3_bucket_thumbnails: str = "thumbnails"
    s3_bucket_processed: str = "processed"

    # ML Models
    openai_api_key: Optional[str] = None
    hf_token: Optional[str] = None
    embedding_model: str = "sentence-transformers/all-mpnet-base-v2"
    clip_model: str = "openai/clip-vit-base-patch32"
    whisper_model: str = "base"

    # Video Processing
    max_video_size_mb: int = 500
    video_chunk_duration_seconds: int = 30
    thumbnail_width: int = 320
    thumbnail_height: int = 180
    frames_per_second: float = 1.0

    # Rate Limiting
    rate_limit_requests: int = 100
    rate_limit_period: int = 60  # seconds

    # Observability
    log_level: str = "INFO"
    enable_metrics: bool = True
    enable_tracing: bool = True
    jaeger_agent_host: str = "localhost"
    jaeger_agent_port: int = 6831


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()

