"""Add conversations table for Stage 1 (Buyer Intelligence) audit trail.

Revision ID: 003
Revises: 002
Create Date: 2026-08-16

This migration adds the conversations table which persists:
  - Raw transcript
  - Stage 1 extraction result (StructuredBrief as JSON)
  - BriefProvenance (explicit/inferred/unknown per field)
  - Extraction metadata (mode, model, latency, confidence)
  - Validation errors and unresolved requirements
  - Link to downstream recommendation_request
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


# revision identifiers, used by Alembic.
revision = "003_buyer_intelligence"
down_revision = "002_rights_intelligence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", UUID(as_uuid=True), nullable=False, primary_key=True),
        sa.Column("buyer_account_id", sa.Integer(), sa.ForeignKey("buyer_accounts.id"), nullable=True),
        sa.Column("seller_name", sa.String(200), nullable=True),

        # Raw input
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("transcript_length_chars", sa.Integer(), nullable=True),

        # Stage 1 extraction metadata
        sa.Column("extraction_id", UUID(as_uuid=True), nullable=True),
        sa.Column("extraction_mode", sa.String(20), nullable=True),
        sa.Column("extraction_model", sa.String(100), nullable=True),
        sa.Column("extraction_latency_ms", sa.Integer(), nullable=True),
        sa.Column("overall_confidence", sa.Float(), nullable=True),

        # Validated brief (JSON snapshots)
        sa.Column("structured_brief_json", JSONB(), nullable=True),
        sa.Column("brief_provenance_json", JSONB(), nullable=True),

        # Issues
        sa.Column("validation_errors", JSONB(), nullable=True, server_default="[]"),
        sa.Column("unresolved_requirements", JSONB(), nullable=True, server_default="[]"),

        # Pivot detection
        sa.Column("is_pivot_brief", sa.Boolean(), nullable=True, server_default="false"),
        sa.Column("pivot_reason", sa.Text(), nullable=True),

        # Link to recommendation pipeline
        sa.Column(
            "recommendation_request_id",
            UUID(as_uuid=True),
            sa.ForeignKey("recommendation_requests.id"),
            nullable=True,
        ),

        # Timestamps
        sa.Column("extracted_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("NOW()"), onupdate=sa.text("NOW()")),
    )

    op.create_index("idx_conv_buyer", "conversations", ["buyer_account_id"])
    op.create_index("idx_conv_extraction_id", "conversations", ["extraction_id"])
    op.create_index("idx_conv_created", "conversations", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_conv_created")
    op.drop_index("idx_conv_extraction_id")
    op.drop_index("idx_conv_buyer")
    op.drop_table("conversations")
