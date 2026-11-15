import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models import AppointmentStatus, Modality

PHONE_PATTERN = r"^[0-9+()\-\s]{6,30}$"


class ClientData(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    phone: str | None = Field(default=None, pattern=PHONE_PATTERN)


class AppointmentCreate(BaseModel):
    """Campos como duración, `end_at`, `status`, `created_by` o `role` no existen aquí: se ignoran."""

    service_id: int
    professional_id: int | None = None
    start_at: dt.datetime
    modality: Modality
    zone_id: int | None = None
    address: str | None = Field(default=None, max_length=255)
    client: ClientData | None = None
    on_behalf_of_client_id: int | None = None
    confirm: bool = False
    # D-8: el personal acepta crear un cliente nuevo aunque ya exista uno con el mismo teléfono.
    allow_duplicate_client: bool = False

    @field_validator("start_at")
    @classmethod
    def _aware(cls, value: dt.datetime) -> dt.datetime:
        if value.tzinfo is None:
            raise ValueError("start_at debe incluir zona horaria (p. ej. -05:00)")
        return value


class AppointmentAction(BaseModel):
    action: Literal["CONFIRM", "CANCEL", "RESCHEDULE"]
    start_at: dt.datetime | None = None
    professional_id: int | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _valid(self) -> "AppointmentAction":
        if self.start_at is not None and self.start_at.tzinfo is None:
            raise ValueError("start_at debe incluir zona horaria")
        if self.action == "RESCHEDULE" and self.start_at is None and self.professional_id is None:
            raise ValueError("RESCHEDULE requiere start_at o professional_id")
        return self


class StatusUpdate(BaseModel):
    status: Literal[AppointmentStatus.COMPLETED, AppointmentStatus.NO_SHOW]
    note: str | None = Field(default=None, max_length=500)


class ServiceRef(BaseModel):
    id: int
    name: str
    duration_minutes: int
    price: Decimal


class ProfessionalRef(BaseModel):
    id: int
    name: str


class ClientRef(BaseModel):
    id: int
    name: str
    phone: str | None


class HistoryOut(BaseModel):
    old_status: AppointmentStatus | None
    new_status: AppointmentStatus
    changed_at: dt.datetime
    actor_user_id: int
    note: str | None


class AppointmentOut(BaseModel):
    id: int
    status: AppointmentStatus
    start_at: dt.datetime
    service_end_at: dt.datetime
    blocked_start_at: dt.datetime | None = None
    blocked_end_at: dt.datetime | None = None
    service: ServiceRef
    professional: ProfessionalRef
    client: ClientRef
    modality: Modality
    zone_id: int | None
    address: str | None
    price: Decimal
    history: list[HistoryOut] | None = None


class AvailabilityProfessional(BaseModel):
    professional_id: int
    name: str
    slots: list[dt.datetime]


class AvailabilityResponse(BaseModel):
    date: dt.date
    professionals: list[AvailabilityProfessional]
