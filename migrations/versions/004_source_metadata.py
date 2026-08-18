"""
Migration 004: Add source_metadata column to titles table.

This stores supplementary fields from the real dataset ingestion that
have no direct schema mapping in the existing architecture:
  - title_id join key (T01-T30)
  - reported_budget_inr_cr
  - reported_box_office_inr_cr
  - censor_class
  - unreleased flag
  - content_performance metrics
  - content_analysis structured fields
  - embedding_source provenance

Revision ID: 004
Revises: 003
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers
revision = '004_source_metadata'
down_revision = '003_buyer_intelligence'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'titles',
        sa.Column(
            'source_metadata',
            JSONB,
            nullable=True,
            comment='Supplementary provenance fields from real-data ingestion',
        ),
    )
    # Index for quick lookup by dataset title_id stored inside JSONB
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_titles_source_title_id "
        "ON titles ((source_metadata->>'title_id'))"
    )


def downgrade():
    op.execute("DROP INDEX IF EXISTS idx_titles_source_title_id")
    op.drop_column('titles', 'source_metadata')
