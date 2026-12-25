"""One backend for both entry points. SQLite is retained as a portable backup format."""
import os
import sqlite3
import threading
from pathlib import Path
from contextlib import closing

DDL = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
PG_DDL = (DDL.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
          .replace(" INTEGER", " BIGINT").replace(" REAL", " DOUBLE PRECISION"))
TABLES = "meta users projects requests work_items payments reports refunds attachments history user_states web_access".split()
SERIALS = "projects work_items payments refunds attachments history".split()
LOCK = 46127521


class Record(dict):
    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


def records(cursor):
    names = [col.name for col in cursor.description or ()]
    return lambda values: Record(zip(names, values))


def connect():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True,
                           connect_timeout=12, row_factory=records,
                           application_name="budkontrol", prepare_threshold=None,
                           options="-c search_path=budkontrol -c statement_timeout=60000")


def rows(conn, name):
    return [tuple(r.values()) for r in conn.execute(f'SELECT * FROM "{name}" ORDER BY 1')]


def copy_and_check(source, dest):
    """Fixed table names only. Check every field including IDs and monetary values."""
    for name in TABLES:
        values = source.execute(f'SELECT * FROM "{name}" ORDER BY 1').fetchall()
        if values:
            marks = ",".join(["%s"] * len(values[0]))
            with dest.cursor() as cur:
                cur.executemany(f'INSERT INTO "{name}" VALUES ({marks})', values)
        # Compare as sets with a primary key, independent of server collation.
        if set(rows(dest, name)) != set(values):
            raise RuntimeError(f"Migration verification failed for {name}")
        if name in SERIALS and values:
            dest.execute("SELECT setval(pg_get_serial_sequence(%s, 'id'), %s)",
                         (name, max(v[0] for v in values)))
    print("Verified all 12 tables against SQLite", flush=True)


class Postgres:
    engine = "postgresql"

    def __init__(self, raw=None):
        self.raw = raw or connect()
        self.writing = False

    def execute(self, sql, args=()):
        if self.raw.closed:
            if self.writing:
                raise RuntimeError("Transaction interrupted")
            self.raw = connect()
        if sql == "BEGIN":
            sql = "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"
        result = self.raw.execute(sql.replace("?", "%s"), tuple(args) or None)
        if sql in ("ROLLBACK", "COMMIT"):
            self.writing = False
        return result

    def begin_write(self):
        self.execute("BEGIN READ WRITE")
        self.writing = True
        try:
            self.execute("SELECT pg_advisory_xact_lock(?)", (LOCK,))
        except Exception:
            self.rollback()
            raise

    def rollback(self):
        self.writing = False
        if not self.raw.closed:
            self.raw.execute("ROLLBACK")

    def close(self):
        self.raw.close()

    def backup(self, dest):
        dest.executescript(DDL)
        with self.raw.transaction(), dest:
            self.raw.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            for name in TABLES:
                values = rows(self.raw, name)
                if values:
                    marks = ",".join(["?"] * len(values[0]))
                    dest.executemany(f'INSERT INTO "{name}" VALUES ({marks})', values)
                if dest.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] != len(values):
                    raise RuntimeError("Incomplete backup")
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or dest.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Backup validation failed")


def open_database(path):
    if os.getenv("DATABASE_URL") or os.getenv("BK_STORAGE") == "postgres":
        db = Postgres()
        if not db.execute("SELECT 1 FROM migration_state WHERE version=1").fetchone():
            raise RuntimeError("Run run_all.py to migrate first")
        return db
    if path.with_suffix(".postgres-active").exists():
        raise RuntimeError("PostgreSQL required. Refusing stale SQLite fallback.")
    return open_sqlite(path)


def open_sqlite(path):
    db = sqlite3.connect(str(path), check_same_thread=False, timeout=30, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;"+DDL)
    return db


def smoke():
    # A separate session with temporary tables only, discarded on close.
    from backend.database import Database
    from backend.domain import today_kyiv
    with closing(connect()) as raw:
        raw.execute("SET search_path=pg_temp")
        raw.execute(PG_DDL.replace("CREATE TABLE", "CREATE TEMP TABLE"))
        db = Database.__new__(Database)
        db.lock = threading.RLock()
        db.conn = Postgres(raw)
        db._init_schema()
        user = db.upsert_user(6000000001, "", "Тест", "foreman", "Саша")
        db.add_project("Тест", "Тест")
        req = db.create_request(user, "Тест", "X", [dict(title="A", unit="м", quantity=2, price_kop=150)])
        rid = req["id"]
        db.approve_request(rid, dict(user, role="pto"), 300)
        db.add_payment(rid, dict(user, role="accountant"), 100, "Готівка")
        _, rep = db.create_report(rid, user, 100, "", [])
        db.review_report(rid, rep, dict(user, role="pto"), True)
        if db.get_request(rid)["reported_kop"] != 100 or not db.web_user(db.web_token(user["tg_id"]), True):
            raise RuntimeError("PostgreSQL smoke test failed")
        from backend import operations
        created = operations.transact(db, user, dict(action="new", clientId="isolated", project="Тест", executor="X",
            workItems=[dict(title="A", unit="м", quantity=2, price=5)], due=today_kyiv()))
        record = db.build_snapshot(user, [created["id"]])["requests"][0]
        operations.transact(db, dict(user, role="pto"), dict(action="approve", id=record["id"], version=record["version"], amount=10))
        if db.get_request(record["id"])["approved_kop"] != 1000:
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


def prepare(path):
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
                raw.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
                raw.execute("CREATE SCHEMA budkontrol")
                raw.execute(PG_DDL)
                source.execute("BEGIN IMMEDIATE")
                if source.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or source.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Invalid source database")
                with closing(sqlite3.connect(path.with_suffix(".before-postgres.db"))) as save, closing(sqlite3.connect(path)) as read:
                    read.backup(save)
                    copy_and_check(save, raw)
                raw.execute("CREATE TABLE migration_state(version INTEGER PRIMARY KEY, migrated_at TIMESTAMPTZ DEFAULT now())")
                raw.execute("INSERT INTO migration_state(version) VALUES(1)")
        marker.write_text("PostgreSQL active. Do not start from the old SQLite file.\n")
        print("PostgreSQL ready: budkontrol", flush=True)
