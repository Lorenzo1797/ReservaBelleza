from pydantic import BaseModel, Field

from app.models import Role


class TelegramAuthRequest(BaseModel):
    init_data: str = Field(min_length=1, max_length=4096)


class UserOut(BaseModel):
    id: int
    display_name: str
    role: Role
    professional_id: int | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
