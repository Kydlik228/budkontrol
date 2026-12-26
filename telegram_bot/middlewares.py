from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message


class ListedManagerMiddleware(BaseMiddleware):
    """Людина з ADMIN_IDS стає керівником, щойно напише боту."""

    async def __call__(
        self, handler: Callable[[Message, dict[str, Any]], Awaitable[Any]], event: Message, data: dict[str, Any]
    ) -> Any:
        person = event.from_user
        if person:
            await asyncio.to_thread(
                data["services"].users.ensure_listed_manager, person.id, person.username or "", person.full_name
            )
        return await handler(event, data)
