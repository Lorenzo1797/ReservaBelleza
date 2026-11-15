from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.security import SessionTokenError, decode_access_token
from app.config import Settings, get_settings
from app.database import get_db
from app.errors import AppError
from app.models import Role
from app.repositories import users as users_repo
from app.services.auth_service import AuthContext, resolve_context

_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}


def get_current_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    if credentials is None:
        raise AppError(401, "not_authenticated", "Se requiere sesión", _UNAUTHORIZED)
    try:
        user_id = decode_access_token(credentials.credentials, settings)
    except SessionTokenError as exc:
        raise AppError(401, "invalid_session", "Sesión inválida o caducada", _UNAUTHORIZED) from exc
    user = users_repo.get_by_id(db, user_id)
    if user is None:
        raise AppError(401, "invalid_session", "Sesión inválida o caducada", _UNAUTHORIZED)
    return resolve_context(db, user, settings)


def require_roles(*roles: Role) -> Callable[[AuthContext], AuthContext]:
    allowed = frozenset(roles)

    def dependency(ctx: AuthContext = Depends(get_current_context)) -> AuthContext:
        if ctx.role not in allowed:
            raise AppError(403, "forbidden", "Permiso insuficiente")
        return ctx

    return dependency
