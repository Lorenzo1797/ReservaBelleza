"""Cálculo puro de franjas (sin acceso a BD). Intervalos semiabiertos [inicio, fin)."""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta

from app.timeutil import GRID_MINUTES, TZ, at_local

Interval = tuple[datetime, datetime]
_STEP = timedelta(minutes=GRID_MINUTES)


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
) -> list[datetime]:
    """Inicios cada 30 min cuyo intervalo bloqueado completo cabe y no choca con citas activas."""
    slots: list[datetime] = []
    for w_start, w_end in windows:
        start = _first_grid_start(w_start)
        while start + blocked <= w_end:
            if start > now and not overlaps(busy, start, start + blocked):
                slots.append(start)
            start += _STEP
    return slots
