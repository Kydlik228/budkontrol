from __future__ import annotations

from backend import operations
from backend import settings
from backend.domain import (
    norm_uk,
    now_utc_iso,
)
from backend.exports import ExportRepository
from backend.requests import RequestRepository
from backend.settings import (
    BACKUPS_DIR,
    DATA_DIR,
    DEFAULT_PROJECTS,
    ROLE_LABELS,
    UPLOADS_DIR,
    temporary_admin,
    web_digest,
)
from pathlib import Path
from typing import Any
import json
import re
import secrets
import sqlite3
import threading
import time


class Database(RequestRepository, ExportRepository):
    def __init__(self, path: Path, *, training=False) -> None:
        self.path = path
        self.lock = threading.RLock()
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        from backend.storage import open_database, open_sqlite
        self.conn = open_sqlite(path) if training else open_database(path)
        self._init_schema()

    def training_db(self):
        with self.lock:
            if not hasattr(self, "_training"):
                shared = Database(self.path.parent / "training-shared.sqlite", training=True)
                shared.merge_training()
                self._training = shared
            return self._training

    def merge_training(self):
        # Both processes serialize the one-time import on the shared volume.
        from contextlib import closing
        self._begin()
        try:
            for path in sorted(self.path.parent.glob("training-*.sqlite")):
                if not path.stem[9:].isdigit():
                    continue
                key = "merged:" + path.name
                if self.conn.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone():
                    continue
                with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as src:
                    src.row_factory = sqlite3.Row
                    src.execute("BEGIN")
                    for project in src.execute("SELECT name,added_by,created_at FROM projects"):
                        self.conn.execute("INSERT INTO projects(name,added_by,created_at) VALUES(?,?,?) ON CONFLICT(name) DO NOTHING", tuple(project))
                    def insert(table, record):
                        names = ",".join(record)
                        marks = ",".join("?" for _ in record)
                        self.conn.execute(f"INSERT INTO {table}({names}) VALUES({marks})", tuple(record.values()))
                    count = 0
                    for row in src.execute("SELECT * FROM requests ORDER BY id"):
                        req = dict(row)
                        old = req["id"]
                        if self.conn.execute("SELECT 1 FROM requests WHERE id=?", (old,)).fetchone():
                            req["id"] = self._next_req_id_tx()
                        insert("requests", req)
                        report_ids = {}
                        for table in ("work_items", "payments", "reports", "refunds", "attachments", "history"):
                            for item in src.execute(f"SELECT * FROM {table} WHERE request_id=?", (old,)):
                                child = dict(item)
                                child["request_id"] = req["id"]
                                pk = child.pop("id")
                                if table == "reports":
                                    child["id"] = secrets.token_hex(12) if self.conn.execute("SELECT 1 FROM reports WHERE id=?", (pk,)).fetchone() else pk
                                    report_ids[pk] = child["id"]
                                if table == "attachments" and child["report_id"]:
                                    child["report_id"] = report_ids[child["report_id"]]
                                insert(table, child)
                        if old != req["id"]:
                            self._add_history_tx(req["id"], "Система", "manager", f"Об’єднання тестових заявок: попередній №{old}")
                        count += 1
                    self.conn.execute("INSERT INTO meta(key,value) VALUES(?,?)", (key, str(count)))
            self._commit()
        except Exception:
            self.conn.rollback()
            raise
        print("Shared training requests:", self.conn.execute("SELECT count(*) FROM requests").fetchone()[0], flush=True)

    def web_token(self, uid, kind="code"):
        with self.lock:
            value = secrets.token_hex(8 if kind == "code" else 32)
            self.conn.execute("DELETE FROM web_access WHERE expires<=? OR (uid=? AND kind='code')", (time.time(), uid))
            until = time.time()+(300 if kind == "code" else 28800)
            if temporary_admin(uid):
                until = min(until, settings.TEMP_ADMIN_END)
            self.conn.execute("INSERT INTO web_access VALUES (?,?,?,?)", (web_digest(value), uid, kind, until))
            return value

    def web_user(self, token, exchange=False):
        with self.lock:
            digest = web_digest(token)
            row = self.conn.execute("SELECT uid FROM web_access WHERE digest=? AND expires>? AND kind=?", (digest, time.time(), "code" if exchange else "session")).fetchone()
            if not row:
                return None
            if exchange and (not self.conn.execute('DELETE FROM web_access WHERE digest=?', (digest,)).rowcount):
                return None
            return self.login_profile(row[0])

    def login_profile(self, tid):
        user = self.get_user(tid)
        uid = str(tid)
        if temporary_admin(tid) and user and user["active"] and user["role"] == "pending":
            return dict(user, training_only=True)
        if (uid in settings.TRAINING_ACCOUNTS or uid in settings.OFFICE_ADMINS) and (not user or (user["active"] and user["role"] == "pending")):
            return dict(tg_id=tid, full_name=settings.OFFICE_ADMINS.get(uid) or settings.TRAINING_ACCOUNTS[uid], training_only=True)
        return user if user and user["active"] and user["role"] in ROLE_LABELS and user["role"] not in ("pending", "blocked") else None


    def _init_schema(self) -> None:
        cur = self.conn.execute("SELECT COUNT(*) FROM projects")
        if cur.fetchone()[0] == 0:
            for name in DEFAULT_PROJECTS:
                self.conn.execute(
                    "INSERT INTO projects(name, added_by, created_at) VALUES(?, ?, ?) ON CONFLICT DO NOTHING",
                    (name, "Стартові об’єкти", None),
                )
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES('next_request_id', '1047') ON CONFLICT DO NOTHING"
        )

    def _begin(self) -> None:
        if hasattr(self.conn, "begin_write"):
            self.conn.begin_write()
        else:
            self.conn.execute("BEGIN IMMEDIATE")

    def _commit(self) -> None:
        self.conn.execute("COMMIT")

    def _rollback(self) -> None:
        try:
            self.conn.rollback()
        except sqlite3.Error:
            pass

    def close(self) -> None:
        with self.lock:
            self.conn.close()

    # -- Користувачі --------------------------------------------------------

    def get_user(self, tg_id: int) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
            return dict(row) if row else None

    def upsert_user(
        self,
        tg_id: int,
        username: str,
        full_name: str,
        role: str,
        engineer: str = "",
        requested_role: str = "",
        active: int = 1,
    ) -> dict[str, Any]:
        with self.lock:
            now = now_utc_iso()
            existing = self.conn.execute("SELECT tg_id FROM users WHERE tg_id=?", (tg_id,)).fetchone()
            if existing:
                self.conn.execute(
                    """UPDATE users
                       SET username=?, full_name=?, role=?, engineer=?, requested_role=?, active=?
                       WHERE tg_id=?""",
                    (username or "", full_name, role, engineer, requested_role, active, tg_id),
                )
            else:
                self.conn.execute(
                    """INSERT INTO users(tg_id, username, full_name, role, engineer, requested_role, created_at, active)
                       VALUES(?, ?, ?, ?, ?, ?, ?, ?)""",
                    (tg_id, username or "", full_name, role, engineer, requested_role, now, active),
                )
            return dict(self.conn.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone())

    def list_users(self, role: str | None = None, only_active: bool = True) -> list[dict[str, Any]]:
        with self.lock:
            q = "SELECT * FROM users WHERE 1=1"
            params: list[Any] = []
            if only_active:
                q += " AND active=1"
            if role:
                q += " AND role=?"
                params.append(role)
            q += " ORDER BY CASE role WHEN 'pending' THEN 0 WHEN 'manager' THEN 1 WHEN 'pto' THEN 2 WHEN 'accountant' THEN 3 WHEN 'engineerS' THEN 4 WHEN 'engineerO' THEN 5 WHEN 'foreman' THEN 6 ELSE 7 END, full_name"
            return [dict(r) for r in self.conn.execute(q, params).fetchall()]

    def has_manager(self) -> bool:
        with self.lock:
            row = self.conn.execute(
                "SELECT 1 FROM users WHERE role='manager' AND active=1 LIMIT 1"
            ).fetchone()
            return bool(row)

    def notify_targets(self, roles: set[str], engineer: str = "", exclude_id: int | None = None) -> list[int]:
        with self.lock:
            ids: set[int] = set()
            for u in self.conn.execute("SELECT tg_id, role FROM users WHERE active=1").fetchall():
                tid, r = int(u["tg_id"]), u["role"]
                if exclude_id is not None and tid == exclude_id:
                    continue
                if r in roles:
                    ids.add(tid)
                elif engineer == "Саша" and r == "engineerS" and "engineer" in roles:
                    ids.add(tid)
                elif engineer == "Олег" and r == "engineerO" and "engineer" in roles:
                    ids.add(tid)
            return sorted(ids)

    # -- FSM-стан у БД ------------------------------------------------------

    def get_state(self, tg_id: int) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM user_states WHERE tg_id=?", (tg_id,)).fetchone()
            if not row:
                return None
            return {
                "flow": row["flow"],
                "step": row["step"],
                "data": json.loads(row["data_json"]),
            }

    def set_state(self, tg_id: int, flow: str, step: str, data: dict[str, Any]) -> None:
        with self.lock:
            self.conn.execute(
                """INSERT INTO user_states(tg_id, flow, step, data_json, updated_at)
                   VALUES(?, ?, ?, ?, ?)
                   ON CONFLICT(tg_id) DO UPDATE SET
                     flow=excluded.flow, step=excluded.step,
                     data_json=excluded.data_json, updated_at=excluded.updated_at""",
                (tg_id, flow, step, json.dumps(data, ensure_ascii=False), now_utc_iso()),
            )

    def clear_state(self, tg_id: int) -> None:
        with self.lock:
            self.conn.execute("DELETE FROM user_states WHERE tg_id=?", (tg_id,))

    # -- Об’єкти ------------------------------------------------------------

    def list_projects(self) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r, engineer=operations.team(self, r["name"])) for r in self.conn.execute("SELECT * FROM projects ORDER BY id").fetchall()]

    def get_project_by_id(self, pid: int) -> dict[str, Any] | None:
        with self.lock:
            r = self.conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
            return dict(r) if r else None

    def add_project(self, name: str, added_by: str) -> dict[str, Any]:
        clean = re.sub(r"\s+", " ", (name or "").strip())
        if not clean or len(clean) > 160:
            raise ValueError("Вкажіть назву об’єкта (до 160 символів).")
        with self.lock:
            for p in self.conn.execute("SELECT name FROM projects").fetchall():
                if norm_uk(p["name"]) == norm_uk(clean):
                    raise ValueError("Об’єкт з такою назвою вже існує.")
            now = now_utc_iso()
            cur = self.conn.execute(
                "INSERT INTO projects(name, added_by, created_at) VALUES(?, ?, ?) RETURNING id",
                (clean, added_by, now),
            )
            return dict(self.conn.execute("SELECT * FROM projects WHERE id=?", (cur.fetchone()[0],)).fetchone())
