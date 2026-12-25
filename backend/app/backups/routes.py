from app.common.constants import BACKUP_ROLES
from app.common.errors import ForbiddenError
from app.core.deps import get_current_user, get_office_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router

router = Router()


@router.get("/api/backup/snapshot")
def download_snapshot(request: HTTPRequest) -> Response:
    user = get_current_user(request)
    if user["role"] not in BACKUP_ROLES:
        raise ForbiddenError("Потрібна роль Керівник / ПТО / Бухгалтерія")
    return JSONResponse(
        get_office_services(user).backups.build_snapshot(),
        indent=2,
        headers={"Content-Disposition": 'attachment; filename="budkontrol-backup.json"'},
    )
