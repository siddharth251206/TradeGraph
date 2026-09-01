"""
Shared data types for the recommendation pipeline.

These are the internal data structures passed between pipeline stages.
They are NOT the same as the API schemas (Pydantic models in src/api/schemas/).
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import uuid as uuid_module
from uuid import UUID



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
    relevance_score: float = 0.0   # Tier 1: how well it matches what the buyer asked for
    commercial_score: float = 0.0  # Tier 2: market attractiveness (tiebreaker)

    # --- Slate metadata (filled by Stage 5) ---
    slate_role: str = ""  # 'anchor', 'direct_match', 'filler', 'exploration'
    confidence: float = 0.0
    headline: str = ""   # Single-sentence summary explanation (two-tier explainability)
    explanations: list[str] = field(default_factory=list)
    seller_pitch: dict = field(default_factory=dict)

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
    demand_is_territory_specific: bool = True  # False when demand data is GLOBAL fallback
    buyer_fit_is_fallback: bool = False   # True when buyer has no history (cold-start)
    budget_fit_is_fallback: bool = False  # True when price is unknown

    # --- Iteration 2: Rights timing metadata (from rights domain layer) ---
    rights_expiry_date: date | None = None
    rights_available_from: date | None = None
    days_until_expiry: int | None = None
    days_until_available: int | None = None
    avail_window_start: date | None = None
    avail_window_end: date | None = None
    rights_timing_status: str = ""       # RightsTimingStatus value
    rights_display_status: str = ""      # e.g. "Available now", "Expiring soon (2026-09-15)"
    rights_display_detail: str = ""      # Factual detail for seller UI
    rights_data_type: str | None = None  # 'Confirmed - Public' / 'Estimated - Industry Benchmark'
    rights_exclusivity: str | None = None
    rights_buyer_licensee: str | None = None
    rights_source_id: str | None = None  # Source rights ID (RR-xxxx)
    rights_unit_id: int | None = None     # RightsUnit PK (DB primary key for the resolved record)
    rights_availability_id: int | None = None  # RightsAvailability PK for the resolved record
    holdback_days: int | None = None     # Holdback period in days from source data
    rights_language: str | None = None   # Language of the resolved rights unit (provenance for surfaced price)

    # --- Bundle value components (Iteration 3: Strategic bundle selection) ---
    bundle_value: float = 0.0                      # Total bundle-level value
    bundle_value_components: object | None = None  # BundleValueComponents dataclass


@dataclass
class Bundle:
    """A commercial bundle of titles recommended together."""
    bundle_id: UUID = field(default_factory=uuid_module.uuid4)
    bundle_name: str = ""
    rationale: str = ""
    titles: list[Candidate] = field(default_factory=list)

@dataclass
class Slate:
    """The final recommendation slate — output of Stage 5."""

    request_id: UUID
    buyer_account_id: int | None
    profile_mode: str  # 'cold_start', 'baseline', 'pivot'
    titles: list[Candidate] = field(default_factory=list)
    bundle: Bundle | None = None
    fallback_warning: Optional[str] = None

    # --- Pipeline metadata ---
    titles_after_rights: int = 0
    titles_after_semantic: int = 0
    rights_bitmap_version: str | None = None
    scoring_weights_version: str | None = None
    embedding_model: str | None = None
    talent_matching_candidates: int | None = None
    talent_nonmatching_candidates: int | None = None

    # --- Bundle strategy metadata (Iteration 3) ---
    bundle_selection_mode: str | None = None  # 'strategic_value_function' or 'greedy_top_n'
    bundle_value_weights: dict | None = None  # Value weights when strategic mode used
    bundle_rejected_candidates: list[dict] = field(default_factory=list)  # Evidence for why candidates were not selected
    bundle_stop_reason: str | None = None
    bundle_pitch: dict = field(default_factory=dict)     # Why selection terminated (e.g. 'budget_exhausted', 'max_titles_reached')

    # --- Stage 5 pre-optimizer rejection tracking (Gap 2) ---
    stage5_rejected_candidates: list[dict] = field(default_factory=list)  # All pre-optimizer rejections with reasons

    # --- Latency ---
    stage1_ms: int = 0
    stage2_ms: int = 0
    stage3_ms: int = 0
    stage4_ms: int = 0
    stage5_ms: int = 0

    @property
    def total_latency_ms(self) -> int:
        return self.stage1_ms + self.stage2_ms + self.stage3_ms + self.stage4_ms + self.stage5_ms
