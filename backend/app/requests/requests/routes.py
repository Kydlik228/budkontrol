from __future__ import annotations

from decimal import InvalidOperation
from typing import Any

from app.common.money import to_kop
from app.core.deps import get_browser_user, get_current_user, get_office_services
from app.core.factories import Services
from app.core.http import HTTPRequest, JSONResponse, Response, Router
from app.requests.requests.schemas import RequestCreate, RequestOut
from app.users.users.schemas import UserOut

router = Router()

MAX_BODY_SIZE = 5 * 1024 * 1024
SEARCH_FIELDS = ("number", "object_name", "executor", "items", "foreman", "engineer", "pto_comment")


@router.get("/api/requests")
def get_requests(request: HTTPRequest) -> Response:
    user = get_current_user(request)
    status = request.query.get("status", [""])[0].strip().lower()
    search = request.query.get("q", [""])[0].strip().lower()
    items = [
        RequestOut.from_request(r).model_dump()
        for r in get_office_services(user).requests.get_visible(user)
    ]
    if status and status != "all":
        items = [item for item in items if item["status"] == status]
    if search:
        items = [item for item in items if search in " ".join(item[name] for name in SEARCH_FIELDS).lower()]
    return JSONResponse({"user": UserOut.from_user(user).model_dump(), "items": items})


@router.post("/api/requests")
def create_request(request: HTTPRequest) -> Response:
    user = get_current_user(request)
    try:
        if request.content_length > MAX_BODY_SIZE:
            return JSONResponse({"error": "Payload too large"}, 413)
        body = request.json()
    except ValueError:
        return JSONResponse({"error": "Invalid JSON"}, 400)
    try:
        data = RequestCreate.from_body(body)
        if user["source"] == "browser" and user["role"] != "foreman":
            return JSONResponse({"error": "Потрібен кабінет прораба"}, 403)
        services = get_office_services(user)
        if data.edit_id:
            return _resubmit(services, user, data.edit_id, data)
        created = services.requests.create(
            user, data.project, data.executor, data.items_as_dicts(), data.description, data.due_date
        )
    except (ValueError, TypeError, AttributeError) as exc:
        return JSONResponse({"error": str(exc)}, 400)
    item = RequestOut.from_request(created).model_dump()
    return JSONResponse({"ok": True, "id": item["id"], "number": item["number"], "item": item}, 201)


def _resubmit(services: Services, user: dict[str, Any], request_id: int, data: RequestCreate) -> Response:
    current = services.requests.get(request_id)
    unchanged = (
        current
        and current["person_tg_id"] == user["tg_id"]
        and current["project"] == data.project
        and current["due_date"] == data.due_date
    )
    if user["role"] != "foreman" or not unchanged:
        return JSONResponse({"error": "Неможливо змінити об’єкт або дату під час виправлення."}, 403)
    services.requests.resubmit(request_id, user, data.executor, data.items_as_dicts(), data.description)
    return JSONResponse({"id": request_id})


@router.post("/api/action")
def execute_action(request: HTTPRequest) -> Response:
    """Старий загальний маршрут. Інтерфейс викликає його лише для staff."""
    try:
        data = request.json_object(65535, "Невірний розмір", "Невірні дані")
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, 400)
    user = get_browser_user(request, "Потрібно увійти.", 401)
    try:
        if not _run_action(get_office_services(user), user, data):
            return JSONResponse({"error": "Дія недоступна"}, 403)
    except (ValueError, TypeError, KeyError, InvalidOperation) as exc:
        return JSONResponse({"error": str(exc)}, 400)
    return JSONResponse({"ok": True})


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
