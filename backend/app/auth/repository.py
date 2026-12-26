from __future__ import annotations

from app.core.database import Database


class WebAccessRepository:
    """Сесії, кроки входу та запам'ятовані пристрої. У базі зберігається лише хеш."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def delete_expired(self, now: float) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM web_access WHERE expires<=%s", (int(now),))

    def add(self, digest: str, uid: int, kind: str, expires: float) -> None:
        with self.db.lock:
            self.db.conn.execute("INSERT INTO web_access VALUES (%s,%s,%s,%s)", (digest, uid, kind, int(expires)))

    def get_uid(self, digest: str, kind: str, now: float) -> int | None:
        with self.db.lock:
            row = self.db.conn.execute(
                "SELECT uid FROM web_access WHERE digest=%s AND expires>%s AND kind=%s", (digest, now, kind)
            ).fetchone()
        return row[0] if row else None

    def delete(self, digest: str) -> bool:
        with self.db.lock:
            return bool(self.db.conn.execute("DELETE FROM web_access WHERE digest=%s", (digest,)).rowcount)

    def delete_for_user(self, uid: int) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM web_access WHERE uid=%s", (uid,))


class LoginAttemptRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, key: str, now: float, expires: float) -> int:
        """Додає спробу й повертає їхню кількість від початку проміжку."""
        with self.db.lock:
            self.db.conn.execute("DELETE FROM login_attempts WHERE expires<=%s", (int(now),))
            return self.db.conn.execute(
                "INSERT INTO login_attempts(key, attempts, expires) VALUES(%s,1,%s)"
                " ON CONFLICT(key) DO UPDATE SET attempts=login_attempts.attempts+1 RETURNING attempts",
                (key, int(expires)),
            ).fetchone()[0]

    def delete(self, key: str) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM login_attempts WHERE key=%s", (key,))
