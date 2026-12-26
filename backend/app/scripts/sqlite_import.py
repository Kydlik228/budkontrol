"""Одноразове перенесення старої бази SQLite до PostgreSQL. Викликає run_all.py."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.common.dates import today_kyiv
from app.core.config import BACKEND_DIR
from app.core.connection import DDL, PG_DDL, TABLES, WRITE_LOCK_ID, PostgresConnection, connect, table_rows
from app.core.database import Database
from app.core.factories import build_services

SERIAL_TABLES = ("projects", "work_items", "payments", "refunds", "attachments", "history")


def copy_and_check(source, dest):
    """Fixed table names only. Check every field including IDs and monetary values."""
    for name in TABLES:
        values = source.execute(f'SELECT * FROM "{name}" ORDER BY 1').fetchall()
        if values:
            marks = ",".join(["%s"] * len(values[0]))
            with dest.cursor() as cur:
                cur.executemany(f'INSERT INTO "{name}" VALUES ({marks})', values)
        # Compare as sets with a primary key, independent of server collation.
        if set(table_rows(dest, name)) != set(values):
            raise RuntimeError(f"Migration verification failed for {name}")
        if name in SERIAL_TABLES and values:
            dest.execute("SELECT setval(pg_get_serial_sequence(%s, 'id'), %s)",
                         (name, max(v[0] for v in values)))
    print(f"Verified all {len(TABLES)} tables against SQLite", flush=True)


def smoke() -> None:
    """Перевірка у тимчасових таблицях, які зникають разом із сеансом."""
    with closing(connect()) as raw:
        raw.execute("SET search_path=pg_temp")
        raw.execute(PG_DDL.replace("CREATE TABLE", "CREATE TEMP TABLE"))
        db = Database.from_connection(PostgresConnection(raw))
        services = build_services(db)
        foreman = services.user_repo.upsert(6000000001, "", "Тест", "foreman", "Саша")
        pto, accountant = dict(foreman, role="pto"), dict(foreman, role="accountant")
        services.projects.add("Тест", "Тест")
        item = dict(title="A", unit="м", quantity=2, price_kop=150)
        rid = services.requests.create(foreman, "Тест", "X", [item])["id"]
        services.requests.approve(rid, pto, 300)
        services.payments.add(rid, accountant, 100, "Готівка")
        report_id = services.reports.create(rid, foreman, 100, "")
        services.reports.review(rid, report_id, pto, True)
        checked = services.requests.get(rid)
        session = services.auth.create_token(foreman["tg_id"], "session")
        if not checked or checked["reported_kop"] != 100 or not services.auth.get_session_user(session):
            raise RuntimeError("PostgreSQL smoke test failed")
        created = services.operations.execute(foreman, dict(
            action="new", clientId="isolated", project="Тест", executor="X",
            workItems=[dict(title="A", unit="м", quantity=2, price=5)], due=today_kyiv(),
        ))
        record = services.office.snapshots.build(foreman, [created["id"]])["requests"][0]
        services.operations.execute(pto, dict(
            action="approve", id=record["id"], version=record["version"], amount=10
        ))
        checked = services.requests.get(record["id"])
        if not checked or checked["approved_kop"] != 1000:
            raise RuntimeError("v23 temporary table check failed")
        print("V23 isolated workflow passed", flush=True)
        with closing(sqlite3.connect(":memory:")) as target:
            db.conn.backup(target)
            with closing(connect()) as verify:
                verify.execute("SET search_path=pg_temp")
                verify.execute(PG_DDL.replace("CREATE TABLE", "CREATE TEMP TABLE"))
                with verify.transaction():
                    copy_and_check(target, verify)
        print("Isolated PostgreSQL operations and backup test passed", flush=True)


def upgrade_schema() -> None:
    """Застосовує нові міграції Alembic."""
    command.upgrade(Config(BACKEND_DIR / "alembic.ini"), "head")


def prepare(path: Path) -> None:
    """Готує PostgreSQL: переносить стару SQLite або перевіряє вже створену схему."""
    path.parent.mkdir(parents=True, exist_ok=True)
    marker = path.with_suffix(".postgres-active")
    with closing(connect()) as raw:
        if raw.execute("SELECT to_regclass('budkontrol.migration_state')").fetchone()[0]:
            check = path.with_suffix(".v23-checked")
            if not check.exists():
                smoke()
                check.write_text("ok")
            if not raw.execute("SELECT 1 FROM migration_state WHERE version=1").fetchone():
                raise RuntimeError("Incomplete schema")
        else:
            if marker.exists():
                raise RuntimeError("Expected migrated database. Refusing re-import.")
            smoke()
            if not path.is_file() or path.stat().st_size == 0:
                raise RuntimeError("Original SQLite database not found")
            with closing(sqlite3.connect(path, timeout=30)) as source, raw.transaction():
                raw.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCK_ID,))
                raw.execute("CREATE SCHEMA budkontrol")
                raw.execute(PG_DDL)
                source.execute("BEGIN IMMEDIATE")
                if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or source.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Invalid source database")
                with closing(sqlite3.connect(path.with_suffix(".before-postgres.db"))) as save, closing(sqlite3.connect(path)) as read:
                    read.backup(save)
                    # Додає таблиці, яких ще не було у старій базі.
                    save.executescript(DDL)
                    copy_and_check(save, raw)
                raw.execute("CREATE TABLE migration_state(version INTEGER PRIMARY KEY, migrated_at TIMESTAMPTZ DEFAULT now())")
                raw.execute("INSERT INTO migration_state(version) VALUES(1)")
        marker.write_text("PostgreSQL active. Do not start from the old SQLite file.\n")
        upgrade_schema()
        print("PostgreSQL ready: budkontrol", flush=True)
