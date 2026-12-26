from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from app.common.errors import AppError
from app.core.http import NoStoreJSONResponse


def register_exception_handlers(app: FastAPI) -> None:
    """Усі помилки повертаються як {"error": "..."}: цей формат читає інтерфейс."""

    @app.exception_handler(AppError)
    async def app_error(_request: Request, exc: AppError) -> NoStoreJSONResponse:
        return NoStoreJSONResponse({"error": str(exc)}, exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _exc: RequestValidationError) -> NoStoreJSONResponse:
        return NoStoreJSONResponse({"error": "Перевірте дані"}, 400)

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> NoStoreJSONResponse:
        return NoStoreJSONResponse({"error": exc.detail}, exc.status_code, headers=exc.headers)

    @app.exception_handler(Exception)
    async def server_error(_request: Request, _exc: Exception) -> NoStoreJSONResponse:
        # Сам traceback друкує uvicorn.
        return NoStoreJSONResponse({"error": "Помилка сервера"}, 500)
