# Fase 2 — Hallazgos, contradicciones y decisiones pendientes

Ninguna propuesta restante se convierte en regla confirmada sin tu aprobación. Esta lista contiene solo lo abierto; las resoluciones están en la sección E.

## A. Contradicciones y ambigüedades del plan

| ID | Hallazgo | Fuente | Propuesta |
|---|---|---|---|
| G-01 | La tabla 2.10 omite RF-001, 002, 009, 010, 018, 019 y AC-001, 007, 008, 014 | 2.10 | Se usa la trazabilidad extendida del archivo 01 |
| G-06 | `AppointmentHistory` solo guarda `old_status` y `new_status`; una modificación de horario no cambia estado | 3.4 | Registrar con `old_status = new_status` y `note` con el horario anterior y nuevo |
| G-07 | 2.4 da "agenda propia" a Recepción, pero Recepción no tiene profesional asociado y `BusinessRole` admite un solo rol | 2.4, 3.4 | Recepción sin agenda propia |
| G-12 | `Client` y `User` duplican `telegram_user_id`; un cliente creado por recepción puede no tener Telegram, y no se le podría notificar | 3.4 | `Client.telegram_user_id` nullable y único; sin Telegram, no se envían mensajes y se registra |
| G-13 | `/ayuda` (plan 5.7) frente a `/help` (orden maestra) | 5.7 | Ambos comandos como alias |
| G-15 | Los servicios cuya duración no es múltiplo de 30 min dejan huecos con rejilla fija | 3.5 | Rejilla de inicio cada 30 min; el fin puede no estar alineado |

## B. Reglas no definidas que necesitan decisión

| ID | Tema | Propuesta |
|---|---|---|
| D-02 | Si el recordatorio se envía al confirmar una cita que ya está a menos de 24 h | Se envía en el siguiente ciclo del job, una sola vez |
| D-03 | Si reprogramar reinicia `reminder_sent_at` | Sí, se reinicia al cambiar `start_at` |
| D-04 | Desactivar un servicio o profesional con citas futuras | Se permite; las citas existentes permanecen, no se aceptan nuevas |
| D-05 | Cambios de disponibilidad con citas ya creadas | No afectan a citas existentes; no se cancelan automáticamente |
| D-06 | Avisos al personal de nuevas solicitudes | Admin y Recepción reciben mensaje `PENDING` (el Día 3 habla de "cliente/personal") |
| D-07 | Alcance de datos del cliente para el profesional | Nombre y teléfono de sus citas; sin observaciones (SEC-006) |
| D-09 | Respuesta ante cita ajena | 403 por defecto; evaluar 404 en Fase 3 |
| D-10 | Cambio de modo `MULTI_PROFESSIONAL` ↔ `INDEPENDENT` con datos existentes | `INDEPENDENT` solo si hay exactamente un profesional activo; el cambio se rechaza si no |

## C. Decisiones del plan que siguen pendientes (no confirmadas)

OPEN-001 a OPEN-005, BR-009 (margen después del servicio) y la rejilla de 30 minutos permanecen como `[PROPUESTO]`.

## D. Validaciones realizadas

Ejecutadas en la Fase 2 y repetidas tras la revisión (resultados reales en el informe de cierre y `docs/PROGRESS.md`):
1. Inventario de identificadores por script.
2. Comparación RF/AC definidos frente a la tabla 2.10 del plan (G-01).
3. Revisión cruzada de 2.4, 3.7 y RF-012 para detectar conflictos de permisos.
4. Cada RF con al menos un AC y una prueba; RF-019 transversal justificado.
5. Coherencia entre los cinco documentos: sin prefijos `P-xx` ni `AC-Pxx`, y todos los TEST y AC referenciados existen.

## E. Historial de resoluciones (revisión de Lorenzo, 2026-11-14)

Resueltas expresamente. Dejan de ser decisiones abiertas.

| ID | Resolución | Reflejada en |
|---|---|---|
| G-02 | RF-018 tiene AC-017 y TEST-023 | 01, 04 |
| G-03 | Solicitud de cliente nace `PENDING`. Admin y Recepción pueden crear en `CONFIRMED` solo con la acción explícita "Crear y confirmar" | 02, 03, 04 (AC-019, TEST-026) |
| G-04 | Profesional: agenda, su disponibilidad, `COMPLETED`/`NO_SHOW` de sus citas. No confirma, modifica ni cancela | 02, 03, 04 |
| G-05 | Endpoints aceptados: `GET /api/me`, disponibilidad semanal, `/api/zones`, `/api/clients`. Añadido `GET /api/appointments/{id}` con historial incluido para evitar rutas redundantes | 01, 03 |
| G-08 | No se marca `COMPLETED`/`NO_SHOW` antes de `start_at` | 02, 03, 04 (TEST-033) |
| G-09 | Todo endpoint requiere sesión, salvo `POST /api/auth/telegram` y `GET /health` | 02, 03, 04 (TEST-030) |
| G-10 | Tabla `BusinessHours` con varios intervalos por día | 01, 03 |
| G-11 | Domicilio requiere negocio y servicio habilitados y zona activa | 02, 03, 04 |
| G-14 | El bloqueo completo debe caber en el horario; el desplazamiento se suma después del servicio | 02, 03, 04 (TEST-032) |
| D-01 | Sin reservas en el pasado; horizonte de 60 días | 02, 03, 04 (AC-024, TEST-029) |
| D-08 | Sesión backend de 8 h; `initData` con antigüedad máxima de 10 min; firma y `auth_date` siempre verificados; plazos independientes | 02, 03, 04 (AC-021, TEST-025, 030) |

### E.2 Decisiones del cierre de Fase 4 (instrucción de Lorenzo, implementadas)

| Decisión | Implementación | Reflejada en |
|---|---|---|
| Congelar nombre, precio y duración en cada cita | Migración `0002`; TEST-091 a 094 | 02, 03, 04 |
| Administración mínima de personal con revocación; admin inicial no revocable | `PATCH /api/staff/roles/{user_id}`, `BusinessRole.active`; TEST-095 a 100 | 02, 03, 04 |
| Confirmación tardía: PENDING con inicio pasado → 409; "Crear y confirmar" intacto | TEST-101 (regla técnica del MVP; requisitos de Fabio sin cambios) | 02, 03, 04 |
| Auditoría de concurrencia (orden determinista, revalidación, sin parciales) | TEST-102 a 105 | 02, 04 |

La aprobación técnica de la Fase 4 por Lorenzo cubre estas decisiones de implementación; no aprueba por sí misma ninguna de las propuestas listadas abajo.

### E.3 Implementación de Fase 5 (en revisión; sin nuevas aprobaciones humanas)

| Decisión técnica implementada | Implementación | Estado |
|---|---|---|
| Notificaciones con outbox transaccional; nunca se llama a Telegram dentro de una transacción | Migración `0003`; TEST-109 a 115 | Implementada, pendiente de revisión |
| Solo se escribe a usuarios con `bot_started_at` | TEST-112, 120 | Implementada, pendiente de revisión |
| Recordatorio a 24 h, una sola vez, no para COMPLETED/NO_SHOW | TEST-116 a 119 | Implementada, pendiente de revisión |
| Informes (conteos, ocupación, servicios top), solo ADMIN | `GET /api/reports/summary`; TEST-106 a 108 | Implementada, pendiente de revisión |

Limitaciones: ver E.4. Pruebas reales en Telegram por HTTPS: NOT RUN (paso humano). Los requisitos de Fabio no se modificaron.

### E.4 Limitaciones conocidas de Fase 5 (abiertas; tratamiento propuesto en Fase 6, no autorizado aún)

| ID | Limitación | Estado |
|---|---|---|
| L-01 | Una cita confirmada con menos de 24 h de antelación puede recibir el recordatorio en el siguiente ciclo de escaneo del despachador (no inmediatamente) | Abierta, no modificada |
| L-02 | Las notificaciones omitidas con motivo `bot_not_started` no se reencolan automáticamente cuando el usuario inicia el bot después | Abierta, no modificada |
| L-03 | Un establecimiento sin configurar muestra en la experiencia del cliente un mensaje de error genérico (con el texto del backend y botón de reintentar) en lugar de una pantalla específica | Abierta, no modificada |
| L-04 | Las pruebas de la Fase 2 (TEST-001 a 033) no tenían mapeo certificado con la suite. Fase 6: TEST-001..020 mapeados a funciones reales (`06_matriz_cobertura_qa.md`); TEST-021..033 siguen sin mapeo 1:1 | Parcialmente resuelta (certificación formal pendiente de Lorenzo) |
| L-05 | Integración real con Telegram por HTTPS sin ejecutar (`NOT RUN`) | Pendiente de Lorenzo |

Pendiente sin revisar expresamente (siguen `[PROPUESTO]`): G-01, G-06, G-07, G-12, G-13, G-15, D-02 a D-07, D-09, D-10, OPEN-001 a OPEN-005, y la rejilla de 30 min.
