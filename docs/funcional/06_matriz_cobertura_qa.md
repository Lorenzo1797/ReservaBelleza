# 06 — Matriz de cobertura QA (plan SDD §6.3, TEST-001..020) — verificada

Fecha: 2026-11-15. Auditoría posterior a la primera entrega de Fase 6: la primera versión de esta matriz citaba funciones equivocadas (p. ej. 057, 080, 081, 085) y se reescribió contra los nombres reales del código.

**Convenciones.** «Fn» = función de prueba real. Archivos en `backend/tests/`: `cat`=test_catalog_api, `ava`=test_availability, `app`=test_appointments_api, `conc`=test_concurrency, `p4`=test_phase4_adjustments, `p5`=test_phase5, `p6`=test_phase6_qa. Todas son pruebas automatizadas con fixtures aislados (BD `reservabelleza_test`), no usuarios reales de Telegram. Evidencia: `docs/evidencias/pytest_fase6_cierre.txt` (168 passed). «Origen» indica la fase de la suite según su numeración (034–090 Fase 3–4; 091–105 cierre Fase 4; 106–123 Fase 5; 124+ Fase 6).

| Plan | Escenario | Archivo :: Fn | Tipo | Resultado | Observaciones |
|---|---|---|---|---|---|
| 001 | Consultar servicio activo: nombre, tarifa, duración | `p6::test_124_service_lookup_returns_exact_name_price_and_duration`; `cat::test_036_service_crud_and_visibility` | Integración API | PASS | 124 comprueba valores exactos y su cambio tras editar |
| 002 | Profesional no habilitado: no elegible y reserva directa rechazada | `p6::test_125_non_enabled_professional_is_not_offered_and_direct_booking_is_rejected`; `app::test_066_professional_must_be_enabled_for_service` | Integración API | PASS | |
| 003 | Servicio cabe en el horario: franjas cubren su duración | `ava::test_046_engine_durations_keep_real_length`; `p6::test_126_endpoint_slots_cover_full_duration_and_respect_closing_and_break` | Unitaria + integración | PASS | |
| 004 | Servicio excede el cierre: franja no ofrecida | `ava::test_045_engine_start_and_exact_end_of_window`; `p6::test_126_…` | Unitaria + integración | PASS | 126: S90 con cierre 18:00 → última franja 16:30 |
| 005 | Pausa: no se ofrecen reservas que la invadan | `p6::test_131_professional_own_break_is_not_offered_and_slot_limits_are_exact`; `p6::test_126_…`; `ava::test_048_engine_break_splits_windows` | Integración API + unitaria | PASS | 131: pausa propia del profesional A (09–12 y 13–15) vía `PUT availability`; comprueba límites exactos (09:00 primera, 11:00 última antes de la pausa, 11:15/12:00/12:45 ausentes, 13:00 y 14:00 presentes, 14:15 ausente) y que el profesional B no se ve afectado. 126 cubre la pausa del establecimiento |
| 006 | Cita activa ocupa parte del intervalo: segunda rechazada | `app::test_067_overlap_conflicts_and_back_to_back` | Integración API | PASS | |
| 007 | Citas consecutivas exactas permitidas | `app::test_067_overlap_conflicts_and_back_to_back`; `ava::test_047_engine_overlaps_and_back_to_back` | Integración + unitaria | PASS | |
| 008 | Dos solicitudes concurrentes: solo una se guarda | `conc::test_008_parallel_bookings_same_slot_only_one_wins`; `test_087`, `test_088`, `test_089`, `test_090`, `test_104`, `test_105` | Concurrencia (hilos, PostgreSQL) | PASS | Serie ×5 de Fase 4: `docs/evidencias/pytest_concurrencia_x5.txt` (no repetida en Fase 6) |
| 009 | Modo independiente: profesional único asignado | `app::test_085_independent_mode_assigns_single_professional` | Integración API | PASS | |
| 010 | Multi-profesional: cliente elige entre habilitados | `p6::test_132_multi_professional_offers_only_enabled_professionals_and_rejects_invalid_selection`; `ava::test_054_…` | Integración API + BD | PASS | Modo MULTI_PROFESSIONAL con 4 profesionales (uno inactivo) y servicios compartidos/distintos: la disponibilidad y `GET /api/professionals?service_id` ofrecen solo habilitados y activos; se rechazan (400) profesional no habilitado ×2, inactivo e inexistente, y solo la reserva válida deja registro en BD. Es una prueba de backend; no hay prueba de la pantalla del asistente |
| 011 | Domicilio desactivado / zona no configurada: rechazo | `app::test_071_home_disabled_by_business_or_inactive_zone`; `app::test_069_home_booking_rules`; `ava::test_057_availability_home_rules` | Integración API | PASS | |
| 012 | Domicilio: bloqueo incluye desplazamiento | `ava::test_049_engine_blocked_interval_must_fit_with_travel`; `app::test_070_…`; `app::test_080_reschedule_keeps_home_travel_buffer` | Unitaria + integración | PASS | |
| 013 | Recepcionista confirma: CONFIRMED y actor registrado | `app::test_073_valid_transitions_and_history`; `p6::test_127_confirmation_and_cancellation_record_the_actor` | Integración + BD | PASS | 127 verifica `actor_user_id` en BD |
| 014 | Recepcionista modifica/cancela: agenda e historial | `app::test_073`, `test_078`, `test_079`; `p6::test_127_…`; `p6::test_130_…` | Integración + BD | PASS | |
| 015 | Profesional ve solo su agenda y marca completada/no asistió | `app::test_076_professional_completes_only_own_and_cannot_modify`; `app::test_082_professional_scope_and_client_data`; `app::test_075_complete_and_no_show_only_after_start` | Integración API | PASS | |
| 016 | Cliente no accede a cita ajena | `app::test_081_ownership_and_scoped_listing`; `app::test_084_history_visibility` | Integración API | PASS | |
| 017 | Función administrativa sin rol: no se ejecuta | `p6::test_128_admin_functions_are_forbidden_without_role_and_change_nothing` (×3 roles); `p6::test_130_…` (×3); `cat::test_034`, `test_041`, `test_043`; `app::test_063`, `test_086`; `p4::test_095`; `p5::test_108` | Integración API + verificación en BD | PASS | Ver matriz de permisos en `docs/evidencias_pruebas_qa.md` |
| 018 | Recordatorio de cita confirmada: una vez y marcado | `p5::test_116_reminder_is_enqueued_once_and_marks_reminder_sent_at_only_after_sending`; `test_117`, `test_118`, `test_119` | Integración asíncrona con **emisor simulado** | PASS solo con emisor simulado (lógica de cola, una sola vez y marca `reminder_sent_at`); **envío real por Telegram: NOT RUN** | No se ha recibido ningún recordatorio real. L-01 y L-02 siguen abiertas |
| 019 | Historial y reporte coinciden con citas | `p6::test_129_client_history_matches_bookings_and_report`; `p5::test_106`, `test_107`; `app::test_083` | Integración API | PASS | |
| 020 | Bot y Mini App en Telegram móvil por HTTPS; flujo principal | Manual (TG-01..04, TG-06) | Manual | **PARCIAL / NOT RUN** | Apertura observada por Lorenzo en Telegram Desktop; reserva completa en móvil no ejecutada (una sola cuenta real) |

Escenarios cubiertos reutilizando pruebas previas sin cambios: 006–012 y 015–016 (Fase 3–4), 008 (Fase 3–4 + serie Fase 4), 018 (Fase 5), 019 (Fase 5 + `app::test_083`). Pruebas nuevas de Fase 6: `test_124`–`test_132` en `p6` (recuento abajo).

**Recuento de Fase 6.** `test_phase6_qa.py` contiene 9 funciones `test_` (124–132); 128 y 130 se parametrizan ×3, por lo que se ejecutan 13 casos. La suite pasó de 155 a 168 casos (`pytest_fase6_cierre.txt`: 168 collected, 168 passed). Los identificadores TEST-124..132 identifican funciones, no el número de casos ejecutados; los números del plan (001–020) son escenarios, no funciones.

**Estado.** 18 de 20 escenarios con pruebas automatizadas en PASS. TEST-018 solo con emisor simulado y TEST-020 parcial/NOT RUN; ninguno certifica la integración real con Telegram, que **no está aprobada**. Limitaciones abiertas: L-01, L-02, L-03, L-05.

La limitación L-04 (mapeo sin certificar) queda **resuelta en lo técnico** por esta matriz; la certificación formal del mapeo corresponde a Lorenzo.

## Addendum Sprint de endurecimiento (TEST-139..184)

`backend/tests/test_phase8_hardening.py` (47 casos). Backend total: **232 passed** (`pytest_fase8.txt`). Estas pruebas no cambian el estado de TEST-001..020, salvo que refuerzan el escenario de domicilio (traslado antes y después: la prueba `test_069` se actualizó a la regla D-3 vigente).

| Hallazgo | Tema | Pruebas | Estado |
|---|---|---|---|
| D-1 | Baja de profesional con citas futuras | TEST-139..143 (143: concurrencia; halló y corrigió una carrera real) | PASS |
| D-2 | Cambio de horario con citas afectadas, confirmación | TEST-144..150 | PASS |
| D-3 | Traslado antes y después | TEST-151..158 | PASS |
| D-7 | Reprogramación con validación completa | TEST-159..166 | PASS |
| D-5 | Definiciones de informes | TEST-167 (backend) + 1 prueba Vitest de etiquetas | PASS |
| D-8 | Posible cliente duplicado | TEST-168..172 | PASS |
| D-9 | Escape de comodines en búsqueda | TEST-173..174 | PASS |
| D-10 | Límites horarios (23:59, sin turnos nocturnos) | TEST-175..178 | PASS |
| F-01 | `DataError` sin filtrar internos | TEST-179..180 | PASS |
| 7.3 | Cabeceras de seguridad | TEST-181 | PASS |
| 7.2 | Conmutador de documentación | TEST-182 | PASS |
| 7.4 | CORS | TEST-183 | PASS |
| 7.7 | Instancia única del bot | TEST-184 | PASS |
| D-6 | Sin `btree_gist` | — | Riesgo aceptado |
| D-4, D-11 | Cliente no cancela; un establecimiento | — | Decisión de alcance |

Mantienen estado sin cambios: TEST-018 solo con emisor simulado (envío real por Telegram NOT RUN), TEST-020 parcial/NOT RUN, TG-05 y TG-07..12 NOT RUN; limitaciones L-01, L-02, L-03 y L-05 abiertas. La integración completa con Telegram **no está aprobada**. Frontend: 31 pruebas Vitest (3 nuevas para D-1/D-2/D-5).

## Addendum Fase 7

TEST-133..138 (ackend/tests/test_phase7_security.py) cubren seguridad (rangos enteros, errores genéricos, CORS, notas, IDOR, secretos). No modifican el estado de TEST-001..020. Backend total: 185 passed. Ver docs/evidencias_seguridad.md.
