import datetime as dt

from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Business, CoverageZone, Modality, OperationMode, Service
from app.repositories import appointments as appt_repo
from app.repositories import catalog as catalog_repo
from app.services import scheduling
from app.timeutil import MAX_ADVANCE_DAYS, TZ, day_bounds, local_date, now_utc


def validate_horizon(start: dt.datetime, now: dt.datetime) -> None:
    if start <= now:
        raise AppError(400, "past_date", "No se permiten reservas en el pasado")
    if local_date(start) > local_date(now) + dt.timedelta(days=MAX_ADVANCE_DAYS):
        raise AppError(400, "beyond_horizon", f"Solo se reserva hasta {MAX_ADVANCE_DAYS} días hacia adelante")


def resolve_modality(
    db: Session,
    business: Business,
    service: Service,
    modality: Modality,
    zone_id: int | None,
    address: str | None,
    *,
    require_address: bool,
) -> tuple[CoverageZone | None, str | None]:
    """Devuelve (zona, dirección). IN_PLACE descarta zona y dirección."""
    if modality == Modality.IN_PLACE:
        return None, None
    if not business.home_service_enabled:
        raise AppError(400, "home_not_enabled", "El establecimiento no ofrece servicio a domicilio")
    if not service.home_service_enabled:
        raise AppError(400, "service_home_not_enabled", "El servicio no se ofrece a domicilio")
    zone = catalog_repo.get_zone(db, zone_id) if zone_id is not None else None
    if zone is None or not zone.active:
        raise AppError(400, "zone_invalid", "La zona de cobertura no existe o está inactiva")
    clean = address.strip() if address else None
    if require_address and not clean:
        raise AppError(400, "address_required", "La modalidad a domicilio requiere dirección")
    return zone, clean


def eligible_professionals(db: Session, business: Business, service_id: int) -> list:
    pros = catalog_repo.list_professionals(db, include_inactive=False, service_id=service_id)
    if business.operation_mode == OperationMode.INDEPENDENT.value:
        return pros[:1]
    return pros


def free_windows(
    db: Session, business: Business, professional_id: int, day: dt.date
) -> list[scheduling.Interval]:
    weekday = day.weekday()
    business_rows = [(h.start_time, h.end_time) for h in business.hours if h.weekday == weekday]
    pro_rows = [
        (a.start_time, a.end_time)
        for a in catalog_repo.get_availability(db, professional_id)
        if a.weekday == weekday
    ]
    return scheduling.working_windows(day, business_rows, pro_rows)


def ensure_slot_free(
    db: Session,
    business: Business,
    professional_id: int,
    span: scheduling.Span,
    *,
    exclude_id: int | None = None,
) -> None:
    """Debe ejecutarse con el profesional bloqueado (FOR UPDATE) para ser atómico."""
    day = span.start.astimezone(TZ).date()
    windows = free_windows(db, business, professional_id, day)
    if not scheduling.fits(windows, span.blocked_start, span.blocked_end):
        raise AppError(409, "outside_schedule", "El horario queda fuera de la disponibilidad")
    day_start, day_end = day_bounds(day)
    busy = appt_repo.active_intervals(db, professional_id, day_start, day_end, exclude_id=exclude_id)
    if scheduling.overlaps(busy, span.blocked_start, span.blocked_end):
        raise AppError(409, "slot_conflict", "El horario ya no está disponible")


def compute_slots(
    db: Session,
    business: Business,
    professional_id: int,
    day: dt.date,
    duration: dt.timedelta,
    travel: dt.timedelta = dt.timedelta(0),
) -> list[dt.datetime]:
    windows = free_windows(db, business, professional_id, day)
    if not windows:
        return []
    day_start, day_end = day_bounds(day)
    busy = appt_repo.active_intervals(db, professional_id, day_start, day_end)
    return scheduling.candidate_slots(windows, busy, duration + travel, now_utc(), lead=travel)
