from dataclasses import dataclass, field

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException as StarletteHTTPException

import logging

logger = logging.getLogger("reservabelleza")


@dataclass
class AppError(Exception):
    status_code: int
    code: str
    message: str
    headers: dict[str, str] = field(default_factory=dict)
    details: list | None = None


_CLIENT_DATA_ERRORS = {"22003", "22001", "22P02", "22007", "22008"}


def _body(code: str, message: str, details: list | None = None) -> dict:
    body: dict = {"code": code, "message": message}
    if details:
        body["details"] = details
    return body


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            _body(exc.code, exc.message, exc.details), status_code=exc.status_code, headers=exc.headers
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            _body(f"http_{exc.status_code}", str(exc.detail)), status_code=exc.status_code
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(
            _body("invalid_input", "Entrada inválida", details), status_code=400
        )

    @app.exception_handler(DataError)
    async def _data_error(_: Request, exc: DataError) -> JSONResponse:
        # Solo los SQLSTATE de valor inválido/fuera de rango son entrada del cliente; el resto es fallo interno.
        state = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
        if state in _CLIENT_DATA_ERRORS:
            logger.warning("Valor fuera de rango rechazado (SQLSTATE %s)", state)
            return JSONResponse(_body("invalid_input", "Entrada inválida"), status_code=400)
        logger.error("Error de datos no clasificado como entrada (SQLSTATE %s)", state, exc_info=exc)
        return JSONResponse(_body("internal_error", "Error interno"), status_code=500)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Error no controlado", exc_info=exc)
        return JSONResponse(
            _body("internal_error", "Error interno del servidor"), status_code=500
        )
