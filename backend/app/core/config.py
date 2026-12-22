# app/core/config.py
from typing import Optional
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
import boto3

# Tính toán đường dẫn gốc của dự án
# config.py -> core (1) -> app (2) -> backend (3) -> Foundation-Project (4)
ROOT_DIR = Path(__file__).resolve().parents[3]
ENV_PATH = ROOT_DIR / ".env"

class Settings(BaseSettings):
    DATABASE_URL: str
    SQL_ECHO: bool = False
    EMBEDDING_BASE_URL: str = ""
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_MODEL: str = ""
    EMBEDDING_DIMENSIONS: int = 0
    EMBEDDING_BATCH_SIZE: int = 32
    # Google quota is per project, not per API key. Optional: when empty the
    # limiter scopes by provider host so a single-project deployment still works.
    GEMINI_PROJECT_ID: str = ""
    INDEX_MAX_RETRIES: int = Field(default=5, ge=1, le=100)

    # --- Embedding quota (0 = client-side limit disabled) ---
    EMBEDDING_RPM_LIMIT: int = Field(default=0, ge=0)
    EMBEDDING_TPM_LIMIT: int = Field(default=0, ge=0)
    EMBEDDING_RPD_LIMIT: int = Field(default=0, ge=0)
    EMBEDDING_QUOTA_SAFETY_FACTOR: float = Field(default=0.85, gt=0, le=1)
    EMBEDDING_REQUEST_BURST: int = Field(default=5, ge=1)
    EMBEDDING_MAX_TOKENS_PER_REQUEST: int = Field(default=0, ge=0)
    EMBEDDING_INLINE_WAIT_SECONDS: float = Field(default=90, ge=0)
    EMBEDDING_SEARCH_MAX_WAIT_SECONDS: float = Field(default=1.5, ge=0)
    EMBEDDING_TIMEOUT_SECONDS: float = Field(default=45, gt=0)
    EMBEDDING_RETRY_BASE_SECONDS: float = Field(default=5, gt=0)
    EMBEDDING_RETRY_MAX_SECONDS: float = Field(default=900, gt=0)
    EMBEDDING_RETRY_JITTER: float = Field(default=0.2, ge=0, le=1)
    EMBEDDING_RATE_LIMIT_FALLBACK_SECONDS: float = Field(default=60, gt=0)
    EMBEDDING_QUERY_CACHE_TTL_SECONDS: int = Field(default=604800, ge=0)

    # --- Index worker lease ---
    INDEX_LEASE_SECONDS: int = Field(default=120, ge=30)
    INDEX_HEARTBEAT_SECONDS: int = Field(default=30, ge=5)
    INDEX_MAX_PUBLISH_RETRIES: int = Field(default=10, ge=1)
    INDEX_MAX_RECOVERIES: int = Field(default=5, ge=1)
    INDEX_NEW_PER_BACKLOG: int = Field(default=0, ge=0)

    SEMANTIC_MIN_SIMILARITY: float = Field(default=0.65, ge=-1, le=1)
    SECRET_KEY: str

    # Chế độ lưu trữ: "local" (mặc định cho main/local) hoặc "r2" (cho cloud/produc)
    STORAGE_BACKEND: str = "local"
    # Enable only with an exclusive storage namespace and a session-capable DB endpoint.
    DOCUMENT_CLEANUP_ENABLED: bool = False
    DOCUMENT_CLEANUP_GRACE_SECONDS: int = Field(default=3600, ge=60)
    DOCUMENT_CLEANUP_DATABASE_URL: Optional[str] = None
    STORAGE_QUOTA_BYTES: int = 15 * 1024 * 1024 * 1024

    # --- Các biến cấu hình Storage Cloudflare R2 / MinIO (tùy chọn) ---
    MINIO_ENDPOINT: Optional[str] = None
    MINIO_ACCESS_KEY: Optional[str] = None
    MINIO_SECRET_KEY: Optional[str] = None
    MINIO_PUBLIC_URL: Optional[str] = None
    BUCKET_NAME: Optional[str] = "elibrary-bucket"

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()

s3_client = None
if settings.MINIO_ENDPOINT and settings.MINIO_ACCESS_KEY and settings.MINIO_SECRET_KEY:
    try:
        s3_client = boto3.client(
            's3',
            endpoint_url=settings.MINIO_ENDPOINT,
            aws_access_key_id=settings.MINIO_ACCESS_KEY,
            aws_secret_access_key=settings.MINIO_SECRET_KEY,
            region_name='auto'  # Chuẩn với Cloudflare R2
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Không thể khởi tạo s3_client: {e}")
