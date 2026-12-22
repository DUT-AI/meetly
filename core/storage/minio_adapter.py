import asyncio
from typing import BinaryIO, Literal

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.client import Config
from botocore.exceptions import ClientError

from core.storage.interface import IStorageProvider
from core.storage.tiering import StorageTier, resolve_storage_key
from core.storage.url_builder import build_storage_public_url

DEFAULT_TRANSFER_CONFIG = TransferConfig(
    multipart_threshold=20 * 1024 * 1024,
    multipart_chunksize=20 * 1024 * 1024,
)


class MinIOStorageAdapter(IStorageProvider):
    """S3 / MinIO tiered storage adapter implementation."""

    def __init__(
        self,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        secure: bool = False,
        public_endpoint_url: str | None = None,
        region_name: str = "us-east-1",
        addressing_style: Literal["path", "virtual", "auto"] = "path",
        signature_version: str = "s3v4",
    ) -> None:
        self.endpoint_url = endpoint_url.rstrip("/")
        self.public_endpoint_url = (public_endpoint_url or endpoint_url).rstrip("/")
        self.region_name = region_name
        self.client = boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            region_name=region_name,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(
                region_name=region_name,
                signature_version=signature_version,
                s3={"addressing_style": addressing_style},
            ),
            verify=secure,
        )

    def build_public_url(self, uri_or_path: str, bucket: str | None = None) -> str:
        return build_storage_public_url(
            uri_or_path, self.public_endpoint_url, bucket=bucket
        )

    def _upload_sync(
        self, bucket: str, key: str, data: BinaryIO, extra_args: dict
    ) -> None:
        try:
            self.client.upload_fileobj(
                data, bucket, key, ExtraArgs=extra_args, Config=DEFAULT_TRANSFER_CONFIG
            )
        except Exception as e:
            if "NoSuchBucket" in type(e).__name__ or "NoSuchBucket" in str(e):
                try:
                    self.client.create_bucket(Bucket=bucket)
                except Exception:
                    pass
                if hasattr(data, "seek"):
                    data.seek(0)
                self.client.upload_fileobj(
                    data,
                    bucket,
                    key,
                    ExtraArgs=extra_args,
                    Config=DEFAULT_TRANSFER_CONFIG,
                )
            else:
                raise

    async def upload(
        self,
        bucket: str,
        key: str,
        data: BinaryIO,
        content_type: str | None = None,
        tier: StorageTier | str | None = None,
    ) -> str:
        tiered_key = resolve_storage_key(key, tier=tier, content_type=content_type)
        extra_args = {}
        if content_type:
            extra_args["ContentType"] = content_type

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            lambda: self._upload_sync(bucket, tiered_key, data, extra_args),
        )
        return f"/{bucket}/{tiered_key}"

    async def get_presigned_url(
        self, bucket: str, key: str, expires: int = 3600
    ) -> str:
        tiered_key = resolve_storage_key(key)
        loop = asyncio.get_running_loop()
        url = await loop.run_in_executor(
            None,
            lambda: self.client.generate_presigned_url(
                ClientMethod="get_object",
                Params={"Bucket": bucket, "Key": tiered_key},
                ExpiresIn=expires,
            ),
        )
        return str(url)

    async def delete(self, bucket: str, key: str) -> None:
        tiered_key = resolve_storage_key(key)
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(
                None,
                lambda: self.client.delete_object(Bucket=bucket, Key=tiered_key),
            )
        except ClientError:
            pass

    async def check_bucket(self, bucket: str) -> None:
        """Verify that the target S3/MinIO bucket is reachable."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            lambda: self.client.head_bucket(Bucket=bucket),
        )
