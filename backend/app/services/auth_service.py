from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.auth.security import create_access_token
from app.auth.telegram import InitDataError, validate_init_data
from app.config import Settings
from app.errors import AppError
from app.models import Role, User
from app.repositories import users as users_repo
from app.timeutil import now_utc


@dataclass(frozen=True)
class AuthContext:
    user: User
    role: Role
    professional_id: int | None


def resolve_context(db: Session, user: User, settings: Settings) -> AuthContext:
    """El rol sale siempre de la configuración del servidor o de la BD, nunca del cliente."""
    if user.telegram_user_id in settings.admin_ids:
        return AuthContext(user, Role.ADMIN, None)
    link = users_repo.get_business_role(db, user.id)
    if link is not None:
        if not link.active:
            raise AppError(403, "access_disabled", "El acceso de este usuario está desactivado")
        return AuthContext(user, Role(link.role), link.professional_id)
    return AuthContext(user, Role.CLIENT, None)


def authenticate_telegram(
    db: Session, init_data: str, settings: Settings
) -> tuple[str, int, AuthContext]:
    if not settings.telegram_bot_token:
        raise AppError(503, "telegram_not_configured", "Telegram no está configurado")
    try:
        identity = validate_init_data(
            init_data,
            settings.telegram_bot_token,
            max_age_seconds=settings.init_data_max_age_seconds,
            future_skew_seconds=settings.init_data_future_skew_seconds,
        )
    except InitDataError as exc:
        raise AppError(401, "invalid_init_data", "Datos de Telegram no válidos") from exc
    user = users_repo.upsert_telegram_user(db, identity.telegram_user_id, identity.display_name)
    if identity.allows_write_to_pm and user.bot_started_at is None:
        user.bot_started_at = now_utc()
        db.commit()
    token, expires_in = create_access_token(user.id, settings)
    return token, expires_in, resolve_context(db, user, settings)
