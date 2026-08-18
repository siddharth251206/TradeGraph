"""
Bitmap Publisher — builds and atomically publishes rights bitmaps to Redis.

DESIGN:
  - Source of truth is PostgreSQL (rights_records table)
  - Redis is cache/serving infrastructure only
  - If Redis is unavailable, the system MUST NOT bypass the rights filter
    (RightsIntelligenceService falls back to direct PostgreSQL queries)
  - Bitmaps are versioned — we never serve a partially rebuilt set
  - Atomic swap: new version is published ONLY after ALL keys are written

BITMAP KEY FORMAT:
  rights:v{version}:avail:{TERRITORY}:{PLATFORM}
    → JSON array of title_ids with AVAILABLE rights

  rights:current_version
    → current version string (atomic pointer)

VERSIONING:
  Version format: YYYYMMDDHHmmss (UTC timestamp of publish)
  Old version keys are deleted after successful swap.
"""

from __future__ import annotations

import json
import time
from datetime import datetime
from typing import Optional

import structlog

logger = structlog.get_logger()


def build_version() -> str:
    """Generate a new rights bitmap version string."""
    return datetime.utcnow().strftime("%Y%m%d%H%M%S")


def build_bitmaps_from_db(engine_session) -> dict[tuple[str, str], list[int]]:
    """
    Build the full bitmap set from PostgreSQL rights_records.

    Returns dict: {(territory_code, platform_code): [title_id, ...]}
    Only includes AVAILABLE records (not SOLD/HELD/EXPIRED/FUTURE).
    """
    from src.db.models import RightsRecord, Territory, Platform

    logger.info("Building rights bitmaps from database")

    # Load reference data
    territories = {t.id: t.code for t in engine_session.query(Territory).all()}
    platforms = {p.id: p.code for p in engine_session.query(Platform).all()}

    # Only AVAILABLE records
    records = engine_session.query(RightsRecord).filter(
        RightsRecord.resolution_state == "AVAILABLE"
    ).all()

    bitmaps: dict[tuple[str, str], set[int]] = {}
    for record in records:
        terr_code = territories.get(record.territory_id)
        plat_code = platforms.get(record.platform_id)

        if not terr_code or not plat_code:
            continue

        key = (terr_code, plat_code)
        if key not in bitmaps:
            bitmaps[key] = set()
        bitmaps[key].add(record.title_id)

    logger.info(
        "Bitmap build complete",
        total_keys=len(bitmaps),
        total_records=len(records),
    )

    # Convert sets to sorted lists for serialization
    return {k: sorted(v) for k, v in bitmaps.items()}


def publish_bitmaps(
    redis_client,
    bitmaps: dict[tuple[str, str], list[int]],
    version: str,
    ttl_seconds: int = 86400 * 7,  # 7 days — old versions auto-expire
) -> bool:
    """
    Atomically publish bitmaps to Redis.

    ATOMIC SWAP PROTOCOL:
    1. Write all keys under new version (NOT yet current)
    2. Atomically update rights:current_version pointer
    3. Delete old version keys (cleanup)

    If step 1 or 2 fails, the old version remains current.
    Partial writes are isolated under the new version prefix,
    which is never pointed to unless all keys are written.

    Returns True on success, False if Redis is unavailable.
    """
    if redis_client is None:
        logger.error("Redis client is None — cannot publish bitmaps")
        return False

    try:
        # Step 0: Get current version before overwriting
        old_version = redis_client.get("rights:current_version")
        if isinstance(old_version, bytes):
            old_version = old_version.decode()

        logger.info("Publishing rights bitmaps", version=version, key_count=len(bitmaps))

        # Step 1: Write all new keys (under new version prefix)
        pipe = redis_client.pipeline()
        for (territory, platform), title_ids in bitmaps.items():
            key = f"rights:v{version}:avail:{territory}:{platform}"
            pipe.set(key, json.dumps(title_ids), ex=ttl_seconds)

        # Write version metadata
        pipe.set(
            f"rights:v{version}:meta",
            json.dumps({
                "version": version,
                "key_count": len(bitmaps),
                "published_at": datetime.utcnow().isoformat(),
            }),
            ex=ttl_seconds,
        )
        pipe.execute()

        # Step 2: Atomically swap the current version pointer
        redis_client.set("rights:current_version", version)

        logger.info(
            "Rights bitmaps published atomically",
            version=version,
            key_count=len(bitmaps),
        )

        # Step 3: Clean up old version keys (best-effort — TTL covers failures)
        if old_version and old_version != version:
            try:
                old_keys = redis_client.keys(f"rights:v{old_version}:*")
                if old_keys:
                    redis_client.delete(*old_keys)
                    logger.info(
                        "Cleaned up old bitmap version",
                        old_version=old_version,
                        keys_deleted=len(old_keys),
                    )
            except Exception as cleanup_err:
                # Non-fatal — old keys will expire via TTL
                logger.warning(
                    "Failed to clean up old bitmap version (non-fatal)",
                    old_version=old_version,
                    error=str(cleanup_err),
                )

        return True

    except Exception as exc:
        logger.error(
            "Failed to publish bitmaps to Redis",
            error=str(exc),
            version=version,
        )
        return False


def record_bitmap_version(engine_session, version: str, bitmaps: dict,
                           duration_seconds: float, published_by: str = "system") -> None:
    """Record the bitmap version in PostgreSQL for audit trail."""
    from src.db.models import BitmapVersion

    # Mark all previous versions as not current
    engine_session.query(BitmapVersion).filter(
        BitmapVersion.is_current == True
    ).update({"is_current": False})

    # Insert new version record
    bv = BitmapVersion(
        version=version,
        total_rights_records=sum(len(v) for v in bitmaps.values()),
        total_titles=len({tid for ids in bitmaps.values() for tid in ids}),
        total_territory_platform_keys=len(bitmaps),
        is_current=True,
        build_duration_seconds=duration_seconds,
        published_by=published_by,
    )
    engine_session.add(bv)
    engine_session.commit()


def rebuild_and_publish(
    engine_session,
    redis_client,
    published_by: str = "system",
) -> dict:
    """
    Full rebuild: read DB → build bitmaps → publish to Redis → record version.

    This is the function called by the admin sync endpoint and the cron job.

    Returns summary dict.
    """
    start = time.time()
    version = build_version()

    bitmaps = build_bitmaps_from_db(engine_session)
    duration = time.time() - start

    redis_ok = publish_bitmaps(redis_client, bitmaps, version)

    # Always record in PostgreSQL — even if Redis fails
    record_bitmap_version(engine_session, version, bitmaps, duration, published_by)

    return {
        "version": version,
        "redis_published": redis_ok,
        "key_count": len(bitmaps),
        "total_available_title_slots": sum(len(v) for v in bitmaps.values()),
        "build_duration_seconds": round(duration, 3),
    }


def load_bitmaps_from_redis(redis_client) -> tuple[dict[tuple[str, str], set[int]], Optional[str]]:
    """
    Load the current bitmap set from Redis into process memory.

    Returns (bitmaps_dict, version) or ({}, None) if Redis unavailable.
    NEVER raises — callers must check if bitmaps are empty.
    """
    if redis_client is None:
        return {}, None

    try:
        version = redis_client.get("rights:current_version")
        if not version:
            logger.warning("No current rights version in Redis")
            return {}, None

        if isinstance(version, bytes):
            version = version.decode()

        keys = redis_client.keys(f"rights:v{version}:avail:*")
        bitmaps: dict[tuple[str, str], set[int]] = {}

        for key in keys:
            if isinstance(key, bytes):
                key = key.decode()
            # Parse key: rights:v{version}:avail:{TERRITORY}:{PLATFORM}
            parts = key.split(":")
            if len(parts) >= 5:
                territory = parts[3]
                platform = parts[4]
                raw = redis_client.get(key)
                if raw:
                    title_ids = json.loads(raw)
                    bitmaps[(territory, platform)] = set(title_ids)

        logger.info(
            "Bitmaps loaded from Redis",
            version=version,
            key_count=len(bitmaps),
        )
        return bitmaps, version

    except Exception as exc:
        logger.error("Failed to load bitmaps from Redis", error=str(exc))
        return {}, None
