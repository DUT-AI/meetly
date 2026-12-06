from dishka import Provider, Scope, provide

from core.config import s3_settings
from core.storage.interface import IStorageProvider
from core.storage.minio_adapter import MinIOStorageAdapter


class StorageProvider(Provider):
    """Dishka provider for tiered S3 Object Storage adapter."""

    scope = Scope.APP

    @provide
    def get_storage_provider(self) -> IStorageProvider:
        return MinIOStorageAdapter(
            endpoint_url=s3_settings.endpoint_url,
            access_key=s3_settings.access_key,
            secret_key=s3_settings.secret_key,
            secure=s3_settings.is_secure,
            public_endpoint_url=s3_settings.public_minio_endpoint,
            region_name=s3_settings.s3_region,
            addressing_style=s3_settings.s3_addressing_style,
            signature_version=s3_settings.s3_signature_version,
        )
