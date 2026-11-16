from collections.abc import Iterable

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    Availability,
    Business,
    BusinessRole,
    CoverageZone,
    Professional,
    ProfessionalService,
    Service,
    User,
)


def get_business(db: Session, *, lock: bool = False, share: bool = False) -> Business | None:
    stmt = select(Business)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    elif share:
        stmt = stmt.with_for_update(read=True).execution_options(populate_existing=True)
    return db.scalar(stmt)


def get_service(db: Session, service_id: int) -> Service | None:
    return db.get(Service, service_id)


def list_services(db: Session, *, include_inactive: bool) -> list[Service]:
    stmt = select(Service).order_by(Service.name, Service.id)
    if not include_inactive:
        stmt = stmt.where(Service.active.is_(True))
    return list(db.scalars(stmt))


def get_professional(db: Session, professional_id: int, *, lock: bool = False) -> Professional | None:
    stmt = select(Professional).where(Professional.id == professional_id)
    if lock:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def count_active_professionals(db: Session, *, exclude_id: int | None = None) -> int:
    stmt = select(func.count()).select_from(Professional).where(Professional.active.is_(True))
    if exclude_id is not None:
        stmt = stmt.where(Professional.id != exclude_id)
    return db.scalar(stmt) or 0


def list_professionals(
    db: Session, *, include_inactive: bool, service_id: int | None = None
) -> list[Professional]:
    stmt = select(Professional).order_by(Professional.name, Professional.id)
    if not include_inactive:
        stmt = stmt.where(Professional.active.is_(True))
    if service_id is not None:
        stmt = stmt.where(
            Professional.id.in_(
                select(ProfessionalService.professional_id).where(
                    ProfessionalService.service_id == service_id
                )
            )
        )
    return list(db.scalars(stmt))


def service_ids_by_professional(db: Session, professional_ids: Iterable[int]) -> dict[int, list[int]]:
    result: dict[int, list[int]] = {pid: [] for pid in professional_ids}
    rows = db.execute(
        select(ProfessionalService.professional_id, ProfessionalService.service_id)
        .where(ProfessionalService.professional_id.in_(list(result)))
        .order_by(ProfessionalService.service_id)
    )
    for pid, sid in rows:
        result[pid].append(sid)
    return result


def is_enabled(db: Session, professional_id: int, service_id: int) -> bool:
    return db.get(ProfessionalService, (professional_id, service_id)) is not None


def replace_professional_services(db: Session, professional_id: int, service_ids: set[int]) -> None:
    db.execute(delete(ProfessionalService).where(ProfessionalService.professional_id == professional_id))
    db.add_all(ProfessionalService(professional_id=professional_id, service_id=s) for s in service_ids)


def existing_service_ids(db: Session, ids: set[int]) -> set[int]:
    return set(db.scalars(select(Service.id).where(Service.id.in_(ids)))) if ids else set()


def get_availability(db: Session, professional_id: int) -> list[Availability]:
    return list(
        db.scalars(
            select(Availability)
            .where(Availability.professional_id == professional_id)
            .order_by(Availability.weekday, Availability.start_time)
        )
    )


def replace_availability(db: Session, professional_id: int, rows: list[Availability]) -> None:
    db.execute(delete(Availability).where(Availability.professional_id == professional_id))
    db.add_all(rows)


def get_zone(db: Session, zone_id: int) -> CoverageZone | None:
    return db.get(CoverageZone, zone_id)


def list_zones(db: Session, *, include_inactive: bool) -> list[CoverageZone]:
    stmt = select(CoverageZone).order_by(CoverageZone.name)
    if not include_inactive:
        stmt = stmt.where(CoverageZone.active.is_(True))
    return list(db.scalars(stmt))


def zone_name_taken(db: Session, name: str, *, exclude_id: int | None = None) -> bool:
    stmt = select(CoverageZone.id).where(func.lower(CoverageZone.name) == name.lower())
    if exclude_id is not None:
        stmt = stmt.where(CoverageZone.id != exclude_id)
    return db.scalar(stmt) is not None


def get_user_by_telegram_id(db: Session, telegram_user_id: int) -> User | None:
    return db.scalar(select(User).where(User.telegram_user_id == telegram_user_id))


def list_staff(db: Session) -> list[tuple[BusinessRole, User]]:
    rows = db.execute(
        select(BusinessRole, User).join(User, User.id == BusinessRole.user_id).order_by(User.id)
    )
    return [(role, user) for role, user in rows]
