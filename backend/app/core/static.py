"""Віддає frontend/ за адресами / та /webapp/."""
import mimetypes

from app.core.config import settings
from app.core.http import HTTPRequest, Response, not_found
from app.core.security import safe_static_path

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; "
    "script-src 'self' https://telegram.org/js/telegram-web-app.js; style-src 'self' 'unsafe-inline'; "
    "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
)


def serve_static(request: HTTPRequest) -> Response:
    path = request.path
    if path == "/webapp" or path.startswith("/webapp/"):
        path = path.removeprefix("/webapp") or "/"
    target = safe_static_path(settings.SITE_DIR, path)
    if not target:
        return not_found(request)
    content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    if content_type.startswith(("text/", "application/javascript", "application/json")):
        content_type += "; charset=utf-8"
    return Response(target.read_bytes(), content_type=content_type, headers={
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
        "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    })
