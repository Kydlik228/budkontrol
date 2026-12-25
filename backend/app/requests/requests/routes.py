from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response

from app.auth.schemas import OkOut
from app.common.errors import ForbiddenError
from app.common.money import to_kop
from app.core.deps import BrowserUserDep, CurrentUser, get_office_services
from app.core.factories import Services
from app.core.http import JSONBody, bad_request_errors
from app.requests.requests.schemas import (
    RequestCreate,
    RequestCreatedOut,
    RequestIdOut,
    RequestListOut,
    RequestOut,
)
from app.users.users.schemas import UserOut

router = APIRouter(prefix="/api", tags=["requests"])

SEARCH_FIELDS = ("number", "object_name", "executor", "items", "foreman", "engineer", "pto_comment")
RequestBody = Annotated[dict[str, Any], Depends(
    JSONBody(5 * 1024 * 1024, "Invalid JSON", size_error="Payload too large", size_status=413)
)]
ActionBody = Annotated[dict[str, Any], Depends(JSONBody(65535, "Невірні дані", size_error="Невірний розмір"))]
ActionUser = Annotated[dict[str, Any], Depends(BrowserUserDep("Потрібно увійти.", 401))]


@router.get("/requests")
def get_requests(user: CurrentUser, status: str = "", q: str = "") -> RequestListOut:
    status, search = status.strip().lower(), q.strip().lower()
    items = [RequestOut.from_request(r) for r in get_office_services(user).requests.get_visible(user)]
    if status and status != "all":
        items = [item for item in items if item.status == status]
    if search:
        items = [
            item for item in items
            if search in " ".join(getattr(item, name) for name in SEARCH_FIELDS).lower()
        ]
    return RequestListOut(user=UserOut.from_user(user), items=items)


@router.post("/requests", status_code=201)
def create_request(user: CurrentUser, body: RequestBody, response: Response) -> RequestCreatedOut | RequestIdOut:
    with bad_request_errors():
        data = RequestCreate.from_body(body)
        if user["source"] == "browser" and user["role"] != "foreman":
            raise ForbiddenError("Потрібен кабінет прораба")
        services = get_office_services(user)
        if data.edit_id:
            _resubmit(services, user, data.edit_id, data)
            response.status_code = 200
            return RequestIdOut(id=data.edit_id)
        created = services.requests.create(
            user, data.project, data.executor, data.items_as_dicts(), data.description, data.due_date
        )
    item = RequestOut.from_request(created)
    return RequestCreatedOut(id=item.id, number=item.number, item=item)


def _resubmit(services: Services, user: dict[str, Any], request_id: int, data: RequestCreate) -> None:
    current = services.requests.get(request_id)
    unchanged = (
        current
        and current["person_tg_id"] == user["tg_id"]
        and current["project"] == data.project
        and current["due_date"] == data.due_date
    )
    if user["role"] != "foreman" or not unchanged:
        raise ForbiddenError("Неможливо змінити об’єкт або дату під час виправлення.")
    services.requests.resubmit(request_id, user, data.executor, data.items_as_dicts(), data.description)


@router.post("/action")
def execute_action(user: ActionUser, body: ActionBody) -> OkOut:
    """Старий загальний маршрут. Інтерфейс викликає його лише для staff."""
    with bad_request_errors():
        if not _run_action(get_office_services(user), user, body):
            raise ForbiddenError("Дія недоступна")
    return OkOut()


def _run_action(services: Services, user: dict[str, Any], data: dict[str, Any]) -> bool:
    action, role = data["action"], user["role"]
    request_id, note = int(data.get("id", 0)), str(data.get("note", ""))
    if action == "staff" and role == "administrator" and user.get("office_admin"):
        services.users.change_staff(user, data)
    elif action == "project" and role in ("manager", "pto", "engineerS", "engineerO"):
        services.projects.save(user, dict(data, engineer=data.get("engineer", "Обидва")))
    elif action == "approve" and role == "pto":
        services.requests.approve(request_id, user, to_kop(data["amount"]), note)
    elif action == "return" and role == "pto":
        services.requests.return_for_changes(request_id, user, note)
    elif action in ("acceptReport", "rejectReport") and role == "pto":
        services.reports.review(request_id, data["pid"], user, action == "acceptReport", note)
    elif action == "pay" and role == "accountant":
        services.payments.add(
            request_id, user, to_kop(data["amount"]), data.get("method", ""), note, data.get("date")
        )
    elif action == "report" and role == "foreman" and services.requests.is_owned(request_id, user):
        services.reports.create(request_id, user, to_kop(data["amount"]), note)
    else:
        return False
    return True
