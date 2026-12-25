from __future__ import annotations

from app.core.database import Database


class WebAccessRepository:
    """Одноразові коди та сесії. У базі зберігається лише хеш."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def delete_stale(self, uid: int, now: float) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM web_access WHERE expires<=? OR (uid=? AND kind='code')", (now, uid))

    def add(self, digest: str, uid: int, kind: str, expires: float) -> None:
        with self.db.lock:
            self.db.conn.execute("INSERT INTO web_access VALUES (?,?,?,?)", (digest, uid, kind, expires))

    def get_uid(self, digest: str, kind: str, now: float) -> int | None:
        with self.db.lock:
            row = self.db.conn.execute(
                "SELECT uid FROM web_access WHERE digest=? AND expires>? AND kind=?", (digest, now, kind)
            ).fetchone()
        return row[0] if row else None

    def delete(self, digest: str) -> bool:
        with self.db.lock:
            return bool(self.db.conn.execute("DELETE FROM web_access WHERE digest=?", (digest,)).rowcount)

    def delete_for_user(self, uid: int) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM web_access WHERE uid=?", (uid,))
