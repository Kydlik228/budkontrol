from __future__ import annotations

import json
from typing import Any

from app.common.dates import now_utc_iso
from app.core.database import Database


class UserStateRepository:
    """Кроки діалогів Telegram-бота."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, tg_id: int) -> dict[str, Any] | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT * FROM user_states WHERE tg_id=?", (tg_id,)).fetchone()
        if not row:
            return None
        return {"flow": row["flow"], "step": row["step"], "data": json.loads(row["data_json"])}

    def set(self, tg_id: int, flow: str, step: str, data: dict[str, Any]) -> None:
        with self.db.lock:
            self.db.conn.execute(
                """INSERT INTO user_states(tg_id, flow, step, data_json, updated_at)
                   VALUES(?, ?, ?, ?, ?)
                   ON CONFLICT(tg_id) DO UPDATE SET
                     flow=excluded.flow, step=excluded.step,
                     data_json=excluded.data_json, updated_at=excluded.updated_at""",
                (tg_id, flow, step, json.dumps(data, ensure_ascii=False), now_utc_iso()),
            )

    def clear(self, tg_id: int) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM user_states WHERE tg_id=?", (tg_id,))
