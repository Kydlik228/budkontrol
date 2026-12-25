from app.core.deps import get_current_user
from app.core.http import HTTPRequest, JSONResponse, Response, Router
from app.users.users.schemas import UserOut

router = Router()


@router.get("/api/me")
def get_me(request: HTTPRequest) -> Response:
    return JSONResponse({"user": UserOut.from_user(get_current_user(request)).model_dump()})
