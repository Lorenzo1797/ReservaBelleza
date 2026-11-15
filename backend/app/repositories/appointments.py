import datetime as dt
from collections.abc import Iterable

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import Appointment, AppointmentHistory, AppointmentStatus, Client, Professional, Service

ACTIVE = (AppointmentStatus.PENDING.value, AppointmentStatus.CONFIRMED.value)


def lock_professional(db: Session, professional_id: int) -> Professional | None:
    return db.scalar(
        select(Professional)
        .where(Professional.id == professional_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def get_appointment(db: Session, appointment_id: int, *, lock: bool = False) -> Appointment | None:
    stmt = select(Appointment).where(Appointment.id == appointment_id)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    return db.scalar(stmt)


def active_intervals(
    db: Session,
    professional_id: int,
    window_start: dt.datetime,
    window_end: dt.datetime,
    *,
    exclude_id: int | None = None,
) -> list[tuple[dt.datetime, dt.datetime]]:
    stmt = select(Appointment.start_at, Appointment.blocked_end_at).where(
        Appointment.professional_id == professional_id,
        Appointment.status.in_(ACTIVE),
        Appointment.start_at < window_end,
        Appointment.blocked_end_at > window_start,
    )
    if exclude_id is not None:
        stmt = stmt.where(Appointment.id != exclude_id)
    return [(s, e) for s, e in db.execute(stmt)]


def add_history(
    db: Session,
    appointment_id: int,
    actor_user_id: int,
    old_status: str | None,
    new_status: str,
    note: str | None = None,
) -> int:
    row = AppointmentHistory(
        appointment_id=appointment_id,
        actor_user_id=actor_user_id,
        old_status=old_status,
        new_status=new_status,
        note=note,
    )
    db.add(row)
    db.flush()
    return row.id


def history_for(db: Session, appointment_ids: Iterable[int]) -> dict[int, list[AppointmentHistory]]:
    result: dict[int, list[AppointmentHistory]] = {}
    ids = list(appointment_ids)
    if not ids:
        return result
    rows = db.scalars(
        select(AppointmentHistory)
        .where(AppointmentHistory.appointment_id.in_(ids))
        .order_by(AppointmentHistory.changed_at, AppointmentHistory.id)
    )
    for row in rows:
        result.setdefault(row.appointment_id, []).append(row)
    return result


def search(
    db: Session,
    *,
    client_scope: int | None,
    professional_scope: int | None,
    start_from: dt.datetime | None,
    start_to: dt.datetime | None,
    status: str | None,
    professional_id: int | None,
    client_id: int | None,
    limit: int,
    offset: int,
) -> list[Appointment]:
    conditions = []
    if client_scope is not None:
        conditions.append(Appointment.client_id == client_scope)
    if professional_scope is not None:
        conditions.append(Appointment.professional_id == professional_scope)
    if start_from is not None:
        conditions.append(Appointment.start_at >= start_from)
    if start_to is not None:
        conditions.append(Appointment.start_at < start_to)
    if status is not None:
        conditions.append(Appointment.status == status)
    if professional_id is not None:
        conditions.append(Appointment.professional_id == professional_id)
    if client_id is not None:
        conditions.append(Appointment.client_id == client_id)
    stmt = (
        select(Appointment)
        .where(and_(*conditions))
        .order_by(Appointment.start_at, Appointment.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


def services_by_id(db: Session, ids: set[int]) -> dict[int, Service]:
    return {s.id: s for s in db.scalars(select(Service).where(Service.id.in_(ids)))} if ids else {}


def professionals_by_id(db: Session, ids: set[int]) -> dict[int, Professional]:
    rows = db.scalars(select(Professional).where(Professional.id.in_(ids))) if ids else []
    return {p.id: p for p in rows}


def clients_by_id(db: Session, ids: set[int]) -> dict[int, Client]:
    return {c.id: c for c in db.scalars(select(Client).where(Client.id.in_(ids)))} if ids else {}


def client_by_telegram(db: Session, telegram_user_id: int) -> Client | None:
    return db.scalar(select(Client).where(Client.telegram_user_id == telegram_user_id))


def list_clients(db: Session, *, query: str | None, limit: int, offset: int) -> list[Client]:
    stmt = select(Client).order_by(Client.name, Client.id).limit(limit).offset(offset)
    if query:
        like = f"%{query}%"
        stmt = stmt.where(Client.name.ilike(like) | Client.phone.ilike(like))
    return list(db.scalars(stmt))
