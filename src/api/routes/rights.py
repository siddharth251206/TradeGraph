"""
POST /api/v1/rights/eligible

First end-to-end vertical slice:

  StructuredBrief
      → Rights Intelligence (DB-backed)
      → Eligible Content Universe

No ranking, no slate optimization, no demand intelligence.
This endpoint proves the rights filter is correct.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.db.session import get_db
from src.engine.brief import StructuredBrief, RightsType, ExclusivityType
from src.engine.rights_intelligence import RightsIntelligenceService, ResolutionState

logger = structlog.get_logger()
router = APIRouter()


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class EligibleRequest(BaseModel):
    """
    Request body for POST /api/v1/rights/eligible.

    This IS the StructuredBrief. We embed it directly as the request
    body so the future LLM layer can POST the same object.
    """
    buyer_name: Optional[str] = None
    requested_by: Optional[str] = None
    territory: str = Field(..., examples=["AE"])
    platform: Optional[RightsType] = None
    channel_name: Optional[str] = None
    rights_start: Optional[str] = Field(None, examples=["2026-09-01"])
    rights_end: Optional[str] = Field(None, examples=["2028-08-31"])
    exclusivity: Optional[ExclusivityType] = None
    sublicensing_required: Optional[bool] = None
    language: Optional[str] = None
    subtitles_required: Optional[list[str]] = None
    dubbing_required: Optional[list[str]] = None
    genres: list[str] = Field(default_factory=list)
    content_preferences: Optional[str] = None
    positive_preferences: list[str] = Field(default_factory=list)
    negative_preferences: list[str] = Field(default_factory=list)
    budget_max: Optional[float] = None
    budget_currency: str = "USD"
    title_requirements: Optional[str] = None
    episode_from: Optional[int] = None
    episode_to: Optional[int] = None
    max_titles: int = 10
    audience_description: Optional[str] = None


class TitleEligibilityDetail(BaseModel):
    title_id: int
    title_name: str
    resolution_state: str
    resolution_reason: str
    crm_contract_no: Optional[str] = None
    is_eligible: bool


class EligibleResponse(BaseModel):
    """
    Response from POST /api/v1/rights/eligible.

    Contains the eligible title IDs plus full per-title audit detail.
    The next stage (Content Intelligence) consumes eligible_title_ids.
    """
    territory: str
    platform: Optional[str]
    rights_data_version: Optional[str]
    eval_time: str

    # Summary
    total_evaluated: int
    total_eligible: int
    total_excluded: int
    exclusion_summary: dict[str, int]

    # Results
    eligible_title_ids: list[int]
    evaluations: list[TitleEligibilityDetail]


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.post(
    "/rights/eligible",
    response_model=EligibleResponse,
    summary="Get eligible content universe for a buyer brief",
    description=(
        "Evaluates all titles in the catalog against the buyer's brief "
        "and returns only those with legally available rights. "
        "Every exclusion includes an auditable reason. "
        "Fails closed: if rights cannot be confirmed, the title is excluded."
    ),
)
async def get_eligible_titles(
    request: EligibleRequest,
    db: Session = Depends(get_db),
):
    """
    POST /api/v1/rights/eligible

    Stage 2 vertical slice:
    StructuredBrief → Rights Intelligence → Eligible Content Universe
    """
    from src.db.models import Title, BitmapVersion
    from datetime import date

    # Build StructuredBrief from request
    try:
        brief_kwargs = request.model_dump(exclude_none=True)

        # Parse date strings
        if brief_kwargs.get("rights_start"):
            brief_kwargs["rights_start"] = date.fromisoformat(brief_kwargs["rights_start"])
        if brief_kwargs.get("rights_end"):
            brief_kwargs["rights_end"] = date.fromisoformat(brief_kwargs["rights_end"])

        brief = StructuredBrief(**brief_kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Get all active title IDs
    all_title_ids = [
        t.id for t in db.query(Title.id).filter(Title.status == "active").all()
    ]

    if not all_title_ids:
        raise HTTPException(
            status_code=503,
            detail=(
                "No titles in catalog. "
                "Run the CRM sync to populate the catalog first."
            ),
        )

    # Get current rights data version
    current_version_row = db.query(BitmapVersion).filter(
        BitmapVersion.is_current == True
    ).first()
    rights_version = current_version_row.version if current_version_row else None

    # Run Rights Intelligence
    service = RightsIntelligenceService(
        engine_session=db,
        rights_data_version=rights_version,
    )

    universe = service.evaluate(brief=brief, all_title_ids=all_title_ids)

    # Write audit log (non-blocking — we don't fail if this fails)
    try:
        service.write_audit_log(universe=universe, db_session=db)
    except Exception as exc:
        logger.warning("Failed to write evaluation audit log", error=str(exc))

    # Build response
    evaluations = [
        TitleEligibilityDetail(
            title_id=ev.title_id,
            title_name=ev.title_name,
            resolution_state=ev.resolution_state.value,
            resolution_reason=ev.resolution_reason,
            crm_contract_no=ev.crm_contract_no,
            is_eligible=ev.is_eligible,
        )
        for ev in universe.evaluations
    ]

    return EligibleResponse(
        territory=universe.territory,
        platform=universe.platform,
        rights_data_version=universe.rights_data_version,
        eval_time=universe.eval_time.isoformat(),
        total_evaluated=universe.total_evaluated,
        total_eligible=universe.total_eligible,
        total_excluded=universe.total_excluded,
        exclusion_summary=universe.exclusion_summary(),
        eligible_title_ids=universe.eligible_title_ids,
        evaluations=evaluations,
    )
