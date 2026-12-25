"""Початкова схема budkontrol

SQL зафіксовано навмисно: міграція не повинна змінюватися разом із schema.sql.
IF NOT EXISTS дозволяє застосувати її до бази, створеної через run_all.py.

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS budkontrol.meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budkontrol.users (
    tg_id BIGINT PRIMARY KEY,
    username TEXT NOT NULL DEFAULT '',
    full_name TEXT NOT NULL,
    role TEXT NOT NULL,
    engineer TEXT NOT NULL DEFAULT '',
    requested_role TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    active BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS budkontrol.projects (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    added_by TEXT NOT NULL DEFAULT '',
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS budkontrol.requests (
    id BIGINT PRIMARY KEY,
    project TEXT NOT NULL,
    person_tg_id BIGINT,
    person TEXT NOT NULL,
    engineer TEXT NOT NULL DEFAULT '',
    executor TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Роботи',
    unit TEXT NOT NULL DEFAULT '',
    quantity DOUBLE PRECISION,
    amount_kop BIGINT NOT NULL,
    approved_kop BIGINT NOT NULL DEFAULT 0,
    stage TEXT NOT NULL CHECK(stage IN ('new', 'returned', 'approved')),
    created_at TEXT NOT NULL,
    due_date TEXT NOT NULL,
    review_at TEXT,
    note TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS budkontrol.work_items (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES budkontrol.requests(id) ON DELETE CASCADE,
    pos BIGINT NOT NULL,
    title TEXT NOT NULL,
    unit TEXT NOT NULL,
    quantity DOUBLE PRECISION NOT NULL,
    price_kop BIGINT
);

CREATE TABLE IF NOT EXISTS budkontrol.payments (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES budkontrol.requests(id) ON DELETE CASCADE,
    amount_kop BIGINT NOT NULL,
    pay_date TEXT NOT NULL,
    method TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budkontrol.reports (
    id TEXT PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES budkontrol.requests(id) ON DELETE CASCADE,
    amount_kop BIGINT NOT NULL,
    date TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL CHECK(state IN ('pending', 'accepted', 'rejected')),
    review_at TEXT,
    comment TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS budkontrol.refunds (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES budkontrol.requests(id) ON DELETE CASCADE,
    amount_kop BIGINT NOT NULL,
    date TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS budkontrol.attachments (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES budkontrol.requests(id) ON DELETE CASCADE,
    report_id TEXT,
    tg_file_id TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL CHECK(kind IN ('photo', 'document')),
    orig_name TEXT NOT NULL,
    local_path TEXT NOT NULL DEFAULT '',
    mime_type TEXT NOT NULL DEFAULT '',
    size_bytes BIGINT NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budkontrol.history (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES budkontrol.requests(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    actor TEXT NOT NULL,
    role TEXT NOT NULL,
    action TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budkontrol.user_states (
    tg_id BIGINT PRIMARY KEY,
    flow TEXT NOT NULL,
    step TEXT NOT NULL,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_req_stage ON budkontrol.requests(stage);
CREATE INDEX IF NOT EXISTS idx_req_person ON budkontrol.requests(person_tg_id);
CREATE INDEX IF NOT EXISTS idx_rep_req ON budkontrol.reports(request_id, state);
CREATE INDEX IF NOT EXISTS idx_pay_req ON budkontrol.payments(request_id);
CREATE INDEX IF NOT EXISTS idx_ref_req ON budkontrol.refunds(request_id);
CREATE INDEX IF NOT EXISTS idx_att_rep ON budkontrol.attachments(report_id);
CREATE TABLE IF NOT EXISTS budkontrol.web_access (digest TEXT PRIMARY KEY, uid BIGINT, kind TEXT, expires BIGINT);

-- Позначка для backend/storage.py: база готова, імпорт із SQLite не потрібен.
CREATE TABLE IF NOT EXISTS budkontrol.migration_state (
    version INTEGER PRIMARY KEY,
    migrated_at TIMESTAMPTZ DEFAULT now()
);
INSERT INTO budkontrol.migration_state(version) VALUES (1) ON CONFLICT DO NOTHING;
"""


def upgrade() -> None:
    op.execute(SCHEMA_SQL)


def downgrade() -> None:
    raise RuntimeError("Початкову міграцію не можна відкотити: це видалило б усі дані.")
