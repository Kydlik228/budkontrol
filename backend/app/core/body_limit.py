from __future__ import annotations

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.http import NoStoreJSONResponse


class BodySizeLimit:
    """Відхиляє завеликі тіла запитів до того, як FastAPI прочитає їх у пам'ять.

    Потрібне адресам, доступним без входу. Маршрути з файлами мають власний ліміт у JSONBody.
    """

    def __init__(self, app: ASGIApp, prefixes: tuple[str, ...], max_size: int = 65535) -> None:
        self.app = app
        self.prefixes = prefixes
        self.max_size = max_size

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"].startswith(self.prefixes):
            size = dict(scope["headers"]).get(b"content-length", b"")
            # Без Content-Length розмір наперед невідомий, браузери завжди його надсилають.
            if not size.isdigit() or int(size) > self.max_size:
                await NoStoreJSONResponse({"error": "Завеликий запит"}, 413)(scope, receive, send)
                return
        await self.app(scope, receive, send)
