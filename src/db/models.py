"""
SQLAlchemy ORM models for the recommendation engine's own database.

These tables are OWNED by the recommendation engine. They store:
- Enriched title catalog (with embeddings)
- Territory/platform reference data
- Precomputed demand features
- Buyer profiles (derived from CRM deals)
- Recommendation audit trail
- Rights bitmaps metadata

The CRM tables (contracts, deals) live in a SEPARATE database
and are accessed via read-only models in crm_models.py.
"""

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from src.db.session import Base


# =============================================================================
# Reference / Seed Data
# =============================================================================


class Territory(Base):
    """Geographic territories for rights and demand signals.

    Seeded with 28 geographies at startup.
    """

    __tablename__ = "territories"

    id = Column(SmallInteger, primary_key=True)
    code = Column(String(10), unique=True, nullable=False, comment="ISO 3166-1 alpha-2")
    name = Column(String(100), nullable=False)
    region = Column(String(50), comment="e.g. 'MENA', 'South Asia', 'North America'")
    tier = Column(SmallInteger, nullable=False, default=3, comment="1=strong data, 2=moderate, 3=thin")

    def __repr__(self):
        return f"<Territory(code={self.code!r}, name={self.name!r})>"


class Platform(Base):
    """Platform/channel types for rights licensing.

    Seeded with standard platform types.
    """

    __tablename__ = "platforms"

    id = Column(SmallInteger, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)

    def __repr__(self):
        return f"<Platform(code={self.code!r})>"


# =============================================================================
# Content Catalog (Enriched)
# =============================================================================


class Title(Base):
    """Enriched title catalog.

    Source of truth for title metadata used by the recommendation engine.
    Populated by syncing from the CRM contracts table + TMDB enrichment.
    The `embedding` column stores pre-computed sentence-transformer vectors.
    """

    __tablename__ = "titles"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # --- External IDs ---
    tmdb_id = Column(Integer, unique=True, nullable=True, comment="TMDB canonical ID")
    imdb_id = Column(String(20), unique=True, nullable=True, comment="tt-prefixed IMDb ID")
    crm_title_name = Column(String(500), nullable=False, comment="Exact title name from CRM contracts")

    # --- Metadata ---
    title = Column(String(500), nullable=False, comment="Display title (English)")
    original_title = Column(String(500))
    release_year = Column(SmallInteger)
    runtime_minutes = Column(SmallInteger)
    original_language = Column(String(10), comment="ISO 639-1")
    genres = Column(JSONB, default=list, comment='["action", "thriller"]')
    production_countries = Column(JSONB, default=list, comment='["IN", "US"]')
    director_names = Column(JSONB, default=list)
    cast_names = Column(JSONB, default=list, comment="Top 5 cast members")
    synopsis = Column(Text)
    poster_url = Column(String(1000))

    # --- Classification ---
    content_type = Column(String(20), nullable=False, default="movie", comment="'movie' or 'series'")
    title_type = Column(String(50), comment="From CRM: title type classification")
    master_language = Column(String(100), comment="From CRM: master language")
    status = Column(String(20), nullable=False, default="active", comment="'active', 'archived'")

    # --- Embedding (pre-computed) ---
    # Note: pgvector extension required. Column type is handled via raw SQL in migration.
    # We store the embedding as a JSON array here for ORM compatibility.
    # The actual column in PostgreSQL will be vector(384).
    embedding_json = Column(JSONB, comment="384-dim embedding as JSON array (pgvector column in DB)")

    # --- Star Power (pre-computed) ---
    star_power_global = Column(Float, default=0.0, comment="Global star power score 0-1")

    # --- Asset Readiness ---
    has_subtitles = Column(Boolean, default=False)
    has_dubbing = Column(Boolean, default=False)
    subtitle_languages = Column(JSONB, default=list)
    dubbing_languages = Column(JSONB, default=list)

    # --- Supplementary source metadata (real-data ingestion) ---
    # Stores fields from the real dataset that have no direct schema mapping:
    # budget, box office, censor class, content analysis, content performance,
    # embedding source provenance, title_id join key.
    source_metadata = Column(JSONB, nullable=True, comment="Supplementary provenance fields from ingestion")

    # --- Timestamps ---
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # --- Indexes ---
    __table_args__ = (
        Index("idx_titles_tmdb_id", "tmdb_id"),
        Index("idx_titles_crm_name", "crm_title_name"),
        Index("idx_titles_status", "status"),
    )

    def __repr__(self):
        return f"<Title(id={self.id}, title={self.title!r}, year={self.release_year})>"


# =============================================================================
# Rights (Canonical Domain Model - Iteration 3)
# =============================================================================

class RightsTypeLookup(Base):
    """Lookup table for rights types."""
    __tablename__ = "rights_type_lookup"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(50), nullable=False, comment="e.g. Streaming, Broadcast, Theatrical")
    code = Column(String(50), nullable=False, unique=True, comment="e.g. SVOD, TVOD, Free TV")
    description = Column(Text, nullable=True)

    def __repr__(self):
        return f"<RightsTypeLookup(code={self.code!r})>"


class RightsUnit(Base):
    """Canonical rights unit representing commercial inventory.
    
    Unique on: (title_id, territory_id, rights_type_id, language, window_type, contract_id)
    """
    __tablename__ = "rights_units"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title_id = Column(Integer, ForeignKey("titles.id"), nullable=False)
    # contracts table doesn't exist yet; storing contract_no directly for now
    contract_id = Column(String(50), nullable=False, comment="Mapped to crm_contract_no")

    territory_id = Column(SmallInteger, ForeignKey("territories.id"), nullable=False)
    rights_type_id = Column(Integer, ForeignKey("rights_type_lookup.id"), nullable=False)

    window_type = Column(String(100), nullable=True)
    valid_from = Column(Date, nullable=True)
    valid_to = Column(Date, nullable=True)

    exclusivity = Column(Boolean, nullable=True)
    language = Column(String(100), nullable=True)
    duration_years = Column(Integer, nullable=True)
    holdback_days = Column(Integer, nullable=True)

    licensee_type = Column(String(50), nullable=True, comment="Direct, Sub-licensed, Aggregator")
    # companies table doesn't exist yet
    licensee_company_id = Column(String(300), nullable=True, comment="Mapped to buyer_licensee string")

    price = Column(Numeric(15, 2), nullable=True)
    currency = Column(String(10), nullable=True, comment="Currency of the price")
    data_type = Column(String(50), nullable=True, comment="Confirmed, Draft, Estimated")
    status = Column(String(50), nullable=False, default="Active", comment="Active, Expired, Terminated, On Hold, Reserved")

    # Source provenance
    source_rights_id = Column(String(50), nullable=True, unique=True)
    platform_id = Column(SmallInteger, ForeignKey("platforms.id"), nullable=True)  # Preserved from old schema for now

    created_by = Column(String(100), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    version = Column(Integer, nullable=False, default=1)

    title = relationship("Title", lazy="select")
    territory = relationship("Territory", lazy="select")
    rights_type = relationship("RightsTypeLookup", lazy="select")

    __table_args__ = (
        UniqueConstraint(
            "title_id", "territory_id", "rights_type_id", "language", "window_type", "contract_id",
            name="uq_rights_unit_identity"
        ),
        CheckConstraint(
            "window_type IN ('First Window', 'Catch-up', 'Library', 'Exclusive Window', 'Non-exclusive') OR window_type IS NULL",
            name="ck_rights_unit_window"
        ),
        CheckConstraint(
            "licensee_type IN ('Direct', 'Sub-licensed', 'Aggregator') OR licensee_type IS NULL",
            name="ck_rights_unit_licensee"
        ),
        CheckConstraint(
            "data_type IN ('Confirmed', 'Draft', 'Estimated') OR data_type IS NULL",
            name="ck_rights_unit_datatype"
        ),
        CheckConstraint(
            "status IN ('Active', 'Expired', 'Terminated', 'On Hold', 'Reserved')",
            name="ck_rights_unit_status"
        ),
    )


class RightsAvailability(Base):
    """Authoritative source for checking/claiming commercial rights inventory."""
    __tablename__ = "rights_availability"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rights_id = Column(Integer, ForeignKey("rights_units.id", ondelete="CASCADE"), nullable=False)

    availability_status = Column(
        String(50), 
        nullable=False, 
        default="available",
        comment="available, reserved, booked, on_hold, expired, blocked"
    )

    # deals table doesn't exist yet
    reserved_for_deal_id = Column(String(50), nullable=True)
    booked_for_deal_id = Column(String(50), nullable=True)

    hold_expiry = Column(DateTime, nullable=True)
    available_from = Column(Date, nullable=True)
    available_until = Column(Date, nullable=True)
    blocked_reason = Column(Text, nullable=True)
    last_checked_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    rights_unit = relationship("RightsUnit", lazy="select", backref="availability")

    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('available', 'reserved', 'booked', 'on_hold', 'expired', 'blocked')",
            name="ck_rights_avail_status"
        ),
    )

# =============================================================================
# Rights (Engine's derived view, built from CRM contracts) - DEPRECATED
# =============================================================================


class RightsRecord(Base):
    """Processed rights records derived from CRM contracts.

    Built by the rights sync job that reads CRM contracts and normalizes
    them into a queryable format for bitmap construction.

    Each row represents: "Title X is available/sold in Territory Y
    on Platform Z from date A to date B."
    """

    __tablename__ = "rights_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title_id = Column(Integer, ForeignKey("titles.id"), nullable=False)
    territory_id = Column(SmallInteger, ForeignKey("territories.id"), nullable=False)
    platform_id = Column(SmallInteger, ForeignKey("platforms.id"), nullable=False)

    # --- Source contract (full CRM traceability) ---
    crm_contract_no = Column(String(50), nullable=False, comment="FK to CRM contracts table")
    crm_contract_name = Column(String(500), comment="Contract name from CRM")
    crm_wbs_code = Column(String(100), comment="WBS code from CRM")
    crm_reference_key = Column(String(100), comment="Reference key from CRM")
    crm_ipr = Column(String(500), comment="IPR info from CRM")

    # --- Rights details ---
    rights_type = Column(String(100), comment="Normalized rights type")
    rights_raw = Column(String(500), comment="Raw 'Rights' field from CRM, preserved for traceability")
    countries_raw = Column(Text, comment="Raw 'Countries' field from CRM")
    subtitles_raw = Column(Text, comment="Raw subtitle languages from CRM")
    dubbing_raw = Column(Text, comment="Raw dubbing languages from CRM")
    status = Column(
        String(20),
        nullable=False,
        default="available",
        comment="'available', 'sold', 'held', 'expired'",
    )
    exclusivity = Column(String(50), comment="'Exclusive', 'Non-Exclusive'")

    # --- Episode range (for series) ---
    from_episode = Column(Integer, comment="Episode range start from CRM")
    to_episode = Column(Integer, comment="Episode range end from CRM")

    # --- Window ---
    window_start = Column(Date, comment="Rights From in CRM")
    window_end = Column(Date, comment="Rights To in CRM")

    # --- Commercial ---
    currency = Column(String(10))
    total_amount = Column(Numeric(15, 2))

    # --- Restrictions ---
    sublicensing = Column(String(50))
    restriction = Column(Text)
    is_multiple_runs = Column(Boolean)
    total_run = Column(Integer)

    # --- Source-native fields (Iteration 2: preserved from X Rights Registry) ---
    source_rights_id = Column(String(30), unique=True, nullable=True,
        comment="Original Rights ID from source data (e.g. 'RR-0001')")
    window_type = Column(String(100), nullable=True,
        comment="Window type from source: 'Pay-0 (Theatrical)', 'Pay-1 Digital', etc.")
    duration_years = Column(Integer, nullable=True,
        comment="License duration in years from source data")
    holdback_days = Column(Integer, nullable=True,
        comment="Holdback period in days from source data")
    buyer_licensee = Column(String(300), nullable=True,
        comment="Buyer/licensee name from source data (e.g. 'Netflix', 'TBD / Regional Distributor')")
    data_type = Column(String(50), nullable=True,
        comment="Data confidence: 'Confirmed - Public' or 'Estimated - Industry Benchmark'")

    # --- Resolution state (deterministic, computed at sync time) ---
    resolution_state = Column(
        String(30),
        nullable=False,
        default="AVAILABLE",
        comment="AVAILABLE | SOLD | HELD | EXPIRED | FUTURE | AMBIGUOUS | UNKNOWN",
    )
    resolution_reason = Column(Text, comment="Why this record has its current resolution_state")
    rights_data_version = Column(String(50), comment="Sync job version that produced this record")

    # --- Metadata ---
    synced_at = Column(DateTime, nullable=False, default=datetime.utcnow, comment="When synced from CRM")
    version = Column(Integer, nullable=False, default=1)

    # --- Relationships ---
    title = relationship("Title", lazy="select")

    __table_args__ = (
        Index("idx_rights_title_terr_plat", "title_id", "territory_id", "platform_id"),
        Index("idx_rights_status", "status"),
        Index("idx_rights_window", "window_start", "window_end"),
        Index("idx_rights_resolution_state", "resolution_state"),
        Index("idx_rights_source_id", "source_rights_id"),
        CheckConstraint("window_end IS NULL OR window_end >= window_start", name="ck_rights_window_order"),
        CheckConstraint(
            "status IN ('available', 'sold', 'held', 'expired', 'terminated', 'on_hold', 'reserved')",
            name="ck_rights_status_valid",
        ),
    )


class RightsAuditLog(Base):
    """Audit log for rights changes.

    Append-only. Populated by trigger on rights_records UPDATE/DELETE.
    """

    __tablename__ = "rights_audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    rights_record_id = Column(Integer, nullable=False)
    field_changed = Column(String(50), nullable=False)
    old_value = Column(Text)
    new_value = Column(Text)
    changed_by = Column(String(100))
    changed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    change_reason = Column(Text)


class RightsEvaluationLog(Base):
    """Per-request audit trail for every rights evaluation.

    Every title evaluated against a buyer brief — whether included or excluded —
    is recorded here. This allows reconstruction of WHY a title was excluded.

    Written by the Rights Intelligence service at request time.
    Append-only. Never updated after insert.
    """

    __tablename__ = "rights_evaluation_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(UUID(as_uuid=True), nullable=True,
        comment="Links to recommendation_requests.id if available")
    eval_time = Column(DateTime, nullable=False, default=datetime.utcnow)

    # What was requested
    territory_code = Column(String(10), nullable=True)
    platform_code = Column(String(20), nullable=True)
    rights_type_requested = Column(String(50), nullable=True)
    window_start_requested = Column(Date, nullable=True)
    window_end_requested = Column(Date, nullable=True)

    # What was evaluated
    title_id = Column(Integer, nullable=True)
    title_name = Column(String(500), nullable=True)
    crm_contract_no = Column(String(50), nullable=True)

    # Resolution
    resolution_state = Column(String(30), nullable=False,
        comment="AVAILABLE | SOLD | HELD | EXPIRED | EXCLUDED | AMBIGUOUS | NO_RIGHTS")
    resolution_reason = Column(Text, nullable=True)

    # Traceability
    rights_data_version = Column(String(50), nullable=True)
    rights_record_id = Column(Integer, nullable=True,
        comment="FK to rights_records.id — NULL if no matching record found")

    __table_args__ = (
        Index("idx_eval_log_request", "request_id"),
        Index("idx_eval_log_title", "title_id"),
    )


class BitmapVersion(Base):
    """Tracks each published rights bitmap set.

    One row per atomic bitmap publication to Redis.
    The current live version has is_current=True.
    """

    __tablename__ = "bitmap_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String(50), nullable=False, unique=True)
    published_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    total_rights_records = Column(Integer, nullable=False, default=0)
    total_titles = Column(Integer, nullable=False, default=0)
    total_territory_platform_keys = Column(Integer, nullable=False, default=0)
    is_current = Column(Boolean, nullable=False, default=False)
    build_duration_seconds = Column(Float)
    published_by = Column(String(100))


# =============================================================================
# Demand Signals & Features
# =============================================================================


class DemandSignal(Base):
    """Raw demand signals from external sources.

    This will be converted to a TimescaleDB hypertable in the migration.
    Append-only — adapters write, engine reads.
    """

    __tablename__ = "demand_signals"

    # Use a surrogate key since title_id can be null for unmatched external titles
    id = Column(Integer, primary_key=True, autoincrement=True)
    time = Column(DateTime, nullable=False)
    
    title_id = Column(Integer, ForeignKey("titles.id"), nullable=True, comment="Null if catalog title not resolved")
    external_title_key = Column(String(255), nullable=True, comment="Source identifier (e.g. TMDB:123, Title:Spider-Man)")
    
    territory_code = Column(String(10), nullable=False)
    source = Column(String(255), nullable=False, comment="'google_trends', 'youtube', etc.")

    metric = Column(String(255), nullable=False, comment="'search_interest', 'view_count', etc.")
    value = Column(Float, nullable=False)
    unit = Column(String(30), comment="'index_0_100', 'count', 'rating_0_10'")
    metadata_extra = Column(JSONB, comment="Source-specific extra data")

    __table_args__ = (
        Index("idx_demand_title_terr_time", "title_id", "territory_code", text("time DESC")),
        Index("idx_demand_external_key", "external_title_key"),
    )


class DemandFeature(Base):
    """Materialized demand features — precomputed daily from demand_signals.

    These are the features used at scoring time (Stage 3).
    """

    __tablename__ = "demand_features"

    title_id = Column(Integer, ForeignKey("titles.id"), nullable=False, primary_key=True)
    territory_code = Column(String(10), nullable=False, primary_key=True)
    computed_date = Column(Date, nullable=False, primary_key=True)

    # --- Feature values ---
    search_velocity_7d = Column(Float, comment="EWMA-smoothed Google Trends velocity")
    youtube_velocity_7d = Column(Float, comment="YouTube view growth rate")
    social_mentions_7d = Column(Integer, comment="Wikipedia page views")
    rating_imdb = Column(Float)
    rating_tmdb = Column(Float)
    tmdb_popularity = Column(Float)
    composite_demand_score = Column(Float, comment="Weighted composite of all demand signals")
    data_completeness = Column(Float, comment="0-1, fraction of sources reporting")
    confidence = Column(Float, comment="Confidence based on data quality")

    __table_args__ = (
        Index("idx_features_latest", "title_id", "territory_code", text("computed_date DESC")),
    )


class DemandEntity(Base):
    """External entities from demand sources with embeddings for semantic matching."""

    __tablename__ = "demand_entities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_name = Column(String(500), nullable=False)
    source = Column(String(255), nullable=False)
    geography = Column(String(10), nullable=True)
    external_entity_id = Column(String(255), nullable=True)
    embedding_json = Column(JSONB, nullable=True, comment="384-dim embedding vector")
    resolved_title_id = Column(Integer, ForeignKey("titles.id"), nullable=True)
    match_confidence = Column(Float, default=0.0)
    match_method = Column(String(50), nullable=True)  # 'exact', 'vector_similarity', 'unresolved'
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_demand_entity_name_source", "entity_name", "source"),
        Index("idx_demand_entity_resolved", "resolved_title_id"),
    )


class SourceRegistry(Base):
    """Registry of data sources (adapters)."""

    __tablename__ = "source_registry"

    id = Column(SmallInteger, primary_key=True)
    name = Column(String(50), unique=True, nullable=False, comment="'tmdb', 'imdb', etc.")
    display_name = Column(String(100))
    source_type = Column(String(30), comment="'api', 'scraper', 'file'")
    is_active = Column(Boolean, default=True)
    config = Column(JSONB, comment="Source-specific configuration")


class SourceRun(Base):
    """Log of each adapter/source run."""

    __tablename__ = "source_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(SmallInteger, ForeignKey("source_registry.id"), nullable=False)
    territory_code = Column(String(10))
    started_at = Column(DateTime, nullable=False)
    finished_at = Column(DateTime)
    status = Column(String(20), nullable=False, comment="'running', 'success', 'failed'")
    records_fetched = Column(Integer, default=0)
    records_resolved = Column(Integer, default=0)
    error_message = Column(Text)
    duration_seconds = Column(Float)


# =============================================================================
# Buyer Profiles (Derived from CRM deals)
# =============================================================================


class BuyerAccount(Base):
    """Buyer accounts — derived from CRM client names.

    Created when we first encounter a client name in CRM deals.
    """

    __tablename__ = "buyer_accounts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(300), nullable=False, unique=True, comment="Client name from CRM deals")
    account_type = Column(String(50), comment="'broadcaster', 'ott_platform', 'distributor'")
    primary_territories = Column(JSONB, default=list)
    primary_platforms = Column(JSONB, default=list)
    typical_budget_low = Column(Numeric(15, 2))
    typical_budget_high = Column(Numeric(15, 2))
    notes = Column(Text)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class BuyerProfile(Base):
    """Buyer profile — preference vector + genre preferences.

    One profile per buyer account. Updated via EWMA on deal events.
    """

    __tablename__ = "buyer_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("buyer_accounts.id"), unique=True, nullable=False)
    preference_vector_json = Column(JSONB, comment="384-dim vector as JSON array")
    genre_preferences = Column(JSONB, default=dict, comment='{"action": 0.8, "drama": 0.5}')
    avg_deal_price = Column(Numeric(15, 2))
    avg_deal_currency = Column(String(10))
    total_deals = Column(Integer, default=0)
    last_deal_date = Column(Date)
    profile_version = Column(Integer, nullable=False, default=1)
    computed_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    account = relationship("BuyerAccount", lazy="select")


# =============================================================================
# Recommendation Audit Trail
# =============================================================================


class RecommendationRequest(Base):
    """Audit record for every recommendation request.

    Stores the full request payload + pipeline metadata so we can
    answer: "Why was title X recommended to buyer Y on date Z?"
    """

    __tablename__ = "recommendation_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    buyer_account_id = Column(Integer, ForeignKey("buyer_accounts.id"), nullable=True)
    requested_by = Column(String(100), comment="Seller / sales person name")
    brief_text = Column(Text, comment="Raw buyer brief text")

    # --- Structured request ---
    territory_code = Column(String(10), nullable=True)
    platform_code = Column(String(20))
    budget_max = Column(Numeric(15, 2))
    budget_currency = Column(String(10))
    window_start = Column(Date)
    genres = Column(JSONB)
    request_metadata = Column(JSONB, comment="Full request body snapshot")

    # --- Pipeline metadata ---
    rights_bitmap_version = Column(String(50))
    scoring_weights_version = Column(String(50))
    embedding_model_version = Column(String(50))
    profile_mode = Column(String(20), comment="'cold_start', 'baseline', 'pivot'")
    total_candidates_stage1 = Column(Integer)
    total_candidates_stage2 = Column(Integer)

    # --- Latency ---
    latency_ms = Column(Integer)
    latency_stage1_ms = Column(Integer)
    latency_stage2_ms = Column(Integer)
    latency_stage3_ms = Column(Integer)
    latency_stage4_ms = Column(Integer)
    latency_stage5_ms = Column(Integer)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    # --- Relationships ---
    results = relationship("RecommendationResult", back_populates="request", lazy="select")


class RecommendationResult(Base):
    """Individual title result within a recommendation.

    One row per title in the final slate.
    """

    __tablename__ = "recommendation_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(UUID(as_uuid=True), ForeignKey("recommendation_requests.id"), nullable=False)
    title_id = Column(Integer, ForeignKey("titles.id"), nullable=False)

    rank = Column(SmallInteger, nullable=False)
    slate_role = Column(String(20), comment="'anchor', 'direct_match', 'filler', 'exploration'")
    final_score = Column(Float, nullable=False)
    score_breakdown = Column(JSONB, comment="Per-factor scores")
    explanation = Column(JSONB, comment="Human-readable explanation strings")
    confidence = Column(Float)

    request = relationship("RecommendationRequest", back_populates="results")
    title = relationship("Title", lazy="select")

    __table_args__ = (
        Index("idx_rec_results_request", "request_id"),
    )


class RecommendationFeedback(Base):
    """Feedback on a recommended title.

    Captures: accepted, rejected (with reason), thumbs_up, thumbs_down.
    """

    __tablename__ = "recommendation_feedback"

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(UUID(as_uuid=True), ForeignKey("recommendation_requests.id"), nullable=False)
    title_id = Column(Integer, ForeignKey("titles.id"), nullable=False)
    feedback_type = Column(String(20), nullable=False, comment="'accepted', 'rejected', 'thumbs_up', 'thumbs_down'")
    rejection_reason = Column(String(100))
    note = Column(Text)
    given_by = Column(String(100), comment="Sales person who gave feedback")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


# =============================================================================
# Title-Source Mapping (Entity Resolution)
# =============================================================================


class TitleSourceMap(Base):
    """Maps external source IDs to internal title IDs.

    Built by the entity resolution pipeline.
    """

    __tablename__ = "titles_source_map"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title_id = Column(Integer, ForeignKey("titles.id"), nullable=False)
    source = Column(String(50), nullable=False, comment="'tmdb', 'imdb', 'youtube', etc.")
    external_id = Column(String(200), nullable=False)
    confidence = Column(Float, default=1.0)
    resolved_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_source_external_id"),
        Index("idx_tsm_title", "title_id"),
    )


# =============================================================================
# Conversation — Stage 1 (Buyer Intelligence) Audit Trail
# =============================================================================


class Conversation(Base):
    """Persists a buyer-seller conversation and its extracted brief.

    This is the audit chain for Stage 1 (Buyer Intelligence):
      conversation (transcript)
        → extracted StructuredBrief
        → RecommendationRequest (Stage 2+ pipeline)

    One conversation may produce multiple recommendation requests
    (e.g. if the seller refines the brief during a call).

    Stored for:
      - Audit / compliance
      - Brief extraction quality review
      - Feedback loop: recommendation → seller updates → new extraction
    """

    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)

    # --- Participants ---
    buyer_account_id = Column(Integer, ForeignKey("buyer_accounts.id"), nullable=True)
    seller_name = Column(String(200), comment="Sales person who submitted the transcript")

    # --- Raw input ---
    transcript = Column(Text, nullable=False, comment="Full raw transcript text")
    transcript_length_chars = Column(Integer)

    # --- Stage 1 (Buyer Intelligence) output ---
    extraction_id = Column(UUID(as_uuid=True), comment="BriefExtractionResult.extraction_id")
    extraction_mode = Column(String(20), comment="'llm', 'rule_based', 'manual'")
    extraction_model = Column(String(100), comment="e.g. 'gemini-1.5-flash' or null")
    extraction_latency_ms = Column(Integer)
    overall_confidence = Column(Float, comment="Stage 1 extraction confidence 0-1")

    # --- Validated StructuredBrief snapshot (JSON, for audit) ---
    structured_brief_json = Column(JSONB, comment="Serialized StructuredBrief from Stage 1")
    brief_provenance_json = Column(JSONB, comment="BriefProvenance: which fields are explicit/inferred/unknown")

    # --- Extraction issues ---
    validation_errors = Column(JSONB, default=list, comment="List of validation error strings")
    unresolved_requirements = Column(JSONB, default=list, comment="Requirements that could not be resolved")

    # --- Pivot detection ---
    is_pivot_brief = Column(Boolean, default=False, comment="True if brief conflicts significantly with buyer history")
    pivot_reason = Column(Text, comment="Why Stage 1 detected a pivot from buyer history")

    # --- Link to downstream recommendation (optional) ---
    recommendation_request_id = Column(
        UUID(as_uuid=True),
        ForeignKey("recommendation_requests.id"),
        nullable=True,
        comment="Set when this conversation fed a recommendation pipeline run"
    )

    # --- Timestamps ---
    extracted_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # --- Relationships ---
    buyer_account = relationship("BuyerAccount", lazy="select")
    recommendation_request = relationship("RecommendationRequest", lazy="select", foreign_keys=[recommendation_request_id])

    __table_args__ = (
        Index("idx_conv_buyer", "buyer_account_id"),
        Index("idx_conv_extraction_id", "extraction_id"),
        Index("idx_conv_created", "created_at"),
    )

    def __repr__(self):
        return (
            f"<Conversation(id={str(self.id)[:8]}..., "
            f"buyer_account_id={self.buyer_account_id}, "
            f"confidence={self.overall_confidence})>"
        )

