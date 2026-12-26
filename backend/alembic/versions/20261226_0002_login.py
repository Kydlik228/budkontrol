"""Вхід за логіном і паролем, Google Authenticator

IF NOT EXISTS потрібне для бази, яку run_all.py щойно створив зі schema.sql.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UPGRADE_SQL = """
CREATE TABLE IF NOT EXISTS budkontrol.credentials (
    uid BIGINT PRIMARY KEY,
    login TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    must_change BIGINT NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budkontrol.two_factor (
    uid BIGINT PRIMARY KEY,
    secret TEXT NOT NULL DEFAULT '',
    pending_secret TEXT NOT NULL DEFAULT '',
    last_step BIGINT NOT NULL DEFAULT 0,
    recovery TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS budkontrol.login_attempts (
    key TEXT PRIMARY KEY,
    attempts BIGINT NOT NULL,
    expires BIGINT NOT NULL
);

-- Одноразові коди з Telegram більше не використовуються.
DELETE FROM budkontrol.web_access WHERE kind = 'code';
"""


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute("DROP TABLE budkontrol.login_attempts, budkontrol.two_factor, budkontrol.credentials")
