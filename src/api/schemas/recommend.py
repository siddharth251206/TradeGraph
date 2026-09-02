"""
Pydantic schemas for the recommendation API.

Request/response models for POST /api/v1/recommend
"""

from datetime import date
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, Field


class RecommendRequest(BaseModel):
    """Request body for POST /api/v1/recommend.

    The ground sales person fills this in based on the buyer conversation.
    In the future, this will be auto-populated from a live transcript parser.
    """

    buyer_account_id: int | None = Field(
        default=None,
        description="Internal buyer account ID. Null for cold-start / unknown buyer.",
    )
    include_buyer_history: bool = Field(
        default=False,
        description="Explicit seller toggle to include buyer history in the recommendation.",
    )
    brief_text: str | None = Field(
        default=None,
        min_length=5,
        max_length=5000,
        description="Free-text buyer brief from the conversation.",
        examples=["Indian action/thrillers for UAE, recognizable talent, SVOD, under $500K"],
    )
    structured_brief_override: dict | None = Field(
        default=None,
        description="Optional explicitly provided StructuredBrief (skips extraction step if provided).",
    )
    territory: str | None = Field(
        default=None,
        min_length=2,
        max_length=10,
        description=(
            "Target territory code (ISO 3166-1 alpha-2). "
            "If omitted, Buyer Intelligence will attempt extraction from brief_text. "
            "Required for rights clearance — requests with no resolved territory are rejected."
        ),
        examples=["AE", "IN", "US", "NG"],
    )
    platform: str | None = Field(
        default=None,
        description="Platform type code (SVOD, AVOD, LINEAR, etc.). Optional — extracted from brief if absent.",
        examples=["SVOD", "LINEAR"],
    )
    budget_max: float | None = Field(
        default=None,
        ge=0,
        description="Maximum budget amount.",
    )
    budget_currency: str | None = Field(
        default=None,
        description="Budget currency code (from CRM: 'USD', 'INR', etc.).",
        examples=["USD", "INR"],
    )
    budget_type: str | None = Field(
        default=None,
        description="Budget constraint type: 'hard_budget_cap', 'soft_budget_target', or 'unknown'.",
        examples=["soft_budget_target"],
    )
    bundle_intent: bool | None = Field(
        default=None,
        description="True if the buyer wants a bundled package instead of individual titles.",
    )
    window_start: date | None = Field(
        default=None,
        description="Desired rights window start date.",
    )
    release_year_min: int | None = Field(
        default=None,
        description="Minimum release year constraint."
    )
    release_year_max: int | None = Field(
        default=None,
        description="Maximum release year constraint."
    )
    genres: list[str] | None = Field(
        default=None,
        description="Desired genres (optional, brief text is primary).",
        examples=[["action", "thriller"]],
    )
    max_titles: int = Field(
        default=10,
        ge=1,
        le=20,
        description="Maximum number of titles in the slate.",
    )
    include_exploration: bool = Field(
        default=True,
        description="Whether to include exploration/discovery titles.",
    )
    language: str | None = Field(
        default=None, 
        description="Preferred language (audio)."
    )
    subtitles_required: list[str] | None = Field(
        default=None, 
        description="Required subtitle languages."
    )
    dubbing_required: list[str] | None = Field(
        default=None, 
        description="Required dubbing languages."
    )
    requested_talent: list[str] | None = Field(
        default=None, 
        description="Explicitly requested actors/directors."
    )
    positive_preferences: list[str] | None = Field(
        default=None, 
        description="Explicit positive preferences (themes, etc)."
    )
    negative_preferences: list[str] | None = Field(
        default=None, 
        description="Explicit negative preferences."
    )
    content_preferences: str | None = Field(
        default=None, 
        description="Free-text content preferences."
    )
    previous_request_id: UUID | None = Field(
        default=None,
        description="If set, this is a follow-up to a previous recommendation request. The engine will merge this query's intent with the previous StructuredBrief.",
    )
    strict_territory_demand: bool = Field(
        default=False,
        description="Whether to strictly enforce territory-specific demand data (ignoring global fallback).",
    )


class ScoreBreakdown(BaseModel):
    """Per-factor score breakdown for a recommended title."""

    # Tier scores
    relevance_score: float = 0.0
    commercial_score: float = 0.0

    # Individual factors
    semantic_match: float
    talent_match: float = 0.0
    genre_match: float
    language_match: float
    demand_velocity: float
    star_power: float
    asset_readiness: float
    buyer_fit: float
    budget_fit: float



class SellerPitch(BaseModel):
    why_this_title: str
    selling_points: list[str]
    caveats: list[str]

class FactorExplanation(BaseModel):
    """Detailed explanation for a single scoring factor."""
    factor: str
    score: float
    label: str  # e.g. "Perfect Match", "High Demand", "Cold Start"
    reason: str  # Human-readable explanation
    details: dict = Field(default_factory=dict)  # Extra context (requested vs actual, etc.)


class SlateTitle(BaseModel):
    """A single title in the recommendation slate."""

    rank: int
    title_id: int
    title: str
    release_year: int | None = None
    genres: list[str] = []
    slate_role: str = Field(description="'anchor', 'direct_match', 'filler', 'exploration'")
    final_score: float
    score_breakdown: ScoreBreakdown
    
    # --- Diagnostic Talent Fields ---
    talent_match: float | None = None
    matched_talent: list[str] | None = None
    unmatched_talent: list[str] | None = None
    rank: int = 1
    explanations: list[str] = Field(description="Human-readable reasons for this recommendation")
    headline: str | None = Field(default=None, description="Single-sentence summary explanation")
    price: float | None = None
    currency: str | None = None
    confidence: float | None = None
    seller_pitch: SellerPitch | None = Field(default=None, description="Structured pitch info for the seller")
    rights_unit_id: int | None = None
    rights_availability_id: int | None = None
    rights_data_type: str | None = None
    rights_timing_status: str | None = None
    rights_display_status: str | None = None
    days_until_expiry: int | None = None
    rights_territory: str | None = None
    rights_exclusivity: str | None = None
    rights_language: str | None = None
    avail_window_start: date | None = None
    avail_window_end: date | None = None
    semantic_fallback: bool = False
    demand_is_fallback: bool = False
    buyer_fit_is_fallback: bool = False
    rank_reason: list[str] = Field(default_factory=list, description="Why this title ranks above the next one")
    factor_explanations: list[FactorExplanation] = Field(default_factory=list, description="Detailed per-factor reasoning")
    # Title metadata for display
    language: str | None = None
    cast: list[str] = []
    directors: list[str] = []
    synopsis: str | None = None


class BuyerAccountSummary(BaseModel):
    """Summary of the buyer account used in the recommendation."""

    id: int | None = None
    name: str | None = None
    profile_mode: str = Field(description="'cold_start', 'baseline', 'pivot'")
    history_used: bool = Field(default=False, description="Whether buyer history was explicitly included in scoring")


class LatencyBreakdown(BaseModel):
    """Per-stage latency in milliseconds."""

    stage1_ms: int = Field(description="Rights Intelligence (bitmap filtering)")
    stage2_ms: int = Field(description="Content Intelligence (semantic search)")
    stage3_ms: int = Field(description="Demand Intelligence (feature lookup)")
    stage4_ms: int = Field(description="Recommendation Engine (ranking + slate)")
    stage5_ms: int = Field(description="Explainability (explanation generation)")


class RecommendationMetadata(BaseModel):
    """Metadata about the recommendation pipeline execution."""

    titles_after_rights_filter: int
    titles_after_semantic_search: int
    latency_ms: int
    latency_breakdown: LatencyBreakdown
    rights_bitmap_version: str | None = None
    scoring_weights_version: str | None = None
    embedding_model: str | None = None
    rights_exclusions: list[dict] = Field(default_factory=list, description="Top titles excluded by rights and reasons")
    content_exclusions: list[dict] = Field(default_factory=list, description="Titles excluded by content hard-gates (negative preferences, release year, subtitle/dubbing requirements)")
    unresolved_requirements: list[dict] = Field(
        default_factory=list,
        description="Requirements detected in brief_text that could not be resolved (e.g. missing territory)",
    )
    optional_fields_missing: list[str] = Field(
        default_factory=list,
        description="Optional fields that were omitted from the query (not considered unresolved)",
    )
    semantic_fallback: bool = Field(
        default=False,
        description="True when embedding model was unavailable — semantic scores are neutral placeholders, not real similarity",
    )
    strict_territory_demand: bool = Field(
        default=False,
        description="True when strict territory demand mode was active (global fallback excluded)",
    )
    
    # --- Diagnostics ---
    extraction_mode: str | None = Field(default=None, description="Mode of extraction: 'rule_based', 'rule_based_fallback'")
    extraction_model: str | None = Field(default=None, description="Model used for extraction, if applicable")
    raw_llm_output: str | None = Field(default=None, description="Raw response text from the LLM")
    extracted_brief_json: dict | None = Field(default=None, description="The validated StructuredBrief JSON")
    talent_match_type: str | None = Field(default=None, description="Extracted talent match type (ALL/ANY)")
    talent_matching_candidates: int | None = Field(default=None, description="Count of legally eligible titles that passed the explicit talent gate")
    talent_nonmatching_candidates: int | None = Field(default=None, description="Count of legally eligible titles that failed the explicit talent gate")

    # --- Hybrid Escalation Diagnostics ---
    llm_attempted: bool = Field(default=False, description="True if LLM was called for this query")
    escalation_reason: str | None = Field(default=None, description="Why LLM escalation was triggered (e.g. 'semantic_negation', 'reference_title')")
    llm_fallback_reason: str | None = Field(default=None, description="If LLM was attempted but failed, why we fell back to rule-based")


class BundleResponse(BaseModel):
    """The commercial bundle returned to the seller."""
    rationale: str
    titles: list[SlateTitle]
    rejected_candidates: list[dict] = Field(default_factory=list, description="Titles rejected during bundle optimization")
    selection_mode: str | None = None
    total_price: float | None = None
    currency: str | None = None
    budget_cap: float | None = None
    bundle_pitch: list[str] = Field(default_factory=list, description="Pitch points for the bundle")


class RecommendResponse(BaseModel):
    """Response body for POST /api/v1/recommend."""

    request_id: UUID
    buyer_account: BuyerAccountSummary
    bundle: BundleResponse | None = None
    slate: list[SlateTitle] = Field(default_factory=list, description="Legacy field. Use bundle.titles instead.")
    metadata: RecommendationMetadata
    warnings: list[str] = Field(default_factory=list, description="Any top-level warnings about the recommendation")
    slate_empty_reason: str | None = Field(
        default=None,
        description="Populated when slate is empty — describes why no titles were returned",
    )
    slate_fallback_warning: str | None = Field(
        default=None,
        description="Global warning indicating if the slate consists only of fallback/partial titles",
    )


class FeedbackRequest(BaseModel):
    """Request body for POST /api/v1/feedback."""

    request_id: UUID = Field(description="The recommendation request this feedback is for.")
    title_id: int = Field(description="The title being given feedback on.")
    feedback_type: str = Field(
        description="'accepted', 'rejected', 'thumbs_up', 'thumbs_down'",
        examples=["accepted", "rejected"],
    )
    rejection_reason: str | None = Field(
        default=None,
        description="Reason for rejection (if applicable).",
        examples=["budget", "creative_mismatch", "competitor", "timing"],
    )
    note: str | None = Field(
        default=None,
        description="Free-text note from the sales person.",
    )
    given_by: str | None = Field(
        default=None,
        description="Name of the sales person giving feedback.",
    )


class FeedbackResponse(BaseModel):
    """Response body for POST /api/v1/feedback."""

    feedback_id: int
    status: str = "accepted"


class AutoRecommendRequest(BaseModel):
    """Request body for POST /api/v1/recommend/auto."""
    buyer_account_id: int
    triggers: list[str] = Field(description="Trigger texts (briefs, notes, etc) to auto-process.")


class AutoRecommendResponse(BaseModel):
    """Response body for POST /api/v1/recommend/auto."""
    buyer_account_id: int
    status: str
    processed_count: int
    queued_count: int
