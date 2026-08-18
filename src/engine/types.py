"""
Shared data types for the recommendation pipeline.

These are the internal data structures passed between pipeline stages.
They are NOT the same as the API schemas (Pydantic models in src/api/schemas/).
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional
from uuid import UUID


@dataclass
class BuyerBrief:
    """Structured buyer brief — output of Stage 1 (Buyer Intelligence)."""

    raw_text: str
    territory: str
    platform: str | None = None
    budget_max: float | None = None
    budget_currency: str | None = None
    window_start: date | None = None
    genres: list[str] = field(default_factory=list)
    language: str | None = None
    positive_preferences: list[str] = field(default_factory=list)
    requested_talent: list[str] = field(default_factory=list)
    talent_match_type: str = "ALL"
    negative_preferences: list[str] = field(default_factory=list)
    subtitles_required: list[str] = field(default_factory=list)
    dubbing_required: list[str] = field(default_factory=list)
    max_titles: int = 10
    include_exploration: bool = True


@dataclass
class Candidate:
    """A candidate title moving through the pipeline.

    Starts as a title_id after Stage 2 (Rights Intelligence),
    accumulates scores and metadata through Stages 3-5.
    """

    title_id: int
    title_name: str = ""
    release_year: int | None = None
    genres: list[str] = field(default_factory=list)

    # --- Scores (filled by Stage 3, 4, 5) ---
    semantic_match: float = 0.0
    genre_match: float = 0.0
    talent_match: float = 0.0
    language_match: float = 0.0
    demand_velocity: float = 0.0
    star_power: float = 0.0
    asset_readiness: float = 0.0
    buyer_fit: float = 0.0
    budget_fit: float = 0.0
    final_score: float = 0.0

    # --- Slate metadata (filled by Stage 5) ---
    slate_role: str = ""  # 'anchor', 'direct_match', 'filler', 'exploration'
    confidence: float = 0.0
    explanations: list[str] = field(default_factory=list)

    # --- Talent match details ---
    talent_eligible: bool | None = None
    matched_talent: list[str] = field(default_factory=list)
    unmatched_talent: list[str] = field(default_factory=list)

    # --- Commercial ---
    price: float | None = None
    currency: str | None = None

    # --- Flags ---
    is_exploration: bool = False
    rights_resolution_state: str = ""
    rights_resolution_reason: str = ""
    # Truthfulness flags — set when a score is a neutral placeholder, not real data
    semantic_fallback: bool = False       # True when embedding model unavailable
    demand_is_fallback: bool = False      # True when no demand data exists for territory
    buyer_fit_is_fallback: bool = False   # True when buyer has no history (cold-start)
    budget_fit_is_fallback: bool = False  # True when price is unknown


@dataclass
class Slate:
    """The final recommendation slate — output of Stage 5."""

    request_id: UUID
    buyer_account_id: int | None
    profile_mode: str  # 'cold_start', 'baseline', 'pivot'
    titles: list[Candidate] = field(default_factory=list)
    fallback_warning: Optional[str] = None

    # --- Pipeline metadata ---
    titles_after_rights: int = 0
    titles_after_semantic: int = 0
    rights_bitmap_version: str | None = None
    scoring_weights_version: str | None = None
    embedding_model: str | None = None
    talent_matching_candidates: int | None = None
    talent_nonmatching_candidates: int | None = None

    # --- Latency ---
    stage1_ms: int = 0
    stage2_ms: int = 0
    stage3_ms: int = 0
    stage4_ms: int = 0
    stage5_ms: int = 0

    @property
    def total_latency_ms(self) -> int:
        return self.stage1_ms + self.stage2_ms + self.stage3_ms + self.stage4_ms + self.stage5_ms
