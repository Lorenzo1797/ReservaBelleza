from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Bogota")
GRID_MINUTES = 30
MAX_ADVANCE_DAYS = 60


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def local_date(moment: datetime) -> date:
    return moment.astimezone(TZ).date()


def at_local(day: date, clock: time) -> datetime:
    return datetime.combine(day, clock, tzinfo=TZ)


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = at_local(day, time.min)
    return start, start + timedelta(days=1)
