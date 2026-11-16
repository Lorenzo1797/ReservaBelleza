from collections.abc import Sequence

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Business, BusinessHours, OperationMode
from app.repositories import catalog as repo
from app.schemas.catalog import BusinessIn, BusinessOut, IntervalIn, IntervalOut
from app.services import schedule_impact as impact


def require_business(db: Session, *, lock: bool = False, share: bool = False) -> Business:
    """`share` (FOR SHARE) ordena una reserva frente a `save_business`, que toma FOR UPDATE (D-2)."""
    business = repo.get_business(db, lock=lock, share=share)
    if business is None:
        raise AppError(404, "business_not_configured", "El establecimiento aún no está configurado")
    return business


def ensure_no_overlap(intervals: Sequence[IntervalIn]) -> None:
    by_day: dict[int, list[tuple]] = {}
    for item in intervals:
        by_day.setdefault(item.weekday, []).append((item.start_time, item.end_time))
    for rows in by_day.values():
        rows.sort()
        for (_, prev_end), (next_start, _) in zip(rows, rows[1:]):
            if next_start < prev_end:
                raise AppError(400, "overlapping_intervals", "Hay intervalos solapados en un mismo día")


def business_out(business: Business) -> BusinessOut:
    hours = sorted(business.hours, key=lambda h: (h.weekday, h.start_time))
    return BusinessOut(
        id=business.id,
        name=business.name,
        category=business.category,
        operation_mode=OperationMode(business.operation_mode),
        address=business.address,
        contact=business.contact,
        home_service_enabled=business.home_service_enabled,
        hours=[IntervalOut.model_validate(h) for h in hours],
    )


def save_business(db: Session, data: BusinessIn, actor_user_id: int | None = None) -> Business:
    """Crea o reemplaza el único establecimiento de la instalación."""
    ensure_no_overlap(data.hours)
    business = repo.get_business(db, lock=True)
    active = repo.count_active_professionals(db)
    if data.operation_mode == OperationMode.INDEPENDENT:
        switching = business is not None and business.operation_mode != OperationMode.INDEPENDENT.value
        if active > 1 or (switching and active != 1):
            raise AppError(
                409,
                "invalid_mode_change",
                "El modo INDEPENDENT requiere exactamente un profesional activo",
            )
    affected = []
    if business is None:
        business = Business()
        db.add(business)
    else:
        affected = impact.newly_outside(
            db,
            old_business=[(h.weekday, h.start_time, h.end_time) for h in business.hours],
            new_business=[(h.weekday, h.start_time, h.end_time) for h in data.hours],
        )
        impact.require_confirmation(db, affected, data.confirm_impact, "horario del establecimiento")
    business.name = data.name
    business.category = data.category
    business.operation_mode = data.operation_mode.value
    business.address = data.address
    business.contact = data.contact
    business.home_service_enabled = data.home_service_enabled
    business.hours = [
        BusinessHours(weekday=h.weekday, start_time=h.start_time, end_time=h.end_time)
        for h in data.hours
    ]
    impact.record_impact(db, affected, actor_user_id, "horario del establecimiento")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "business_exists", "Ya existe un establecimiento") from exc
    return business
