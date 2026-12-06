from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


class S3Settings(BaseSettings):
    """S3 / MinIO Object Storage Configuration."""

    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env",),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Primary S3 Configuration
    s3_endpoint_url: str = ""
    s3_region: str = "us-east-1"
    s3_bucket_name: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_addressing_style: Literal["path", "virtual", "auto"] = "path"
    s3_signature_version: str = "s3v4"
    s3_public_endpoint_url: str | None = None

    # Legacy MinIO Configuration (backward-compatible fallbacks)
    minio_endpoint: str = "http://localhost:9000"
    minio_access_key: str = ""
    minio_secret_key: str = ""
    minio_root_user: str = ""
    minio_root_password: str = ""
    minio_secure: bool = False
    default_bucket: str = "meetly-dev"
    minio_public_endpoint: str | None = None

    @model_validator(mode="after")
    def _sync_effective_fields(self) -> "S3Settings":
        if self.s3_endpoint_url.strip():
            raw = self.s3_endpoint_url.strip().rstrip("/")
            if not raw.startswith(("http://", "https://")):
                raw = f"https://{raw}"
            self.minio_endpoint = raw
        else:
            self.minio_endpoint = self.minio_endpoint.strip().rstrip("/")

        if self.s3_bucket_name.strip():
            self.default_bucket = self.s3_bucket_name.strip()
        return self

    @property
    def endpoint_url(self) -> str:
        return self.minio_endpoint.rstrip("/")

    @property
    def access_key(self) -> str:
        return (
            self.s3_access_key.strip() or self.minio_access_key or self.minio_root_user
        )

    @property
    def secret_key(self) -> str:
        return (
            self.s3_secret_key.strip()
            or self.minio_secret_key
            or self.minio_root_password
        )

    @property
    def public_minio_endpoint(self) -> str:
        pub = (
            self.s3_public_endpoint_url
            or self.minio_public_endpoint
            or self.minio_endpoint
        )
        return pub.rstrip("/")

    @property
    def is_secure(self) -> bool:
        return self.minio_secure or self.minio_endpoint.startswith("https://")
