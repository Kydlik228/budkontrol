from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.common.errors import ForbiddenError
from app.core.deps import BrowserUser, get_office_services
from app.core.http import JSONBody
from app.editors.schemas import EditorsOut

router = APIRouter(prefix="/api", tags=["editors"])

NOT_AVAILABLE = "Запис недоступний"
EditorBody = Annotated[dict[str, Any], Depends(JSONBody(2048, NOT_AVAILABLE, size_error=NOT_AVAILABLE, status=403))]


@router.post("/editors")
def announce_editor(user: BrowserUser, body: EditorBody) -> EditorsOut:
    try:
        return EditorsOut(names=get_office_services(user).editors.announce(user, body))
    except (TypeError, ValueError) as exc:
        raise ForbiddenError(NOT_AVAILABLE) from exc
