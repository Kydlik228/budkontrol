"""Навчальний режим: хто його бачить."""
from __future__ import annotations

from app.core.config import settings
from app.meta.repository import MetaRepository
from app.users.users.repository import UserRepository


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
