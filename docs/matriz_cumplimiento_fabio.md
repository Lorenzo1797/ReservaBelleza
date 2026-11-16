# Matriz de cumplimiento — Enunciado de Fabio (`Proyecto Final.pdf`)

Fuente primaria: `Proyecto Final.pdf` (11 páginas; aplicativo 4 «ReservaBelleza»). Fecha: 15-nov-2026. Estados: PASS = implementación + evidencia ejecutada; PARTIAL = implementado/evidenciado en parte; NOT RUN = requiere validación humana; FAIL = incumple (ninguno).

Evidencias de esta fase: `docs/evidencias/pytest_fase9.txt` (234 passed, exit 0), `frontend_fase9.txt` (typecheck, Vitest 31, build, `npm audit` 0, `npm ls valibot`: todos exit 0), `pip_audit_fase9.txt` (sin vulnerabilidades, exit 0).

## A. Metodología y entregables (pp. 1–3)

| ID | Pág./apdo. | Requisito | SDD | Módulo / ruta | Prueba | Evidencia | Estado | Hallazgo / acción |
|---|---|---|---|---|---|---|---|---|
| PDF-01 | p.1 §1 | Trabajo individual | — | Repositorio | — | `git log` | PASS | — |
| PDF-02 | p.2 §3 | Metodología SDD (7 pasos) | `docs/funcional/01..06` | `docs/` | — | Docs 01–06, `PROGRESS.md` | PASS | Trazabilidad NEED→GOAL→RF→BR→AC→TEST en doc 01/04/06 |
| PDF-03 | p.2 §4 | Uso crítico de agentes de IA del primer proyecto con evidencia (agente, tarea, instrucciones, resultado, validación) | — | `docs/evidencias_uso_ia.md` | — | Sección del primer proyecto vacía | **PARTIAL** | Campos `[PENDIENTE — Lorenzo]`: no pueden completarse por IA |
| PDF-04 | p.2 §5 | Telegram como interfaz principal + Mini App integrada | RF de canal | `backend/app/bot/`, `frontend/` | `test_bot.py`, `test_auth_api.py`, Vitest | pytest/Vitest fase 9 | PARTIAL | Integración real sobre HTTPS = NOT RUN (L-05); TG-04 solo apertura |
| PDF-05 | p.2 §5 | Backend responsable de lógica, autenticación, autorización, validación y persistencia | BR-* | `backend/app/{api,services,auth}` | TEST-133..138, 124..132 | pytest fase 9 | PASS | — |
| PDF-06 | p.2 §5 | Permisos por rol controlados | Matriz de permisos (doc 02) | `backend/app/auth/` | `test_phase6_qa.py`, `test_phase7_security.py` | pytest fase 9 | PASS | Con fixtures; cuentas reales de 4 roles = NOT RUN |
| PDF-07 | p.2 §5 | Información del negocio protegida | Seguridad | auth, cabeceras, CORS | TEST-133..138, 139..184 | `pip_audit_fase9.txt`, pytest | PASS | — |
| PDF-08 | p.2 §5 | Solución funcional de forma independiente | — | `docker-compose`, README | Regresión limpia | pytest (BD limpia vía Alembic) | PASS | — |
| PDF-09 | p.3 §6.1 | Especificación funcional y criterios de aceptación | Docs 01–05 | `docs/funcional/` | — | AC-001..AC-024 | PASS | Decisiones `[PROPUESTO]` siguen pendientes de Lorenzo |
| PDF-10 | p.3 §6.2 | Especificación técnica y arquitectura | — | `docs/arquitectura_tecnica.md` | — | Revisado contra código (0001–0005) | PASS | — |
| PDF-11 | p.3 §6.3 | Modelo de datos y componentes | — | `docs/modelo_datos.md` | `test_health_and_schema.py` | ER corregido en esta fase contra `backend/app/models/` | PASS | Se corrigió un ER erróneo (FKs inexistentes) |
| PDF-12 | p.3 §6.4 | Evidencia de uso de agentes de IA | — | `docs/evidencias_uso_ia.md` | — | Ver PDF-03 | PARTIAL | Tarea de Lorenzo |
| PDF-13 | p.3 §6.5 | Código fuente organizado y ejecutable | — | `backend/`, `frontend/` | Suite completa | pytest 234 + Vitest 31 + build | PASS | — |
| PDF-14 | p.3 §6.6 | Plan y evidencias de pruebas | — | `docs/06_matriz_cobertura_qa.md`, `docs/evidencias_pruebas_qa.md`, `docs/evidencias/` | — | Evidencias fases 6–9 | PASS | Pruebas humanas TG-05, TG-07..12 NOT RUN |
| PDF-15 | p.3 §6.7 | Manual breve y documentación técnica básica | — | `docs/manual_usuario.md`, `README.md` | — | Documentos presentes | PASS | Lorenzo debe revisar el manual |
| PDF-16 | p.3 §6.8 | Demostración funcional | — | `docs/guion_demostracion.md`, `docs/checklist_entrega.md` | — | Guion preparado | NOT RUN | La demo la ejecuta Lorenzo (con Telegram real) |
| PDF-17 | p.3 §7 | Criterios de valoración: trazabilidad, regla de negocio validada, calidad, IA crítica, pruebas, demo | — | Docs 01/04/06, `matriz_defensa_fabio.md` | — | Matrices | PARTIAL | Depende de PDF-03 y PDF-16 |

## B. Criterios comunes (p. 4 §1.2–1.3)

| ID | Pág. | Requisito | SDD | Módulo / ruta | Prueba | Estado | Hallazgo |
|---|---|---|---|---|---|---|---|
| PDF-18 | p.4 | Separación de información por establecimiento | D-11: un establecimiento por instalación | `models/business.py` (`singleton` único) | `test_catalog_api.py` (034–044) | PASS | Decisión de alcance: sin multiempresa |
| PDF-19 | p.4 | Usuarios, roles y permisos | Doc 02 | `auth/`, `api/catalog.py` (`staff/roles`) | 124..138 | PASS | — |
| PDF-20 | p.4 | Validación y prevención de duplicados | BR de solapamiento | `services/appointment_service.py` (FOR UPDATE, `_warn_possible_duplicates`), `dedupe_key` | `test_concurrency.py` (008, 087..090), TEST-143, TEST-185 | PASS | TEST-143 puede ser no determinista; TEST-185 es su variante determinista (verificada por mutación) |
| PDF-21 | p.4 | Fechas, estados y responsables registrados | Estados de cita | `models/appointment.py`, `appointment_history.actor_user_id` | `test_appointments_api.py` (059..086) | PASS | — |
| PDF-22 | p.4 | Mensajes claros y confirmación antes de operaciones importantes | — | `ConfirmDialog` (cancelar, desactivar, etc.) | Vitest (31) | PARTIAL | Solo cobertura Vitest; revisión visual NOT RUN |
| PDF-23 | p.4 | Manejo de errores, cancelaciones y excepciones | `errors.py` | `app/errors.py` | TEST-139..184 | PASS | L-03: mensaje genérico si el establecimiento no está configurado (aceptado) |
| PDF-24 | p.4 | Informes básicos | Reportes | `api/reports.py` | 106..108, 167 | PASS | — |
| PDF-25 | p.4 | Protección de datos personales | Seguridad | visibilidad por rol, cabeceras, sin secretos en repo | TEST-136, 133..138 | PASS | Auditoría de secretos en `docs/evidencias/` fase 7 |
| PDF-26 | p.4 | Cada operación verifica usuario, rol, negocio y permisos | G-09 | dependencias de auth en todos los endpoints salvo `/auth/telegram`, `/health` | `test_phase7_security.py` | PASS | — |

## C. ReservaBelleza (p. 8)

| ID | Requisito | Módulo / ruta | Prueba | Estado | Hallazgo |
|---|---|---|---|---|---|
| PDF-27 | Rol Admin: configura negocio, servicios, tarifas, profesionales, horarios y permisos | `api/catalog.py` | 034..044, 124..132 | PASS | — |
| PDF-28 | Rol Profesional: define/consulta disponibilidad y gestiona citas asignadas | `api/catalog.py` (availability), `api/appointments.py` | 045..058, 091..103 | PASS | Según G-04, solo cierra COMPLETED/NO_SHOW |
| PDF-29 | Rol Recepcionista: agenda, confirma, modifica y cancela | `api/appointments.py` | 059..086 | PASS | — |
| PDF-30 | Rol Cliente: consulta servicios, elige profesional si aplica, solicita cita | `api/catalog.py`, `api/appointments.py`, `BookingWizard` | 132, 059..086 | PASS | D-4: el cliente no cancela (contacta al establecimiento); decisión de alcance a revisar por Lorenzo |
| PDF-31 | Perfil de negocio/independiente (horarios, contacto) | `models/business.py`, `business_hours` | 034..044 | PASS | — |
| PDF-32 | Catálogo de servicios | `models/service.py` | 034..044 | PASS | — |
| PDF-33 | Profesionales y especialidades | `professional`, `professional_service` | 034..044 | PASS | Especialidad = servicios habilitados |
| PDF-34 | Tarifas y duración (incluye condiciones) | `service.price/duration_minutes/description` | 034..044 | PASS | — |
| PDF-35 | Agenda por profesional, servicio, fecha y franja | `services/availability_service` | 045..058 (TEST-005 pausa propia, TEST-010 multiprofesional) | PASS | — |
| PDF-36 | Modalidad en sitio o domicilio con cobertura y condiciones | `coverage_zone`, `appointment.modality` | domicilio en 045..058, 091..103 | PASS | D-3: traslado antes y después (supera G-14); a revisar por Lorenzo |
| PDF-37 | Gestión de clientes (datos, historial, observaciones) | `models/client.py` (`notes`) | TEST-044, TEST-136 | PASS | — |
| PDF-38 | Confirmaciones, recordatorios, cambios y cancelaciones | `services/notification_service` | TEST-110 y fase 5 (106..123) | PARTIAL | Validado con emisor simulado; envío real NOT RUN (TEST-018, L-05); L-01 y L-02 aceptadas |
| PDF-39 | Historial e informes (atendidas, canceladas, ausencias, ocupación, servicios top) | `api/reports.py`, `appointment_history` | 106..108, 167 | PASS | — |
| PDF-40 | Flujo de 6 pasos: consultar, seleccionar, calcular duración/agenda, solicitar, confirmar, recordar/actualizar | `BookingWizard`, servicios backend | TEST-001..020 (doc 06) | PARTIAL | Recorrido móvil completo = TEST-020 parcial/NOT RUN |
| PDF-41 | Varios profesionales y profesionales independientes | `operation_mode` | 132, TEST-010 | PASS | — |
| PDF-42 | Bloqueo por duración y sin solapamientos por profesional | `blocked_*`, constraint `ck_appointment_blocked_*`, bloqueo por fila | 008, 087..090, 143, 185 | PASS | D-6: sin exclusión `btree_gist` (riesgo aceptado, mitigado con FOR UPDATE) |
| PDF-43 | Domicilio considera zona y tiempo de desplazamiento | `coverage_zone.travel_minutes` | TEST-186 (backfill) y 091..103 | PASS | Migración 0004 verificada con datos (TEST-186) |

## D. Pendientes conocidos revisados

| Ítem | Significado (doc 05) | Resultado de la revisión | Estado |
|---|---|---|---|
| TEST-143 | Concurrencia: condición de carrera desactivación vs. reserva | Se añadió TEST-185 determinista (bloqueo real en `pg_stat_activity`); falla si se quita la re-validación tras el bloqueo | PASS |
| D-2 | Ventana residual al cambiar horarios | Reproducida con dos sesiones PostgreSQL en ambos órdenes. TEST-187 (cita primero, crear y reprogramar): la cita validaba el horario antiguo y `save_business` no la veía → corregido con `business FOR SHARE` → `professional FOR UPDATE`. TEST-188 (cambio de horario primero, crear/reprogramar × sesión limpia/Business ya en el identity map): la cita espera `FOR SHARE`, y se rechaza con `outside_schedule`. Con el `Business` ya cargado, sin `populate_existing` la validación usaba el horario viejo (2 fallos reproducidos) → corregido en `get_business` | PASS (defecto corregido; riesgo cerrado) |
| D-3 | Traslado antes y después de domicilios | Implementado y probado; migración 0004 con backfill verificada con datos | PASS |
| D-7 | Validaciones de reprogramación | Implementadas en `_reschedule`, pruebas fase 8 | PASS |
| Migraciones | 0004 y 0005 | Limpia: fixture `alembic upgrade head`; con datos: TEST-186 (0003→head). Hallado: 0004 creó el check con nombre duplicado `ck_appointment_ck_appointment_blocked_start`; corregido con migración 0005 (renombrado, reversible) | PASS |
| L-01 | Recordatorio de cita confirmada con <24 h sale en el siguiente ciclo | Limitación de diseño | Aceptada |
| L-02 | Notificaciones `bot_not_started` no se reencolan | Limitación de diseño | Aceptada |
| L-03 | Mensaje genérico con establecimiento sin configurar | Existe `business_not_configured` (404) y prueba Vitest | Aceptada (P3) |
| L-05 | Integración real con Telegram sobre HTTPS | Requiere cuentas y túnel reales | NOT RUN |
| TG-01..03 | Pruebas humanas | PASS (evidencia de Lorenzo) | PASS |
| TG-04 / TG-06 | Apertura como admin; configuración sin vincular personal | Parciales | PARTIAL |
| TG-05, TG-07..12 | Requieren otras cuentas reales | No ejecutadas | NOT RUN |
| TEST-018 | Notificación real | Solo emisor simulado | NOT RUN (real) |
| TEST-020 | Recorrido móvil completo | Parcial | PARTIAL |
| Visual | Recepción, escritorio, tema oscuro, flujo hasta COMPLETED | Sin ejecutar | NOT RUN |

## E. Tareas de Lorenzo

1. Completar en `docs/evidencias_uso_ia.md` los campos del primer proyecto (agente, tarea, instrucciones, resultado y su validación personal).
2. Ejecutar TG-05 y TG-07..12 con cuentas de otros roles; probar notificaciones reales (TEST-018) y el recorrido móvil (TEST-020).
3. Revisión visual (recepción, escritorio, tema oscuro) y ensayo de la demo con `docs/guion_demostracion.md`.
4. Aprobar o rechazar las decisiones `[PROPUESTO]` (en especial D-1, D-3, D-4, D-6, D-11).
5. Revisar el manual de usuario.
