from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_context, require_roles
from app.config import Settings, get_settings
from app.database import get_db
from app.errors import AppError
from app.models import Client, Role
from app.repositories import appointments as appt_repo
from app.repositories import catalog as repo
from app.schemas.catalog import (
    AvailabilityIn,
    AvailabilityOut,
    BusinessIn,
    BusinessOut,
    ClientOut,
    ClientPatch,
    IntervalOut,
    ProfessionalIn,
    ProfessionalOut,
    ProfessionalPatch,
    ServiceIn,
    ServiceOut,
    ServicePatch,
    StaffRoleIn,
    StaffRoleOut,
    StaffRolePatch,
    ZoneIn,
    ZoneOut,
    ZonePatch,
)
from app.services import business_service, catalog_service
from app.services.auth_service import AuthContext

router = APIRouter(prefix="/api", tags=["catalog"])

_STAFF = (Role.ADMIN, Role.RECEPTIONIST)
admin_only = require_roles(Role.ADMIN)
staff_only = require_roles(*_STAFF)


# ---- Establecimiento --------------------------------------------------------

@router.get("/business", response_model=BusinessOut)
def get_business(db: Session = Depends(get_db), _: AuthContext = Depends(get_current_context)):
    return business_service.business_out(business_service.require_business(db))


@router.put("/business", response_model=BusinessOut)
def put_business(data: BusinessIn, db: Session = Depends(get_db), ctx: AuthContext = Depends(admin_only)):
    return business_service.business_out(business_service.save_business(db, data, ctx.user.id))


# ---- Servicios --------------------------------------------------------------

@router.get("/services", response_model=list[ServiceOut])
def list_services(db: Session = Depends(get_db), ctx: AuthContext = Depends(get_current_context)):
    return repo.list_services(db, include_inactive=ctx.role in _STAFF)


@router.post("/services", response_model=ServiceOut, status_code=201)
def create_service(data: ServiceIn, db: Session = Depends(get_db), _: AuthContext = Depends(admin_only)):
    return catalog_service.create_service(db, data)


@router.patch("/services/{service_id}", response_model=ServiceOut)
def patch_service(
    service_id: int, data: ServicePatch, db: Session = Depends(get_db), _: AuthContext = Depends(admin_only)
):
    return catalog_service.update_service(db, service_id, data)


# ---- Profesionales ----------------------------------------------------------

def _pro_out(pro, service_ids, ctx: AuthContext) -> ProfessionalOut:
    if ctx.role not in _STAFF:
        return ProfessionalOut(id=pro.id, name=pro.name)
    return ProfessionalOut(
        id=pro.id,
        name=pro.name,
        active=pro.active,
        service_ids=service_ids,
        telegram_user_id=pro.telegram_user_id if ctx.role == Role.ADMIN else None,
    )


@router.get("/professionals", response_model=list[ProfessionalOut], response_model_exclude_none=True)
def list_professionals(
    service_id: int | None = None,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(get_current_context),
):
    pros = repo.list_professionals(db, include_inactive=ctx.role in _STAFF, service_id=service_id)
    ids = repo.service_ids_by_professional(db, [p.id for p in pros])
    return [_pro_out(p, ids[p.id], ctx) for p in pros]


@router.post("/professionals", response_model=ProfessionalOut, status_code=201, response_model_exclude_none=True)
def create_professional(
    data: ProfessionalIn, db: Session = Depends(get_db), ctx: AuthContext = Depends(admin_only)
):
    pro, ids = catalog_service.create_professional(db, data)
    return _pro_out(pro, ids, ctx)


@router.patch("/professionals/{professional_id}", response_model=ProfessionalOut, response_model_exclude_none=True)
def patch_professional(
    professional_id: int,
    data: ProfessionalPatch,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(admin_only),
):
    pro, ids = catalog_service.update_professional(db, professional_id, data)
    return _pro_out(pro, ids, ctx)


@router.get("/professionals/{professional_id}/availability", response_model=AvailabilityOut)
def get_weekly_availability(
    professional_id: int, db: Session = Depends(get_db), ctx: AuthContext = Depends(get_current_context)
):
    catalog_service.ensure_availability_access(ctx, professional_id, write=False)
    rows = catalog_service.read_availability(db, professional_id)
    return AvailabilityOut(
        professional_id=professional_id, intervals=[IntervalOut.model_validate(r) for r in rows]
    )


@router.put("/professionals/{professional_id}/availability", response_model=AvailabilityOut)
def put_weekly_availability(
    professional_id: int,
    data: AvailabilityIn,
    db: Session = Depends(get_db),
    ctx: AuthContext = Depends(get_current_context),
):
    catalog_service.ensure_availability_access(ctx, professional_id, write=True)
    rows = catalog_service.write_availability(db, professional_id, data, ctx.user.id)
    return AvailabilityOut(
        professional_id=professional_id, intervals=[IntervalOut.model_validate(r) for r in rows]
    )


# ---- Zonas ------------------------------------------------------------------

@router.get("/zones", response_model=list[ZoneOut])
def list_zones(db: Session = Depends(get_db), ctx: AuthContext = Depends(get_current_context)):
    return repo.list_zones(db, include_inactive=ctx.role == Role.ADMIN)


@router.post("/zones", response_model=ZoneOut, status_code=201)
def create_zone(data: ZoneIn, db: Session = Depends(get_db), _: AuthContext = Depends(admin_only)):
    return catalog_service.create_zone(db, data)


@router.patch("/zones/{zone_id}", response_model=ZoneOut)
def patch_zone(
    zone_id: int, data: ZonePatch, db: Session = Depends(get_db), _: AuthContext = Depends(admin_only)
):
    return catalog_service.update_zone(db, zone_id, data)


# ---- Clientes ---------------------------------------------------------------

@router.get("/clients", response_model=list[ClientOut])
def list_clients(
    q: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: AuthContext = Depends(staff_only),
):
    return appt_repo.list_clients(db, query=q, limit=limit, offset=offset)


def _client_or_404(db: Session, client_id: int) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise AppError(404, "client_not_found", "Cliente inexistente")
    return client


@router.get("/clients/{client_id}", response_model=ClientOut)
def get_client(client_id: int, db: Session = Depends(get_db), _: AuthContext = Depends(staff_only)):
    return _client_or_404(db, client_id)


@router.patch("/clients/{client_id}", response_model=ClientOut)
def patch_client(
    client_id: int, data: ClientPatch, db: Session = Depends(get_db), _: AuthContext = Depends(staff_only)
):
    client = _client_or_404(db, client_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name", "x") is None:
        raise AppError(400, "invalid_input", "name no puede ser nulo")
    for key, value in changes.items():
        setattr(client, key, value)
    db.commit()
    return client


# ---- Personal ---------------------------------------------------------------

def _staff_out(link, user) -> StaffRoleOut:
    return StaffRoleOut(
        user_id=user.id,
        telegram_user_id=user.telegram_user_id,
        display_name=user.display_name,
        role=Role(link.role),
        professional_id=link.professional_id,
        active=link.active,
    )


@router.post("/staff/roles", response_model=StaffRoleOut, status_code=201)
def assign_role(
    data: StaffRoleIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: AuthContext = Depends(admin_only),
):
    return _staff_out(*catalog_service.assign_staff_role(db, data, settings.admin_ids))


@router.get("/staff/roles", response_model=list[StaffRoleOut])
def list_roles(db: Session = Depends(get_db), _: AuthContext = Depends(admin_only)):
    return [_staff_out(link, user) for link, user in repo.list_staff(db)]


@router.patch("/staff/roles/{user_id}", response_model=StaffRoleOut)
def patch_role(
    user_id: int,
    data: StaffRolePatch,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: AuthContext = Depends(admin_only),
):
    return _staff_out(*catalog_service.update_staff_role(db, user_id, data, settings.admin_ids))
