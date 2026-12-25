from fastapi import APIRouter, Response

from app.common.errors import NotFoundError
from app.core.deps import BrowserUser, get_office_services

router = APIRouter(prefix="/api", tags=["attachments"])


@router.get("/file")
def get_file(user: BrowserUser, id: int, key: str) -> Response:
    try:
        found = get_office_services(user).attachments.read(user, id, key)
    except (OSError, ValueError, KeyError, OverflowError):
        found = None
    if not found:
        raise NotFoundError("Файл недоступний")
    data, mime = found
    return Response(data, media_type=mime or "application/octet-stream", headers={
        "Content-Disposition": "inline" if mime else "attachment",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    })
