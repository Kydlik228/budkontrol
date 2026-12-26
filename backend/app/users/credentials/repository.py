from __future__ import annotations

from typing import Any

from app.common.dates import now_utc_iso
from app.core.database import Database


class CredentialsRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, uid: int) -> dict[str, Any] | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT * FROM credentials WHERE uid=%s", (uid,)).fetchone()
        return dict(row) if row else None

    def get_by_login(self, login: str) -> dict[str, Any] | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT * FROM credentials WHERE login=%s", (login,)).fetchone()
        return dict(row) if row else None

    def get_logins(self) -> dict[int, str]:
        with self.db.lock:
            return {row[0]: row[1] for row in self.db.conn.execute("SELECT uid, login FROM credentials").fetchall()}

    def save(self, uid: int, login: str, password_hash: str, must_change: bool) -> None:
        with self.db.lock:
            self.db.conn.execute(
                """INSERT INTO credentials(uid, login, password_hash, must_change, updated_at) VALUES(%s,%s,%s,%s,%s)
                   ON CONFLICT(uid) DO UPDATE SET login=excluded.login, password_hash=excluded.password_hash,
                     must_change=excluded.must_change, updated_at=excluded.updated_at""",
                (uid, login, password_hash, int(must_change), now_utc_iso()),
            )
