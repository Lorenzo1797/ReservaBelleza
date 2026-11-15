from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import appointments, auth, catalog, health, reports
from app.config import ROOT_DIR, get_settings
from app.errors import register_error_handlers

FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Sirve la Mini App compilada desde el mismo origen que la API (un solo túnel HTTPS).

    Se hace en el manejador de 404 para que ninguna ruta de la API (presente o futura) quede tapada.
    """
    index = dist / "index.html"
    root = dist.resolve()
    api_handler = app.exception_handlers[StarletteHTTPException]

    async def handler(request: Request, exc: StarletteHTTPException):
        path = request.url.path.lstrip("/")
        is_api = path in ("api", "health") or path.startswith(("api/", "health/"))
        if exc.status_code != 404 or request.method not in ("GET", "HEAD") or is_api:
            return await api_handler(request, exc)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and root in candidate.parents:
            return FileResponse(candidate)
        if "text/html" not in request.headers.get("accept", ""):
            return await api_handler(request, exc)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    app.add_exception_handler(StarletteHTTPException, handler)


def create_app(enable_docs: bool | None = None) -> FastAPI:
    settings = get_settings()
    docs = settings.enable_api_docs if enable_docs is None else enable_docs
    app = FastAPI(
        title="ReservaBelleza API",
        version="0.1.0",
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        # Sin CSP ni X-Frame-Options: Telegram incrusta la Mini App en un WebView/iframe.
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(appointments.router)
    app.include_router(reports.router)
    if (FRONTEND_DIST / "index.html").is_file():
        _serve_frontend(app, FRONTEND_DIST)
    return app


app = create_app()
