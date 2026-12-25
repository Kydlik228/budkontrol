from app.common.errors import AppError, UnauthorizedError
from app.core.deps import get_current_user, get_live_services, get_office_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router
from app.users.users.schemas import UserOut

router = Router()

LOGIN_REQUIRED = "Введіть новий код із бота."


@router.get("/api/office")
def get_office(request: HTTPRequest) -> Response:
    try:
        user = get_current_user(request)
    except AppError as exc:
        raise AppError(LOGIN_REQUIRED, exc.status) from exc
    if user["source"] != "browser":
        raise UnauthorizedError(LOGIN_REQUIRED)
    office = get_office_services(user).office.get_office(user)
    contacts = get_live_services().office.get_admin_contacts()
    return JSONResponse({
        **office,
        "user": UserOut.from_user(user).model_dump(),
        "contacts": [contact.model_dump() for contact in contacts],
    })
