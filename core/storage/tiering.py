from enum import StrEnum
from pathlib import Path


class StorageTier(StrEnum):
    """Physical storage tier prefix inside the S3 bucket."""

    SSD = "ssd"
    HDD = "hdd"


SSD_EXTENSIONS: frozenset[str] = frozenset(
    {
        "png",
        "jpg",
        "jpeg",
        "webp",
        "gif",
        "svg",
        "bmp",
        "ico",
        "tiff",
        "txt",
        "md",
        "json",
        "csv",
        "log",
        "sql",
        "ts",
        "tsx",
        "js",
        "jsx",
        "py",
        "html",
        "css",
        "xml",
        "yml",
        "yaml",
    }
)

SSD_CATEGORIES: frozenset[str] = frozenset({"IMAGE", "CODE"})


def sanitize_storage_key(key: str) -> str:
    """Normalize object key and guard against empty keys or path traversal."""
    clean = (key or "").strip().replace("\\", "/").lstrip("/")
    while "//" in clean:
        clean = clean.replace("//", "/")

    if not clean:
        raise ValueError("Storage object key cannot be empty")

    segments = clean.split("/")
    if any(seg in ("..", ".") for seg in segments):
        raise ValueError(f"Invalid storage object key: {key}")

    return clean


def infer_storage_tier(
    key: str,
    *,
    content_type: str | None = None,
    category: str | None = None,
) -> StorageTier:
    """Infer physical storage tier (SSD vs HDD) for Meetly objects."""
    clean_key = sanitize_storage_key(key)
    key_lower = clean_key.lower()

    if key_lower.startswith("ssd/"):
        return StorageTier.SSD
    if key_lower.startswith("hdd/"):
        return StorageTier.HDD

    # Meeting audio recordings and companion metadata from Discord Bot go to HDD
    if key_lower.startswith("meetings/"):
        return StorageTier.HDD

    if category:
        return (
            StorageTier.SSD
            if category.strip().upper() in SSD_CATEGORIES
            else StorageTier.HDD
        )

    parts = clean_key.split("/")
    # Direct workspace/project logos: workspaces/<id>.<ext> or projects/<id>.<ext>
    if len(parts) == 2 and parts[0].lower() in ("workspaces", "projects"):
        return StorageTier.SSD

    ext = Path(clean_key).suffix.lstrip(".").lower()
    mime = (content_type or "").lower()
    if ext in SSD_EXTENSIONS or mime.startswith(("image/", "text/")):
        return StorageTier.SSD

    return StorageTier.HDD


def resolve_storage_key(
    key: str,
    tier: StorageTier | str | None = None,
    *,
    content_type: str | None = None,
    category: str | None = None,
) -> str:
    """Ensure object key starts with 'ssd/' or 'hdd/' without duplicating prefixes."""
    clean_key = sanitize_storage_key(key)
    key_lower = clean_key.lower()

    if key_lower.startswith("ssd/"):
        return f"ssd/{clean_key[4:]}"
    if key_lower.startswith("hdd/"):
        return f"hdd/{clean_key[4:]}"

    resolved_tier = (
        StorageTier(tier.lower())
        if isinstance(tier, str)
        else (
            tier
            or infer_storage_tier(
                clean_key, content_type=content_type, category=category
            )
        )
    )
    return f"{resolved_tier.value}/{clean_key}"
