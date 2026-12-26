from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.core.deps import BrowserUserDep, LiveServices, get_office_services
from app.core.openapi import OFFICE
from app.users.users.schemas import UserOut

router = APIRouter(prefix="/api", tags=[OFFICE])

OfficeUser = Annotated[dict[str, Any], Depends(BrowserUserDep("Увійдіть знову."))]


@router.get("/office", summary="Усі дані кабінету")
def get_office(user: OfficeUser, live: LiveServices) -> dict[str, Any]:
    """
    Нічого вводити не треба. Кожен бачить лише те, що дозволяє роль: виконроб свої заявки, інженер своєї команди.

    **Що взяти з відповіді для інших роутів:**

    | Поле | Навіщо |
    |---|---|
    | `requests[].id` і `requests[].version` | Потрібні в **POST /api/operation** для дій із заявкою |
    | `requests[].stage` | Етап: `new` на погодженні, `returned` на доопрацюванні, `approved` погоджено, `cancelled` у кошику |
    | `requests[].reports[].id` | `reportId` для дій зі звітом |
    | `requests[].corrections[].id` | `correctionId` для `correct1c` |
    | `requests[].attachments[].key` | `key` для **GET /api/file** |
    | `projects[].name` | Назва об’єкта для нової заявки |
    | `members[]` | Виконроби (бачать ВТВ та адміністратор) |
    | `staff[].id` | `uid` працівника (бачить лише адміністратор) |
    | `user`, `contacts` | Ваш профіль і адміністратори, до яких можна звернутися |
    """
    office = get_office_services(user).office.get_office(user)
    contacts = live.office.get_admin_contacts()
    return {
        **office,
        "user": UserOut.from_user(user).model_dump(),
        "contacts": [contact.model_dump() for contact in contacts],
    }
