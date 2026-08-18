"""
GET /api/v1/buyers/{id} — Buyer profile endpoints.
"""

import structlog
from fastapi import APIRouter

logger = structlog.get_logger()
router = APIRouter()


@router.get("/buyers/{buyer_id}")
async def get_buyer_profile(buyer_id: int):
    """Get buyer profile summary.

    Returns the buyer's preference vector, genre preferences,
    deal history summary, and profile mode.
    """
    # TODO Phase 4: Return real buyer profile
    return {
        "buyer_id": buyer_id,
        "status": "not_implemented",
        "message": "Buyer profiles will be available in Phase 4.",
    }


@router.get("/buyers/{buyer_id}/history")
async def get_buyer_history(buyer_id: int):
    """Get buyer's deal history (read from CRM deals table)."""
    # TODO Phase 4: Query CRM deals table
    return {
        "buyer_id": buyer_id,
        "deals": [],
        "message": "Deal history will be available in Phase 4.",
    }
