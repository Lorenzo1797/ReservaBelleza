"""Cálculo puro de franjas (sin acceso a BD). Intervalos semiabiertos [inicio, fin)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.timeutil import GRID_MINUTES, TZ, at_local

Interval = tuple[datetime, datetime]
_STEP = timedelta(minutes=GRID_MINUTES)


@dataclass(frozen=True)
class Span:
    """Intervalo de una cita. Única fuente de la regla de desplazamiento (D-3).

    La cita a domicilio reserva `travel` antes y después del servicio; la presencial usa travel = 0.
    """

    blocked_start: datetime
    start: datetime
    service_end: datetime
    blocked_end: datetime


def make_span(start: datetime, duration: timedelta, travel: timedelta = timedelta(0)) -> Span:
    service_end = start + duration
    return Span(start - travel, start, service_end, service_end + travel)


def merge(intervals: Iterable[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def intersect(a: list[Interval], b: list[Interval]) -> list[Interval]:
    result: list[Interval] = []
    for a_start, a_end in a:
        for b_start, b_end in b:
            start, end = max(a_start, b_start), min(a_end, b_end)
            if start < end:
                result.append((start, end))
    return merge(result)


def to_intervals(day: date, rows: Iterable[tuple[time, time]]) -> list[Interval]:
    return merge((at_local(day, start), at_local(day, end)) for start, end in rows)


def working_windows(
    day: date, business_rows: Iterable[tuple[time, time]], pro_rows: Iterable[tuple[time, time]]
) -> list[Interval]:
    """Horas en que el negocio abre y el profesional trabaja; las pausas quedan fuera."""
    return intersect(to_intervals(day, business_rows), to_intervals(day, pro_rows))


def is_grid_aligned(moment: datetime) -> bool:
    local = moment.astimezone(TZ)
    return local.minute % GRID_MINUTES == 0 and local.second == 0 and local.microsecond == 0


def fits(windows: list[Interval], start: datetime, end: datetime) -> bool:
    return any(w_start <= start and end <= w_end for w_start, w_end in windows)


def overlaps(busy: Iterable[Interval], start: datetime, end: datetime) -> bool:
    return any(b_start < end and start < b_end for b_start, b_end in busy)


def _first_grid_start(window_start: datetime) -> datetime:
    local = window_start.astimezone(TZ)
    seconds = local.hour * 3600 + local.minute * 60 + local.second + (local.microsecond > 0)
    step = GRID_MINUTES * 60
    aligned = -(-seconds // step) * step
    return at_local(local.date(), time.min) + timedelta(seconds=aligned)


def candidate_slots(
    windows: list[Interval],
    busy: list[Interval],
    blocked: timedelta,
    now: datetime,
    lead: timedelta = timedelta(0),
) -> list[datetime]:
    """Inicios cada 30 min cuyo intervalo bloqueado [inicio - lead, inicio + blocked) cabe y no choca."""
    slots: list[datetime] = []
    for w_start, w_end in windows:
        start = _first_grid_start(w_start + lead)
        while start + blocked <= w_end:
            if start > now and not overlaps(busy, start - lead, start + blocked):
                slots.append(start)
            start += _STEP
    return slots
