"""
StructuredBrief — the canonical buyer brief contract.

This is the stable interface contract between:
  Stage 1: Buyer Intelligence  (produces this brief from transcript / seller input)
AND
  Stage 2: Rights Intelligence (consumes this brief to filter the legal universe)
  Stage 3: Content Intelligence
  Stage 4: Demand Intelligence
  Stage 5: Deterministic Recommendation Engine
  Stage 6: Explainability & Feedback

Stage 1 (Buyer Intelligence) MUST produce this object.
Stages 2-6 MUST NOT change their interface when Stage 1 evolves.

All fields except territory are optional — the seller may not have all information
from the buyer. The engine degrades gracefully and fails closed on ambiguity.

Field provenance is tracked via BriefProvenance so Stage 6 (Explainability)
can distinguish between requirements explicitly stated by the buyer, requirements
inferred by Buyer Intelligence, and requirements that are unknown/absent.

Iteration 1 additions (2026-08-21):
  - UrgencyType enum
  - similarity_titles, urgency, rights_expiry_interest, future_availability_ok
  - bundle_intent, bundle_size_preference
  - include_buyer_history (seller-controlled toggle, API/UI only — not LLM-extracted)
  - semantic_intent (free-text semantic meaning for Stage 3 enrichment)
  - unresolved_notes (ambiguous buyer statements preserved verbatim)

New fields added with safe defaults so all existing downstream code is unchanged.
Fields marked "Iteration 2+" are extracted and validated but not yet consumed
by rights/scoring/bundle logic — they are preserved for observability and
future iterations.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class RightsType(str, Enum):
    """Canonical rights types the engine understands."""
    SVOD = "SVOD"
    AVOD = "AVOD"
    LINEAR = "LINEAR"
    PAY_TV = "PAY_TV"
    THEATRICAL = "THEATRICAL"
    FAST = "FAST"
    ALL = "ALL"


class ExclusivityType(str, Enum):
    EXCLUSIVE = "Exclusive"
    NON_EXCLUSIVE = "Non-Exclusive"
    UNKNOWN = "Unknown"


class BudgetConstraintType(str, Enum):
    HARD_CAP = "hard_budget_cap"
    SOFT_TARGET = "soft_budget_target"
    UNKNOWN = "unknown"


class UrgencyType(str, Enum):
    """
    Buyer's stated urgency for rights acquisition.

    Iteration 1: extracted and preserved in StructuredBrief.
    Iteration 2: consumed by rights timing logic to surface expiring titles.

    - IMMEDIATE: buyer needs rights available now / urgently
    - NEAR_TERM: buyer can wait weeks but not months
    - FLEXIBLE: buyer has no time pressure
    - UNSPECIFIED: urgency not mentioned in conversation
    """
    IMMEDIATE = "immediate"
    NEAR_TERM = "near_term"
    FLEXIBLE = "flexible"
    UNSPECIFIED = "unspecified"


class BriefFieldSource(str, Enum):
    """Provenance of a field in the StructuredBrief.

    Used by Stage 1 (Buyer Intelligence) to mark each extracted field.
    Stage 6 (Explainability) uses this to correctly attribute recommendations.
    """
    EXPLICIT = "explicit"    # Directly stated by buyer / seller
    INFERRED = "inferred"    # Reasoned from context by Buyer Intelligence
    UNKNOWN = "unknown"      # Not provided — field is absent / None
    DEFAULT = "default"      # System default applied (e.g. max_titles=10)


class BriefProvenance(BaseModel):
    """Tracks the source of each field in the StructuredBrief.

    Produced by Stage 1 (Buyer Intelligence) alongside the brief.
    Enables Stage 6 (Explainability) to distinguish:
      - "Rights confirmed in AE (buyer explicitly requested AE territory)"
      - "Action genre inferred from conversation context"
      - "Budget not stated by buyer"

    Only fields that were provided or inferred need entries.
    Absent fields default to BriefFieldSource.UNKNOWN.
    """
    # Existing fields
    territory: BriefFieldSource = BriefFieldSource.UNKNOWN
    platform: BriefFieldSource = BriefFieldSource.UNKNOWN
    genres: BriefFieldSource = BriefFieldSource.UNKNOWN
    budget_max: BriefFieldSource = BriefFieldSource.UNKNOWN
    language: BriefFieldSource = BriefFieldSource.UNKNOWN
    include_buyer_history: BriefFieldSource = BriefFieldSource.UNKNOWN
    rights_start: BriefFieldSource = BriefFieldSource.UNKNOWN
    rights_end: BriefFieldSource = BriefFieldSource.UNKNOWN
    content_preferences: BriefFieldSource = BriefFieldSource.UNKNOWN
    negative_preferences: BriefFieldSource = BriefFieldSource.UNKNOWN
    audience_description: BriefFieldSource = BriefFieldSource.UNKNOWN
    exclusivity: BriefFieldSource = BriefFieldSource.UNKNOWN
    buyer_name: BriefFieldSource = BriefFieldSource.UNKNOWN
    budget_type: BriefFieldSource = BriefFieldSource.UNKNOWN
    release_year_min: BriefFieldSource = BriefFieldSource.UNKNOWN
    release_year_max: BriefFieldSource = BriefFieldSource.UNKNOWN
    positive_preferences: BriefFieldSource = BriefFieldSource.UNKNOWN

    # Iteration 1 additions — provenance tracking for new fields
    similarity_titles: BriefFieldSource = BriefFieldSource.UNKNOWN
    urgency: BriefFieldSource = BriefFieldSource.UNKNOWN
    semantic_intent: BriefFieldSource = BriefFieldSource.UNKNOWN
    bundle_intent: BriefFieldSource = BriefFieldSource.UNKNOWN
    rights_expiry_interest: BriefFieldSource = BriefFieldSource.UNKNOWN

    model_config = {"use_enum_values": True}


class StructuredBrief(BaseModel):
    """
    Structured buyer brief — the stable contract produced by Stage 1 (Buyer Intelligence).

    Produced by: Stage 1 — Buyer Intelligence (seller input or LLM transcript extraction).
    Consumed by: Stage 2 — Rights Intelligence (legal filtering).
                 Stage 3 — Content Intelligence (semantic matching).
                 Stage 4 — Demand Intelligence (territory demand scoring).
                 Stage 5 — Recommendation Engine (ranking & slate).
                 Stage 6 — Explainability & Feedback (attribution).

    This model is the stable interface contract. Changes to Stage 1
    (e.g. upgrading the LLM extractor) MUST NOT require changes to Stages 2-6.

    IMPORTANT: Do not silently turn unknown values into guessed values.
    Use BriefProvenance to distinguish EXPLICIT / INFERRED / UNKNOWN.

    Iteration 1 additions are backward-compatible: all new fields have safe
    defaults so existing downstream code (pipeline, scoring, rights) is unchanged.
    """
    
    model_config = {"use_enum_values": True}

    # -----------------------------------------------------------------------
    # Identity
    # -----------------------------------------------------------------------
    buyer_name: Optional[str] = Field(
        None,
        description="Buyer / client name (e.g. 'MBC Group', 'ZEE5')",
        examples=["MBC Group"],
    )
    requested_by: Optional[str] = Field(
        None,
        description="Internal seller / sales rep submitting this brief",
        examples=["John Sales"],
    )

    # -----------------------------------------------------------------------
    # Geography & Platform — Rights filter inputs (most critical)
    # -----------------------------------------------------------------------
    territory: Optional[str] = Field(
        None,
        min_length=2,
        max_length=10,
        description="ISO 3166-1 alpha-2 territory code (optional)",
        examples=["AE", "IN", "US"],
    )
    platform: Optional[RightsType] = Field(
        None,
        description="Requested rights type / platform. None = any.",
        examples=["SVOD"],
    )
    channel_name: Optional[str] = Field(
        None,
        description="Specific channel name (e.g. 'MBC4', 'OSN'). Informational only — not consumed by rights filter.",
        examples=["MBC4"],
    )

    # -----------------------------------------------------------------------
    # Rights Window
    # -----------------------------------------------------------------------
    rights_start: Optional[date] = Field(
        None,
        description="Desired rights start date",
        examples=["2026-09-01"],
    )
    rights_end: Optional[date] = Field(
        None,
        description="Desired rights end date",
        examples=["2028-08-31"],
    )

    # -----------------------------------------------------------------------
    # Rights Terms
    # -----------------------------------------------------------------------
    exclusivity: Optional[ExclusivityType] = Field(
        None,
        description="Whether the buyer requires exclusive rights. Extracted and preserved. Enforced as a hard gate.",
    )
    sublicensing_required: Optional[bool] = Field(
        None,
        description="Whether the buyer needs sublicensing rights. Extracted and preserved. "
                    "Not enforced by Stage 2 until Iteration 2.",
    )

    # -----------------------------------------------------------------------
    # Language
    # -----------------------------------------------------------------------
    language: Optional[str] = Field(
        None,
        description="Preferred language (e.g. 'Hindi', 'Arabic')",
        examples=["Hindi"],
    )
    subtitles_required: Optional[list[str]] = Field(
        None,
        description="Required subtitle languages",
        examples=[["Arabic", "English"]],
    )
    dubbing_required: Optional[list[str]] = Field(
        None,
        description="Required dubbing languages",
        examples=[["Arabic"]],
    )

    # -----------------------------------------------------------------------
    # Content Preferences (for Stage 3 — Content Intelligence and Stage 5 — Ranking)
    # -----------------------------------------------------------------------
    genres: list[str] = Field(
        default_factory=list,
        description="Preferred genres — only use when buyer explicitly states genre categories. "
                    "Semantic/thematic preferences go in semantic_intent or content_preferences.",
        examples=[["Action", "Thriller"]],
    )
    content_preferences: Optional[str] = Field(
        None,
        description="Free-text content preferences (passed to semantic search). "
                    "Use for: counterfactuals, similarity expressions, thematic nuance.",
        examples=["Indian action thrillers with recognizable talent"],
    )
    positive_preferences: list[str] = Field(
        default_factory=list,
        description="Explicit positive preferences (genres, themes, cast, etc.)",
        examples=[["Shah Rukh Khan", "A-list cast"]],
    )
    requested_talent: list[str] = Field(
        default_factory=list,
        description="Explicitly requested actors/directors (used for structured talent matching)",
    )
    talent_match_type: str = Field(
        "ALL",
        description="Whether the requested talent should be treated as ALL (AND) or ANY (OR). "
                    "Only valid values are 'ALL' or 'ANY'.",
    )
    negative_preferences: list[str] = Field(
        default_factory=list,
        description="Explicit negative preferences / exclusions",
        examples=[["adult content", "violence"]],
    )

    # -----------------------------------------------------------------------
    # Budget
    # -----------------------------------------------------------------------
    budget_max: Optional[float] = Field(
        None,
        ge=0,
        description="Maximum budget in the specified currency",
        examples=[500000.0],
    )
    budget_currency: str = Field(
        "USD",
        description="Currency code (ISO 4217). Preserved as stated — no live FX conversion.",
        examples=["USD", "INR", "AED"],
    )
    budget_type: BudgetConstraintType = Field(
        BudgetConstraintType.UNKNOWN,
        description="Whether the budget is a hard cap, soft target, or unknown",
    )

    # -----------------------------------------------------------------------
    # Title Requirements
    # -----------------------------------------------------------------------
    title_requirements: Optional[str] = Field(
        None,
        description="Specific title requirements (e.g. 'only A-certified', '2023 releases')",
    )
    release_year_min: Optional[int] = Field(
        None,
        description="Minimum release year (inclusive)",
    )
    release_year_max: Optional[int] = Field(
        None,
        description="Maximum release year (inclusive)",
    )
    episode_from: Optional[int] = Field(
        None,
        ge=1,
        description="Episode range start (for series)",
    )
    episode_to: Optional[int] = Field(
        None,
        ge=1,
        description="Episode range end (for series)",
    )
    max_titles: int = Field(
        10,
        ge=1,
        le=50,
        description="Maximum number of titles to return in the slate",
    )

    # -----------------------------------------------------------------------
    # Audience
    # -----------------------------------------------------------------------
    audience_description: Optional[str] = Field(
        None,
        description="Target audience description (e.g. 'family audience', '18-35 urban')",
    )

    # -----------------------------------------------------------------------
    # Iteration 1: New semantic intent fields
    # -----------------------------------------------------------------------
    similarity_titles: list[str] = Field(
        default_factory=list,
        description="Reference titles used as similarity anchors (e.g. 'something like Pathaan'). "
                    "Extracted from buyer conversation. Used by Stage 3 semantic enrichment "
                    "in Iteration 2 for vector-based similarity search.",
        examples=[["Pathaan", "RRR"]],
    )
    semantic_intent: Optional[str] = Field(
        None,
        description="Free-text semantic meaning that should not be taxonomized into genres. "
                    "Captures: counterfactuals, thematic feelings, vibe descriptions, "
                    "similarity expressions. Wired into build_brief_text() for Stage 3 enrichment "
                    "in this iteration.",
        examples=["patriotic feel without being explicitly patriotic genre"],
    )
    unresolved_notes: list[str] = Field(
        default_factory=list,
        description="Verbatim buyer statements that are genuinely ambiguous or conflicting "
                    "and could not be resolved into any field. Preserved for audit, "
                    "explainability, and seller awareness. NOT the same as optional_fields_missing.",
        examples=["Buyer is undecided between Hindi and Telugu content."],
    )

    # -----------------------------------------------------------------------
    # Iteration 1: Rights intent fields (extracted, not yet consumed by Stage 2)
    # -----------------------------------------------------------------------
    urgency: Optional[UrgencyType] = Field(
        None,
        description="Buyer's stated urgency for rights acquisition. "
                    "Iteration 1: extracted and preserved. "
                    "Iteration 2: consumed by rights timing logic to surface expiring titles.",
    )
    rights_expiry_interest: bool = Field(
        False,
        description="True when buyer explicitly expresses interest in titles whose current "
                    "rights are expiring soon (making them available). "
                    "Iteration 1: extracted and preserved. "
                    "Iteration 2: consumed by Stage 2 to surface near-expiry titles.",
    )
    future_availability_ok: bool = Field(
        False,
        description="True when buyer explicitly accepts titles not currently available "
                    "but available from a future date. "
                    "Iteration 1: extracted and preserved. "
                    "Iteration 2: modifies Stage 2 to include FUTURE-state titles.",
    )

    # -----------------------------------------------------------------------
    # Iteration 1: Bundle intent (extracted, not yet consumed by Stage 5)
    # -----------------------------------------------------------------------
    bundle_intent: bool = Field(
        False,
        description="True when buyer requests a coherent package / bundle / slate of titles. "
                    "Iteration 1: extracted and preserved. "
                    "Iteration 3: consumed by Stage 5 bundle construction.",
    )
    bundle_size_preference: Optional[int] = Field(
        None,
        ge=2,
        le=50,
        description="Preferred bundle size when bundle_intent=True (e.g. 'package of 5-6' → 6). "
                    "Iteration 3: consumed by Stage 5.",
    )

    # -----------------------------------------------------------------------
    # Iteration 1: Seller-controlled buyer history toggle
    # -----------------------------------------------------------------------
    include_buyer_history: bool = Field(
        False,
        description="Seller-controlled toggle: when True, buyer profile history is loaded "
                    "and used for buyer_fit scoring and pivot detection. "
                    "When False, pipeline treats this as cold-start even if buyer_account_id "
                    "is known. NEVER set by the LLM — API/UI input only.",
    )
    strict_territory_demand: bool = Field(
        False,
        description="Seller-controlled toggle: when True, only demand signals strictly recorded "
                    "for the buyer's requested territory are evaluated; global demand fallback is suppressed. "
                    "When False (default), titles without local data fall back to global demand.",
    )

    # -----------------------------------------------------------------------
    # Validation
    # -----------------------------------------------------------------------
    @model_validator(mode="after")
    def validate_rights_window(self) -> "StructuredBrief":
        """Rights end must be after rights start."""
        if self.rights_start and self.rights_end:
            if self.rights_end <= self.rights_start:
                raise ValueError(
                    f"rights_end ({self.rights_end}) must be after rights_start ({self.rights_start})"
                )
        return self

    @model_validator(mode="after")
    def validate_episode_range(self) -> "StructuredBrief":
        """Episode to must be >= episode from."""
        if self.episode_from and self.episode_to:
            if self.episode_to < self.episode_from:
                raise ValueError(
                    f"episode_to ({self.episode_to}) must be >= episode_from ({self.episode_from})"
                )
        return self

    @model_validator(mode="after")
    def normalize_territory(self) -> "StructuredBrief":
        """Normalize territory to uppercase."""
        if self.territory:
            self.territory = self.territory.upper()
        return self

    @field_validator("talent_match_type")
    @classmethod
    def validate_talent_match_type(cls, v: str) -> str:
        """Ensure talent_match_type is exactly ALL or ANY."""
        normalized = str(v).upper().strip()
        if normalized not in ("ALL", "ANY"):
            return "ALL"  # Safe default — never reject a brief for this
        return normalized

    @field_validator("budget_type", mode="before")
    @classmethod
    def validate_budget_type_enum(cls, v: str | BudgetConstraintType) -> str | BudgetConstraintType:
        """Fix LLM hallucinating the python enum key instead of value."""
        if isinstance(v, str):
            val = v.upper().strip()
            if val == "HARD_CAP":
                return BudgetConstraintType.HARD_CAP
            elif val == "SOFT_TARGET":
                return BudgetConstraintType.SOFT_TARGET
        return v

    @field_validator("platform", mode="before")
    @classmethod
    def validate_platform_enum(cls, v: str | RightsType | None) -> str | RightsType | None:
        """Fix LLM hallucinating the python enum class name."""
        if isinstance(v, str):
            val = v.upper().strip()
            if val.startswith("RIGHTSTYPE."):
                return val.replace("RIGHTSTYPE.", "")
        return v


    # -----------------------------------------------------------------------
    # Provenance (set by Stage 1 — Buyer Intelligence)
    # -----------------------------------------------------------------------
    provenance: BriefProvenance = None  # type: ignore

    @model_validator(mode="after")
    def ensure_provenance(self) -> "StructuredBrief":
        """Always initialize provenance to avoid None checks downstream."""
        if self.provenance is None:
            self.provenance = BriefProvenance()
        return self

    model_config = {"use_enum_values": False}
