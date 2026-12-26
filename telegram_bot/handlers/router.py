"""Визначає, який обробник відповідає на повідомлення або кнопку."""
from __future__ import annotations

from typing import Any

from app.core.factories import Services
from telegram_bot import keyboards, texts
from telegram_bot.handlers.access import AccessHandler
from telegram_bot.handlers.menu import MenuHandler
from telegram_bot.sender import MessageSender

# Клавіатура попередньої версії ще може бути відкрита в чатах адміністраторів.
OLD_STAFF_BUTTONS = {"👥 Працівники та ролі", "＋ Додати працівника", "👤 Моя роль", "🛡 Відновити адміна"}


def full_name(person: dict[str, Any]) -> str:
    parts = (person.get("first_name"), person.get("last_name"))
    return " ".join(part for part in parts if part)[:100]


def is_private(chat: dict[str, Any], uid: int | None) -> bool:
    return bool(uid) and chat.get("type") == "private" and chat.get("id") == uid


class Router:
    def __init__(self, services: Services, sender: MessageSender) -> None:
        self.services = services
        self.sender = sender
        self.menu = MenuHandler(services, sender)
        self.access = AccessHandler(services, sender)

    def process(self, update: dict[str, Any]) -> None:
        if "callback_query" in update:
            self.on_callback(update["callback_query"])
        elif "message" in update:
            self.on_message(update["message"])

    def on_message(self, message: dict[str, Any]) -> None:
        person = message.get("from", {})
        uid = person.get("id")
        if not is_private(message.get("chat", {}), uid):
            return
        username = person.get("username") or ""
        self.services.users.ensure_listed_manager(uid, username, full_name(person) or username or str(uid))

        text = (message.get("text") or "").strip()
        command = text.split(maxsplit=1)[0] if text else ""
        if command == "/id":
            self.menu.show_id(uid)
        elif text in OLD_STAFF_BUTTONS or command in ("/user", "/admin"):
            self.sender.send(uid, texts.STAFF_MOVED, keyboards.REMOVE_KEYBOARD)
        else:
            self.menu.show_home(uid)

    def on_callback(self, callback: dict[str, Any]) -> None:
        person = callback.get("from", {})
        uid = person.get("id")
        if not is_private(callback.get("message", {}).get("chat", {}), uid):
            return
        self.sender.answer_callback(callback["id"])
        if callback.get("data") == "apply":
            self.access.request(uid, full_name(person))
        else:
            self.menu.show_home(uid)
