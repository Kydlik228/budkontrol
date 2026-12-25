"""Спільне для маршрутів: формат відповідей і читання JSON з обмеженням розміру."""
from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from app.common.errors import AppError


class NoStoreJSONResponse(JSONResponse):
    """Дані кабінету не можна кешувати ні браузеру, ні проксі."""

    def init_headers(self, headers: Any = None) -> None:
        super().init_headers(headers)
        self.headers.setdefault("Cache-Control", "no-store")


class JSONBody:
    """Залежність: читає тіло запиту не далі max_size байтів і повертає об'єкт JSON."""

    def __init__(self, max_size: int, error: str = "Перевірте дані", *, status: int = 400,
                 size_error: str = "Завеликий запит", size_status: int | None = None) -> None:
        self.max_size = max_size
        self.error = error
        self.status = status
        self.size_error = size_error
        self.size_status = size_status or status

    async def __call__(self, request: Request) -> dict[str, Any]:
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > self.max_size:
                raise AppError(self.size_error, self.size_status)
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise AppError(self.error, self.status)
        return data


@contextmanager
def bad_request_errors() -> Iterator[None]:
    """Помилки в даних користувача стають відповіддю 400 замість 500."""
    try:
        yield
    except AppError:
        raise
    except (ValueError, KeyError, AttributeError, TypeError, ArithmeticError) as exc:
        raise AppError(str(exc)[:180]) from exc
