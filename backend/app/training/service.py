"""Спільний навчальний реєстр training-shared.sqlite."""
from __future__ import annotations

import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.requests.requests.repository import RequestRepository
from app.users.users.repository import UserRepository

SHARED_NAME = "training-shared.sqlite"
CHILD_TABLES = ("work_items", "payments", "reports", "refunds", "attachments", "history")


class TrainingService:
    def __init__(self, db: Database, request_repo: RequestRepository) -> None:
        self.db = db
        self.request_repo = request_repo

    def merge_personal_databases(self) -> None:
        """Один раз переносить старі особисті бази training-<id>.sqlite до спільної."""
        if self.db.path is None:
            return
        with self.db.transaction():
            for path in sorted(self.db.path.parent.glob("training-*.sqlite")):
                key = "merged:" + path.name
                if not path.stem.removeprefix("training-").isdigit() or self._is_merged(key):
                    continue
                count = self._merge_file(path)
                self.db.conn.execute("INSERT INTO meta(key,value) VALUES(?,?)", (key, str(count)))
        total = self.db.conn.execute("SELECT count(*) FROM requests").fetchone()[0]
        print("Shared training requests:", total, flush=True)

    def _is_merged(self, key: str) -> bool:
        return bool(self.db.conn.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone())

    def _insert(self, table: str, record: dict[str, Any]) -> None:
        columns = ",".join(record)
        marks = ",".join("?" for _ in record)
        self.db.conn.execute(f"INSERT INTO {table}({columns}) VALUES({marks})", tuple(record.values()))

    def _exists(self, table: str, row_id: Any) -> bool:
        return bool(self.db.conn.execute(f"SELECT 1 FROM {table} WHERE id=?", (row_id,)).fetchone())

    def _merge_file(self, path: Path) -> int:
        count = 0
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
            source.row_factory = sqlite3.Row
            source.execute("BEGIN")
            for project in source.execute("SELECT name,added_by,created_at FROM projects"):
                self.db.conn.execute(
                    "INSERT INTO projects(name,added_by,created_at) VALUES(?,?,?) ON CONFLICT(name) DO NOTHING",
                    tuple(project),
                )
            for row in source.execute("SELECT * FROM requests ORDER BY id"):
                self._merge_request(source, dict(row))
                count += 1
        return count

    def _merge_request(self, source: sqlite3.Connection, request: dict[str, Any]) -> None:
        old_id = request["id"]
        if self._exists("requests", old_id):
            request["id"] = self.request_repo.next_id()
        self._insert("requests", request)
        report_ids: dict[str, str] = {}
        for table in CHILD_TABLES:
            for row in source.execute(f"SELECT * FROM {table} WHERE request_id=?", (old_id,)):
                child = dict(row)
                child["request_id"] = request["id"]
                child_id = child.pop("id")
                if table == "reports":
                    child["id"] = secrets.token_hex(12) if self._exists("reports", child_id) else child_id
                    report_ids[child_id] = child["id"]
                if table == "attachments" and child["report_id"]:
                    child["report_id"] = report_ids[child["report_id"]]
                self._insert(table, child)
        if old_id != request["id"]:
            self.request_repo.history.add(
                request["id"], "Система", "manager", f"Об’єднання тестових заявок: попередній №{old_id}"
            )


def resolve_tester(meta_repo: MetaRepository, user_repo: UserRepository) -> None:
    """Знаходить тестувальника за BK_TEST_NAME і запам'ятовує його ID."""
    name = settings.TEST_NAME.casefold()
    if not name or settings.TEST_TG_ID:
        return
    key = "training_uid:" + name
    uid = meta_repo.get_text(key)
    if uid is None:
        matches = [u for u in user_repo.get_all(only_active=False) if u["full_name"].strip().casefold() == name]
        suitable = len(matches) == 1 and matches[0]["active"] and matches[0]["role"] not in ("pending", "blocked")
        meta_repo.add_text(key, str(matches[0]["tg_id"]) if suitable else "")
        # Інший процес міг записати значення раніше.
        uid = meta_repo.get_text(key) or ""
    settings.TEST_TG_ID = uid
    print("Training account:", "matched" if uid else "no unique active match", flush=True)
