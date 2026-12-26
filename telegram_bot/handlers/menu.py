from __future__ import annotations

from app.common.constants import ROLE_LABELS
from app.core.factories import Services
from telegram_bot import keyboards, texts
from telegram_bot.sender import MessageSender


class MenuHandler:
    def __init__(self, services: Services, sender: MessageSender) -> None:
        self.services = services
        self.sender = sender

    def show_home(self, uid: int) -> None:
        title = self._title(uid)
        text = texts.HOME.format(title=title or "Немає доступу", uid=uid)
        self.sender.send(uid, text, keyboards.home(can_request_access=title is None))

    def show_id(self, uid: int) -> None:
        self.sender.send(uid, texts.MY_ID.format(uid=uid))

    def _title(self, uid: int) -> str | None:
        """Роль людини або None, якщо доступу немає."""
        if self.services.users.is_active_admin(uid):
            return "Адміністратор"
        profile = self.services.auth.get_profile(uid)
        if not profile:
            return None
        return "Тестер" if profile.get("training_only") else ROLE_LABELS[profile["role"]]
