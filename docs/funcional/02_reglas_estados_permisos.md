# Fase 2 — Reglas de negocio, estados de cita y matriz de permisos

## 1. Catálogo de reglas de negocio

| BR | Regla | Dónde se aplica | Verificación |
|---|---|---|---|
| BR-001 | El profesional solo presta servicios asociados | Disponibilidad y creación de cita | TEST-002 |
| BR-002 | La duración sale del servicio en BD; se ignora cualquier duración del cliente | Creación de cita | TEST-003 |
| BR-003 | Cita activa ocupa de `start_at` a su fin | Dominio | TEST-006 |
| BR-004 | No hay solape entre citas activas del profesional; intervalos `[inicio, fin)` | Dominio + bloqueo de fila | TEST-006, 007, 008 |
| BR-005 | Dentro del horario del negocio y de la disponibilidad del profesional; el intervalo bloqueado completo (`blocked_end_at` incluido) debe caber en ambos | Dominio | TEST-003, 004, 005, 032 |
| BR-006 | `INDEPENDENT`: un solo profesional activo, asignado automáticamente | Negocio / profesionales | TEST-009 |
| BR-007 | `MULTI_PROFESSIONAL`: el cliente elige entre profesionales habilitados | Disponibilidad | TEST-010 |
| BR-008 | Domicilio requiere negocio **y** servicio habilitados, y una zona configurada y activa | Creación de cita | TEST-011 |
| BR-009 | Bloqueo domicilio = servicio + minutos de la zona, sumados después del servicio; se guardan `service_end_at` y `blocked_end_at` | Dominio | TEST-012 |
| BR-010 | `PENDING` y `CONFIRMED` bloquean; `CANCELLED`, `COMPLETED`, `NO_SHOW` no | Consultas de disponibilidad | TEST-006 |
| BR-011 | Todo cambio de estado verifica rol y registra actor y fecha | Servicio de citas | TEST-013, 014, 015 |
| BR-012 | El cliente solo ve y crea sus propias solicitudes | Endpoints de citas | TEST-016 |

Reglas técnicas derivadas de la Sección 3.5 y 5.3 (confirmadas por el plan salvo etiqueta):
- Franjas candidatas cada 30 minutos `[PROPUESTO]`.
- Fechas en `timestamptz`, presentación en `America/Bogota`.
- No se permiten reservas en el pasado; horizonte máximo de 60 días (TEST-029).
- Todo endpoint funcional exige sesión válida, salvo `POST /api/auth/telegram` y `GET /health` (TEST-030).
- `initData` se acepta con `auth_date` de hasta 10 minutos de antigüedad y firma válida; la sesión emitida dura 8 horas. Son dos plazos independientes.
- Precio decimal en COP, `duration_minutes` entero positivo.
- Toda creación o modificación de cita pasa por un único servicio de dominio, con `SELECT ... FOR UPDATE` sobre el profesional.
- **Datos históricos (cierre de Fase 4, TEST-091 a 094):** al crear la cita se copian del servicio en BD `service_name_snapshot`, `price_snapshot` y `duration_minutes_snapshot`, en la misma transacción. Nunca provienen del navegador. Los cambios posteriores del servicio no alteran citas existentes; la FK al servicio se conserva y las respuestas usan los snapshots. Reprogramar usa la duración del snapshot.
- **Desactivación de personal (TEST-095 a 100):** `BusinessRole.active = false` rechaza con `403 access_disabled` el inicio de sesión y las peticiones con tokens ya emitidos. No se borran usuario, citas ni historial. Los administradores de `TELEGRAM_ADMIN_IDS` se resuelven antes que cualquier fila de `BusinessRole`, no se almacenan y no pueden revocarse; `ADMIN` no es asignable.
- **Atomicidad y bloqueo (TEST-102 a 105):** toda escritura de citas pasa por `appointment_service` con rollback explícito ante cualquier excepción; al cambiar de profesional se bloquean ambos en orden ascendente de id y la disponibilidad se revalida tras el bloqueo.
- Un fallo de notificación nunca revierte una cita guardada (criterio de cierre del Día 3).

## 2. Estados de la cita

| Estado | Bloquea agenda | Transiciones | Quién la ejecuta |
|---|---|---|---|
| `PENDING` | Sí | → `CONFIRMED`, → `CANCELLED` | Admin, Recepción |
| `CONFIRMED` | Sí | → `CANCELLED`, → `COMPLETED`, → `NO_SHOW` | Cancelar: Admin/Recepción. Completar o no asistió: Profesional asignado, Admin, Recepción |
| `CANCELLED` | No | terminal | |
| `COMPLETED` | No | terminal | |
| `NO_SHOW` | No | terminal | |

Matriz completa de transiciones (origen en filas, destino en columnas):

| Origen \ Destino | PENDING | CONFIRMED | CANCELLED | COMPLETED | NO_SHOW |
|---|---|---|---|---|---|
| (nueva, solicitud de cliente o creación normal de admin/recepción) | Sí | | | | |
| (nueva, acción explícita "Crear y confirmar" de admin/recepción) | | Sí | | | |
| PENDING | | Sí | Sí | No | No |
| CONFIRMED | No | | Sí | Sí | Sí |
| CANCELLED / COMPLETED / NO_SHOW | No | No | No | No | No |

Una cita nueva nace `PENDING` salvo que Admin o Recepción usen "Crear y confirmar", que la crea `CONFIRMED` con la misma validación de disponibilidad y deja una fila de historial (`old_status` nulo). El cliente nunca puede crear una cita `CONFIRMED`. `COMPLETED` y `NO_SHOW` solo desde `CONFIRMED` y no antes de `start_at` (409 si se intenta antes).

**Confirmación tardía (regla técnica del MVP, implementada en el cierre de Fase 4, TEST-101):** una cita `PENDING` cuyo `start_at` ya pasó no puede pasar a `CONFIRMED`; responde `409` (`appointment_started`) sin modificar datos. No afecta a "Crear y confirmar" de Admin/Recepción, que crea la cita `CONFIRMED` con inicio futuro. No modifica ningún requisito oficial de Fabio.

Toda transición no listada responde `409` o `400` sin modificar datos. Cada transición escribe una fila en `AppointmentHistory` con actor, estado anterior, nuevo y fecha. Las modificaciones de horario o profesional no cambian el estado: se registran con `old_status = new_status` y una nota `[PROPUESTO]` (G-06).

## 3. Roles

| Rol | Origen | Notas |
|---|---|---|
| `ADMIN` | `TELEGRAM_ADMIN_IDS` en `.env` | Titular de la instalación |
| `RECEPTIONIST` | Vinculado por el admin (RF-018) | Un rol por usuario en `BusinessRole` |
| `PROFESSIONAL` | Vinculado por el admin a un `Professional` | `professional_id` obligatorio en su `BusinessRole` |
| `CLIENT` | Cualquier usuario Telegram con sesión válida sin rol interno | Rol por defecto `[PROPUESTO]` |

El rol se obtiene siempre de la sesión y la base de datos; nunca de un valor enviado por el navegador.

## 4. Matriz de permisos por operación

Leyenda: **S** permitido, **N** denegado, **P** solo recursos propios o asignados, **L** lectura con campos limitados.

| Operación | ADMIN | RECEPTIONIST | PROFESSIONAL | CLIENT |
|---|---|---|---|---|
| Autenticar con `initData` (público, único junto con `GET /health`) | S | S | S | S |
| Leer perfil del negocio | S | S | S | L |
| Editar perfil, modo, horario, domicilio, zonas | S | N | N | N |
| Leer catálogo de servicios activos | S | S | S | S |
| Ver servicios inactivos | S | S | N | N |
| Crear/editar/desactivar servicios | S | N | N | N |
| Crear/editar profesionales y servicios habilitados | S | N | N | N |
| Listar profesionales elegibles de un servicio | S | S | S | L (nombre) |
| Ver disponibilidad semanal de un profesional | S | S | P | N |
| Editar disponibilidad semanal | S | N | P | N |
| Consultar franjas libres (`availability`) | S | S | S | S |
| Solicitar cita (queda `PENDING`) | S | S | N | S (propia) |
| Crear cita en nombre de un cliente (incl. "Crear y confirmar") | S | S | N | N |
| Listar citas del negocio | S | S | N | N |
| Listar agenda propia | S (si es profesional) | N | P | P (sus citas) |
| Ver detalle de una cita | S | S | P | P |
| Confirmar cita | S | S | N | N |
| Modificar cita | S | S | N | N |
| Cancelar cita | S | S | N | N |
| Marcar `COMPLETED` / `NO_SHOW` (solo desde `CONFIRMED`, no antes de `start_at`) | S | S | P | N |
| Ver clientes y su historial | S | S | P (nombre y teléfono de sus citas) | N |
| Ver/editar observaciones del cliente | S | S | N | N |
| Vincular personal y asignar rol | S | N | N | N |
| Cambiar rol, activar o desactivar personal | S | N | N | N |
| Listar personal | S | N | N | N |
| Reportes | S | N | N | N |
| Historial de cambios de una cita | S | S | P | N |

Notas:
- El profesional consulta su agenda, define y modifica su propia disponibilidad y marca sus citas asignadas como `COMPLETED` o `NO_SHOW` (no antes de `start_at`). No confirma, modifica ni cancela citas. `[RESUELTO G-04]`
- "Crear y confirmar" es una acción explícita de Admin y Recepción. `[RESUELTO G-03]`
- Todos los endpoints exigen sesión, incluido el catálogo; solo `POST /api/auth/telegram` y `GET /health` son públicos. `[RESUELTO G-09]`
- La recepcionista no tiene agenda propia salvo que esté vinculada como profesional; como un usuario tiene un solo rol, no aplica `[PROPUESTO]` (G-07, sin revisar).
- Acceso a una cita ajena: `403` (o `404` para no revelar existencia, a decidir en Fase 3).
- Autenticación ausente o inválida: `401`.

### Reglas añadidas en Fase 5 (implementadas)
- Solo se notifica a usuarios con `bot_started_at`; las notificaciones nunca se envían dentro de la transacción de la cita (ver `03`, 3.5).
- Recordatorio: una vez por cita y horario, solo `CONFIRMED`, nunca para `COMPLETED`, `NO_SHOW` ni `CANCELLED`.
- Informes: solo ADMIN (`GET /api/reports/summary`).
- Interfaz: las rutas de la Mini App se protegen por rol (p. ej. un profesional que abre `/gestion` ve "Sin permiso"); la autoridad real sigue siendo el backend.
- Marcar `COMPLETED`/`NO_SHOW` está disponible en la interfaz para Admin, Recepción y el profesional asignado, sobre citas `CONFIRMED` ya iniciadas.

### Reglas añadidas en el sprint de endurecimiento (implementadas; D-1, D-2, D-3, D-7, D-8, D-10)
- **D-1:** no se puede desactivar un profesional con citas futuras activas (PENDING/CONFIRMED): 409 `professional_has_future_appointments`. Roles: ADMIN.
- **D-2:** guardar horario del negocio o disponibilidad del profesional que deja citas activas fuera del nuevo horario exige confirmación explícita (`confirm_impact`); si se confirma, las citas no se cancelan y se anota en su historial.
- **D-3:** en domicilio se bloquea el traslado antes y después del servicio (`blocked_start_at`..`blocked_end_at`); la zona aporta `travel_minutes` como estimación manual.
- **D-7:** reprogramar aplica las mismas validaciones que crear (servicio y profesional activos, horizonte, rejilla de 30 min, modalidad domicilio, solapamiento excluyendo la propia cita).
- **D-8:** crear cita con cliente que coincide por teléfono normalizado o nombre normalizado con otro cliente → advertencia 409 confirmable.
- **D-10:** el día termina como máximo a las 23:59; no hay turnos nocturnos.
- **Permisos:** `blocked_start_at` solo se muestra al personal; el cliente no lo ve. D-1 (`PATCH /api/professionals/{id}`) y D-2 sobre el horario del negocio (`PUT /api/business`) son solo ADMIN. D-2 sobre la disponibilidad (`PUT /api/professionals/{id}/availability`) sigue las reglas de acceso previas (`ensure_availability_access`: el propio profesional y el personal autorizado). No se añadieron roles ni permisos nuevos.
