from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from app.common.constants import ROLE_LABELS
from app.core.factories import Services
from telegram_bot import keyboards, texts

# Клавіатура попередньої версії ще може бути відкрита в чатах адміністраторів.
OLD_STAFF_BUTTONS = {"👥 Працівники та ролі", "＋ Додати працівника", "👤 Моя роль", "🛡 Відновити адміна"}

router = Router(name="menu")
router.message.filter(F.chat.type == ChatType.PRIVATE)
router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)


@router.message(Command("id"))
async def show_id(message: Message) -> None:
    await message.answer(texts.MY_ID.format(uid=message.chat.id))


@router.message(Command("user", "admin"))
@router.message(F.text.in_(OLD_STAFF_BUTTONS))
async def staff_moved(message: Message) -> None:
    await message.answer(texts.STAFF_MOVED, reply_markup=ReplyKeyboardRemove())


@router.message()
async def show_home(message: Message, services: Services) -> None:
    await send_home(message, message.chat.id, services)


@router.callback_query()
async def show_home_by_button(callback: CallbackQuery, services: Services) -> None:
    await send_home(callback.message, callback.from_user.id, services)
    await callback.answer()


async def send_home(message: Message, uid: int, services: Services) -> None:
    title = await asyncio.to_thread(get_title, services, uid)
    text = texts.HOME.format(title=title or "Немає доступу", uid=uid)
    await message.answer(text, reply_markup=keyboards.home(can_request_access=title is None))


def get_title(services: Services, uid: int) -> str | None:
    """Роль людини або None, якщо доступу немає."""
    if services.users.is_active_admin(uid):
        return "Адміністратор"
    profile = services.auth.get_profile(uid)
    if not profile:
        return None
    return "Тестер" if profile.get("training_only") else ROLE_LABELS[profile["role"]]
