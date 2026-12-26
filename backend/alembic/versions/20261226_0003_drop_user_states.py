"""Прибирає кроки діалогів старого Telegram-бота

Revision ID: 0003
Revises: 0002
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS budkontrol.user_states")


def downgrade() -> None:
    op.execute("""
        CREATE TABLE budkontrol.user_states (
            tg_id BIGINT PRIMARY KEY,
            flow TEXT NOT NULL,
            step TEXT NOT NULL,
            data_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
