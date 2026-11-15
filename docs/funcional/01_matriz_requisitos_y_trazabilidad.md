# Fase 2 — Matriz de requisitos y trazabilidad

Fuente: `docs/spec/ReservaBelleza_Plan_SDD_MVP_4_dias.md` (Secciones 1, 2 y 6). Los identificadores RF, RNF, BR, AC, NEED, GOAL y TEST del plan se conservan sin cambios. Los criterios adicionales son AC-017 a AC-024 y las pruebas adicionales TEST-021 en adelante; no se usan prefijos alternativos. Las adiciones no aprobadas llevan `[PROPUESTO]`.

Inventario del plan verificado con script: 19 RF, 6 RNF, 12 BR, 16 AC, 8 NEED/GOAL, 20 TEST. Con las adiciones de la revisión: 24 AC y 33 TEST.

## 1. Requisitos funcionales implementables

| RF | Resumen | Actor | Módulo backend (5.2) | Endpoint (3.7) | Fase | AC | TEST |
|---|---|---|---|---|---|---|---|
| RF-001 | Perfil del negocio y modo operativo | Admin | business | `GET/PUT /api/business` | 4 | AC-001, AC-018 | TEST-021 |
| RF-002 | Horario semanal del negocio (varios intervalos por día, tabla `BusinessHours`) | Admin | business | `PUT /api/business` | 4 | AC-004, AC-018 | TEST-004, TEST-022 |
| RF-003 | CRUD de servicios (tarifa, duración, activar) | Admin | services | `/api/services` | 4 | AC-003 | TEST-001 |
| RF-004 | CRUD de profesionales y servicios habilitados | Admin | professionals | `/api/professionals` | 4 | AC-002 | TEST-002, TEST-010 |
| RF-005 | Disponibilidad semanal del profesional | Admin/Prof. | professionals | `GET/PUT /api/professionals/{id}/availability` | 4 | AC-004 | TEST-005, TEST-031 |
| RF-006 | Cálculo de franjas | Backend | availability | `GET /api/availability` | 4 | AC-004, AC-006 | TEST-003, 004, 005, 007 |
| RF-007 | Cliente consulta y solicita cita | Cliente | appointments | `POST /api/appointments` | 4–5 | AC-002, 003, 009, 023, 024 | TEST-001, 010, 028, 029 |
| RF-008 | Modo independiente: asignación automática | Cliente | availability | (implícito) | 4 | AC-001 | TEST-009 |
| RF-009 | Habilitar domicilio, zonas y minutos | Admin | business | `PUT /api/business`, `GET/POST/PATCH /api/zones` | 5 | AC-007, AC-008 | TEST-011 |
| RF-010 | Validar zona y bloquear desplazamiento (el bloqueo completo debe caber en horario) | Backend | availability | `POST /api/appointments` | 5 | AC-007 | TEST-012, TEST-032 |
| RF-011 | Datos de cliente e historial | Sistema/Recepción | clients | `GET /api/clients`, `GET/PATCH /api/clients/{id}` | 5 | AC-013 | TEST-019 |
| RF-012 | Crear (con "Crear y confirmar"), confirmar, modificar, cancelar | Admin/Recep. | appointments | `POST /api/appointments`, `PATCH /api/appointments/{id}` | 5 | AC-010, AC-011, AC-019, AC-022 | TEST-013, 014, 026, 027 |
| RF-013 | Agenda del profesional y estados finales (no antes de `start_at`) | Profesional | appointments | `GET /api/appointments`, `GET /api/appointments/{id}`, `PATCH .../status` | 5 | AC-012 | TEST-015, TEST-033 |
| RF-014 | Mensajes Telegram de eventos | Sistema | notifications | (interno) | 5 | AC-009, AC-010, AC-020 | TEST-024 |
| RF-015 | Recordatorio único | Sistema | notifications/jobs | (interno) | 5 | AC-015 | TEST-018 |
| RF-016 | Historial por rol | Admin/Recep./Prof. | appointments | `GET /api/appointments` | 5 | AC-013 | TEST-019 |
| RF-017 | Reportes básicos | Admin | reports | `GET /api/reports/summary` | 5 | AC-016 | TEST-019 |
| RF-018 | Vincular personal por Telegram ID | Admin | auth/professionals | `POST/GET /api/staff/roles`, `PATCH /api/staff/roles/{user_id}` | 3–4 | AC-017 | TEST-023 |
| RF-019 | Permisos por rol en backend (transversal: se verifica en cada endpoint protegido) | Backend | auth | transversal; `GET /api/me` | 3 | AC-014, AC-021 | TEST-016, 017, 030 |

### Estado de implementación (verificado el 2026-11-15 contra el código)

Leyenda: **Implementado** = existe en backend/frontend; **Prueba automatizada** = la suite backend (155 passed) o Vitest (28 passed) la ejercita; **Telegram real** = validación manual con HTTPS, pendiente para toda la Fase 5.

| RF | Implementado | Prueba automatizada | Pendiente |
|---|---|---|---|
| RF-001 a RF-013, RF-016, RF-018, RF-019 | Sí (backend; pantallas de la Mini App en Fase 5) | Sí (backend; interfaz con Vitest, parcial) | Recorrido manual real en Telegram |
| RF-014 Notificaciones | Sí: outbox + despachador en `python -m app.bot` | Sí (TEST-109 a 115, con remitente simulado) | Envío real por Telegram (NOT RUN) |
| RF-015 Recordatorio 24 h | Sí | Sí (TEST-116 a 119, remitente simulado) | Envío real (NOT RUN); límites en `05` (L-01, L-02) |
| RF-017 Reportes | Sí: `GET /api/reports/summary` y pantalla Informes | Sí (TEST-106 a 108) | — |
| RNF-004 Usabilidad | Interfaz responsive verificada en navegador con datos sintéticos | No automatizable | Revisión en Telegram real |
| RNF-006 Ejecutabilidad | README y manual | — | Fase 7 |

La numeración de la suite implementada (TEST-034 en adelante, p. ej. TEST-045 disponibilidad, TEST-059 citas, TEST-091 a 105 cierre de Fase 4, TEST-106 a 123 Fase 5, TEST-124 a 132 Fase 6) es distinta de la de TEST-001 a 033 definidos en la Fase 2. En la Fase 6 se verificó el mapeo de los escenarios TEST-001..020 del plan contra funciones reales en `06_matriz_cobertura_qa.md` (suite: 168 passed). TEST-021..033 siguen sin mapeo 1:1 certificado y no se marcan `PASS` individualmente. TEST-018 (envío real) y TEST-020 (flujo completo en Telegram móvil) no están ejecutados de forma real.

Las pruebas TEST-021 a TEST-033 y los criterios AC-017 a AC-024 se definen en `04_criterios_aceptacion_verificables.md`. Endpoints añadidos al plan y aceptados (G-05): `GET /api/me`, `GET/PUT /api/professionals/{id}/availability`, `GET/POST/PATCH /api/zones`, `GET /api/clients`, `GET/PATCH /api/clients/{id}`, `GET /api/appointments/{id}` (incluye el historial de cambios). Con el historial dentro del detalle y el historial del cliente por `GET /api/appointments?client_id`, no se añaden rutas redundantes.

## 2. Requisitos no funcionales

| RNF | Verificación | Dónde se prueba |
|---|---|---|
| RNF-001 Integridad de agenda | Rechazo de solape; bloqueo de fila del profesional | TEST-006, 007, 008 |
| RNF-002 Identidad | Firma `initData` válida y `auth_date` con antigüedad máxima de 10 minutos antes de emitir sesión | TEST-025 (firma inválida, antigüedad > 10 min), TEST-020 |
| RNF-003 Autorización | Comprobación en backend, API directa; todo endpoint exige sesión salvo `POST /api/auth/telegram` y `GET /health` | TEST-016, 017, 030 |
| RNF-004 Usabilidad | Responsive, errores claros | Revisión manual Fase 5/6 |
| RNF-005 Mantenibilidad | Separación api / services / repositories / bot / frontend | Revisión de estructura |
| RNF-006 Ejecutabilidad | README y `.env` | Fase 7 |

## 3. Trazabilidad extendida NEED → GOAL → RF → BR → AC → TEST

La tabla 2.10 del plan omite 6 RF y 4 AC (RF-001, 002, 009, 010, 018, 019; AC-001, 007, 008, 014). La tabla siguiente la completa sin modificar la original.

| NEED | GOAL | RF | BR | AC | TEST |
|---|---|---|---|---|---|
| NEED-001 | GOAL-001 | RF-003 | BR-002 | AC-003 | TEST-001 |
| NEED-002 | GOAL-002 | RF-001, 002, 004, 005, 008, 018 | BR-001, 005, 006, 007 | AC-001, 002, 004, 017, 018 | TEST-002, 005, 009, 010, 021, 022, 023, 031 |
| NEED-003 | GOAL-003 | RF-006, 007, 009, 010 | BR-002, 003, 004, 008, 009, 010 | AC-005, 006, 007, 008, 023, 024 | TEST-003 a 008, 011, 012, 028, 029, 032 |
| NEED-004 | GOAL-004 | RF-007, 008 | BR-007, 012 | AC-009 | TEST-020, TEST-009 |
| NEED-005 | GOAL-005 | RF-012, 013, 019 | BR-011 | AC-010, 011, 012, 014, 019, 021, 022 | TEST-013 a 017, 026, 027, 030, 033 |
| NEED-006 | GOAL-006 | RF-011, 016 | BR-012 | AC-013 | TEST-019 |
| NEED-007 | GOAL-007 | RF-014, 015 | BR-011 | AC-009, 010, 015, 020 | TEST-018, 024 |
| NEED-008 | GOAL-008 | RF-016, 017 | | AC-013, 016 | TEST-019 |

### Resultado de la verificación

| Elemento | Total | Presentes en 2.10 original | Faltantes |
|---|---|---|---|
| RF | 19 | 13 | RF-001, 002, 009, 010, 018, 019 |
| AC | 16 | 12 | AC-001, 007, 008, 014 |
| Cobertura de AC por RF | 19 | | ninguno (RF-018 → AC-017) |

Todos los NEED tienen GOAL y al menos un RF. Cada RF tiene al menos un AC y una prueba; RF-019 es transversal y se cubre con AC-014, AC-021 y las pruebas TEST-016, 017 y 030, que recorren los endpoints protegidos. Ver verificación ejecutada en `05_hallazgos_y_decisiones_pendientes.md`, sección D.

## Addendum Fase 7

RNF-006 (ejecutabilidad): README, checklist de entrega y guion de demostración actualizados. Seguridad: SEC-001..007 en docs/evidencias_seguridad.md; TEST-133..138 añadidas. Sin cambios en requisitos ni reglas.
