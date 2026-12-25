from app.core.deps import get_browser_user, get_office_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router

router = Router()


@router.get("/api/file")
def get_file(request: HTTPRequest) -> Response:
    user = get_browser_user(request)
    try:
        found = get_office_services(user).attachments.read(
            user, int(request.query["id"][0]), request.query["key"][0]
        )
    except (OSError, ValueError, KeyError, OverflowError):
        found = None
    if not found:
        return JSONResponse({"error": "Файл недоступний"}, 404)
    data, mime = found
    return Response(data, content_type=mime or "application/octet-stream", headers={
        "Content-Disposition": "inline" if mime else "attachment",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    })
