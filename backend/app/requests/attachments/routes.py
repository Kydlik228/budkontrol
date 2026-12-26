from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.common.errors import NotFoundError
from app.core.deps import BrowserUser, get_office_services
from app.core.openapi import REQUESTS

router = APIRouter(prefix="/api", tags=[REQUESTS])


@router.get("/file", summary="Відкрити фото або документ заявки")
def get_file(
    user: BrowserUser,
    id: Annotated[int, Query(description="Номер заявки")],
    key: Annotated[str, Query(description="Ключ файлу: attachments[].key заявки або її звіту, 48 символів")],
) -> Response:
    """Обидва значення візьміть із **GET /api/office**. Файл видно лише тому, хто бачить саму заявку."""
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
