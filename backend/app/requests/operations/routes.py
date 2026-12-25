from app.common.errors import AppError
from app.core.deps import get_browser_user, get_office_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router

router = Router()

MAX_BODY_SIZE = 41_000_000
BAD_REQUEST_ERRORS = (ValueError, KeyError, AttributeError, TypeError, OverflowError)


@router.post("/api/operation")
def execute_operation(request: HTTPRequest) -> Response:
    user = get_browser_user(request)
    try:
        payload = request.json_object(MAX_BODY_SIZE, "Завеликий запит", "Перевірте дані")
        return JSONResponse(get_office_services(user).operations.execute(user, payload))
    except AppError:
        raise
    except BAD_REQUEST_ERRORS as exc:
        return JSONResponse({"error": str(exc)[:180]}, 400)
