from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.core.deps import BrowserUser, CurrentUser, get_office_services
from app.core.http import JSONBody, bad_request_errors
from app.core.openapi import PROJECTS, json_body, object_schema

router = APIRouter(prefix="/api", tags=[PROJECTS])

ProjectBody = Annotated[dict[str, Any], Depends(JSONBody(65535))]

PROJECT_DOCS = json_body(
    object_schema({
        "name": ("string", "Назва об’єкта, до 160 символів. Для assign точно така, як у GET /api/projects"),
        "engineer": ("string", "Команда: Саша, Олег або Обидва. Головному інженеру не потрібно: береться його команда"),
        "action": ("string", "Не вказуйте, щоб створити об’єкт. assign: змінити команду наявного"),
        "previous": ("string", "Лише для assign, необов’язково: теперішня команда. Захищає від одночасних змін"),
    }, ("name",)),
    {
        "create": ("Створити об’єкт", "", {"name": "ЖК Сонячний, секція 2", "engineer": "Обидва"}),
        "assign": ("Змінити команду наявного об’єкта", "", {
            "action": "assign", "name": "ЖК Сонячний, секція 2", "engineer": "Саша", "previous": "Обидва",
        }),
    },
)


@router.get("/projects", summary="Список об’єктів")
def get_projects(user: CurrentUser) -> dict[str, Any]:
    """
    Нічого вводити не треба. Виконроб бачить об’єкти своєї команди, решта всі.

    **Далі:** `name` потрібен, щоб подати заявку, `engineer` показує команду об’єкта.
    """
    return {"items": get_office_services(user).projects.get_allowed(user)}


@router.post("/project", summary="Створити об’єкт або змінити його команду", openapi_extra=PROJECT_DOCS)
def save_project(user: BrowserUser, body: ProjectBody) -> dict[str, Any]:
    """
    **Хто створює:** адміністратор, керівник, ВТВ, головний інженер.
    **Хто змінює команду:** адміністратор, керівник, ВТВ.

    Потрібний варіант оберіть у списку **Examples** над полем запиту.
    """
    with bad_request_errors():
        return get_office_services(user).projects.save(user, body)
