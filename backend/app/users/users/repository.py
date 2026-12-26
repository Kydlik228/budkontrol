from __future__ import annotations

from typing import Any

from app.common.constants import LOCAL_ID_START
from app.common.dates import now_utc_iso
from app.core.database import Database


class UserRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, tg_id: int) -> dict[str, Any] | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT * FROM users WHERE tg_id=%s", (tg_id,)).fetchone()
        return dict(row) if row else None

    def get_all(self, role: str | None = None, only_active: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM users WHERE 1=1"
        params: list[Any] = []
        if only_active:
            sql += " AND active=1"
        if role:
            sql += " AND role=%s"
            params.append(role)
        sql += (
            " ORDER BY CASE role WHEN 'pending' THEN 0 WHEN 'manager' THEN 1 WHEN 'pto' THEN 2"
            " WHEN 'accountant' THEN 3 WHEN 'engineerS' THEN 4 WHEN 'engineerO' THEN 5"
            " WHEN 'foreman' THEN 6 ELSE 7 END, full_name"
        )
        with self.db.lock:
            return [dict(row) for row in self.db.conn.execute(sql, params).fetchall()]

    def get_active_ids(self, role: str) -> list[int]:
        with self.db.lock:
            rows = self.db.conn.execute("SELECT tg_id FROM users WHERE active=1 AND role=%s", (role,)).fetchall()
        return sorted(int(row[0]) for row in rows)

    def upsert(self, tg_id: int, username: str, full_name: str, role: str, engineer: str = "",
               requested_role: str = "", active: int = 1) -> dict[str, Any]:
        with self.db.lock:
            row = self.db.conn.execute(
                """INSERT INTO users(tg_id, username, full_name, role, engineer, requested_role, created_at, active)
                   VALUES(%s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT(tg_id) DO UPDATE SET
                     username=excluded.username, full_name=excluded.full_name, role=excluded.role,
                     engineer=excluded.engineer, requested_role=excluded.requested_role, active=excluded.active
                   RETURNING *""",
                (tg_id, username or "", full_name, role, engineer, requested_role, now_utc_iso(), active),
            ).fetchone()
            return dict(row)

    def next_local_id(self) -> int:
        """Номер для працівника, який не користується Telegram."""
        with self.db.lock:
            row = self.db.conn.execute(
                "SELECT MAX(tg_id) FROM users WHERE tg_id>=%s", (LOCAL_ID_START,)
            ).fetchone()
        return (row[0] or LOCAL_ID_START) + 1

    def add_pending(self, tg_id: int, full_name: str) -> bool:
        with self.db.lock:
            return bool(self.db.conn.execute(
                "INSERT INTO users(tg_id,full_name,role,created_at) VALUES(%s,%s,'pending',%s)"
                " ON CONFLICT(tg_id) DO NOTHING",
                (tg_id, full_name, now_utc_iso()),
            ).rowcount)

    def update_if_unchanged(self, tg_id: int, values: dict[str, Any], expected: dict[str, Any]) -> bool:
        """Оновлює профіль, якщо його ще не змінив інший адміністратор."""
        assignments = ",".join(f"{name}=%s" for name in values)
        conditions = " AND ".join(f"{name}=%s" for name in expected)
        with self.db.lock:
            return self.db.conn.execute(
                f"UPDATE users SET {assignments} WHERE tg_id=%s AND {conditions}",
                (*values.values(), tg_id, *expected.values()),
            ).rowcount == 1
