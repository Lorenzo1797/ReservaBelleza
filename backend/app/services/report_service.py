"""Informe básico para el administrador (definiciones D-5).

- Atendidas = COMPLETED; canceladas = CANCELLED; ausencias = NO_SHOW (conteos por estado de `by_status`).
- Servicios más reservados = conteo de citas no canceladas (incluye PENDING, CONFIRMED, COMPLETED y NO_SHOW).
- "Tiempo comprometido" (campos `occupancy_*`/`booked_minutes`, nombre conservado por contrato) = minutos
  reservados / minutos disponibles. NO es tiempo atendido: cuenta también citas aún no realizadas.
- disponibles: suma, por cada día del rango, de las ventanas de trabajo (horario del negocio ∩ disponibilidad
  del profesional, sin pausas);
- reservados: unión de los intervalos [inicio bloqueado, fin bloqueado) de sus citas no canceladas, recortada a
  esas ventanas. La unión evita contar dos veces un mismo minuto y el bloqueo incluye el desplazamiento de
  ida y de vuelta en las citas a domicilio.
"""

import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Appointment, Professional
from app.schemas.reports import ProfessionalOccupancy, ReportSummary, StatusCounts, TopService
from app.services import booking_rules as rules
from app.services import scheduling
from app.services.business_service import require_business
from app.timeutil import day_bounds, local_date, now_utc

MAX_RANGE_DAYS = 366


def _minutes(intervals: list[scheduling.Interval]) -> float:
    return sum((end - start).total_seconds() for start, end in intervals) / 60


def default_range(today: dt.date) -> tuple[dt.date, dt.date]:
    first = today.replace(day=1)
    nxt = (first + dt.timedelta(days=32)).replace(day=1)
    return first, nxt - dt.timedelta(days=1)


def summary(db: Session, date_from: dt.date | None, date_to: dt.date | None) -> ReportSummary:
    if date_from is None or date_to is None:
        d_from, d_to = default_range(local_date(now_utc()))
        date_from, date_to = date_from or d_from, date_to or d_to
    if date_to < date_from:
        raise AppError(400, "invalid_range", "La fecha final es anterior a la inicial")
    if (date_to - date_from).days + 1 > MAX_RANGE_DAYS:
        raise AppError(400, "range_too_large", "El rango máximo es de 366 días")

    start = day_bounds(date_from)[0]
    end = day_bounds(date_to)[1]
    in_range = (Appointment.start_at >= start, Appointment.start_at < end)

    counts = StatusCounts()
    for status, n in db.execute(
        select(Appointment.status, func.count()).where(*in_range).group_by(Appointment.status)
    ):
        setattr(counts, status, n)

    top_rows = db.execute(
        select(
            Appointment.service_id,
            func.count().label("n"),
            func.max(Appointment.service_name_snapshot).label("name"),
        )
        .where(*in_range, Appointment.status != "CANCELLED")
        .group_by(Appointment.service_id)
        .order_by(func.count().desc(), Appointment.service_id)
        .limit(5)
    ).all()
    top = [TopService(service_id=r.service_id, name=r.name, appointments=r.n) for r in top_rows]

    business = require_business(db)
    days = [date_from + dt.timedelta(days=i) for i in range((date_to - date_from).days + 1)]
    occupancy: list[ProfessionalOccupancy] = []
    for pro in db.scalars(select(Professional).where(Professional.active.is_(True)).order_by(Professional.id)):
        windows: list[scheduling.Interval] = []
        for day in days:
            windows += rules.free_windows(db, business, pro.id, day)
        busy = scheduling.merge(
            (a_start, a_end)
            for a_start, a_end in db.execute(
                select(Appointment.blocked_start_at, Appointment.blocked_end_at).where(
                    Appointment.professional_id == pro.id, Appointment.status != "CANCELLED", *in_range
                )
            )
        )
        booked = _minutes(scheduling.intersect(busy, scheduling.merge(windows)))
        available = _minutes(windows)
        percent = round(100 * booked / available, 1) if available else 0.0
        occupancy.append(
            ProfessionalOccupancy(
                professional_id=pro.id,
                name=pro.name,
                booked_minutes=round(booked),
                available_minutes=round(available),
                occupancy_percent=min(percent, 100.0),
            )
        )

    return ReportSummary(
        date_from=date_from,
        date_to=date_to,
        total=sum(counts.model_dump().values()),
        by_status=counts,
        occupancy=occupancy,
        top_services=top,
    )
