from __future__ import annotations

import secrets
import time
from typing import Any

from app.common.constants import LOCAL_ID_START
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.notifications.messages import request_messages
from app.requests.history.repository import HistoryRepository
from app.requests.requests.repository import RequestRepository
from app.users.users.repository import UserRepository


class NotificationService:
    """Ставить повідомлення в чергу. Доставляє їх Telegram-бот."""

    def __init__(self, db: Database, meta_repo: MetaRepository, user_repo: UserRepository,
                 request_repo: RequestRepository, history_repo: HistoryRepository) -> None:
        self.db = db
        self.meta_repo = meta_repo
        self.user_repo = user_repo
        self.request_repo = request_repo
        self.history_repo = history_repo

    def enqueue(self, uid: int, role: str, text: str, **info: Any) -> None:
        if uid >= LOCAL_ID_START:
            return  # Працівник без Telegram.
        key = f"notice:{time.time_ns()}:{secrets.token_hex(5)}"
        self.meta_repo.put(key, dict(uid=uid, role=role, text=text, **info))

    def notify_request(self, user: dict[str, Any], action: str, request_id: int) -> None:
        # Навчальні дії та перевірки у тимчасових таблицях працівників не турбують.
        if user.get("tester") or self.db.is_training or self.db.path is None:
            return
        found = self.request_repo.get_owner_and_stage(request_id)
        if not found:
            return
        owner, stage = found
        creator = self.history_repo.first_actor(request_id) or "невідомо"
        role, office_text, status_text = request_messages(request_id, action, stage, creator, user)
        if role:
            for uid in self.user_repo.get_active_ids(role):
                self.enqueue(uid, role, office_text)
        if owner and owner != user["tg_id"]:
            self.enqueue(owner, "foreman", status_text, id=request_id, own=True)
