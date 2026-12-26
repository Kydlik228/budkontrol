"""Прибирає позначку імпорту зі старої бази SQLite

Revision ID: 0004
Revises: 0003
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS migration_state")


def downgrade() -> None:
    op.execute("CREATE TABLE migration_state (version INTEGER PRIMARY KEY, migrated_at TIMESTAMPTZ DEFAULT now())")
    op.execute("INSERT INTO migration_state(version) VALUES (1)")
