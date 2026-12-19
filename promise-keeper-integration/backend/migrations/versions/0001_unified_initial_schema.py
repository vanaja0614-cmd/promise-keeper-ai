"""unified_initial_schema

Revision ID: 0001_unified_schema
Revises:
Create Date: 2026-12-19 21:20:00
"""

revision = "0001_unified_schema"
down_revision = None
branch_labels = None
depends_on = None

from alembic import op
from app.services.migrations import run_migrations


def upgrade():
    bind = op.get_bind()
    run_migrations(bind.engine)


def downgrade():
    for table in [
        "notifications",
        "activities",
        "lessons",
        "memories",
        "audit_records",
        "resolution_records",
        "verifications",
        "commitments",
        "messages",
        "tickets",
        "refunds",
        "orders",
        "customers",
        "revoked_tokens",
        "preferences",
        "users",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table}")
