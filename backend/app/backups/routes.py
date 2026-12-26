import json

from fastapi import APIRouter, Response

from app.common.constants import BACKUP_ROLES
from app.common.errors import ForbiddenError
from app.core.deps import CurrentUser, get_office_services
from app.core.openapi import SERVICE

router = APIRouter(prefix="/api/backup", tags=[SERVICE])


@router.get("/snapshot", summary="Завантажити резервну копію")
def download_snapshot(user: CurrentUser) -> Response:
    """
    **Хто:** адміністратор, керуючий, ПТО, бухгалтер. Нічого вводити не треба.

    Повертає файл JSON з усіма заявками та об’єктами, натисніть **Download file**. Самих фото у файлі немає.
    """
    if user["role"] not in BACKUP_ROLES:
        raise ForbiddenError("Потрібна роль Керівник / ПТО / Бухгалтерія")
    snapshot = get_office_services(user).backups.build_snapshot()
    return Response(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="budkontrol-backup.json"',
            "Cache-Control": "no-store",
        },
    )
