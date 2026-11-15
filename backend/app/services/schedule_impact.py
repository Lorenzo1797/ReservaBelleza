"""Impacto de cambios de configuración sobre citas futuras (D-1 y D-2).

Las citas nunca se cancelan ni se mueven automáticamente: el servicio solo informa y exige confirmación.
"""

import datetime as dt
from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Appointment
from app.repositories import appointments as appt_repo
from app.repositories import catalog as catalog_repo
from app.services import scheduling
from app.timeutil import TZ, now_utc

MAX_LISTED = 20
Row = tuple[int, dt.time, dt.time]  # (weekday, inicio, fin)


def describe(db: Session, appts: list[Appointment]) -> list[dict]:
    pros = appt_repo.professionals_by_id(db, {a.professional_id for a in appts})
    return [
        {
            "appointment_id": a.id,
            "start_at": a.start_at.astimezone(TZ).isoformat(),
            "service": a.service_name_snapshot,
            "professional": pros[a.professional_id].name,
            "status": a.status,
        }
        for a in appts[:MAX_LISTED]
    ]


def ensure_no_future_appointments(db: Session, professional_id: int) -> None:
    """D-1: no se desactiva a un profesional con citas futuras activas."""
    appts = appt_repo.future_active(db, now_utc(), professional_id=professional_id)
    if appts:
        raise AppError(
            409,
            "professional_has_future_appointments",
            f"El profesional tiene {len(appts)} cita(s) futura(s) activa(s). "
            "Cancélelas o reprográmelas antes de desactivarlo.",
            details=describe(db, appts),
        )


def _outside(
    db: Session, appts: list[Appointment], business_rows: Iterable[Row], pro_rows: dict[int, list[Row]]
) -> set[int]:
    business_rows = list(business_rows)
    result: set[int] = set()
    for a in appts:
        day = a.start_at.astimezone(TZ).date()
        weekday = day.weekday()
        rows = pro_rows.get(a.professional_id)
        if rows is None:
            rows = [(r.weekday, r.start_time, r.end_time) for r in catalog_repo.get_availability(db, a.professional_id)]
            pro_rows[a.professional_id] = rows
        windows = scheduling.working_windows(
            day,
            [(s, e) for w, s, e in business_rows if w == weekday],
            [(s, e) for w, s, e in rows if w == weekday],
        )
        if not scheduling.fits(windows, a.blocked_start_at, a.blocked_end_at):
            result.add(a.id)
    return result


def newly_outside(
    db: Session,
    *,
    old_business: list[Row],
    new_business: list[Row],
    professional_id: int | None = None,
    new_pro_rows: list[Row] | None = None,
) -> list[Appointment]:
    """Citas futuras que cabían en el horario vigente y dejarían de caber con el nuevo."""
    appts = appt_repo.future_active(db, now_utc(), professional_id=professional_id)
    if not appts:
        return []
    before = _outside(db, appts, old_business, {})
    override = {professional_id: new_pro_rows} if professional_id is not None and new_pro_rows is not None else {}
    after = _outside(db, appts, new_business, override)
    return [a for a in appts if a.id in after and a.id not in before]


def require_confirmation(db: Session, affected: list[Appointment], confirmed: bool, what: str) -> None:
    if affected and not confirmed:
        raise AppError(
            409,
            "schedule_change_affects_appointments",
            f"El cambio de {what} deja {len(affected)} cita(s) futura(s) fuera del nuevo horario. "
            "Las citas se conservan; confirme para aplicarlo y atiéndalas o reprográmelas manualmente.",
            details=describe(db, affected),
        )


def record_impact(db: Session, affected: list[Appointment], actor_user_id: int | None, what: str) -> None:
    """Deja constancia en el historial de cada cita afectada (sin cambiar su estado)."""
    if actor_user_id is None:
        return
    for a in affected:
        appt_repo.add_history(
            db, a.id, actor_user_id, a.status, a.status, f"Cambio de {what}: la cita queda fuera del nuevo horario"
        )
