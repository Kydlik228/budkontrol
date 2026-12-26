from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse, Response

from app.auth.permissions import is_temporary_admin
from app.auth.routes import router as auth_router
from app.backups.routes import router as backups_router
from app.backups.scheduler import BackupScheduler
from app.common.exceptions import register_exception_handlers
from app.core.body_limit import BodySizeLimit
from app.core.config import settings
from app.core.deps import LiveServices, close_services, get_live_services, get_training_services
from app.core.http import NoStoreJSONResponse
from app.core.logging import configure_logging
from app.core.openapi import DESCRIPTION, ERROR_RESPONSES, SERVICE, TAGS, add_field_tables
from app.core.security import check_two_factor_key
from app.core.static import FrontendFiles
from app.editors.routes import router as editors_router
from app.office.routes import router as office_router
from app.projects.routes import router as projects_router
from app.requests.attachments.routes import router as attachments_router
from app.requests.operations.routes import router as operations_router
from app.requests.requests.routes import router as requests_router
from app.training.service import resolve_tester
from app.users.users.routes import router as users_router


def startup() -> None:
    check_two_factor_key()
    services = get_live_services()
    resolve_tester(services.meta, services.user_repo)
    services.users.ensure_protected_admins()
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


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    await run_in_threadpool(startup)
    backups = BackupScheduler()
    backups.start()
    yield
    await run_in_threadpool(backups.stop)
    close_services()


app = FastAPI(
    title="БудКонтроль",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    responses=ERROR_RESPONSES,
    # Після оновлення сторінки не треба знову вставляти token.
    swagger_ui_parameters={"persistAuthorization": True},
    lifespan=lifespan,
    default_response_class=NoStoreJSONResponse,
    docs_url="/docs" if settings.API_DOCS else None,
    openapi_url="/openapi.json" if settings.API_DOCS else None,
    redoc_url=None,
)
add_field_tables(app)
register_exception_handlers(app)
app.add_middleware(BodySizeLimit, prefixes=("/api/login", "/api/mini", "/api/account", "/api/staff"))


@app.get("/api/health", tags=[SERVICE], summary="Чи працює сервер")
def health(services: LiveServices) -> Response:
    """Вхід не потрібен. `ok: true` означає, що сервер працює і бачить базу."""
    try:
        with services.db.lock:
            services.db.conn.execute("SELECT 1 FROM requests LIMIT 1").fetchone()
        return NoStoreJSONResponse({"ok": True, "database": services.db.engine})
    except Exception:
        return NoStoreJSONResponse({"ok": False}, 503)


app.include_router(auth_router)
app.include_router(users_router)

app.include_router(office_router)
app.include_router(projects_router)
app.include_router(editors_router)

app.include_router(requests_router)
app.include_router(operations_router)
app.include_router(attachments_router)

app.include_router(backups_router)


@app.get("/webapp", include_in_schema=False)
def redirect_to_mini_app() -> RedirectResponse:
    return RedirectResponse("/webapp/")


# Фронтенд підключається останнім, щоб не перекрити адреси API.
app.mount("/webapp", FrontendFiles(directory=settings.SITE_DIR, html=True), name="mini-app")
app.mount("/", FrontendFiles(directory=settings.SITE_DIR, html=True), name="frontend")


def main() -> None:
    """Запуск з адресою і портом із налаштувань: python -m app.main"""
    uvicorn.run(app, host=settings.WEB_HOST, port=settings.WEB_PORT, server_header=False, timeout_graceful_shutdown=3)


if __name__ == "__main__":
    main()
