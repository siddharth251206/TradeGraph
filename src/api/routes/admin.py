"""
Admin endpoints — CRM sync, cache refresh, diagnostics.
"""

import time
from datetime import datetime

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.db.session import get_db, get_crm_db

logger = structlog.get_logger()
router = APIRouter()


@router.post("/sync/rights")
async def sync_rights(
    db: Session = Depends(get_db),
    crm_db: Session = Depends(get_crm_db),
):
    """
    Trigger a rights sync from CRM contracts table.

    1. Read CRM contracts
    2. Upsert into rights_records (idempotent)
    3. Rebuild rights bitmaps
    4. Atomically publish to Redis
    5. Record version in PostgreSQL
    """
    from src.engine.rights_sync import sync_rights_from_crm, build_version
    from src.engine.bitmap_publisher import rebuild_and_publish

    logger.info("Rights sync triggered via admin endpoint")
    start = time.time()

    # Step 1+2: Sync CRM → rights_records
    version = build_version()
    try:
        sync_stats = sync_rights_from_crm(
            crm_session=crm_db,
            engine_session=db,
            version=version,
            published_by="admin_endpoint",
        )
    except Exception as exc:
        logger.error("CRM sync failed", error=str(exc))
        raise HTTPException(status_code=500, detail=f"CRM sync failed: {exc}")

    # Step 3+4+5: Rebuild bitmaps and publish to Redis
    try:
        import redis as redis_lib
        from src.config.settings import settings
        redis_client = redis_lib.from_url(settings.redis_url)
        bitmap_stats = rebuild_and_publish(
            engine_session=db,
            redis_client=redis_client,
            published_by="admin_endpoint",
        )
    except Exception as exc:
        logger.warning("Bitmap publish failed (non-fatal — DB sync still succeeded)", error=str(exc))
        bitmap_stats = {"redis_published": False, "error": str(exc)}

    duration = round(time.time() - start, 2)

    return {
        "status": "ok",
        "duration_seconds": duration,
        "sync_stats": sync_stats,
        "bitmap_stats": bitmap_stats,
        "version": version,
        "synced_at": datetime.utcnow().isoformat(),
    }


@router.post("/sync/deals")
async def sync_deals():
    """Trigger a deal history sync (Milestone 3 — buyer profile hydration)."""
    logger.info("Deal sync triggered (not yet implemented)")
    return {
        "status": "not_implemented",
        "message": "Deal sync and buyer profile hydration will be available in Milestone 3.",
    }


@router.post("/cache/refresh")
async def refresh_cache(db: Session = Depends(get_db)):
    """
    Force-refresh the rights bitmaps from PostgreSQL (without CRM sync).

    Use this when the DB is already up-to-date but Redis needs refreshing.
    """
    try:
        import redis as redis_lib
        from src.config.settings import settings
        from src.engine.bitmap_publisher import rebuild_and_publish

        redis_client = redis_lib.from_url(settings.redis_url)
        result = rebuild_and_publish(
            engine_session=db,
            redis_client=redis_client,
            published_by="admin_cache_refresh",
        )
        return {"status": "ok", "result": result}
    except Exception as exc:
        logger.error("Cache refresh failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/diagnostics")
async def diagnostics(db: Session = Depends(get_db)):
    """System diagnostics — rights data freshness, bitmap versions, catalog size."""
    from src.db.models import Title, RightsRecord, BitmapVersion, Territory, Platform

    title_count = db.query(Title).filter(Title.status == "active").count()
    rights_count = db.query(RightsRecord).count()
    territory_count = db.query(Territory).count()
    platform_count = db.query(Platform).count()

    current_bv = db.query(BitmapVersion).filter(BitmapVersion.is_current == True).first()

    return {
        "status": "ok",
        "catalog": {
            "active_titles": title_count,
            "rights_records": rights_count,
            "territories": territory_count,
            "platforms": platform_count,
        },
        "rights_bitmaps": {
            "current_version": current_bv.version if current_bv else None,
            "published_at": current_bv.published_at.isoformat() if current_bv else None,
            "total_available_slots": current_bv.total_rights_records if current_bv else 0,
        },
    }
