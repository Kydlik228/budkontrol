from __future__ import annotations

import time
from typing import Any

from app.common.errors import ForbiddenError
from app.core.config import settings


def is_temporary_admin(tg_id: int | str) -> bool:
    configured = settings.TEMP_ADMIN_ID
    return configured.isdigit() and str(tg_id) == configured and time.time() < settings.TEMP_ADMIN_END


def is_office_admin(tg_id: int | str) -> bool:
    uid = str(tg_id)
    primary = uid == settings.TEST_TG_ID and "primary" in settings.OFFICE_ADMINS
    return is_temporary_admin(tg_id) or uid in settings.OFFICE_ADMINS or primary


def office_admin_ids() -> list[tuple[str, str]]:
    """Пари (Telegram ID, ПІБ). Ключ primary означає TEST_TG_ID."""
    return [
        (settings.TEST_TG_ID if key == "primary" else key, name)
        for key, name in settings.OFFICE_ADMINS.items()
    ]


def ensure_can_change(user: dict[str, Any]) -> None:
    if user["role"] == "administrator" and (not user.get("office_admin") or user.get("tester")):
        raise ForbiddenError("Немає доступу")
