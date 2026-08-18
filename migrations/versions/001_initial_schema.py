"""Initial schema — all recommendation engine tables.

Creates:
- Extension: pgvector (for title embeddings)
- territories, platforms  (seed/reference data)
- titles                  (enriched catalog)
- rights_records          (derived from CRM contracts)
- rights_audit_log
- demand_signals, demand_features, source_registry, source_runs
- buyer_accounts, buyer_profiles
- recommendation_requests, recommendation_results, recommendation_feedback
- titles_source_map

Revision ID: 001_initial_schema
Revises: (none)
Create Date: 2026-08-11
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # Extensions
    # ------------------------------------------------------------------
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    # ------------------------------------------------------------------
    # territories
    # ------------------------------------------------------------------
    op.create_table(
        "territories",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column("code", sa.String(10), unique=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("region", sa.String(50)),
        sa.Column("tier", sa.SmallInteger(), nullable=False, server_default="3"),
    )
    op.create_index("idx_territories_code", "territories", ["code"])

    # ------------------------------------------------------------------
    # platforms
    # ------------------------------------------------------------------
    op.create_table(
        "platforms",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column("code", sa.String(20), unique=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
    )

    # ------------------------------------------------------------------
    # titles
    # ------------------------------------------------------------------
    op.create_table(
        "titles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tmdb_id", sa.Integer(), unique=True),
        sa.Column("imdb_id", sa.String(20), unique=True),
        sa.Column("crm_title_name", sa.String(500), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("original_title", sa.String(500)),
        sa.Column("release_year", sa.SmallInteger()),
        sa.Column("runtime_minutes", sa.SmallInteger()),
        sa.Column("original_language", sa.String(10)),
        sa.Column("genres", JSONB(), server_default="[]"),
        sa.Column("production_countries", JSONB(), server_default="[]"),
        sa.Column("director_names", JSONB(), server_default="[]"),
        sa.Column("cast_names", JSONB(), server_default="[]"),
        sa.Column("synopsis", sa.Text()),
        sa.Column("poster_url", sa.String(1000)),
        sa.Column("content_type", sa.String(20), nullable=False, server_default="movie"),
        sa.Column("title_type", sa.String(50)),
        sa.Column("master_language", sa.String(100)),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        # Embedding stored as JSONB for ORM compatibility; pgvector column added below
        sa.Column("embedding_json", JSONB()),
        sa.Column("star_power_global", sa.Float(), server_default="0"),
        sa.Column("has_subtitles", sa.Boolean(), server_default="false"),
        sa.Column("has_dubbing", sa.Boolean(), server_default="false"),
        sa.Column("subtitle_languages", JSONB(), server_default="[]"),
        sa.Column("dubbing_languages", JSONB(), server_default="[]"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_titles_tmdb_id", "titles", ["tmdb_id"])
    op.create_index("idx_titles_crm_name", "titles", ["crm_title_name"])
    op.create_index("idx_titles_status", "titles", ["status"])

    # Add pgvector embedding column (separate from ORM mapping)
    op.execute("ALTER TABLE titles ADD COLUMN IF NOT EXISTS embedding vector(384)")

    # ------------------------------------------------------------------
    # rights_records
    # ------------------------------------------------------------------
    op.create_table(
        "rights_records",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("territory_id", sa.SmallInteger(), sa.ForeignKey("territories.id"), nullable=False),
        sa.Column("platform_id", sa.SmallInteger(), sa.ForeignKey("platforms.id"), nullable=False),
        sa.Column("crm_contract_no", sa.String(50), nullable=False),
        sa.Column("rights_type", sa.String(100)),
        sa.Column("status", sa.String(20), nullable=False, server_default="available"),
        sa.Column("exclusivity", sa.String(50)),
        sa.Column("window_start", sa.Date()),
        sa.Column("window_end", sa.Date()),
        sa.Column("currency", sa.String(10)),
        sa.Column("total_amount", sa.Numeric(15, 2)),
        sa.Column("sublicensing", sa.String(50)),
        sa.Column("restriction", sa.Text()),
        sa.Column("is_multiple_runs", sa.Boolean()),
        sa.Column("total_run", sa.Integer()),
        sa.Column("synced_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint(
            "window_end IS NULL OR window_end >= window_start",
            name="ck_rights_window_order",
        ),
        sa.CheckConstraint(
            "status IN ('available', 'sold', 'held', 'expired')",
            name="ck_rights_status_valid",
        ),
    )
    op.create_index("idx_rights_title_terr_plat", "rights_records", ["title_id", "territory_id", "platform_id"])
    op.create_index("idx_rights_status", "rights_records", ["status"])
    op.create_index("idx_rights_window", "rights_records", ["window_start", "window_end"])

    # ------------------------------------------------------------------
    # rights_audit_log
    # ------------------------------------------------------------------
    op.create_table(
        "rights_audit_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("rights_record_id", sa.Integer(), nullable=False),
        sa.Column("field_changed", sa.String(50), nullable=False),
        sa.Column("old_value", sa.Text()),
        sa.Column("new_value", sa.Text()),
        sa.Column("changed_by", sa.String(100)),
        sa.Column("changed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("change_reason", sa.Text()),
    )

    # ------------------------------------------------------------------
    # source_registry
    # ------------------------------------------------------------------
    op.create_table(
        "source_registry",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column("name", sa.String(50), unique=True, nullable=False),
        sa.Column("display_name", sa.String(100)),
        sa.Column("source_type", sa.String(30)),
        sa.Column("is_active", sa.Boolean(), server_default="true"),
        sa.Column("config", JSONB()),
    )

    # ------------------------------------------------------------------
    # source_runs
    # ------------------------------------------------------------------
    op.create_table(
        "source_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("source_id", sa.SmallInteger(), sa.ForeignKey("source_registry.id"), nullable=False),
        sa.Column("territory_code", sa.String(10)),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("records_fetched", sa.Integer(), server_default="0"),
        sa.Column("records_resolved", sa.Integer(), server_default="0"),
        sa.Column("error_message", sa.Text()),
        sa.Column("duration_seconds", sa.Float()),
    )

    # ------------------------------------------------------------------
    # demand_signals (hypertable — needs TimescaleDB for full function)
    # ------------------------------------------------------------------
    op.create_table(
        "demand_signals",
        sa.Column("time", sa.DateTime(), nullable=False),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("territory_code", sa.String(10), nullable=False),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("metric", sa.String(50), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(30)),
        sa.Column("metadata_extra", JSONB()),
        sa.PrimaryKeyConstraint("time", "title_id", "territory_code", "source"),
    )
    op.create_index("idx_demand_title_terr_time", "demand_signals", ["title_id", "territory_code", sa.text("time DESC")])

    # ------------------------------------------------------------------
    # demand_features
    # ------------------------------------------------------------------
    op.create_table(
        "demand_features",
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("territory_code", sa.String(10), nullable=False),
        sa.Column("computed_date", sa.Date(), nullable=False),
        sa.Column("search_velocity_7d", sa.Float()),
        sa.Column("youtube_velocity_7d", sa.Float()),
        sa.Column("social_mentions_7d", sa.Integer()),
        sa.Column("rating_imdb", sa.Float()),
        sa.Column("rating_tmdb", sa.Float()),
        sa.Column("tmdb_popularity", sa.Float()),
        sa.Column("composite_demand_score", sa.Float()),
        sa.Column("data_completeness", sa.Float()),
        sa.Column("confidence", sa.Float()),
        sa.PrimaryKeyConstraint("title_id", "territory_code", "computed_date"),
    )
    op.create_index("idx_features_latest", "demand_features", ["title_id", "territory_code", sa.text("computed_date DESC")])

    # ------------------------------------------------------------------
    # buyer_accounts
    # ------------------------------------------------------------------
    op.create_table(
        "buyer_accounts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(300), nullable=False, unique=True),
        sa.Column("account_type", sa.String(50)),
        sa.Column("primary_territories", JSONB(), server_default="[]"),
        sa.Column("primary_platforms", JSONB(), server_default="[]"),
        sa.Column("typical_budget_low", sa.Numeric(15, 2)),
        sa.Column("typical_budget_high", sa.Numeric(15, 2)),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # ------------------------------------------------------------------
    # buyer_profiles
    # ------------------------------------------------------------------
    op.create_table(
        "buyer_profiles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("buyer_accounts.id"), unique=True, nullable=False),
        sa.Column("preference_vector_json", JSONB()),
        sa.Column("genre_preferences", JSONB(), server_default="{}"),
        sa.Column("avg_deal_price", sa.Numeric(15, 2)),
        sa.Column("avg_deal_currency", sa.String(10)),
        sa.Column("total_deals", sa.Integer(), server_default="0"),
        sa.Column("last_deal_date", sa.Date()),
        sa.Column("profile_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("computed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # ------------------------------------------------------------------
    # recommendation_requests
    # ------------------------------------------------------------------
    op.create_table(
        "recommendation_requests",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("buyer_account_id", sa.Integer(), sa.ForeignKey("buyer_accounts.id"), nullable=True),
        sa.Column("requested_by", sa.String(100)),
        sa.Column("brief_text", sa.Text()),
        sa.Column("territory_code", sa.String(10), nullable=False),
        sa.Column("platform_code", sa.String(20)),
        sa.Column("budget_max", sa.Numeric(15, 2)),
        sa.Column("budget_currency", sa.String(10)),
        sa.Column("window_start", sa.Date()),
        sa.Column("genres", JSONB()),
        sa.Column("request_metadata", JSONB()),
        sa.Column("rights_bitmap_version", sa.String(50)),
        sa.Column("scoring_weights_version", sa.String(50)),
        sa.Column("embedding_model_version", sa.String(50)),
        sa.Column("profile_mode", sa.String(20)),
        sa.Column("total_candidates_stage1", sa.Integer()),
        sa.Column("total_candidates_stage2", sa.Integer()),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("latency_stage1_ms", sa.Integer()),
        sa.Column("latency_stage2_ms", sa.Integer()),
        sa.Column("latency_stage3_ms", sa.Integer()),
        sa.Column("latency_stage4_ms", sa.Integer()),
        sa.Column("latency_stage5_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # ------------------------------------------------------------------
    # recommendation_results
    # ------------------------------------------------------------------
    op.create_table(
        "recommendation_results",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("request_id", UUID(as_uuid=True), sa.ForeignKey("recommendation_requests.id"), nullable=False),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("slate_role", sa.String(20)),
        sa.Column("final_score", sa.Float(), nullable=False),
        sa.Column("score_breakdown", JSONB()),
        sa.Column("explanation", JSONB()),
        sa.Column("confidence", sa.Float()),
    )
    op.create_index("idx_rec_results_request", "recommendation_results", ["request_id"])

    # ------------------------------------------------------------------
    # recommendation_feedback
    # ------------------------------------------------------------------
    op.create_table(
        "recommendation_feedback",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("request_id", UUID(as_uuid=True), sa.ForeignKey("recommendation_requests.id"), nullable=False),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("feedback_type", sa.String(20), nullable=False),
        sa.Column("rejection_reason", sa.String(100)),
        sa.Column("note", sa.Text()),
        sa.Column("given_by", sa.String(100)),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # ------------------------------------------------------------------
    # titles_source_map
    # ------------------------------------------------------------------
    op.create_table(
        "titles_source_map",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title_id", sa.Integer(), sa.ForeignKey("titles.id"), nullable=False),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("external_id", sa.String(200), nullable=False),
        sa.Column("confidence", sa.Float(), server_default="1.0"),
        sa.Column("resolved_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("source", "external_id", name="uq_source_external_id"),
    )
    op.create_index("idx_tsm_title", "titles_source_map", ["title_id"])


def downgrade() -> None:
    op.drop_table("titles_source_map")
    op.drop_table("recommendation_feedback")
    op.drop_table("recommendation_results")
    op.drop_table("recommendation_requests")
    op.drop_table("buyer_profiles")
    op.drop_table("buyer_accounts")
    op.drop_table("demand_features")
    op.drop_table("demand_signals")
    op.drop_table("source_runs")
    op.drop_table("source_registry")
    op.drop_table("rights_audit_log")
    op.drop_table("rights_records")
    op.drop_table("titles")
    op.drop_table("platforms")
    op.drop_table("territories")
