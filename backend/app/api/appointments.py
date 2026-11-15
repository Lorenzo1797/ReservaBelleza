import datetime as dt

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_context
from app.database import get_db
from app.models import AppointmentStatus, Modality
from app.schemas.appointments import (
    AppointmentAction,
    AppointmentCreate,
    AppointmentOut,
    AvailabilityResponse,
    StatusUpdate,
)
from app.services import appointment_service as service
from app.services import availability_service
from app.services.auth_service import AuthContext

router = APIRouter(prefix="/api", tags=["appointments"])


@router.get("/availability", response_model=AvailabilityResponse)
def availability(
    service_id: int,
    date: dt.date,
    modality: Modality,
    professional_id: int | None = None,
    zone_id: int | None = None,
    db: Session = Depends(get_db),
    _: AuthContext = Depends(get_current_context),
):
    return availability_service.get_availability(
        db,
        service_id=service_id,
        day=date,
        modality=modality,
        professional_id=professional_id,
        zone_id=zone_id,
    )


@router.post("/appointments", response_model=AppointmentOut, response_model_exclude_none=True, status_code=201)
def create_appointment(
    data: AppointmentCreate, db: Session = Depends(get_db), ctx: AuthContext = Depends(get_current_context)
):
    return service.create_appointment(db, ctx, data)


@router.get("/appointments", response_model=list[AppointmentOut], response_model_exclude_none=True)
def list_appointments(
    from_: dt.datetime | None = Query(default=None, alias="from"),
    to: dt.datetime | None = None,
    status: AppointmentStatus | None = None,
    professional_id: int | None = None,
    client_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(get_current_context),
):
    return service.list_appointments(
        db,
        ctx,
        start_from=from_,
        start_to=to,
        status=status,
        professional_id=professional_id,
        client_id=client_id,
        limit=limit,
        offset=offset,
    )


@router.get("/appointments/{appointment_id}", response_model=AppointmentOut, response_model_exclude_none=True)
def get_appointment(
    appointment_id: int, db: Session = Depends(get_db), ctx: AuthContext = Depends(get_current_context)
):
    return service.get_appointment(db, ctx, appointment_id)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentOut, response_model_exclude_none=True)
def update_appointment(
    appointment_id: int,
    data: AppointmentAction,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(get_current_context),
):
    return service.update_appointment(db, ctx, appointment_id, data)


@router.patch(
    "/appointments/{appointment_id}/status", response_model=AppointmentOut, response_model_exclude_none=True
)
def update_status(
    appointment_id: int,
    data: StatusUpdate,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(get_current_context),
):
    return service.update_status(db, ctx, appointment_id, data)
