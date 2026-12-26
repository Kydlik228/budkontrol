from __future__ import annotations

import json
from typing import Any

from app.core.database import Database


class TwoFactorRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, uid: int) -> dict[str, Any] | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT * FROM two_factor WHERE uid=%s", (uid,)).fetchone()
        return dict(row, recovery=json.loads(row["recovery"])) if row else None

    def get_enabled_ids(self) -> set[int]:
        with self.db.lock:
            return {row[0] for row in self.db.conn.execute("SELECT uid FROM two_factor WHERE secret<>''").fetchall()}

    def save_pending(self, uid: int, secret: str) -> None:
        with self.db.lock:
            self.db.conn.execute(
                "INSERT INTO two_factor(uid, pending_secret) VALUES(%s,%s)"
                " ON CONFLICT(uid) DO UPDATE SET pending_secret=excluded.pending_secret",
                (uid, secret),
            )

    def enable(self, uid: int, step: int, recovery: list[str]) -> None:
        with self.db.lock:
            self.db.conn.execute(
                "UPDATE two_factor SET secret=pending_secret, pending_secret='', last_step=%s, recovery=%s WHERE uid=%s",
                (step, json.dumps(recovery), uid),
            )

    def set_last_step(self, uid: int, step: int) -> None:
        with self.db.lock:
            self.db.conn.execute("UPDATE two_factor SET last_step=%s WHERE uid=%s", (step, uid))

    def set_recovery(self, uid: int, recovery: list[str]) -> None:
        with self.db.lock:
            self.db.conn.execute("UPDATE two_factor SET recovery=%s WHERE uid=%s", (json.dumps(recovery), uid))

    def delete(self, uid: int) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM two_factor WHERE uid=%s", (uid,))
