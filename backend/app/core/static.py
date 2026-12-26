from __future__ import annotations

from typing import Any

from fastapi import Response
from fastapi.staticfiles import StaticFiles

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; "
        "script-src 'self' https://telegram.org/js/telegram-web-app.js; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
    ),
}


class FrontendFiles(StaticFiles):
    """Папка з фронтендом (SITE_DIR) із заголовками безпеки."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers.update(HEADERS)
        return response
