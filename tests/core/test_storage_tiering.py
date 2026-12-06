import asyncio
import io
from unittest.mock import MagicMock, patch

import pytest

from core.config.s3 import S3Settings
from core.storage.minio_adapter import MinIOStorageAdapter
from core.storage.tiering import StorageTier, infer_storage_tier, resolve_storage_key
from core.storage.url_builder import build_storage_public_url, parse_storage_uri


@pytest.mark.parametrize(
    ("key", "category", "expected_tier"),
    [
        ("workspaces/t2g3i6bXRI4P.png", None, StorageTier.SSD),
        ("projects/o0SWILrhS6vL.jpeg", None, StorageTier.SSD),
        (
            "workspaces/01M20EN/task/01M3PJ/01M3_screenshot.png",
            "IMAGE",
            StorageTier.SSD,
        ),
        (
            "workspaces/01M20EN/task/01M3PJ/01M3_schema.sql",
            "CODE",
            StorageTier.SSD,
        ),
        (
            "workspaces/01M20EN/task/01M3PJ/01M3_demo.mp4",
            "VIDEO",
            StorageTier.HDD,
        ),
        (
            "workspaces/01M20EN/task/01M3PJ/01M3_report.pdf",
            "DOCUMENT",
            StorageTier.HDD,
        ),
        (
            "workspaces/01M20EN/task/01M3PJ/01M3_bundle.zip",
            "ARCHIVE",
            StorageTier.HDD,
        ),
        ("meetings/0195c621/audio.mp3", None, StorageTier.HDD),
        ("meetings/0195c621/metadata.json", None, StorageTier.HDD),
    ],
)
def test_infer_storage_tier(key: str, category: str | None, expected_tier: StorageTier):
    assert infer_storage_tier(key, category=category) == expected_tier


def test_resolve_storage_key_idempotent_and_safe():
    assert resolve_storage_key("workspaces/logo.png") == "ssd/workspaces/logo.png"
    assert resolve_storage_key("ssd/workspaces/logo.png") == "ssd/workspaces/logo.png"
    assert (
        resolve_storage_key("/hdd/meetings/m1/audio.mp3") == "hdd/meetings/m1/audio.mp3"
    )

    with pytest.raises(ValueError):
        resolve_storage_key("")
    with pytest.raises(ValueError):
        resolve_storage_key("workspaces/../../etc/passwd")


def test_parse_storage_uri_handles_full_https_urls_and_relative_paths():
    assert parse_storage_uri(
        "https://s3.dutai.io.vn/meetly-dev/ssd/workspaces/logo%201.png"
    ) == ("meetly-dev", "ssd/workspaces/logo 1.png")
    assert parse_storage_uri("s3://meetly-dev/hdd/meetings/m1/audio.mp3") == (
        "meetly-dev",
        "hdd/meetings/m1/audio.mp3",
    )
    assert parse_storage_uri("/meetly-dev/ssd/projects/p1.png") == (
        "meetly-dev",
        "ssd/projects/p1.png",
    )
    assert (
        build_storage_public_url(
            "/meetly-dev/ssd/workspaces/logo 1.png", "https://s3.dutai.io.vn"
        )
        == "https://s3.dutai.io.vn/meetly-dev/ssd/workspaces/logo%201.png"
    )


def test_s3_settings_prefers_s3_env_over_legacy_minio():
    cfg = S3Settings(
        s3_endpoint_url="https://s3.dutai.io.vn/",
        s3_region="us-east-1",
        s3_bucket_name="meetly-dev",
        s3_access_key="ak_new",
        s3_secret_key="sk_new",
        minio_endpoint="https://dataplatforms3.dutai.io.vn",
        default_bucket="ai-data-platform",
    )
    assert cfg.endpoint_url == "https://s3.dutai.io.vn"
    assert cfg.default_bucket == "meetly-dev"
    assert cfg.access_key == "ak_new"
    assert cfg.secret_key == "sk_new"
    assert cfg.is_secure is True


def test_minio_storage_adapter_uploads_and_deletes_with_tiered_keys():
    with patch("core.storage.minio_adapter.boto3.client") as mock_boto_client:
        mock_s3 = MagicMock()
        mock_s3.generate_presigned_url.return_value = "https://s3.dutai.io.vn/signed"
        mock_boto_client.return_value = mock_s3

        adapter = MinIOStorageAdapter(
            endpoint_url="https://s3.dutai.io.vn",
            access_key="ak",
            secret_key="sk",
            secure=True,
            region_name="us-east-1",
            addressing_style="path",
            signature_version="s3v4",
        )

        uri = asyncio.run(
            adapter.upload(
                bucket="meetly-dev",
                key="workspaces/abc123456789.png",
                data=io.BytesIO(b"png"),
                content_type="image/png",
                tier=StorageTier.SSD,
            )
        )
        assert uri == "/meetly-dev/ssd/workspaces/abc123456789.png"
        assert mock_s3.upload_fileobj.call_args.args[1] == "meetly-dev"
        assert (
            mock_s3.upload_fileobj.call_args.args[2]
            == "ssd/workspaces/abc123456789.png"
        )

        asyncio.run(adapter.delete("meetly-dev", "ssd/workspaces/abc123456789.png"))
        mock_s3.delete_object.assert_called_once_with(
            Bucket="meetly-dev", Key="ssd/workspaces/abc123456789.png"
        )
