"""
Pydantic schemas for the Buyer Intelligence API.

POST /api/v1/buyer-intelligence/extract
POST /api/v1/buyer-intelligence/extract-and-recommend

These are the input/output contracts for Stage 1 (Buyer Intelligence).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------

class ExtractRequest(BaseModel):
    """Input to POST /api/v1/buyer-intelligence/extract."""

    transcript: str = Field(
        ...,
        min_length=5,
        description="Raw conversation transcript or seller-provided text describing buyer requirements",
        examples=["The client is MBC Group. They want Indian action movies for UAE SVOD, budget around $300k USD, exclusive rights."],
    )
    buyer_id: Optional[int] = Field(
        None,
        description="Optional buyer account ID (from recommendation engine's buyer_accounts table). "
                    "Used to load buyer history for pivot detection and buyer_fit scoring.",
    )
    conversation_id: Optional[str] = Field(
        None,
        description="Optional caller-provided conversation ID for correlation. "
                    "If not provided, a UUID will be generated.",
    )
    seller_name: Optional[str] = Field(
        None,
        description="Name of the sales person submitting this transcript",
    )


class ExtractAndRecommendRequest(BaseModel):
    """Input to POST /api/v1/buyer-intelligence/extract-and-recommend.

    Runs the full pipeline:
      Transcript → Stage 1 Buyer Intelligence → Stage 2-6 Recommendation.
    """
    transcript: str = Field(..., min_length=5)
    buyer_id: Optional[int] = None
    conversation_id: Optional[str] = None
    seller_name: Optional[str] = None
    max_titles: int = Field(10, ge=1, le=50, description="Override max slate size")


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------

class ExtractedFieldInfo(BaseModel):
    """A single extracted field with value, provenance, and confidence."""
    value: Optional[str]
    source: str    # 'explicit', 'inferred', 'unknown'
    confidence: Optional[float]


class UnresolvedRequirementResponse(BaseModel):
    """An ambiguous or unresolvable requirement from the transcript."""
    field: str
    raw_text: str
    reason: str
    suggested_values: list[str] = []


class BuyerHistorySummaryResponse(BaseModel):
    """Summary of buyer history returned with extraction response."""
    buyer_name: str
    total_deals: int
    recent_deals: int
    preferred_territories: list[str]
    preferred_languages: list[str]
    preferred_channels: list[str]
    avg_deal_amount_usd: Optional[float]
    is_cold_start: bool


class ExtractResponse(BaseModel):
    """
    Output of POST /api/v1/buyer-intelligence/extract.

    Contains the validated StructuredBrief as a dict,
    plus extraction metadata for transparency.
    """
    extraction_id: UUID
    conversation_id: str

    # The validated brief (None if extraction failed)
    structured_brief: Optional[dict] = Field(
        None,
        description="Validated StructuredBrief. None if extraction failed or brief is invalid."
    )

    # Provenance: which fields are explicit/inferred/unknown
    provenance: Optional[dict] = Field(
        None,
        description="BriefProvenance: field → 'explicit' | 'inferred' | 'unknown'"
    )

    # Extraction metadata
    extraction_mode: str    # 'llm', 'rule_based', 'manual'
    extraction_model: Optional[str]
    extraction_latency_ms: int
    overall_confidence: float
    field_confidence: dict[str, float]

    # Issues
    validation_errors: list[str]
    unresolved_requirements: list[UnresolvedRequirementResponse]

    # Pivot detection
    is_pivot_brief: bool
    pivot_reason: Optional[str]

    # Buyer history summary
    buyer_history: Optional[BuyerHistorySummaryResponse]

    # Status
    is_valid: bool
    extracted_at: datetime
