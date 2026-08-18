"""
Stage 1 — Buyer Intelligence API Routes.

POST /api/v1/buyer-intelligence/extract
    Converts a transcript into a validated StructuredBrief.
    Does NOT run the recommendation pipeline.

POST /api/v1/buyer-intelligence/extract-and-recommend
    Full end-to-end path:
      Transcript
        → Stage 1: Buyer Intelligence (extract + validate StructuredBrief)
        → Stage 2: Rights Intelligence (legal filter)
        → Stage 3: Content Intelligence (semantic matching)
        → Stage 4: Demand Intelligence (territory demand)
        → Stage 5: Recommendation Engine (rank + slate)
        → Stage 6: Explainability (per-factor reasons)

    Uses the SAME single RecommendationPipeline as POST /api/v1/recommend.
    There is ONE recommendation pipeline — no duplication.

GET /api/v1/buyer-intelligence/conversations/{conversation_id}
    Retrieve a stored conversation and its extracted brief.

GET /api/v1/buyers/{buyer_id}/history
    Retrieve buyer history signals derived from CRM deals.
"""

import json
from uuid import uuid4, UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.schemas.buyer_intelligence import (
    ExtractRequest,
    ExtractAndRecommendRequest,
    ExtractResponse,
    BuyerHistorySummaryResponse,
    UnresolvedRequirementResponse,
)
from src.api.routes.recommend import get_scoring_config
from src.db.session import get_db, get_crm_db
from src.db.models import Conversation, BuyerAccount
from src.engine.buyer_intelligence import get_extractor, ExtractionMode
from src.engine.buyer_history import (
    load_buyer_history_from_crm,
    load_buyer_history_from_engine_db,
)
from src.engine.pipeline import RecommendationPipeline

logger = structlog.get_logger()
router = APIRouter()


def _save_conversation(
    db: Session,
    result,
    buyer_history,
    seller_name: str | None,
) -> Conversation:
    """Persist the extraction result to the conversations table."""
    brief_json = None
    prov_json = None
    if result.structured_brief:
        brief_json = result.structured_brief.model_dump(mode="json")
        if result.structured_brief.provenance:
            prov_json = result.structured_brief.provenance.model_dump(mode="json")

    unresolved_json = [
        {
            "field": u.field,
            "raw_text": u.raw_text,
            "reason": u.reason,
            "suggested_values": u.suggested_values,
        }
        for u in result.unresolved_requirements
    ]

    conv = Conversation(
        id=result.extraction_id,
        buyer_account_id=result.buyer_account_id,
        seller_name=seller_name,
        transcript=result.raw_transcript,
        transcript_length_chars=len(result.raw_transcript),
        extraction_id=result.extraction_id,
        extraction_mode=result.extraction_mode.value,
        extraction_model=result.extraction_model,
        extraction_latency_ms=result.extraction_latency_ms,
        overall_confidence=result.overall_confidence,
        structured_brief_json=brief_json,
        brief_provenance_json=prov_json,
        validation_errors=result.validation_errors,
        unresolved_requirements=unresolved_json,
        is_pivot_brief=result.is_pivot_brief,
        pivot_reason=result.pivot_reason,
        extracted_at=result.extracted_at,
    )
    try:
        db.add(conv)
        db.commit()
        db.refresh(conv)
    except Exception as exc:
        db.rollback()
        logger.warning("Failed to persist conversation", error=str(exc))
    return conv


def _build_history_summary(buyer_history) -> BuyerHistorySummaryResponse | None:
    if buyer_history is None:
        return None
    return BuyerHistorySummaryResponse(
        buyer_name=buyer_history.buyer_name,
        total_deals=buyer_history.total_deals,
        recent_deals=buyer_history.recent_deals,
        preferred_territories=buyer_history.preferred_territories[:5],
        preferred_languages=buyer_history.preferred_languages[:5],
        preferred_channels=buyer_history.preferred_channels[:5],
        avg_deal_amount_usd=buyer_history.avg_deal_amount_usd,
        is_cold_start=buyer_history.is_cold_start,
    )


# ---------------------------------------------------------------------------
# POST /extract
# ---------------------------------------------------------------------------

@router.post("/buyer-intelligence/extract", response_model=ExtractResponse)
async def extract_brief(
    request: ExtractRequest,
    db: Session = Depends(get_db),
    crm_db: Session = Depends(get_crm_db),
):
    """
    POST /api/v1/buyer-intelligence/extract

    Stage 1 (Buyer Intelligence): Convert a transcript into a validated StructuredBrief.

    - Uses LLM extraction if GEMINI_API_KEY is configured; otherwise rule-based.
    - Validates ALL extracted fields before returning.
    - Invalid extraction cannot enter the recommendation pipeline.
    - Marks each field as explicit (stated), inferred (reasoned), or unknown.
    - Detects pivot briefs (current intent conflicts with buyer history).
    - Persists conversation + brief to audit trail.
    """
    conversation_id = request.conversation_id or str(uuid4())
    extractor = get_extractor()

    # Load buyer history (for pivot detection)
    buyer_history = None
    if request.buyer_id:
        try:
            buyer_history = load_buyer_history_from_engine_db(request.buyer_id, db)
        except Exception as exc:
            logger.warning("Buyer history load failed (non-fatal)", error=str(exc))

    history_dict = buyer_history.to_scoring_dict() if buyer_history else None

    # Run Stage 1 extraction
    result = extractor.extract(
        transcript=request.transcript,
        conversation_id=conversation_id,
        buyer_account_id=request.buyer_id,
        buyer_history=history_dict,
    )

    # Persist conversation
    _save_conversation(db, result, buyer_history, request.seller_name)

    # Build provenance dict for response
    prov_dict = None
    if result.structured_brief and result.structured_brief.provenance:
        prov_dict = result.structured_brief.provenance.model_dump(mode="json")

    history_summary = _build_history_summary(buyer_history)

    return ExtractResponse(
        extraction_id=result.extraction_id,
        conversation_id=conversation_id,
        structured_brief=result.structured_brief.model_dump(mode="json") if result.structured_brief else None,
        provenance=prov_dict,
        extraction_mode=result.extraction_mode.value,
        extraction_model=result.extraction_model,
        extraction_latency_ms=result.extraction_latency_ms,
        overall_confidence=result.overall_confidence,
        field_confidence=result.field_confidence,
        validation_errors=result.validation_errors,
        unresolved_requirements=[
            UnresolvedRequirementResponse(
                field=u.field,
                raw_text=u.raw_text,
                reason=u.reason,
                suggested_values=u.suggested_values,
            )
            for u in result.unresolved_requirements
        ],
        is_pivot_brief=result.is_pivot_brief,
        pivot_reason=result.pivot_reason,
        buyer_history=history_summary,
        is_valid=result.is_valid,
        extracted_at=result.extracted_at,
    )


# ---------------------------------------------------------------------------
# POST /extract-and-recommend
# ---------------------------------------------------------------------------

@router.post("/buyer-intelligence/extract-and-recommend")
async def extract_and_recommend(
    request: ExtractAndRecommendRequest,
    db: Session = Depends(get_db),
    crm_db: Session = Depends(get_crm_db),
):
    """
    POST /api/v1/buyer-intelligence/extract-and-recommend

    Full end-to-end pipeline:
      Transcript
        → Stage 1: Buyer Intelligence (extract + validate)
        → Stage 2: Rights Intelligence
        → Stage 3: Content Intelligence
        → Stage 4: Demand Intelligence
        → Stage 5: Recommendation Engine
        → Stage 6: Explainability

    Uses the SAME single RecommendationPipeline as /api/v1/recommend.
    No recommendation logic is duplicated.
    """
    conversation_id = request.conversation_id or str(uuid4())
    extractor = get_extractor()

    # Load buyer history
    buyer_history = None
    if request.buyer_id:
        try:
            buyer_history = load_buyer_history_from_engine_db(request.buyer_id, db)
        except Exception as exc:
            logger.warning("Buyer history load failed (non-fatal)", error=str(exc))

    history_dict = buyer_history.to_scoring_dict() if buyer_history else None

    # Stage 1: Extract
    extraction_result = extractor.extract(
        transcript=request.transcript,
        conversation_id=conversation_id,
        buyer_account_id=request.buyer_id,
        buyer_history=history_dict,
    )

    # Persist conversation
    conv = _save_conversation(db, extraction_result, buyer_history, request.seller_name)

    # Gate: invalid extraction cannot enter pipeline
    if not extraction_result.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "Brief extraction failed — cannot proceed to recommendation",
                "validation_errors": extraction_result.validation_errors,
                "unresolved_requirements": [
                    {"field": u.field, "reason": u.reason}
                    for u in extraction_result.unresolved_requirements
                ],
                "conversation_id": conversation_id,
                "extraction_id": str(extraction_result.extraction_id),
            }
        )

    brief = extraction_result.structured_brief
    # Apply max_titles override from request
    brief = brief.model_copy(update={"max_titles": request.max_titles})

    # Stages 2-6: Run recommendation pipeline (same pipeline, no duplication)
    scoring_config = get_scoring_config()
    pipeline = RecommendationPipeline(db_session=db, scoring_config=scoring_config)

    try:
        pipeline_result = pipeline.run(
            brief=brief,
            buyer_account_id=request.buyer_id,
        )
    except Exception as exc:
        logger.error("Pipeline error after extraction", error=str(exc), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Recommendation pipeline error: {exc}")

    # Save audit record and link conversation to recommendation
    try:
        pipeline.save_audit_record(pipeline_result)
        # Update conversation with recommendation_request_id
        if conv.id:
            db.query(Conversation).filter(Conversation.id == conv.id).update(
                {"recommendation_request_id": pipeline_result.request_id}
            )
            db.commit()
    except Exception as exc:
        logger.warning("Audit link failed (non-fatal)", error=str(exc))

    # Build slate response
    slate_items = []
    for rank, candidate in enumerate(pipeline_result.slate.titles, start=1):
        slate_items.append({
            "rank": rank,
            "title_id": candidate.title_id,
            "title": candidate.title_name,
            "genres": candidate.genres,
            "slate_role": candidate.slate_role or "direct_match",
            "final_score": round(candidate.final_score, 4),
            "score_breakdown": {
                "semantic_match": round(candidate.semantic_match, 4),
                "demand_velocity": round(candidate.demand_velocity, 4),
                "star_power": round(candidate.star_power, 4),
                "asset_readiness": round(candidate.asset_readiness, 4),
                "buyer_fit": round(candidate.buyer_fit, 4),
                "budget_fit": round(candidate.budget_fit, 4),
            },
            "explanations": candidate.explanations,
            # Provenance for explainability: tag which were explicit vs inferred
            "brief_field_sources": prov_dict if (prov_dict := (
                brief.provenance.model_dump(mode="json") if brief.provenance else None
            )) else {},
        })

    return {
        "conversation_id": conversation_id,
        "extraction_id": str(extraction_result.extraction_id),
        "request_id": str(pipeline_result.request_id),

        # Stage 1 summary
        "extraction": {
            "mode": extraction_result.extraction_mode.value,
            "confidence": extraction_result.overall_confidence,
            "is_pivot_brief": extraction_result.is_pivot_brief,
            "pivot_reason": extraction_result.pivot_reason,
            "unresolved_count": len(extraction_result.unresolved_requirements),
        },

        # Extracted brief (validated)
        "structured_brief": brief.model_dump(mode="json"),

        # Stage 2-6 results
        "slate": slate_items,
        "metadata": {
            "titles_after_rights_filter": pipeline_result.total_eligible,
            "titles_after_semantic_search": pipeline_result.total_after_semantic,
            "total_ms": pipeline_result.total_ms,
            "stage_latency_ms": {
                "stage1_buyer_intelligence": extraction_result.extraction_latency_ms,
                "stage2_rights": pipeline_result.stage1_ms,
                "stage3_content": pipeline_result.stage2_ms,
                "stage4_demand": pipeline_result.stage3_ms,
                "stage5_recommendation": pipeline_result.stage4_ms,
                "stage6_explainability": pipeline_result.stage5_ms,
            },
            "profile_mode": pipeline_result.profile_mode,
        },
    }


# ---------------------------------------------------------------------------
# GET /conversations/{conversation_id}
# ---------------------------------------------------------------------------

@router.get("/buyer-intelligence/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, db: Session = Depends(get_db)):
    """
    GET /api/v1/buyer-intelligence/conversations/{conversation_id}

    Retrieve a stored conversation and its extracted StructuredBrief.
    Provides full audit trail for Stage 1 (Buyer Intelligence).
    """
    try:
        conv_uuid = UUID(conversation_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid conversation_id format (expected UUID)")

    conv = db.query(Conversation).filter(Conversation.id == conv_uuid).first()
    if not conv:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id!r} not found")

    return {
        "conversation_id": str(conv.id),
        "buyer_account_id": conv.buyer_account_id,
        "seller_name": conv.seller_name,
        "transcript_length_chars": conv.transcript_length_chars,
        "extraction_mode": conv.extraction_mode,
        "extraction_model": conv.extraction_model,
        "extraction_latency_ms": conv.extraction_latency_ms,
        "overall_confidence": conv.overall_confidence,
        "structured_brief": conv.structured_brief_json,
        "provenance": conv.brief_provenance_json,
        "validation_errors": conv.validation_errors,
        "unresolved_requirements": conv.unresolved_requirements,
        "is_pivot_brief": conv.is_pivot_brief,
        "pivot_reason": conv.pivot_reason,
        "recommendation_request_id": str(conv.recommendation_request_id) if conv.recommendation_request_id else None,
        "extracted_at": conv.extracted_at.isoformat() if conv.extracted_at else None,
    }


# ---------------------------------------------------------------------------
# GET /buyers/{buyer_id}/history  (replaces the stub in buyers.py)
# ---------------------------------------------------------------------------

@router.get("/buyers/{buyer_id}/history")
async def get_buyer_history(
    buyer_id: int,
    db: Session = Depends(get_db),
    crm_db: Session = Depends(get_crm_db),
):
    """
    GET /api/v1/buyers/{buyer_id}/history

    Derive historical signals for a buyer from the real CRM deals table.
    Returns preferences, budget patterns, and deal frequency.

    Historical signals DO NOT modify StructuredBrief — they inform Stage 5 ranking only.
    """
    # First check buyer exists in our engine DB
    account = db.query(BuyerAccount).filter(BuyerAccount.id == buyer_id).first()
    if not account:
        raise HTTPException(status_code=404, detail=f"Buyer account {buyer_id} not found")

    # Load from CRM deals
    history = load_buyer_history_from_crm(account.name, crm_db)

    return {
        "buyer_id": buyer_id,
        "buyer_name": history.buyer_name,
        "is_cold_start": history.is_cold_start,
        "total_deals": history.total_deals,
        "recent_deals_12m": history.recent_deals,
        "first_deal_date": history.first_deal_date.isoformat() if history.first_deal_date else None,
        "last_deal_date": history.last_deal_date.isoformat() if history.last_deal_date else None,
        "preferred_territories": history.preferred_territories,
        "preferred_languages": history.preferred_languages,
        "preferred_channels": history.preferred_channels,
        "preferred_rights_types": history.preferred_rights_types,
        "budget": {
            "avg_usd": history.avg_deal_amount_usd,
            "min_usd": history.min_deal_amount_usd,
            "max_usd": history.max_deal_amount_usd,
            "typical_currency": history.typical_currency,
        },
        "purchased_titles_sample": history.purchased_title_names[:10],
        "recency_weight": history.recency_weight,
    }
