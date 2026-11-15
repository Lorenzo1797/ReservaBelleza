from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_context
from app.config import Settings, get_settings
from app.database import get_db
from app.schemas.auth import TelegramAuthRequest, TokenResponse, UserOut
from app.services.auth_service import AuthContext, authenticate_telegram

router = APIRouter(prefix="/api", tags=["auth"])


def _user_out(ctx: AuthContext) -> UserOut:
    return UserOut(
        id=ctx.user.id,
        display_name=ctx.user.display_name,
        role=ctx.role,
        professional_id=ctx.professional_id,
    )


@router.post("/auth/telegram", response_model=TokenResponse)
def login_with_telegram(
    body: TelegramAuthRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    token, expires_in, ctx = authenticate_telegram(db, body.init_data, settings)
    return TokenResponse(access_token=token, expires_in=expires_in, user=_user_out(ctx))


@router.get("/me", response_model=UserOut)
def me(ctx: AuthContext = Depends(get_current_context)) -> UserOut:
    return _user_out(ctx)
