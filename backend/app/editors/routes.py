from app.core.deps import get_browser_user, get_office_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router

router = Router()


@router.post("/api/editors")
def announce_editor(request: HTTPRequest) -> Response:
    user = get_browser_user(request)
    try:
        data = request.json_object(2048, "Завеликий запит", "Перевірте дані")
        names = get_office_services(user).editors.announce(user, data)
    except (TypeError, ValueError):
        return JSONResponse({"error": "Запис недоступний"}, 403)
    return JSONResponse({"names": names})
