"""Milestone 2 — extend rights_records with full CRM traceability fields.

Adds:
  - crm_contract_name    (for human readability)
  - crm_wbs_code         (financial tracking)
  - crm_reference_key    (CRM reference)
  - crm_ipr              (IP rights info)
  - rights_raw           (raw string from CRM, preserved for audit)
  - countries_raw        (raw country string from CRM)
  - subtitles_raw        (subtitle languages string from CRM)
  - dubbing_raw          (dubbing languages string from CRM)
  - from_episode / to_episode (episode range for series)
  - resolution_reason    (why this title was excluded, if applicable)
  - resolution_state     (AVAILABLE / SOLD / HELD / EXPIRED / EXCLUDED + reason)
  - rights_data_version  (which rights sync generated this record)

Also creates rights_evaluation_log table for per-request audit trail.

Revision ID: 002_rights_intelligence
Revises: 001_initial_schema
Create Date: 2026-08-16
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "002_rights_intelligence"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # Extend rights_records with full CRM source fields
    # ------------------------------------------------------------------
    op.add_column("rights_records", sa.Column("crm_contract_name", sa.String(500)))
    op.add_column("rights_records", sa.Column("crm_wbs_code", sa.String(100)))
    op.add_column("rights_records", sa.Column("crm_reference_key", sa.String(100)))
    op.add_column("rights_records", sa.Column("crm_ipr", sa.String(500)))
    op.add_column("rights_records", sa.Column("rights_raw", sa.String(500),
        comment="Raw 'Rights' field from CRM, preserved for traceability"))
    op.add_column("rights_records", sa.Column("countries_raw", sa.Text,
        comment="Raw 'Countries' field from CRM"))
    op.add_column("rights_records", sa.Column("subtitles_raw", sa.Text))
    op.add_column("rights_records", sa.Column("dubbing_raw", sa.Text))
    op.add_column("rights_records", sa.Column("from_episode", sa.Integer))
    op.add_column("rights_records", sa.Column("to_episode", sa.Integer))
    op.add_column("rights_records", sa.Column("resolution_state", sa.String(30),
        server_default="AVAILABLE",
        comment="AVAILABLE | SOLD | HELD | EXPIRED | EXCLUDED | AMBIGUOUS"))
    op.add_column("rights_records", sa.Column("resolution_reason", sa.Text,
        comment="Why this record has its current resolution_state"))
    op.add_column("rights_records", sa.Column("rights_data_version", sa.String(50),
        comment="Sync job version that produced this record"))

    op.create_index(
        "idx_rights_resolution_state",
        "rights_records",
        ["resolution_state"],
    )

    # ------------------------------------------------------------------
    # rights_evaluation_log — per-request audit trail
    # Every rights decision that affects the eligible universe is logged here.
    # ------------------------------------------------------------------
    op.create_table(
        "rights_evaluation_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("request_id", UUID(as_uuid=True), nullable=True,
            comment="Links to recommendation_requests.id if available"),
        sa.Column("eval_time", sa.DateTime(), nullable=False, server_default=sa.func.now()),

        # What was requested
        sa.Column("territory_code", sa.String(10), nullable=False),
        sa.Column("platform_code", sa.String(20), nullable=True),
        sa.Column("rights_type_requested", sa.String(50), nullable=True),
        sa.Column("window_start_requested", sa.Date(), nullable=True),
        sa.Column("window_end_requested", sa.Date(), nullable=True),

        # What was evaluated
        sa.Column("title_id", sa.Integer(), nullable=True),
        sa.Column("title_name", sa.String(500), nullable=True),
        sa.Column("crm_contract_no", sa.String(50), nullable=True),

        # Resolution
        sa.Column("resolution_state", sa.String(30), nullable=False,
            comment="AVAILABLE | SOLD | HELD | EXPIRED | EXCLUDED | AMBIGUOUS | NO_RIGHTS"),
        sa.Column("resolution_reason", sa.Text(), nullable=True),

        # Traceability
        sa.Column("rights_data_version", sa.String(50), nullable=True),
        sa.Column("rights_record_id", sa.Integer(), nullable=True,
            comment="FK to rights_records.id — NULL if no matching record"),
    )
    op.create_index(
        "idx_eval_log_request", "rights_evaluation_log", ["request_id"]
    )
    op.create_index(
        "idx_eval_log_title", "rights_evaluation_log", ["title_id"]
    )
    op.create_index(
        "idx_eval_log_time", "rights_evaluation_log", [sa.text("eval_time DESC")]
    )

    # ------------------------------------------------------------------
    # bitmap_versions — tracks each published bitmap set
    # ------------------------------------------------------------------
    op.create_table(
        "bitmap_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("version", sa.String(50), nullable=False, unique=True),
        sa.Column("published_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("total_rights_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_titles", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_territory_platform_keys", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("build_duration_seconds", sa.Float()),
        sa.Column("published_by", sa.String(100)),
    )


def downgrade() -> None:
    op.drop_table("bitmap_versions")
    op.drop_table("rights_evaluation_log")

    # Remove added columns from rights_records
    for col in [
        "crm_contract_name", "crm_wbs_code", "crm_reference_key", "crm_ipr",
        "rights_raw", "countries_raw", "subtitles_raw", "dubbing_raw",
        "from_episode", "to_episode", "resolution_state", "resolution_reason",
        "rights_data_version",
    ]:
        op.drop_column("rights_records", col)
