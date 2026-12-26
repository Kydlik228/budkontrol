"""Зібраний фронтенд (SITE_DIR). Адреси сторінок існують лише в React, тому для них віддаємо index.html."""
from __future__ import annotations

from pathlib import PurePosixPath

from fastapi import Response
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.types import Scope

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; "
        "script-src 'self' https://telegram.org/js/telegram-web-app.js; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
    ),
}
# Назва файлу в assets/ змінюється разом із вмістом, тому браузер може зберігати його назавжди.
ASSET_CACHE = "public, max-age=31536000, immutable"
NOT_BUILT = (
    "Фронтенд не зібрано.\n\n"
    "Для розробки виконайте в папці frontend/ npm run dev і відкрийте http://localhost:5173.\n"
    "Щоб сайт віддавав цей сервер, виконайте там npm run build.\n"
)


class FrontendFiles(StaticFiles):
    async def check_config(self) -> None:
        """Папки може не бути, доки фронтенд не зібрали. API і бот мають працювати й без неї."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or not self._is_page(path):
                raise
            response = await self._get_index(scope)
        response.headers.update(HEADERS)
        if path.startswith("assets/"):
            response.headers["Cache-Control"] = ASSET_CACHE
        return response

    @staticmethod
    def _is_page(path: str) -> bool:
        parts = PurePosixPath(path).parts
        return parts[:1] != ("api",) and not PurePosixPath(path).suffix

    async def _get_index(self, scope: Scope) -> Response:
        try:
            return await super().get_response("index.html", scope)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            return PlainTextResponse(NOT_BUILT, 503)
