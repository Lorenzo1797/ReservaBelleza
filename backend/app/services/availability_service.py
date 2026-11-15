import datetime as dt

from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Modality, OperationMode
from app.repositories import catalog as catalog_repo
from app.schemas.appointments import AvailabilityProfessional, AvailabilityResponse
from app.services import booking_rules as rules
from app.services.business_service import require_business
from app.timeutil import MAX_ADVANCE_DAYS, local_date, now_utc


def get_availability(
    db: Session,
    *,
    service_id: int,
    day: dt.date,
    modality: Modality,
    professional_id: int | None,
    zone_id: int | None,
) -> AvailabilityResponse:
    business = require_business(db)
    service = catalog_repo.get_service(db, service_id)
    if service is None:
        raise AppError(404, "service_not_found", "Servicio inexistente")
    if not service.active:
        raise AppError(400, "service_inactive", "El servicio está inactivo")
    zone, _ = rules.resolve_modality(db, business, service, modality, zone_id, None, require_address=False)

    today = local_date(now_utc())
    if day < today or day > today + dt.timedelta(days=MAX_ADVANCE_DAYS):
        raise AppError(400, "date_out_of_range", f"La fecha debe estar entre hoy y {MAX_ADVANCE_DAYS} días")

    travel = dt.timedelta(minutes=zone.travel_minutes if zone else 0)
    duration = dt.timedelta(minutes=service.duration_minutes)
    pros = rules.eligible_professionals(db, business, service_id)
    if professional_id is not None:
        pros = [p for p in pros if p.id == professional_id]
    result = []
    for pro in pros:
        slots = rules.compute_slots(db, business, pro.id, day, duration, travel)
        result.append(AvailabilityProfessional(professional_id=pro.id, name=pro.name, slots=slots))
    if business.operation_mode == OperationMode.MULTI_PROFESSIONAL.value:
        result = [p for p in result if p.slots]
    return AvailabilityResponse(date=day, professionals=result)
