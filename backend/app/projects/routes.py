from app.common.errors import AppError
from app.core.deps import get_browser_user, get_current_user, get_office_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router

router = Router()

MAX_BODY_SIZE = 41_000_000


@router.get("/api/projects")
def get_projects(request: HTTPRequest) -> Response:
    user = get_current_user(request)
    return JSONResponse({"items": get_office_services(user).projects.get_allowed(user)})


@router.post("/api/project")
def save_project(request: HTTPRequest) -> Response:
    user = get_browser_user(request)
    try:
        data = request.json_object(MAX_BODY_SIZE, "Завеликий запит", "Перевірте дані")
        return JSONResponse(get_office_services(user).projects.save(user, data))
    except AppError:
        raise
    except (ValueError, KeyError, AttributeError, TypeError) as exc:
        return JSONResponse({"error": str(exc)[:180]}, 400)
