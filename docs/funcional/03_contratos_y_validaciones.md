# Fase 2 — Contratos de datos, operaciones y validaciones

Las rutas provienen de 3.7 del plan; los campos, de 3.4 y 5.4. Todo valor marcado `[PROPUESTO]` requiere revisión. Los errores usan un esquema común `{ "code": str, "message": str, "details"?: [...] }`, sin trazas internas.

## 1. Códigos de error

| HTTP | Uso |
|---|---|
| 400 | Entrada inválida (Pydantic, rango, formato) |
| 401 | Sesión ausente, inválida o expirada; `initData` inválido |
| 403 | Rol o propiedad insuficientes |
| 404 | Recurso inexistente |
| 409 | Conflicto de disponibilidad o transición de estado inválida |

## 2. Autenticación

Todos los endpoints funcionales exigen sesión válida (`Authorization: Bearer`). Únicas excepciones: `POST /api/auth/telegram` y `GET /health`. Sin sesión, caducada o inválida: 401.

`POST /api/auth/telegram`
- Entrada: `{ init_data: string }`.
- Validaciones: firma HMAC con el token del bot; `auth_date` con antigüedad máxima de **10 minutos** (mayor o fecha futura: 401); `user.id` presente. Se verifican siempre ambas cosas.
- Un usuario interno con `BusinessRole.active = false` recibe `403 access_disabled` (también en peticiones posteriores con un token vigente).
- Efectos: crea o actualiza `User`; determina rol (`TELEGRAM_ADMIN_IDS` → `ADMIN`; `BusinessRole` → rol; si no, `CLIENT`).
- Salida: `{ access_token, expires_in, user: { id, display_name, role, professional_id? } }`.
- La sesión es un JWT emitido por el backend, firmado con `JWT_SECRET_KEY`, con vigencia de **8 horas**, independiente de la antigüedad de `initData`. Claims: `sub`, `exp`. El rol se vuelve a leer en BD en cada petición protegida.

`GET /api/me`: devuelve el usuario autenticado y su rol, leídos de BD. Es la fuente de permisos para el frontend.

## 3. Servicios de dominio

### 3.1 Disponibilidad
`GET /api/availability?service_id&date&modality&professional_id?&zone_id?`
- Validaciones: servicio activo; `modality ∈ {IN_PLACE, HOME}`; si `HOME`, domicilio habilitado en negocio **y** servicio, y `zone_id` activa; profesional activo y habilitado para el servicio; `date` no pasada y a lo sumo 60 días en el futuro.
- Algoritmo (3.5): duración desde BD → horarios del negocio y del profesional → citas `PENDING`/`CONFIRMED` → candidatas cada 30 min `[PROPUESTO]` → `service_end_at`, `blocked_end_at` → descartar si el intervalo bloqueado completo no cabe en el horario o se solapa.
- Salida: `{ date, professionals: [{ professional_id, name, slots: [ISO datetime] }] }`.
- Modo `INDEPENDENT`: devuelve un único profesional sin requerir selección.

### 3.2 Solicitud o creación de cita
`POST /api/appointments`
- Entrada: `{ service_id, professional_id?, start_at, modality, zone_id?, address?, client?: { name, phone? }, on_behalf_of_client_id?, confirm?: bool }`. `confirm=true` ("Crear y confirmar") solo lo aceptan Admin y Recepción; de un cliente se responde 403.
- Campos ignorados o prohibidos desde el navegador: duración, `end_at`, `status`, `created_by`, `role`, `business_id`.
- Validaciones en transacción:
  1. Rol permitido (Cliente, Admin, Recepción).
  2. Servicio activo, profesional activo y habilitado (BR-001). En `INDEPENDENT`, asignación automática.
  3. `start_at` alineado a la rejilla de 30 min `[PROPUESTO]`, futuro y a lo sumo 60 días adelante.
  4. Domicilio: negocio y servicio habilitados, zona activa y configurada, dirección no vacía (BR-008).
  5. `SELECT ... FOR UPDATE` del profesional; recalcular intervalo `[start_at, blocked_end_at)`; comprobar que cabe completo en horarios y que no hay solapes.
- Salida `201`: `{ id, status, start_at, service_end_at, service, professional, modality, price }`. `status` es `PENDING` salvo `confirm=true` (`CONFIRMED`). El cliente no recibe `blocked_end_at`.
- Campos de `Appointment` añadidos en la migración `0002` (cierre de Fase 4), todos NOT NULL y calculados por el backend: `service_name_snapshot` (texto, máx. 120), `price_snapshot` (decimal ≥ 0, COP), `duration_minutes_snapshot` (entero > 0). Los campos `service` y `price` de la respuesta los toman de estos snapshots. Además `BusinessRole.active` (booleano, por defecto `true`).
- Errores: 400, 401, 403, 404, 409 (solape o fuera de horario).
- Efecto posterior (fuera de la transacción): notificación; su fallo se registra y no revierte.

### 3.3 Gestión de cita
`PATCH /api/appointments/{id}`
- Entrada: `{ action: "CONFIRM" | "CANCEL" | "RESCHEDULE", start_at?, professional_id?, note? }`.
- Acceso: Admin, Recepción.
- Validaciones: `CONFIRM` de una cita `PENDING` con `start_at` ya pasado devuelve 409 `appointment_started`; transición válida (ver matriz); `RESCHEDULE` solo en `PENDING` o `CONFIRMED` y revalida horarios y solape excluyendo la propia cita, con bloqueo de fila.
- Salida: cita actualizada. Escribe `AppointmentHistory` y dispara notificación.

`PATCH /api/appointments/{id}/status`
- Entrada: `{ status: "COMPLETED" | "NO_SHOW", note? }`.
- Acceso: Profesional asignado, Admin, Recepción. Origen obligatorio `CONFIRMED`.
- No se permite marcar antes de `start_at`: 409 sin cambios.

`GET /api/appointments/{id}`: detalle con historial de cambios. Cliente solo la propia; Profesional solo asignadas; Admin y Recepción cualquiera. El profesional ve nombre y teléfono del cliente, sin observaciones.

`GET /api/appointments?from&to&status&professional_id&client_id`
- Filtrado automático por rol: Cliente solo propias; Profesional solo asignadas; Admin y Recepción todas.
- Los filtros que contradigan el alcance del rol se ignoran o devuelven `403`, nunca amplían el alcance.

### 3.4 Negocio, servicios, profesionales, personal, reportes
| Operación | Entrada mínima | Validaciones clave |
|---|---|---|
| `PUT /api/business` | `name`, `category`, `operation_mode`, `address`, `contact`, `hours[]` (weekday, start, end; tabla `BusinessHours`, varios intervalos por día), `home_service_enabled` | Un único registro; intervalos `start < end`, sin solape por día; cambiar a `INDEPENDENT` exige un único profesional activo |
| `GET/PUT /api/professionals/{id}/availability` | `intervals[]` (weekday, start, end; varios por día) | Admin cualquiera; Profesional solo el propio; `start < end`, sin solape |
| `GET/POST/PATCH /api/zones` | `name`, `travel_minutes`, `active` | Admin escribe; resto lee zonas activas; `travel_minutes ≥ 0` |
| `GET /api/clients`, `GET/PATCH /api/clients/{id}` | PATCH: `name`, `phone`, `notes` | Admin y Recepción; el profesional no accede a este endpoint; el historial se consulta con `GET /api/appointments?client_id` |
| `POST/PATCH /api/services` | `name`, `description`, `price`, `duration_minutes`, `active`, `home_service_enabled` | `price ≥ 0` decimal; `duration_minutes` entero > 0 |
| `POST/PATCH /api/professionals` | `name`, `telegram_user_id?`, `active`, `service_ids[]` | Servicios existentes; en `INDEPENDENT` máximo un profesional activo |
| `POST /api/staff/roles` | `telegram_user_id`, `role ∈ {RECEPTIONIST, PROFESSIONAL}`, `professional_id?` | Rol `ADMIN` no asignable por API; `PROFESSIONAL` exige `professional_id` existente |
| `GET /api/staff/roles` | — | Solo ADMIN. Devuelve `user_id`, `telegram_user_id`, `role`, `professional_id`, `active` |
| `PATCH /api/staff/roles/{user_id}` | `role?` (`RECEPTIONIST` \| `PROFESSIONAL`), `professional_id?`, `active?` | Solo ADMIN. 404 `staff_not_found`; 409 `admin_protected` si el Telegram ID está en `TELEGRAM_ADMIN_IDS`; `PROFESSIONAL` exige `professional_id` existente (400/404) y no vinculado a otro usuario (409); `RECEPTIONIST` con `professional_id` es 400; `ADMIN` no asignable. Desactivar no borra citas ni historial |
| `GET /api/reports/summary?from&to` | fechas `YYYY-MM-DD` opcionales (por defecto, el mes actual de Bogotá) | Solo ADMIN. `to ≥ from` (400 `invalid_range`) y máximo 366 días (400 `range_too_large`). Salida: `date_from`, `date_to`, `total`, `by_status` (los cinco estados), `occupancy[]` (`professional_id`, `name`, `booked_minutes`, `available_minutes`, `occupancy_percent`; unión del tiempo bloqueado sobre ventanas laborales) y `top_services[]` (`service_id`, `name`, `appointments`) |

### 3.5 Notificaciones (RF-014, RF-015) — implementado en Fase 5
Patrón de bandeja de salida (outbox): el evento se guarda en la tabla `Notification` (migración `0003`) dentro de la misma transacción que cambia la cita, y el despachador del proceso `python -m app.bot` envía por Telegram fuera de toda transacción. Un fallo al encolar o al enviar nunca revierte la cita.

| Evento | Destinatario | Contenido |
|---|---|---|
| Solicitud creada | Cliente; además, ADMIN (de `TELEGRAM_ADMIN_IDS`) y RECEPTIONIST activos reciben aviso de solicitud pendiente | Servicio (snapshot), fecha, profesional, modalidad, lugar, contacto |
| Confirmada | Cliente | Igual |
| Modificada (reprogramada) | Cliente | Nuevo horario y el anterior |
| Cancelada | Cliente | Cita cancelada |
| Recordatorio | Cliente | Una vez, cuando faltan 24 h o menos, solo `CONFIRMED` con `reminder_sent_at` nulo y `start_at` futuro; la clave incluye `start_at`, así que una reprogramación genera un recordatorio nuevo |

Reglas del despachador: solo se escribe a usuarios con `bot_started_at` (se marca con `/start`, `/help`, `/ayuda`, `/reservar`, `/mis_citas` o `allows_write_to_pm` al iniciar sesión); si no, la fila se omite con motivo `bot_not_started` y no se reencola. Usuario que bloqueó el bot: se omite sin reintento. Otros fallos: hasta 5 intentos con espera exponencial (30 s, tope 30 min); respeta `retry_after` de Telegram. Un recordatorio se omite si la cita cambió o dejó de estar `CONFIRMED` tras encolarlo. `reminder_sent_at` se fija solo tras el envío. Deduplicación por `dedupe_key` única.

### 3.6 Bot y servicio de la Mini App (Fase 5)
- Comandos: `/start`, `/help`, `/ayuda`, `/reservar` (botón de Mini App si `MINI_APP_URL` es HTTPS; si no, no se inventa enlace) y `/mis_citas`.
- FastAPI sirve `frontend/dist` y devuelve `index.html` para navegaciones HTML desconocidas; los errores 404 de `/api` siguen siendo JSON.

Los errores de Telegram se registran y no afectan la cita.

## 4. Validaciones transversales del backend

1. Esquemas Pydantic con tipos estrictos y límites de longitud.
2. ORM y consultas parametrizadas; sin HTML no confiable.
3. El rol y la propiedad se verifican en cada endpoint protegido mediante una dependencia común.
4. CORS limitado al origen de la Mini App.
5. Zona horaria única `America/Bogota`; comparación de intervalos en UTC.
6. Errores sin trazas internas ni secretos.
7. Autenticación obligatoria en todo endpoint salvo `POST /api/auth/telegram` y `GET /health`.
8. `DataError` de la base de datos: 400 `invalid_input` solo para SQLSTATE de dato de cliente (22003, 22001, 22P02, 22007, 22008); cualquier otro → 500 `internal_error` sin detalles internos (F-01).
9. Cabeceras: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` en `/api/`; sin CSP ni `X-Frame-Options` (Mini App incrustada en Telegram).
10. Swagger/ReDoc/OpenAPI se desactivan con `ENABLE_API_DOCS=false` (por defecto `true`).
11. El bot adquiere un advisory lock de PostgreSQL; una segunda instancia sale con error.

### Contratos añadidos en el sprint de endurecimiento
| Operación | Campo / respuesta | Detalle |
|---|---|---|
| `PUT /api/business`, `PUT /api/professionals/{id}/availability` | Entrada `confirm_impact: bool = false` | Sin él y con citas afectadas: 409 `schedule_change_affects_appointments` con `details` (citas) |
| `PATCH /api/professionals/{id}` (`active=false`) | 409 `professional_has_future_appointments` | `details` con las citas futuras |
| `POST /api/appointments` | Entrada `allow_duplicate_client: bool = false` | 409 `possible_duplicate_client` con `details` de clientes coincidentes |
| `AppointmentOut` | `blocked_start_at` (solo personal) | Inicio del intervalo bloqueado, incluye traslado previo en domicilio |
| `GET /api/clients?q=` | `%` y `_` literales | Escapados en `ILIKE` |
| Reprogramación | Mismas validaciones que la creación | Ver D-7 en `02` |
| Informes `GET /api/reports/summary` | Los campos `occupancy` se conservan; se etiquetan "tiempo comprometido" | Definiciones D-5 en `report_service` |
Migración 0004: `appointment.blocked_start_at` NOT NULL y check `blocked_start_at <= start_at`. Todos los errores incluyen `details` opcional.
