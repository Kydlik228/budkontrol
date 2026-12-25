"""Невеликий HTTP-шар до переходу на FastAPI. Router навмисно схожий на APIRouter."""
from __future__ import annotations

import json
import urllib.parse
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler
from typing import Any, BinaryIO

from app.common.errors import AppError
from app.core.logging import log


@dataclass
class Response:
    body: bytes
    status: int = 200
    content_type: str = "application/octet-stream"
    headers: dict[str, str] = field(default_factory=dict)


class JSONResponse(Response):
    def __init__(self, payload: Any, status: int = 200, *, headers: dict[str, str] | None = None,
                 indent: int | None = None) -> None:
        super().__init__(
            json.dumps(payload, ensure_ascii=False, indent=indent).encode("utf-8"),
            status,
            "application/json; charset=utf-8",
            {"Cache-Control": "no-store", **(headers or {})},
        )


@dataclass
class HTTPRequest:
    path: str
    query: dict[str, list[str]]
    headers: Mapping[str, str]
    stream: BinaryIO

    @property
    def content_length(self) -> int:
        return int(self.headers.get("Content-Length") or 0)

    def json(self) -> Any:
        return json.loads(self.stream.read(self.content_length))

    def json_object(self, max_size: int, size_error: str, type_error: str) -> dict[str, Any]:
        if not 0 < self.content_length <= max_size:
            raise ValueError(size_error)
        data = self.json()
        if not isinstance(data, dict):
            raise ValueError(type_error)
        return data


Endpoint = Callable[[HTTPRequest], Response]


class Router:
    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], Endpoint] = {}

    def _add(self, method: str, path: str) -> Callable[[Endpoint], Endpoint]:
        def register(endpoint: Endpoint) -> Endpoint:
            if (method, path) in self.routes:
                raise RuntimeError(f"Маршрут {method} {path} уже існує")
            self.routes[method, path] = endpoint
            return endpoint
        return register

    def get(self, path: str) -> Callable[[Endpoint], Endpoint]:
        return self._add("GET", path)

    def post(self, path: str) -> Callable[[Endpoint], Endpoint]:
        return self._add("POST", path)

    def include_router(self, router: Router) -> None:
        for (method, path), endpoint in router.routes.items():
            self._add(method, path)(endpoint)


def not_found(_request: HTTPRequest) -> Response:
    return JSONResponse({"error": "Not found"}, 404)


def create_handler(router: Router, fallback: Endpoint) -> type[BaseHTTPRequestHandler]:
    """fallback обробляє GET-запити без маршруту, тобто статичні файли."""

    class RequestHandler(BaseHTTPRequestHandler):
        server_version = "BudKontrolAPI/2.0"

        def log_message(self, format: str, *args: Any) -> None:
            print(f"[WEB] {self.address_string()} - {format % args}", flush=True)

        def do_GET(self) -> None:
            self._dispatch("GET", fallback)

        def do_POST(self) -> None:
            self._dispatch("POST", not_found)

        def _dispatch(self, method: str, default: Endpoint) -> None:
            url = urllib.parse.urlparse(self.path)
            request = HTTPRequest(url.path, urllib.parse.parse_qs(url.query), self.headers, self.rfile)
            try:
                response = router.routes.get((method, url.path), default)(request)
            except AppError as exc:
                response = JSONResponse({"error": str(exc)}, exc.status)
            except Exception:
                log.exception("Помилка обробки %s %s", method, url.path)
                response = JSONResponse({"error": "Помилка сервера"}, 500)
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(response.body)))
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(response.body)

    return RequestHandler
