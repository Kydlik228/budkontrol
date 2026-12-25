import json

from fastapi import APIRouter, Response

from app.common.constants import BACKUP_ROLES
from app.common.errors import ForbiddenError
from app.core.deps import CurrentUser, get_office_services

router = APIRouter(prefix="/api/backup", tags=["backups"])


@router.get("/snapshot")
def download_snapshot(user: CurrentUser) -> Response:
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
