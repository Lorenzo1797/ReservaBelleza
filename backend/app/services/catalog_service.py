from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import (
    Availability,
    Business,
    BusinessRole,
    CoverageZone,
    OperationMode,
    Professional,
    Role,
    Service,
    User,
)
from app.repositories import catalog as repo
from app.schemas.catalog import (
    AvailabilityIn,
    ProfessionalIn,
    ProfessionalPatch,
    ServiceIn,
    ServicePatch,
    StaffRoleIn,
    StaffRolePatch,
    ZoneIn,
    ZonePatch,
)
from app.services import schedule_impact as impact
from app.services.auth_service import AuthContext
from app.services.business_service import ensure_no_overlap, require_business

_NON_NULLABLE_SERVICE = ("name", "price", "duration_minutes", "active", "home_service_enabled")


def _reject_nulls(changes: dict, fields: tuple[str, ...]) -> None:
    for name in fields:
        if name in changes and changes[name] is None:
            raise AppError(400, "invalid_input", f"{name} no puede ser nulo")


def _commit(db: Session, code: str, message: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, code, message) from exc


# ---- Servicios -------------------------------------------------------------

def create_service(db: Session, data: ServiceIn) -> Service:
    service = Service(**data.model_dump())
    db.add(service)
    db.commit()
    return service


def update_service(db: Session, service_id: int, patch: ServicePatch) -> Service:
    service = repo.get_service(db, service_id)
    if service is None:
        raise AppError(404, "service_not_found", "Servicio inexistente")
    changes = patch.model_dump(exclude_unset=True)
    _reject_nulls(changes, _NON_NULLABLE_SERVICE)
    for key, value in changes.items():
        setattr(service, key, value)
    db.commit()
    return service


# ---- Profesionales ---------------------------------------------------------

def _validate_service_ids(db: Session, ids: list[int]) -> set[int]:
    wanted = set(ids)
    missing = wanted - repo.existing_service_ids(db, wanted)
    if missing:
        raise AppError(400, "unknown_service", f"Servicios inexistentes: {sorted(missing)}")
    return wanted


def _ensure_telegram_free(db: Session, telegram_user_id: int | None, own_id: int | None) -> None:
    if telegram_user_id is None:
        return
    for pro in repo.list_professionals(db, include_inactive=True):
        if pro.telegram_user_id == telegram_user_id and pro.id != own_id:
            raise AppError(409, "telegram_in_use", "Ese Telegram ID ya está asignado a un profesional")


def _ensure_independent_limit(business: Business, db: Session, *, exclude_id: int | None) -> None:
    if (
        business.operation_mode == OperationMode.INDEPENDENT.value
        and repo.count_active_professionals(db, exclude_id=exclude_id) >= 1
    ):
        raise AppError(
            409,
            "independent_single_professional",
            "En modo INDEPENDENT solo puede haber un profesional activo",
        )


def create_professional(db: Session, data: ProfessionalIn) -> tuple[Professional, list[int]]:
    business = require_business(db, lock=True)
    service_ids = _validate_service_ids(db, data.service_ids)
    _ensure_telegram_free(db, data.telegram_user_id, None)
    if data.active:
        _ensure_independent_limit(business, db, exclude_id=None)
    pro = Professional(name=data.name.strip(), telegram_user_id=data.telegram_user_id, active=data.active)
    db.add(pro)
    db.flush()
    repo.replace_professional_services(db, pro.id, service_ids)
    _commit(db, "professional_conflict", "No se pudo crear el profesional")
    return pro, sorted(service_ids)


def update_professional(
    db: Session, professional_id: int, patch: ProfessionalPatch
) -> tuple[Professional, list[int]]:
    business = require_business(db, lock=True)
    pro = repo.get_professional(db, professional_id, lock=True)
    if pro is None:
        raise AppError(404, "professional_not_found", "Profesional inexistente")
    changes = patch.model_dump(exclude_unset=True)
    _reject_nulls(changes, ("name", "active"))
    if changes.get("active") and not pro.active:
        _ensure_independent_limit(business, db, exclude_id=pro.id)
    if changes.get("active") is False and pro.active:
        impact.ensure_no_future_appointments(db, pro.id)
    if "telegram_user_id" in changes:
        _ensure_telegram_free(db, changes["telegram_user_id"], pro.id)
    for key in ("name", "telegram_user_id", "active"):
        if key in changes:
            setattr(pro, key, changes[key])
    if "service_ids" in changes:
        _reject_nulls(changes, ("service_ids",))
        repo.replace_professional_services(db, pro.id, _validate_service_ids(db, changes["service_ids"]))
    _commit(db, "professional_conflict", "No se pudo actualizar el profesional")
    return pro, repo.service_ids_by_professional(db, [pro.id])[pro.id]


# ---- Disponibilidad semanal -------------------------------------------------

def ensure_availability_access(ctx: AuthContext, professional_id: int, *, write: bool) -> None:
    if ctx.role == Role.ADMIN:
        return
    if ctx.role == Role.RECEPTIONIST and not write:
        return
    if ctx.role == Role.PROFESSIONAL and ctx.professional_id == professional_id:
        return
    raise AppError(403, "forbidden", "Permiso insuficiente")


def read_availability(db: Session, professional_id: int) -> list[Availability]:
    if repo.get_professional(db, professional_id) is None:
        raise AppError(404, "professional_not_found", "Profesional inexistente")
    return repo.get_availability(db, professional_id)


def write_availability(
    db: Session, professional_id: int, data: AvailabilityIn, actor_user_id: int | None = None
) -> list[Availability]:
    # El bloqueo de la fila serializa el reemplazo frente a reservas concurrentes (D-05: las citas no se tocan).
    if repo.get_professional(db, professional_id, lock=True) is None:
        raise AppError(404, "professional_not_found", "Profesional inexistente")
    ensure_no_overlap(data.intervals)
    business = repo.get_business(db)
    business_rows = [(h.weekday, h.start_time, h.end_time) for h in business.hours] if business else []
    new_rows = [(i.weekday, i.start_time, i.end_time) for i in data.intervals]
    affected = impact.newly_outside(
        db,
        old_business=business_rows,
        new_business=business_rows,
        professional_id=professional_id,
        new_pro_rows=new_rows,
    )
    impact.require_confirmation(db, affected, data.confirm_impact, "disponibilidad")
    rows = [
        Availability(
            professional_id=professional_id,
            weekday=i.weekday,
            start_time=i.start_time,
            end_time=i.end_time,
        )
        for i in data.intervals
    ]
    repo.replace_availability(db, professional_id, rows)
    impact.record_impact(db, affected, actor_user_id, "disponibilidad")
    db.commit()
    return repo.get_availability(db, professional_id)


# ---- Zonas ------------------------------------------------------------------

def create_zone(db: Session, data: ZoneIn) -> CoverageZone:
    name = data.name.strip()
    if repo.zone_name_taken(db, name):
        raise AppError(409, "zone_name_taken", "Ya existe una zona con ese nombre")
    zone = CoverageZone(name=name, travel_minutes=data.travel_minutes, active=data.active)
    db.add(zone)
    _commit(db, "zone_name_taken", "Ya existe una zona con ese nombre")
    return zone


def update_zone(db: Session, zone_id: int, patch: ZonePatch) -> CoverageZone:
    zone = repo.get_zone(db, zone_id)
    if zone is None:
        raise AppError(404, "zone_not_found", "Zona inexistente")
    changes = patch.model_dump(exclude_unset=True)
    _reject_nulls(changes, ("name", "travel_minutes", "active"))
    if "name" in changes:
        changes["name"] = changes["name"].strip()
        if repo.zone_name_taken(db, changes["name"], exclude_id=zone.id):
            raise AppError(409, "zone_name_taken", "Ya existe una zona con ese nombre")
    for key, value in changes.items():
        setattr(zone, key, value)
    _commit(db, "zone_name_taken", "Ya existe una zona con ese nombre")
    return zone


# ---- Personal ---------------------------------------------------------------

def assign_staff_role(db: Session, data: StaffRoleIn, admin_ids: set[int]) -> tuple[BusinessRole, User]:
    if data.telegram_user_id in admin_ids:
        raise AppError(400, "admin_not_assignable", "El administrador se define en TELEGRAM_ADMIN_IDS")
    business = require_business(db, lock=True)
    if data.role == Role.PROFESSIONAL:
        if data.professional_id is None:
            raise AppError(400, "professional_required", "PROFESSIONAL exige professional_id")
        if repo.get_professional(db, data.professional_id) is None:
            raise AppError(404, "professional_not_found", "Profesional inexistente")
    elif data.professional_id is not None:
        raise AppError(400, "invalid_input", "RECEPTIONIST no lleva professional_id")

    user = repo.get_user_by_telegram_id(db, data.telegram_user_id)
    if user is None:
        user = User(telegram_user_id=data.telegram_user_id, display_name=f"Usuario {data.telegram_user_id}")
        db.add(user)
        db.flush()
    link = db.get(BusinessRole, user.id)
    if link is None:
        link = BusinessRole(user_id=user.id, business_id=business.id, role=data.role.value)
        db.add(link)
    link.role = data.role.value
    link.professional_id = data.professional_id
    link.active = True
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "professional_already_linked", "El profesional ya está vinculado a otro usuario") from exc
    return link, user


def update_staff_role(
    db: Session, user_id: int, patch: StaffRolePatch, admin_ids: set[int]
) -> tuple[BusinessRole, User]:
    """Cambia rol o estado de un empleado; nunca borra usuario, citas ni historial."""
    user = db.get(User, user_id)
    link = db.get(BusinessRole, user_id) if user else None
    if user is None or link is None:
        raise AppError(404, "staff_not_found", "No hay un empleado con ese identificador")
    if user.telegram_user_id in admin_ids:
        raise AppError(409, "admin_protected", "El administrador inicial no puede modificarse aquí")
    changes = patch.model_dump(exclude_unset=True)
    if changes.get("active") is None:
        changes.pop("active", None)
    if changes.get("role") is None:
        changes.pop("role", None)
    role = changes.get("role", Role(link.role))
    role = role.value if isinstance(role, Role) else role
    pro_id = changes["professional_id"] if "professional_id" in changes else link.professional_id
    if role == Role.RECEPTIONIST.value:
        if "professional_id" in changes and changes["professional_id"] is not None:
            raise AppError(400, "invalid_input", "RECEPTIONIST no lleva professional_id")
        pro_id = None
    else:
        if pro_id is None:
            raise AppError(400, "professional_required", "PROFESSIONAL exige professional_id")
        if repo.get_professional(db, pro_id) is None:
            raise AppError(404, "professional_not_found", "Profesional inexistente")
    link.role = role
    link.professional_id = pro_id
    if "active" in changes:
        link.active = changes["active"]
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "professional_already_linked", "El profesional ya está vinculado a otro usuario") from exc
    return link, user
