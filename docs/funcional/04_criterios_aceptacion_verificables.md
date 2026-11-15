# Fase 2 — Criterios de aceptación verificables

Cada AC del plan se traduce a una prueba automatizable o manual. Los datos base son una fixture de prueba aislada (negocio ficticio, servicios de 30 y 60 min, horario 09:00–18:00 con pausa 13:00–14:00, dos profesionales). Estado de TEST-001 a TEST-020 (plan): mapeados a funciones reales y ejecutados en verde en la Fase 6, salvo TEST-018 (solo emisor simulado; envío real NOT RUN) y TEST-020 (parcial, NOT RUN) — ver `06_matriz_cobertura_qa.md`. TEST-021 a TEST-033 (definidos en Fase 2) no se marcan individualmente `PASS`: la suite usa numeración propia (TEST-034 en adelante; Fase 6: TEST-124 a 132). La suite completa se ejecutó el 2026-11-15: 168 passed (`docs/evidencias/pytest_fase6_cierre.txt`).

## 1. AC del plan

| AC | Precondición | Acción | Resultado verificable | Tipo | TEST |
|---|---|---|---|---|---|
| AC-001 | Negocio `INDEPENDENT` | `PUT /api/business` y `GET /api/availability` | Un único profesional; la respuesta no exige elegir; un segundo profesional activo se rechaza con 400/409 | Integración | TEST-009, TEST-021 |
| AC-002 | Negocio `MULTI_PROFESSIONAL`; A habilitado, B no | `GET /api/availability` | Solo A aparece | Integración | TEST-010, TEST-002 |
| AC-003 | Servicio con precio y duración | `GET /api/services` | Nombre, precio y duración exactos | Integración | TEST-001 |
| AC-004 | Horario del profesional definido | `GET /api/availability`; el profesional edita su disponibilidad | Ninguna franja fuera del horario del negocio y del profesional, ni dentro de pausas; el profesional edita solo la propia (403 en otra) | Unitaria + integración | TEST-003, 004, 005, 031 |
| AC-005 | Cita activa 10:00–11:00 | `POST` de 10:30 | 409 y una sola cita en BD | Integración | TEST-006 |
| AC-006 | Cita 10:00–11:00 | `POST` de 11:00 | 201 | Unitaria + integración | TEST-007 |
| AC-007 | Domicilio (negocio y servicio habilitados) y zona activa con 30 min | `POST` HOME de servicio 60 min a las 10:00 | `service_end_at` 11:00, `blocked_end_at` 11:30; otra cita a 11:00 se rechaza, a 11:30 se acepta; si `blocked_end_at` excede el horario, se rechaza aunque el servicio quepa | Integración | TEST-012, TEST-032 |
| AC-008 | Domicilio desactivado en negocio o servicio, o zona inexistente o inactiva | `POST` HOME | 400/409 y sin cita creada | Integración | TEST-011 |
| AC-009 | Franja libre | `POST` como cliente | 201 `PENDING`; se invoca notificación (adaptador simulado) | Integración | TEST-024 |
| AC-010 | Cita `PENDING` | `PATCH CONFIRM` como recepción | `CONFIRMED`, fila en historial, notificación al cliente | Integración | TEST-013 |
| AC-011 | Cita activa | `RESCHEDULE` y `CANCEL` como recepción | Revalida; historial escrito; la franja liberada vuelve a estar disponible | Integración | TEST-014 |
| AC-012 | Cita `CONFIRMED` asignada | `PATCH status` como profesional | `COMPLETED` o `NO_SHOW` con registro; en cita ajena, 403; antes de `start_at`, 409 sin cambios | Integración | TEST-015, TEST-033 |
| AC-013 | Citas de varios clientes y profesionales | `GET /api/appointments` con filtros | Admin y Recepción: todas; Profesional: asignadas | Integración | TEST-019 |
| AC-014 | Usuario sin el rol | Llamada directa a endpoint administrativo | 403 sin efecto en BD | Integración | TEST-016, 017 |
| AC-015 | `CONFIRMED` dentro de las 24 h | Ejecutar el job dos veces | Un único envío; `reminder_sent_at` fijado | Integración | TEST-018 |
| AC-016 | Citas en distintos estados | `GET /api/reports/summary` | Totales por estado, ocupación y servicios más solicitados coinciden con los datos | Integración | TEST-019 |

## 2. Criterios adicionales AC-017 a AC-024

Cubren requisitos sin AC o decisiones resueltas en la revisión. Se conserva el estado `NOT RUN`.

| ID | Cubre | Verificación | Prueba | Origen |
|---|---|---|---|---|
| AC-017 | RF-018 | Admin vincula un Telegram ID como `RECEPTIONIST`; en su siguiente sesión obtiene ese rol; un no admin recibe 403 al vincular; `ADMIN` no es asignable por API | TEST-023 | G-02 |
| AC-018 | RF-001, RF-002 | Admin guarda perfil y horario con varios intervalos por día; un no admin recibe 403 | TEST-021, 022 | G-10 |
| AC-019 | RF-012 | Admin y Recepción crean cita para un cliente (queda `PENDING`) y con "Crear y confirmar" (`CONFIRMED`) con la misma validación de disponibilidad; un cliente con `confirm=true` recibe 403 | TEST-026 | G-03 |
| AC-020 | RF-014 | Modificar y cancelar generan notificación; un error del adaptador no revierte la cita | TEST-024 | |
| AC-021 | RNF-002, RNF-003, RF-019 | `initData` con firma alterada, `auth_date` de más de 10 minutos, o sin usuario, devuelve 401 y no crea usuario; una sesión de 8 h sigue válida aunque su `initData` original tenga más de 10 min; sin sesión todo endpoint funcional devuelve 401, salvo `POST /api/auth/telegram` y `GET /health` | TEST-025, 030 | G-09, D-08 |
| AC-022 | Estados, BR-011 | Todas las transiciones no permitidas devuelven 409 sin modificar datos; `COMPLETED`/`NO_SHOW` antes de `start_at` devuelven 409 | TEST-027, 033 | G-04, G-08 |
| AC-023 | BR-002 | Un `duration_minutes` o `end_at` enviado por el cliente se ignora | TEST-028 | |
| AC-024 | Fechas, D-01 | Reservar en el pasado o a más de 60 días devuelve 400 | TEST-029 | D-01 |

## 3. Pruebas adicionales TEST-021 a TEST-033

Todas `NOT RUN`. Integración con PostgreSQL de prueba, salvo TEST-025 (unitaria con fixture de firma, separada de la autenticación real).

| ID | Escenario | AC |
|---|---|---|
| TEST-021 | Admin edita perfil y modo; no admin recibe 403 | AC-001, AC-018 |
| TEST-022 | Horario del negocio con varios intervalos por día | AC-018 |
| TEST-023 | Vinculación de personal por Telegram ID y rol | AC-017 |
| TEST-024 | Notificaciones de solicitud, modificación y cancelación; fallo del adaptador no revierte | AC-009, AC-020 |
| TEST-025 | `initData`: firma inválida, antigüedad > 10 min, sin usuario | AC-021 |
| TEST-026 | Crear cita como admin/recepción, con y sin "Crear y confirmar"; cliente no puede confirmar | AC-019 |
| TEST-027 | Transiciones de estado no permitidas | AC-022 |
| TEST-028 | Duración y fin enviados por el cliente se ignoran | AC-023 |
| TEST-029 | Reserva en el pasado y a más de 60 días | AC-024 |
| TEST-030 | Endpoints sin sesión o con sesión expirada (8 h) devuelven 401; excepciones | AC-021 |
| TEST-031 | Profesional edita su disponibilidad y no la de otro | AC-004 |
| TEST-032 | Domicilio cuyo bloqueo con desplazamiento excede el horario | AC-007 |
| TEST-033 | `COMPLETED`/`NO_SHOW` antes de `start_at` rechazado | AC-012, AC-022 |

## 4. Pruebas del cierre de Fase 4: TEST-091 a TEST-105

Implementadas en `backend/tests/test_phase4_adjustments.py` (091–103) y `backend/tests/test_concurrency.py` (104–105). Resultado real: **PASS** en la suite completa (137 pasan, 0 fallan; `docs/evidencias/pytest_fase4_cierre.txt`) y 5/5 ejecuciones consecutivas de `test_concurrency.py` (`docs/evidencias/pytest_concurrencia_x5.txt`). Las pruebas TEST-034 a TEST-090 existen en el código de la Fase 4 y cubren los AC de las secciones 1 y 2 (incl. TEST-008 y TEST-030); no se detallan aquí.

| ID | Objetivo | Resultado |
|---|---|---|
| TEST-091 | Nombre, precio y duración de la cita no cambian al editar el servicio | PASS |
| TEST-092 | Una cita nueva toma los valores vigentes del servicio; se ignoran precio y duración enviados | PASS |
| TEST-093 | Reprogramar conserva la duración del snapshot | PASS |
| TEST-094 | Columnas snapshot NOT NULL en la BD | PASS |
| TEST-095 | `GET`/`POST`/`PATCH /api/staff/roles` solo ADMIN | PASS |
| TEST-096 | Personal desactivado rechazado al autenticar y con token existente (403 `access_disabled`) | PASS |
| TEST-097 | Desactivar conserva citas e historial | PASS |
| TEST-098 | Cambio de rol y sus validaciones | PASS |
| TEST-099 | Administrador inicial no revocable ni asignable | PASS |
| TEST-100 | Administrador de `.env` protegido aun con fila de rol obsoleta (409) | PASS |
| TEST-101 | Confirmar PENDING con inicio pasado → 409; "Crear y confirmar" sigue funcionando | PASS |
| TEST-102 | Un conflicto no deja registros parciales | PASS |
| TEST-103 | Solo `appointment_service` crea `Appointment`; el bloqueo se usa en el servicio (comprobación estática) | PASS |
| TEST-104 | Cambios cruzados de profesional A↔B no producen interbloqueo ni solapes | PASS |
| TEST-105 | Los profesionales se bloquean en orden ascendente de id | PASS |

## 5. Pruebas de Fase 5: TEST-106 a TEST-123 (`backend/tests/test_phase5.py`)

| ID | Objetivo | Resultado |
|---|---|---|
| TEST-106 | El informe cuenta estados y servicios más reservados | PASS |
| TEST-107 | Ocupación = unión de tiempo bloqueado sobre ventanas laborales | PASS |
| TEST-108 | Informe solo ADMIN y rango validado | PASS |
| TEST-109 | Solicitud de cliente notifica al cliente y avisa al personal | PASS |
| TEST-110 | Confirmar/cancelar/reprogramar/crear y confirmar encolan avisos | PASS |
| TEST-111 | El mismo evento no se duplica | PASS |
| TEST-112 | Solo se envía a usuarios que iniciaron el bot | PASS |
| TEST-113 | Un fallo de envío no deshace la reserva y se reintenta | PASS |
| TEST-114 | Usuario que bloqueó el bot se omite sin reintento | PASS |
| TEST-115 | Un fallo al encolar no rompe la reserva | PASS |
| TEST-116 | Recordatorio encolado una vez; `reminder_sent_at` solo tras enviar | PASS |
| TEST-117 | Ventana y estados del recordatorio | PASS |
| TEST-118 | Recordatorio omitido si la cita cambió tras encolar | PASS |
| TEST-119 | COMPLETED/NO_SHOW nunca reciben recordatorio | PASS |
| TEST-120 | Login con permiso de escritura marca `bot_started_at` | PASS |
| TEST-121 | `/reservar` y `/mis_citas` sin HTTPS no inventan enlaces | PASS |
| TEST-122 | `/reservar` ofrece botón de Mini App con HTTPS | PASS |
| TEST-123 | Fallback SPA sirve HTML pero no errores de API | PASS |

Frontend (Vitest, 28 pruebas en 3 archivos, sin ID TEST propio): navegación por rol, asistente de reserva, 409, negocio sin configurar, agenda, confirmar, `appointment_started`, restricciones del profesional, contacto del cliente, confirmación de desactivación de personal, 403, informe y disponibilidad. Evidencias: `docs/evidencias/pytest_fase5.txt` (155 passed) y `frontend_fase5.txt`.

TEST-008 (concurrencia) usa dos transacciones reales contra PostgreSQL; no se simula.

## 6. Sprint de endurecimiento: TEST-139 a TEST-184 (`backend/tests/test_phase8_hardening.py`, 47 casos, todos PASS)

| Rango | Objetivo |
|---|---|
| TEST-139..143 | D-1 baja de profesional con citas futuras; 143 concurrencia (halló y corrigió una carrera) |
| TEST-144..150 | D-2 confirmación explícita al cambiar horarios (negocio y profesional) y nota en historial |
| TEST-151..158 | D-3 traslado antes y después; coherencia entre franjas ofrecidas y reserva |
| TEST-159..166 | D-7 reprogramación con validación completa |
| TEST-167 | D-5 definiciones de informes |
| TEST-168..172 | D-8 posible cliente duplicado |
| TEST-173..174 | D-9 escape de `%` y `_` |
| TEST-175..178 | D-10 límites horarios |
| TEST-179..180 | F-01 `DataError` |
| TEST-181 / 182 / 183 / 184 | Cabeceras / conmutador de docs / CORS / bloqueo de instancia del bot |

Frontend: Vitest 31 pruebas (3 nuevas: diálogo D-2, mensaje D-1, etiquetas D-5). El diálogo D-8 no tiene prueba de interfaz. Resultados reales: `pytest_fase8.txt` (232 passed), `frontend_fase8.txt`. Estas pruebas se asocian a los hallazgos, no a RF nuevos; los RF existentes conservan sus AC.
