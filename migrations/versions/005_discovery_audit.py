"""Allow NULL territory_code on recommendation_requests for discovery-mode audits."""

from alembic import op
import sqlalchemy as sa

revision = "005_discovery_audit"
down_revision = "004_source_metadata"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "recommendation_requests",
        "territory_code",
        existing_type=sa.String(10),
        nullable=True,
    )


def downgrade():
    op.alter_column(
        "recommendation_requests",
        "territory_code",
        existing_type=sa.String(10),
        nullable=False,
    )
