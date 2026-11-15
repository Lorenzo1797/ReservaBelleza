import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import OperationMode, Role


class IntervalIn(BaseModel):
    weekday: int = Field(ge=0, le=6, description="0 = lunes … 6 = domingo")
    start_time: dt.time
    end_time: dt.time

    @model_validator(mode="after")
    def _valid(self) -> "IntervalIn":
        if self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("Las horas no llevan zona horaria")
        if self.start_time >= self.end_time:
            raise ValueError("start_time debe ser menor que end_time")
        return self


class IntervalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    weekday: int
    start_time: dt.time
    end_time: dt.time


class BusinessIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=60)
    operation_mode: OperationMode
    address: str | None = Field(default=None, max_length=255)
    contact: str | None = Field(default=None, max_length=120)
    home_service_enabled: bool = False
    hours: list[IntervalIn] = Field(default_factory=list, max_length=70)
    # D-2: el administrador acepta que citas futuras queden fuera del nuevo horario (se conservan).
    confirm_impact: bool = False
    @classmethod
    def _not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("No puede estar vacío")
        return value


class BusinessOut(BaseModel):
    id: int
    name: str
    category: str
    operation_mode: OperationMode
    address: str | None
    contact: str | None
    home_service_enabled: bool
    hours: list[IntervalOut]


class AvailabilityIn(BaseModel):
    intervals: list[IntervalIn] = Field(max_length=70)
    confirm_impact: bool = False


class AvailabilityOut(BaseModel):
    professional_id: int
    intervals: list[IntervalOut]


class ServiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    duration_minutes: int = Field(gt=0, le=720)
    active: bool = True
    home_service_enabled: bool = False

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("No puede estar vacío")
        return value


class ServicePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    duration_minutes: int | None = Field(default=None, gt=0, le=720)
    active: bool | None = None
    home_service_enabled: bool | None = None

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("No puede estar vacío")
        return value and value.strip()


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    price: Decimal
    duration_minutes: int
    active: bool
    home_service_enabled: bool


class ProfessionalIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    telegram_user_id: int | None = Field(default=None, gt=0)
    active: bool = True
    service_ids: list[int] = Field(default_factory=list, max_length=200)


class ProfessionalPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    telegram_user_id: int | None = Field(default=None, gt=0)
    active: bool | None = None
    service_ids: list[int] | None = Field(default=None, max_length=200)


class ProfessionalOut(BaseModel):
    id: int
    name: str
    active: bool | None = None
    service_ids: list[int] | None = None
    telegram_user_id: int | None = None


class ZoneIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    travel_minutes: int = Field(ge=0, le=480)
    active: bool = True


class ZonePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    travel_minutes: int | None = Field(default=None, ge=0, le=480)
    active: bool | None = None


class ZoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    travel_minutes: int
    active: bool


class StaffRoleIn(BaseModel):
    telegram_user_id: int = Field(gt=0)
    role: Literal[Role.RECEPTIONIST, Role.PROFESSIONAL]
    professional_id: int | None = None


class StaffRoleOut(BaseModel):
    user_id: int
    telegram_user_id: int
    display_name: str
    role: Role
    professional_id: int | None
    active: bool


class StaffRolePatch(BaseModel):
    role: Literal[Role.RECEPTIONIST, Role.PROFESSIONAL] | None = None
    professional_id: int | None = None
    active: bool | None = None


class ClientPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    phone: str | None = Field(default=None, max_length=30, pattern=r"^[0-9+()\-\s]{6,30}$")
    notes: str | None = Field(default=None, max_length=500)


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    phone: str | None
    notes: str | None
    telegram_user_id: int | None
