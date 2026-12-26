from __future__ import annotations

from app.common.text import esc
from app.core.factories import Services
from telegram_bot import keyboards, texts
from telegram_bot.sender import MessageSender


class AccessHandler:
    """Запит на доступ від нової людини. Розглядає його адміністратор на сайті."""

    def __init__(self, services: Services, sender: MessageSender) -> None:
        self.services = services
        self.sender = sender

    def request(self, uid: int, name: str) -> None:
        # У Telegram ім'я може складатися лише з цифр або емодзі, а ПІБ потребує літер.
        if not any(char.isalpha() for char in name):
            name = f"Без імені {uid}"
        if self.services.auth.get_profile(uid) or not self.services.users.request_access(uid, name):
            self.sender.send(uid, texts.ACCESS_EXISTS)
            return
        for admin in self.services.users.get_active_admin_ids():
            self.sender.send(admin, texts.ACCESS_REQUEST.format(name=esc(name), uid=uid), keyboards.open_app())
        self.sender.send(uid, texts.ACCESS_SENT)
