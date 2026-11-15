"""Encola notificaciones de citas. No llama a Telegram: solo escribe filas en `notification`
dentro de la misma transacción que la cita, así nunca se envía algo que no quedó guardado."""

import datetime as dt
import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Appointment,
    Business,
    BusinessRole,
    Client,
    Modality,
    Notification,
    NotificationEvent as E,
    Professional,
    Role,
    User,
)
from app.timeutil import TZ

logger = logging.getLogger("reservabelleza.notifications")

_DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_MONTHS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def format_when(moment: dt.datetime) -> str:
    local = moment.astimezone(TZ)
    hour12 = local.hour % 12 or 12
    suffix = "a. m." if local.hour < 12 else "p. m."
    return (
        f"{_DAYS[local.weekday()]} {local.day} de {_MONTHS[local.month - 1]}, "
        f"{hour12}:{local.minute:02d} {suffix}"
    )


def _staff_telegram_ids(db: Session) -> set[int]:
    ids = set(get_settings().admin_ids)
    rows = db.scalars(
        select(User.telegram_user_id)
        .join(BusinessRole, BusinessRole.user_id == User.id)
        .where(BusinessRole.role == Role.RECEPTIONIST.value, BusinessRole.active.is_(True))
    )
    return ids | set(rows)


def _where(appt: Appointment, business: Business | None) -> str:
    if appt.modality == Modality.HOME.value:
        return f"A domicilio: {appt.address}"
    place = business.address if business and business.address else "En el establecimiento"
    return f"En el establecimiento: {place}" if business and business.address else place


def _details(appt: Appointment, pro: Professional, business: Business | None) -> str:
    lines = [
        f"Servicio: {appt.service_name_snapshot}",
        f"Fecha: {format_when(appt.start_at)}",
        f"Profesional: {pro.name}",
        f"Modalidad: {'A domicilio' if appt.modality == Modality.HOME.value else 'En el establecimiento'}",
        _where(appt, business),
    ]
    if business and business.contact:
        lines.append(f"Contacto: {business.contact}")
    return "\n".join(lines)


def _insert(
    db: Session, event: E, appt: Appointment, telegram_id: int, text: str, key: str
) -> None:
    stmt = (
        pg_insert(Notification)
        .values(
            event_type=event.value,
            appointment_id=appt.id,
            recipient_telegram_id=telegram_id,
            text=text,
            dedupe_key=key,
            appointment_start_at=appt.start_at,
        )
        .on_conflict_do_nothing(index_elements=["dedupe_key"])
    )
    db.execute(stmt)


def enqueue_for_change(
    db: Session,
    appt: Appointment,
    event: E,
    *,
    change_id: int,
    previous: tuple[dt.datetime, str] | None = None,
    alert_staff: bool = False,
) -> None:
    """`change_id` es el id de la fila de historial: identifica el hecho y evita duplicados."""
    try:
        with db.begin_nested():
            _enqueue(db, appt, event, change_id, previous, alert_staff)
    except Exception:  # noqa: BLE001 - un fallo de la cola nunca debe deshacer la reserva
        logger.exception("No se pudo encolar la notificación de la cita %s", appt.id)


def _enqueue(
    db: Session,
    appt: Appointment,
    event: E,
    change_id: int,
    previous: tuple[dt.datetime, str] | None,
    alert_staff: bool,
) -> None:
    pro = db.get(Professional, appt.professional_id)
    client = db.get(Client, appt.client_id)
    business = db.scalar(select(Business))
    details = _details(appt, pro, business)

    if client is not None and client.telegram_user_id is not None:
        title = {
            E.REQUEST_RECEIVED: "Recibimos tu solicitud de cita ✨\nTe avisaremos cuando sea confirmada.",
            E.CONFIRMED: "Tu cita está confirmada ✅",
            E.RESCHEDULED: "Tu cita fue modificada 🗓️",
            E.CANCELLED: "Tu cita fue cancelada ❌",
        }[event]
        body = f"{title}\n\n{details}"
        if event == E.RESCHEDULED and previous:
            body += f"\n\nAntes: {format_when(previous[0])} con {previous[1]}"
        _insert(db, event, appt, client.telegram_user_id, body, f"{event.value}:{change_id}:client")

    if alert_staff and event == E.REQUEST_RECEIVED:
        body = (
            "Nueva solicitud de cita pendiente 🔔\n\n"
            f"Cliente: {client.name if client else '—'}\n{details}"
        )
        for telegram_id in sorted(_staff_telegram_ids(db)):
            _insert(
                db, E.REQUEST_FOR_STAFF, appt, telegram_id, body,
                f"{E.REQUEST_FOR_STAFF.value}:{change_id}:{telegram_id}",
            )


def build_reminder_text(db: Session, appt: Appointment) -> str:
    pro = db.get(Professional, appt.professional_id)
    business = db.scalar(select(Business))
    return f"Recordatorio: tu cita es en 24 horas ⏰\n\n{_details(appt, pro, business)}"


def enqueue_due_reminders(db: Session, now: dt.datetime, lead: dt.timedelta = dt.timedelta(hours=24)) -> int:
    """Encola un único recordatorio por cita CONFIRMED que empieza dentro de `lead` y aún no lo recibió.

    La clave incluye el inicio: si la cita se reprograma, se programa un recordatorio nuevo.
    """
    appts = db.scalars(
        select(Appointment).where(
            Appointment.status == "CONFIRMED",
            Appointment.reminder_sent_at.is_(None),
            Appointment.start_at > now,
            Appointment.start_at <= now + lead,
        )
    ).all()
    created = 0
    for appt in appts:
        client = db.get(Client, appt.client_id)
        if client is None or client.telegram_user_id is None:
            continue
        key = f"REMINDER:{appt.id}:{int(appt.start_at.timestamp())}"
        before = db.scalar(select(Notification.id).where(Notification.dedupe_key == key))
        if before is not None:
            continue
        _insert(db, E.REMINDER, appt, client.telegram_user_id, build_reminder_text(db, appt), key)
        created += 1
    db.commit()
    return created
