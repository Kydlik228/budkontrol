from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.common.errors import ForbiddenError
from app.core.deps import BrowserUser, get_office_services
from app.core.http import JSONBody
from app.core.openapi import SERVICE, json_body, object_schema
from app.editors.schemas import EditorsOut

router = APIRouter(prefix="/api", tags=[SERVICE])

NOT_AVAILABLE = "Запис недоступний"
EditorBody = Annotated[dict[str, Any], Depends(JSONBody(2048, NOT_AVAILABLE, size_error=NOT_AVAILABLE, status=403))]

EDITOR_DOCS = json_body(
    object_schema({
        "kind": ("string", "Що редагують: request (заявка) або project (об’єкт)"),
        "id": ("integer", "Номер заявки (число). Для project тут назва об’єкта (рядок)"),
        "tab": ("string", "Будь-який код вкладки браузера, від 1 до 64 символів"),
        "leave": ("boolean", "true: редагування закінчено"),
    }, ("kind", "id", "tab")),
    {
        "open": ("Відкрив заявку", "", {"kind": "request", "id": 1, "tab": "tab-1"}),
        "leave": ("Закрив заявку", "", {"kind": "request", "id": 1, "tab": "tab-1", "leave": True}),
        "project": ("Відкрив об’єкт", "", {"kind": "project", "id": "ЖК Сонячний, секція 2", "tab": "tab-1"}),
    },
)


@router.post("/editors", summary="Хто ще редагує цей запис", openapi_extra=EDITOR_DOCS)
def announce_editor(user: BrowserUser, body: EditorBody) -> EditorsOut:
    """
    Сайт викликає його сам кожні кілька секунд, поки відкрито форму. У відповіді `names`: ПІБ інших людей,
    які зараз редагують той самий запис. Позначка зникає через 18 секунд.
    """
    try:
        return EditorsOut(names=get_office_services(user).editors.announce(user, body))
    except (TypeError, ValueError) as exc:
        raise ForbiddenError(NOT_AVAILABLE) from exc
