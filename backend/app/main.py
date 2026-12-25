"""Вебсервер: з папки backend/ виконайте python -m app.main"""
from __future__ import annotations

from http.server import ThreadingHTTPServer

from app.auth.permissions import is_temporary_admin
from app.auth.routes import router as auth_router
from app.backups.routes import router as backups_router
from app.core.config import settings
from app.core.deps import get_live_services, get_training_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router, create_handler
from app.core.logging import configure_logging
from app.core.static import serve_static
from app.editors.routes import router as editors_router
from app.office.routes import router as office_router
from app.projects.routes import router as projects_router
from app.requests.attachments.routes import router as attachments_router
from app.requests.operations.routes import router as operations_router
from app.requests.requests.routes import router as requests_router
from app.training.service import resolve_tester
from app.users.users.routes import router as users_router

router = Router()


@router.get("/api/health")
def health(_request: HTTPRequest) -> Response:
    try:
        db = get_live_services().db
        with db.lock:
            db.conn.execute("SELECT 1 FROM requests LIMIT 1").fetchone()
        return JSONResponse({"ok": True, "database": db.engine})
    except Exception:
        return JSONResponse({"ok": False}, 503)


router.include_router(auth_router)
router.include_router(users_router)

router.include_router(office_router)
router.include_router(projects_router)
router.include_router(editors_router)

router.include_router(requests_router)
router.include_router(operations_router)
router.include_router(attachments_router)

router.include_router(backups_router)

RequestHandler = create_handler(router, fallback=serve_static)


def startup() -> None:
    services = get_live_services()
    resolve_tester(services.meta, services.user_repo)
    if settings.TEST_TG_ID or settings.TRAINING_ACCOUNTS:
        get_training_services()
    admins = [person for person in services.users.get_staff() if person.admin]
    if settings.TEMP_ADMIN_ID.isdigit():
        uid = int(settings.TEMP_ADMIN_ID)
        active = is_temporary_admin(uid) and services.auth.get_profile(uid)
        print("Temporary admin active:", bool(active), flush=True)
    blocked = sum(person.role == "blocked" for person in admins)
    print("Office admin profiles:", len(admins), "blocked:", blocked, flush=True)
    print("Additional training profiles:", len(settings.TRAINING_ACCOUNTS), flush=True)
    print("Storage web:", services.db.engine, flush=True)


def main() -> None:
    configure_logging()
    startup()
    server = ThreadingHTTPServer((settings.WEB_HOST, settings.WEB_PORT), RequestHandler)
    print(f"[WEB] BudKontrol API v2 listening on http://{settings.WEB_HOST}:{settings.WEB_PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[WEB] Stopping...", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
