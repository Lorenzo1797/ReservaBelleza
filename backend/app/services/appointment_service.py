import datetime as dt
import functools

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import (
    Appointment,
    AppointmentStatus as S,
    Business,
    Client,
    Modality,
    NotificationEvent,
    OperationMode,
    Professional,
    Role,
    Service,
)
from app.repositories import appointments as repo
from app.repositories import catalog as catalog_repo
from app.schemas.appointments import (
    AppointmentAction,
    AppointmentCreate,
    AppointmentOut,
    ClientRef,
    HistoryOut,
    ProfessionalRef,
    ServiceRef,
    StatusUpdate,
)
from app.services import booking_rules as rules
from app.services import notification_service as notifications
from app.services import scheduling
from app.services.auth_service import AuthContext
from app.services.business_service import require_business
from app.timeutil import now_utc

STAFF = (Role.ADMIN, Role.RECEPTIONIST)
_MAX_LOCK_RETRIES = 3


def _atomic(func):
    """Toda operación que escribe es una transacción: ante cualquier error se revierte por completo."""

    @functools.wraps(func)
    def wrapper(db: Session, *args, **kwargs):
        try:
            return func(db, *args, **kwargs)
        except BaseException:
            db.rollback()
            raise

    return wrapper


def _forbidden() -> AppError:
    return AppError(403, "forbidden", "Permiso insuficiente")


# ---- Clientes ---------------------------------------------------------------

def _own_client(db: Session, ctx: AuthContext, phone: str | None) -> Client:
    client = repo.client_by_telegram(db, ctx.user.telegram_user_id)
    if client is None:
        try:
            with db.begin_nested():
                client = Client(
                    telegram_user_id=ctx.user.telegram_user_id,
                    name=ctx.user.display_name,
                    phone=phone or ctx.user.phone,
                )
                db.add(client)
        except IntegrityError:
            client = repo.client_by_telegram(db, ctx.user.telegram_user_id)
            if client is None:
                raise
    elif phone and client.phone != phone:
        client.phone = phone
    return client


def _warn_possible_duplicates(db: Session, data: AppointmentCreate) -> None:
    """D-8: mismo teléfono normalizado => advertencia; el personal decide si crea otro cliente (sin fusiones)."""
    if data.allow_duplicate_client or data.client is None:
        return
    matches = repo.clients_with_phone(db, data.client.phone)
    if not matches:
        return
    wanted = repo.normalize_name(data.client.name)
    raise AppError(
        409,
        "possible_duplicate_client",
        f"Ya existe(n) {len(matches)} cliente(s) con ese teléfono. Revíselo(s) antes de crear otro.",
        details=[
            {
                "client_id": c.id,
                "name": c.name,
                "phone": c.phone,
                "same_name": repo.normalize_name(c.name) == wanted,
            }
            for c in matches[:10]
        ],
    )


def _resolve_client(db: Session, ctx: AuthContext, data: AppointmentCreate) -> Client:
    phone = data.client.phone if data.client else None
    if ctx.role == Role.CLIENT:
        return _own_client(db, ctx, phone)
    if data.client and data.on_behalf_of_client_id is not None:
        raise AppError(400, "invalid_input", "Indique client u on_behalf_of_client_id, no ambos")
    if data.on_behalf_of_client_id is not None:
        client = db.get(Client, data.on_behalf_of_client_id)
        if client is None:
            raise AppError(404, "client_not_found", "Cliente inexistente")
        return client
    if data.client:
        _warn_possible_duplicates(db, data)
        client = Client(name=data.client.name.strip(), phone=data.client.phone)
        db.add(client)
        db.flush()
        return client
    return _own_client(db, ctx, None)


# ---- Salida -----------------------------------------------------------------

def _own_client_id(db: Session, ctx: AuthContext) -> int | None:
    client = repo.client_by_telegram(db, ctx.user.telegram_user_id)
    return client.id if client else None


def _can_view(db: Session, ctx: AuthContext, appt: Appointment) -> bool:
    if ctx.role in STAFF:
        return True
    if ctx.role == Role.PROFESSIONAL:
        return ctx.professional_id == appt.professional_id
    return _own_client_id(db, ctx) == appt.client_id


def _build(db: Session, ctx: AuthContext, appts: list[Appointment], *, detail: bool) -> list[AppointmentOut]:
    pros = repo.professionals_by_id(db, {a.professional_id for a in appts})
    clients = repo.clients_by_id(db, {a.client_id for a in appts})
    histories = repo.history_for(db, [a.id for a in appts]) if detail else {}
    out = []
    for a in appts:
        pro, cli = pros[a.professional_id], clients[a.client_id]
        sees_history = detail and (
            ctx.role in STAFF or (ctx.role == Role.PROFESSIONAL and ctx.professional_id == a.professional_id)
        )
        out.append(
            AppointmentOut(
                id=a.id,
                status=S(a.status),
                start_at=a.start_at,
                service_end_at=a.service_end_at,
                blocked_start_at=a.blocked_start_at if ctx.role in STAFF else None,
                blocked_end_at=a.blocked_end_at if ctx.role in STAFF else None,
                service=ServiceRef(
                    id=a.service_id,
                    name=a.service_name_snapshot,
                    duration_minutes=a.duration_minutes_snapshot,
                    price=a.price_snapshot,
                ),
                professional=ProfessionalRef(id=pro.id, name=pro.name),
                client=ClientRef(id=cli.id, name=cli.name, phone=cli.phone),
                modality=Modality(a.modality),
                zone_id=a.zone_id,
                address=a.address,
                price=a.price_snapshot,
                history=(
                    [
                        HistoryOut(
                            old_status=h.old_status,
                            new_status=h.new_status,
                            changed_at=h.changed_at,
                            actor_user_id=h.actor_user_id,
                            note=h.note,
                        )
                        for h in histories.get(a.id, [])
                    ]
                    if sees_history
                    else None
                ),
            )
        )
    return out


# ---- Reserva ----------------------------------------------------------------

def _pick_professional(
    db: Session, business: Business, service: Service, requested: int | None
):
    if business.operation_mode == OperationMode.INDEPENDENT.value:
        pros = rules.eligible_professionals(db, business, service.id)
        if not pros:
            raise AppError(409, "no_professional", "No hay profesional activo para este servicio")
        if requested is not None and requested != pros[0].id:
            raise AppError(400, "professional_not_allowed", "En modo INDEPENDENT no se elige profesional")
        return pros[0]
    if requested is None:
        raise AppError(400, "professional_required", "Debe indicar professional_id")
    return _checked_professional(db, requested, service.id)


def _checked_professional(db: Session, professional_id: int, service_id: int):
    pro = catalog_repo.get_professional(db, professional_id)
    if pro is None or not pro.active:
        raise AppError(400, "professional_invalid", "Profesional inexistente o inactivo")
    if not catalog_repo.is_enabled(db, pro.id, service_id):
        raise AppError(400, "professional_not_enabled", "El profesional no presta este servicio")
    return pro


def _require_grid(start: dt.datetime) -> None:
    if not scheduling.is_grid_aligned(start):
        raise AppError(400, "invalid_start", "La hora debe ser múltiplo de 30 minutos")


@_atomic
def create_appointment(db: Session, ctx: AuthContext, data: AppointmentCreate) -> AppointmentOut:
    if ctx.role == Role.PROFESSIONAL:
        raise _forbidden()
    if ctx.role == Role.CLIENT and (data.confirm or data.on_behalf_of_client_id is not None):
        raise _forbidden()

    business = require_business(db, share=True)  # orden de bloqueos: establecimiento y luego profesional
    service = catalog_repo.get_service(db, data.service_id)
    if service is None:
        raise AppError(404, "service_not_found", "Servicio inexistente")
    if not service.active:
        raise AppError(400, "service_inactive", "El servicio está inactivo")
    pro = _pick_professional(db, business, service, data.professional_id)

    start = data.start_at
    rules.validate_horizon(start, now_utc())
    _require_grid(start)
    zone, address = rules.resolve_modality(
        db, business, service, data.modality, data.zone_id, data.address, require_address=True
    )
    span = scheduling.make_span(
        start,
        dt.timedelta(minutes=service.duration_minutes),
        dt.timedelta(minutes=zone.travel_minutes if zone else 0),
    )

    client = _resolve_client(db, ctx, data)
    locked = repo.lock_professional(db, pro.id)
    if locked is None or not locked.active:  # puede haberse desactivado mientras esperábamos el bloqueo
        raise AppError(400, "professional_invalid", "Profesional inexistente o inactivo")
    rules.ensure_slot_free(db, business, pro.id, span)

    status = S.CONFIRMED if data.confirm else S.PENDING
    appt = Appointment(
        client_id=client.id,
        professional_id=pro.id,
        service_id=service.id,
        service_name_snapshot=service.name,
        price_snapshot=service.price,
        duration_minutes_snapshot=service.duration_minutes,
        blocked_start_at=span.blocked_start,
        start_at=span.start,
        service_end_at=span.service_end,
        blocked_end_at=span.blocked_end,
        modality=data.modality.value,
        zone_id=zone.id if zone else None,
        address=address,
        status=status.value,
        created_by=ctx.user.id,
    )
    db.add(appt)
    db.flush()
    hid = repo.add_history(db, appt.id, ctx.user.id, None, status.value)
    notifications.enqueue_for_change(
        db,
        appt,
        NotificationEvent.CONFIRMED if data.confirm else NotificationEvent.REQUEST_RECEIVED,
        change_id=hid,
        alert_staff=ctx.role == Role.CLIENT,
    )
    db.commit()
    return _build(db, ctx, [appt], detail=True)[0]


# ---- Consultas --------------------------------------------------------------

def get_appointment(db: Session, ctx: AuthContext, appointment_id: int) -> AppointmentOut:
    appt = repo.get_appointment(db, appointment_id)
    if appt is None:
        raise AppError(404, "appointment_not_found", "Cita inexistente")
    if not _can_view(db, ctx, appt):
        raise _forbidden()
    return _build(db, ctx, [appt], detail=True)[0]


def list_appointments(
    db: Session,
    ctx: AuthContext,
    *,
    start_from: dt.datetime | None,
    start_to: dt.datetime | None,
    status: S | None,
    professional_id: int | None,
    client_id: int | None,
    limit: int,
    offset: int,
) -> list[AppointmentOut]:
    client_scope = professional_scope = None
    if ctx.role == Role.CLIENT:
        client_scope = _own_client_id(db, ctx)
        if client_scope is None:
            return []
    elif ctx.role == Role.PROFESSIONAL:
        professional_scope = ctx.professional_id
        if professional_scope is None:
            return []
    rows = repo.search(
        db,
        client_scope=client_scope,
        professional_scope=professional_scope,
        start_from=start_from,
        start_to=start_to,
        status=status.value if status else None,
        professional_id=professional_id,
        client_id=client_id,
        limit=limit,
        offset=offset,
    )
    return _build(db, ctx, rows, detail=False)


# ---- Mutaciones -------------------------------------------------------------

def _lock_appointment(
    db: Session, appointment_id: int, extra_professionals: set[int], *, lock_business: bool = False
) -> Appointment:
    """Bloquea establecimiento (si procede), profesionales (orden por id) y luego la cita; reintenta si cambió de profesional."""
    for _ in range(_MAX_LOCK_RETRIES):
        if lock_business:
            require_business(db, share=True)
        probe = repo.get_appointment(db, appointment_id)
        if probe is None:
            raise AppError(404, "appointment_not_found", "Cita inexistente")
        for pid in sorted({probe.professional_id} | extra_professionals):
            repo.lock_professional(db, pid)
        appt = repo.get_appointment(db, appointment_id, lock=True)
        if appt is None:
            raise AppError(404, "appointment_not_found", "Cita inexistente")
        if appt.professional_id == probe.professional_id:
            return appt
        db.rollback()
    raise AppError(409, "concurrent_update", "La cita cambió, intente de nuevo")


def _transition(db: Session, ctx: AuthContext, appt: Appointment, target: S, note: str | None) -> int:
    old = appt.status
    appt.status = target.value
    return repo.add_history(db, appt.id, ctx.user.id, old, target.value, note)


def _invalid(appt: Appointment, target: str) -> AppError:
    return AppError(409, "invalid_transition", f"No se puede pasar de {appt.status} a {target}")


@_atomic
def update_appointment(
    db: Session, ctx: AuthContext, appointment_id: int, data: AppointmentAction
) -> AppointmentOut:
    if ctx.role not in STAFF:
        raise _forbidden()
    extra: set[int] = set()
    if data.action == "RESCHEDULE" and data.professional_id is not None:
        extra.add(data.professional_id)
    appt = _lock_appointment(db, appointment_id, extra, lock_business=data.action == "RESCHEDULE")
    now = now_utc()

    if data.action == "CONFIRM":
        if appt.status != S.PENDING.value:
            raise _invalid(appt, S.CONFIRMED.value)
        if appt.start_at <= now:
            raise AppError(409, "appointment_started", "La cita ya comenzó; no puede confirmarse")
        hid = _transition(db, ctx, appt, S.CONFIRMED, data.note)
        notifications.enqueue_for_change(db, appt, NotificationEvent.CONFIRMED, change_id=hid)
    elif data.action == "CANCEL":
        if appt.status not in (S.PENDING.value, S.CONFIRMED.value):
            raise _invalid(appt, S.CANCELLED.value)
        hid = _transition(db, ctx, appt, S.CANCELLED, data.note)
        notifications.enqueue_for_change(db, appt, NotificationEvent.CANCELLED, change_id=hid)
    else:
        old_pro = db.get(Professional, appt.professional_id)
        previous = (appt.start_at, old_pro.name if old_pro else "")
        hid = _reschedule(db, ctx, appt, data, now)
        notifications.enqueue_for_change(
            db, appt, NotificationEvent.RESCHEDULED, change_id=hid, previous=previous
        )
    db.commit()
    return _build(db, ctx, [appt], detail=True)[0]


def _reschedule(
    db: Session, ctx: AuthContext, appt: Appointment, data: AppointmentAction, now: dt.datetime
) -> int:
    if appt.status not in (S.PENDING.value, S.CONFIRMED.value):
        raise _invalid(appt, appt.status)
    new_start = data.start_at or appt.start_at
    new_pro_id = data.professional_id or appt.professional_id
    if new_start == appt.start_at and new_pro_id == appt.professional_id:
        raise AppError(400, "no_change", "La reprogramación no cambia fecha ni profesional")
    business = require_business(db)
    service = catalog_repo.get_service(db, appt.service_id)
    if service is None or not service.active:
        raise AppError(400, "service_inactive", "El servicio está inactivo")
    _checked_professional(db, new_pro_id, appt.service_id)
    rules.validate_horizon(new_start, now)
    _require_grid(new_start)
    zone = None
    if appt.modality == Modality.HOME.value:
        zone, _ = rules.resolve_modality(
            db, business, service, Modality.HOME, appt.zone_id, appt.address, require_address=True
        )
    span = scheduling.make_span(
        new_start,
        dt.timedelta(minutes=appt.duration_minutes_snapshot),
        dt.timedelta(minutes=zone.travel_minutes if zone else 0),
    )
    rules.ensure_slot_free(db, business, new_pro_id, span, exclude_id=appt.id)

    appt.blocked_start_at, appt.start_at = span.blocked_start, span.start
    appt.service_end_at, appt.blocked_end_at = span.service_end, span.blocked_end
    appt.professional_id = new_pro_id
    appt.reminder_sent_at = None
    return repo.add_history(db, appt.id, ctx.user.id, appt.status, appt.status, data.note or "Reprogramada")


@_atomic
def update_status(
    db: Session, ctx: AuthContext, appointment_id: int, data: StatusUpdate
) -> AppointmentOut:
    if ctx.role == Role.CLIENT:
        raise _forbidden()
    appt = _lock_appointment(db, appointment_id, set())
    if ctx.role == Role.PROFESSIONAL and ctx.professional_id != appt.professional_id:
        raise _forbidden()
    if appt.status != S.CONFIRMED.value:
        raise _invalid(appt, data.status.value)
    if now_utc() < appt.start_at:
        raise AppError(409, "too_early", "No puede cerrarse una cita antes de su hora de inicio")
    _transition(db, ctx, appt, data.status, data.note)
    db.commit()
    return _build(db, ctx, [appt], detail=True)[0]
