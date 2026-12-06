"""
Migrate Meetly objects from legacy MinIO / shared S3 buckets into tiered S3 storage
(meetly-dev/ssd/<key> and meetly-dev/hdd/<key>) and rewrite PostgreSQL storage records.

Usage examples:
  # 1. Dry-run preview (no writes to S3 or PostgreSQL)
  .venv/bin/python scripts/migrate_minio_to_s3.py --dry-run

  # 2. Live migration of S3 objects + PostgreSQL URLs/keys
  .venv/bin/python scripts/migrate_minio_to_s3.py
"""

from __future__ import annotations

import argparse
import asyncio
import io
import mimetypes
import os
import sys
import urllib.parse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import asyncpg
import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from loguru import logger

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from core.storage.tiering import resolve_storage_key
from core.storage.url_builder import build_storage_public_url

MEETLY_ALLOWED_PREFIXES = frozenset({"workspaces", "projects", "meetings"})
DEFAULT_SOURCE_BUCKETS = "ai-data-platform,meetly-dev,meetly-prod"
MULTIPART_TRANSFER_CONFIG = TransferConfig(
    multipart_threshold=20 * 1024 * 1024,
    multipart_chunksize=20 * 1024 * 1024,
    max_concurrency=4,
)


@dataclass(frozen=True)
class SourceObjectRef:
    """Reference to an object in legacy storage."""

    bucket: str
    key: str
    size: int | None = None
    category: str | None = None


@dataclass
class MigrationStats:
    """Counters for migration reconciliation output."""

    scanned: int = 0
    skipped_foreign_prefix: int = 0
    uploaded: int = 0
    skipped_existing: int = 0
    failed: int = 0
    tier_counts: dict[str, int] = field(default_factory=lambda: {"ssd": 0, "hdd": 0})
    tier_bytes: dict[str, int] = field(default_factory=lambda: {"ssd": 0, "hdd": 0})
    prefix_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    db_updated: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def is_meetly_object_key(key: str) -> bool:
    """Return True only for object keys belonging to Meetly (excluding shared CV datasets)."""
    clean = key.strip().lstrip("/")
    lower = clean.lower()
    if lower.startswith(("ssd/", "hdd/")):
        lower = lower[4:]
    top = lower.split("/", 1)[0] if "/" in lower else ""
    return top in MEETLY_ALLOWED_PREFIXES


def extract_legacy_bucket_and_key(
    url: str | None, source_hosts: set[str]
) -> tuple[str, str] | None:
    """Extract (bucket, key) from a legacy public URL if its host matches source_hosts."""
    if not url or not isinstance(url, str):
        return None
    parsed = urllib.parse.urlparse(url.strip())
    if (
        parsed.scheme not in ("http", "https")
        or parsed.netloc.lower() not in source_hosts
    ):
        return None
    path = urllib.parse.unquote(parsed.path).lstrip("/")
    if "/" not in path:
        return None
    bucket, key = path.split("/", 1)
    if not bucket or not key:
        return None
    return bucket, key


def create_s3_client(
    endpoint_url: str,
    access_key: str,
    secret_key: str,
    region_name: str = "us-east-1",
) -> Any:
    """Create a thread-safe boto3 S3 client configured with path style and SigV4."""
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url.rstrip("/"),
        region_name=region_name,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(
            region_name=region_name,
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=10,
            read_timeout=60,
            max_pool_connections=32,
            retries={"max_attempts": 3},
        ),
    )


def list_bucket_objects(s3_client: Any, bucket: str) -> dict[str, int]:
    """Return {object_key: size_bytes} for all objects in a bucket."""
    objects: dict[str, int] = {}
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            key = item["Key"]
            if key.endswith("/") and item.get("Size", 0) == 0:
                continue
            objects[key] = int(item.get("Size", 0))
    return objects


def _resolve_mime_type(key: str, header_ct: str | None) -> str:
    guessed = mimetypes.guess_type(key)[0]
    if header_ct and header_ct not in (
        "binary/octet-stream",
        "application/octet-stream",
    ):
        return header_ct
    return guessed or header_ct or "application/octet-stream"


def copy_single_object(
    source_s3: Any,
    target_s3: Any,
    src: SourceObjectRef,
    target_bucket: str,
    target_key: str,
    existing_target_sizes: dict[str, int],
    dry_run: bool,
) -> tuple[str, int]:
    """Copy one object from legacy MinIO to target S3 if not already synced."""
    src_size = src.size
    head_ct: str | None = None

    if src_size is None:
        head = source_s3.head_object(Bucket=src.bucket, Key=src.key)
        src_size = int(head.get("ContentLength", 0))
        head_ct = head.get("ContentType")

    if (
        target_key in existing_target_sizes
        and existing_target_sizes[target_key] == src_size
    ):
        return "skipped", src_size

    if dry_run:
        return "uploaded", src_size

    resp = source_s3.get_object(Bucket=src.bucket, Key=src.key)
    body = resp["Body"].read()
    content_type = _resolve_mime_type(src.key, resp.get("ContentType") or head_ct)

    target_s3.upload_fileobj(
        io.BytesIO(body),
        target_bucket,
        target_key,
        ExtraArgs={"ContentType": content_type},
        Config=MULTIPART_TRANSFER_CONFIG,
    )
    return "uploaded", len(body)


def normalize_asyncpg_dsn(db_url: str) -> str:
    """Convert SQLAlchemy postgresql+asyncpg:// DSN into plain postgresql:// for asyncpg."""
    return (
        db_url.strip()
        .replace("postgresql+asyncpg://", "postgresql://")
        .replace("postgresql+psycopg://", "postgresql://")
    )


async def scan_and_rewrite_db(
    db_url: str,
    *,
    source_hosts: set[str],
    target_endpoint: str,
    target_bucket: str,
    apply_updates: bool,
) -> tuple[dict[str, int], dict[str, str], set[SourceObjectRef]]:
    """
    Scan workspaces, projects, and assets tables in PostgreSQL.
    Returns (updated_counts, {raw_asset_key: category}, referenced_objects).
    """
    dsn = normalize_asyncpg_dsn(db_url)
    conn = await asyncpg.connect(dsn)
    updated = {
        "workspaces.image_url": 0,
        "projects.image_url": 0,
        "assets (bucket + storage_key)": 0,
    }
    category_map: dict[str, str] = {}
    refs: set[SourceObjectRef] = set()

    try:
        tx = conn.transaction()
        await tx.start()
        try:
            for table, label in [
                ("workspaces", "workspaces.image_url"),
                ("projects", "projects.image_url"),
            ]:
                rows = await conn.fetch(
                    f"SELECT id, image_url FROM {table} "
                    "WHERE image_url IS NOT NULL AND image_url != ''"
                )
                for row in rows:
                    extracted = extract_legacy_bucket_and_key(
                        row["image_url"], source_hosts
                    )
                    if not extracted:
                        continue
                    src_bucket, src_key = extracted
                    tiered_key = resolve_storage_key(src_key, tier="ssd")
                    new_url = build_storage_public_url(
                        f"/{target_bucket}/{tiered_key}", target_endpoint
                    )
                    refs.add(SourceObjectRef(bucket=src_bucket, key=src_key))
                    if new_url != row["image_url"]:
                        updated[label] += 1
                        if apply_updates:
                            await conn.execute(
                                f"UPDATE {table} SET image_url = $1 WHERE id = $2",
                                new_url,
                                row["id"],
                            )

            asset_rows = await conn.fetch(
                "SELECT id, bucket, storage_key, category FROM assets"
            )
            for row in asset_rows:
                old_bucket = row["bucket"]
                old_key = row["storage_key"]
                category = row["category"]
                raw_inner = (
                    old_key[4:]
                    if old_key.lower().startswith(("ssd/", "hdd/"))
                    else old_key
                )
                category_map[raw_inner] = category
                tiered_key = resolve_storage_key(old_key, category=category)

                if old_bucket != target_bucket:
                    refs.add(
                        SourceObjectRef(
                            bucket=old_bucket, key=raw_inner, category=category
                        )
                    )

                if old_bucket != target_bucket or old_key != tiered_key:
                    updated["assets (bucket + storage_key)"] += 1
                    if apply_updates:
                        await conn.execute(
                            "UPDATE assets SET bucket = $1, storage_key = $2 WHERE id = $3",
                            target_bucket,
                            tiered_key,
                            row["id"],
                        )

            if apply_updates:
                await tx.commit()
            else:
                await tx.rollback()
        except Exception:
            await tx.rollback()
            raise
    finally:
        await conn.close()

    return updated, category_map, refs


def build_copy_plan(
    source_s3: Any,
    source_buckets: list[str],
    category_map: dict[str, str],
    db_refs: set[SourceObjectRef],
    stats: MigrationStats,
) -> dict[str, SourceObjectRef]:
    """Collect Meetly objects across source buckets and map each to ssd/<key> or hdd/<key>."""
    plan: dict[str, SourceObjectRef] = {}
    bucket_cache: dict[str, dict[str, int]] = {}

    for bucket in source_buckets:
        objs = list_bucket_objects(source_s3, bucket)
        bucket_cache[bucket] = objs
        logger.info(f"Listed {len(objs)} total objects in source bucket '{bucket}'.")
        for key, size in objs.items():
            if not is_meetly_object_key(key):
                stats.skipped_foreign_prefix += 1
                continue
            raw_inner = key[4:] if key.lower().startswith(("ssd/", "hdd/")) else key
            cat = category_map.get(raw_inner)
            tiered_key = resolve_storage_key(raw_inner, category=cat)
            plan[tiered_key] = SourceObjectRef(
                bucket=bucket, key=key, size=size, category=cat
            )

    for ref in db_refs:
        if not is_meetly_object_key(ref.key):
            continue
        tiered_key = resolve_storage_key(ref.key, category=ref.category)
        if tiered_key not in plan:
            if ref.bucket not in bucket_cache:
                bucket_cache[ref.bucket] = list_bucket_objects(source_s3, ref.bucket)
            known_size = bucket_cache[ref.bucket].get(ref.key)
            plan[tiered_key] = SourceObjectRef(
                bucket=ref.bucket,
                key=ref.key,
                size=known_size,
                category=ref.category,
            )

    return plan


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Migrate Meetly files from legacy MinIO to tiered S3 (ssd/ and hdd/)."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview without writing."
    )
    parser.add_argument(
        "--source-endpoint",
        default=os.getenv(
            "SOURCE_MINIO_ENDPOINT", "https://dataplatforms3.dutai.io.vn"
        ),
    )
    parser.add_argument(
        "--source-access-key",
        default=os.getenv("SOURCE_MINIO_ACCESS_KEY", ""),
    )
    parser.add_argument(
        "--source-secret-key",
        default=os.getenv("SOURCE_MINIO_SECRET_KEY", ""),
    )
    parser.add_argument(
        "--source-buckets",
        default=os.getenv("SOURCE_MINIO_BUCKETS", DEFAULT_SOURCE_BUCKETS),
    )
    parser.add_argument(
        "--source-public-hosts",
        default="dataplatforms3.dutai.io.vn",
    )
    parser.add_argument(
        "--target-endpoint",
        default=os.getenv("S3_ENDPOINT_URL", "https://s3.dutai.io.vn"),
    )
    parser.add_argument(
        "--target-region",
        default=os.getenv("S3_REGION", "us-east-1"),
    )
    parser.add_argument(
        "--target-bucket",
        default=os.getenv("S3_BUCKET_NAME", "meetly-dev"),
    )
    parser.add_argument(
        "--target-access-key",
        default=os.getenv("S3_ACCESS_KEY", ""),
    )
    parser.add_argument(
        "--target-secret-key",
        default=os.getenv("S3_SECRET_KEY", ""),
    )
    parser.add_argument(
        "--db-url",
        default=os.getenv("DATABASE_URL", ""),
    )
    parser.add_argument("--skip-db", action="store_true")
    parser.add_argument("--copy-only-skip-db-write", action="store_true")
    parser.add_argument("--concurrency", type=int, default=12)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source_endpoint = args.source_endpoint.rstrip("/")
    target_endpoint = args.target_endpoint.rstrip("/")
    source_hosts = {
        h.strip().lower() for h in args.source_public_hosts.split(",") if h.strip()
    }
    parsed_src = urllib.parse.urlparse(source_endpoint).netloc.lower()
    if parsed_src:
        source_hosts.add(parsed_src)

    stats = MigrationStats()
    category_map: dict[str, str] = {}
    db_refs: set[SourceObjectRef] = set()

    if not args.skip_db and args.db_url:
        stats.db_updated, category_map, db_refs = asyncio.run(
            scan_and_rewrite_db(
                args.db_url,
                source_hosts=source_hosts,
                target_endpoint=target_endpoint,
                target_bucket=args.target_bucket,
                apply_updates=False,
            )
        )

    source_s3 = create_s3_client(
        source_endpoint,
        args.source_access_key,
        args.source_secret_key,
        args.target_region,
    )
    target_s3 = create_s3_client(
        target_endpoint,
        args.target_access_key,
        args.target_secret_key,
        args.target_region,
    )

    if not args.dry_run:
        target_s3.put_bucket_acl(Bucket=args.target_bucket, ACL="public-read")

    existing_target = list_bucket_objects(target_s3, args.target_bucket)
    source_buckets = [b.strip() for b in args.source_buckets.split(",") if b.strip()]
    copy_plan = build_copy_plan(source_s3, source_buckets, category_map, db_refs, stats)

    stats.scanned = len(copy_plan)
    for target_key, src_ref in copy_plan.items():
        tier = "ssd" if target_key.startswith("ssd/") else "hdd"
        inner = target_key[4:]
        top = inner.split("/", 1)[0] if "/" in inner else "(root)"
        stats.tier_counts[tier] += 1
        stats.prefix_counts[f"{tier}/{top}"] += 1
        if src_ref.size is not None:
            stats.tier_bytes[tier] += src_ref.size

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        futures = {
            pool.submit(
                copy_single_object,
                source_s3,
                target_s3,
                src_ref,
                args.target_bucket,
                target_key,
                existing_target,
                args.dry_run,
            ): (target_key, src_ref)
            for target_key, src_ref in copy_plan.items()
        }
        for future in as_completed(futures):
            target_key, src_ref = futures[future]
            try:
                status_str, size_bytes = future.result()
                if src_ref.size is None:
                    tier = "ssd" if target_key.startswith("ssd/") else "hdd"
                    stats.tier_bytes[tier] += size_bytes
                if status_str == "uploaded":
                    stats.uploaded += 1
                else:
                    stats.skipped_existing += 1
            except Exception as exc:
                msg = f"{src_ref.bucket}/{src_ref.key} -> {target_key}: {exc}"
                stats.failed += 1
                stats.errors.append(msg)
                logger.error(f"Failed object migration: {msg}")

    if (
        not args.skip_db
        and args.db_url
        and not args.dry_run
        and not args.copy_only_skip_db_write
    ):
        if stats.failed > 0:
            logger.error("Aborting DB update due to failed S3 object copies.")
            return 1
        stats.db_updated, _, _ = asyncio.run(
            scan_and_rewrite_db(
                args.db_url,
                source_hosts=source_hosts,
                target_endpoint=target_endpoint,
                target_bucket=args.target_bucket,
                apply_updates=True,
            )
        )

    final_count = (
        len(existing_target)
        if args.dry_run
        else len(list_bucket_objects(target_s3, args.target_bucket))
    )

    print("\n" + "=" * 72)
    print(f"MEETLY S3 MIGRATION SUMMARY ({'DRY-RUN' if args.dry_run else 'COMPLETED'})")
    print("=" * 72)
    print(f"Target Bucket           : {target_endpoint}/{args.target_bucket}")
    print(f"Skipped Non-Meetly Keys : {stats.skipped_foreign_prefix}")
    print(f"Total Meetly Objects    : {stats.scanned}")
    print(
        f"  -> SSD (ssd/<key>)    : {stats.tier_counts['ssd']} objects "
        f"({stats.tier_bytes['ssd'] / (1024 * 1024):.2f} MiB)"
    )
    print(
        f"  -> HDD (hdd/<key>)    : {stats.tier_counts['hdd']} objects "
        f"({stats.tier_bytes['hdd'] / (1024 * 1024):.2f} MiB)"
    )
    print(f"Newly Uploaded          : {stats.uploaded}")
    print(f"Skipped (Already Sync)  : {stats.skipped_existing}")
    print(f"Failed                  : {stats.failed}")
    print(f"Target Bucket Objects   : {final_count}")
    print("-" * 72)
    print("Prefix Breakdown:")
    for pk, cnt in sorted(stats.prefix_counts.items(), key=lambda x: (x[0][:3], -x[1])):
        print(f"  {pk:32s}: {cnt} objects")
    if not args.skip_db and args.db_url:
        print("-" * 72)
        print("Database Updates:")
        for col, cnt in stats.db_updated.items():
            print(f"  {col:36s}: {cnt} rows")
    if stats.errors:
        print("-" * 72)
        for err in stats.errors[:20]:
            print(f"  - {err}")
    print("=" * 72)

    return 1 if stats.failed > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
