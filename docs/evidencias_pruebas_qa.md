# Evidencias de pruebas — ReservaBelleza (QA)

Solo se registran ejecuciones reales. Los resultados de pruebas con datos sintéticos (navegador con `initData` firmado de prueba, remitente de Telegram simulado) **no equivalen** a autenticación ni entrega reales de Telegram. Última actualización: 2026-11-15.

## 1. Pruebas automatizadas ejecutadas

Entorno: Windows, Python 3.12 (`backend\.venv`), Node 24, PostgreSQL 16 en Docker (`reservabelleza-db`), BD de pruebas `reservabelleza_test`. Código: commit `9fb3583` (sin cambios de código posteriores en este cierre).

| ID | Fecha | Acción ejecutada | Resultado esperado | Resultado observado | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-AUTO-01 | 2026-11-15 | `cd backend; .\.venv\Scripts\python.exe -m pytest -v` | Toda la suite pasa | `155 passed, 9 warnings in 43.56s` | PASS | `docs/evidencias/pytest_fase5.txt` |
| QA-AUTO-02 | 2026-11-15 | `cd frontend; npm run typecheck` | Sin errores de tipos | Exit 0 | PASS | `docs/evidencias/frontend_fase5.txt` |
| QA-AUTO-03 | 2026-11-15 | `npm test` (Vitest) | Todas pasan | 3 archivos, 28 pruebas passed | PASS | ídem |
| QA-AUTO-04 | 2026-11-15 | `npm run build` | Compila | Exit 0 | PASS | ídem |
| QA-AUTO-05 | 2026-11-15 | `npm audit` | 0 vulnerabilidades | `found 0 vulnerabilities` | PASS | ídem |
| QA-AUTO-06 | 2026-11-15 | `npm ls valibot` | Todas las instancias en 1.5.0 | `valibot@1.5.0` (deduped) | PASS | ídem |

Notas:
- PowerShell puede devolver código de salida 1 con pytest cuando los avisos (warnings) salen por stderr; el resultado válido es el resumen de pytest. En la ejecución de referencia no hubo fallos.
- Históricas (no repetidas hoy): `pytest_fase4_cierre.txt` (137 passed, 2026-11-15 cierre de Fase 4), `pytest_concurrencia_x5.txt` (5 ejecuciones consecutivas de las pruebas de concurrencia, 7 passed cada una), `frontend_fase4_cierre.txt`.
- Pruebas de Fase 5 backend: TEST-106 a 123 (ver `docs/funcional/04_criterios_aceptacion_verificables.md`), con el remitente de Telegram simulado.
- Prueba de frontend adaptada: el test de inicio de `app.test.tsx` se reescribió para la nueva pantalla de inicio del cliente (la pantalla cambió; no se modificó ninguna prueba del backend de Fase 4).

## 2. Verificación visual con datos sintéticos (no es prueba de Telegram)

| ID | Fecha | Entorno | Acción | Resultado observado | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-VIS-01 | 2026-11-14/15 | Navegador, servidor local, BD temporal con datos ficticios, bot token falso, `initData` firmado de prueba | Recorrer cliente (reserva completa), administrador (solicitudes con confirmación real, gestión, informes, agenda) y profesional (disponibilidad, «Sin permiso» en `/gestion`) | Flujos operativos; se corrigieron defectos de CSS; sin desbordes horizontales en las pantallas revisadas | PASS (limitado) | Capturas temporales no conservadas; no hay archivo de evidencia |
| QA-VIS-02 | — | Navegador | Rol Recepcionista, ancho de escritorio, tema oscuro, flujo completo hasta COMPLETED y consulta posterior del informe | No ejecutado: exigiría un servidor demo con `initData` firmado de prueba e interacción real; las únicas vías disponibles serían sintéticas y no se declara PASS por ellas | NOT RUN | — |

## 3. Pruebas manuales en Telegram real (HTTPS)

Resultados declarados por Lorenzo (observación humana con su única cuenta real de Telegram, Telegram Desktop). No hay capturas ni logs en el repositorio. Las pruebas que requieren otras cuentas reales quedan `NOT RUN`; los cuatro roles se verifican con fixtures automatizados (ver `docs/funcional/06_matriz_cobertura_qa.md`). Procedimiento en `docs/validacion_telegram.md`.

| ID | Prueba | Fecha | Estado | Evidencia / motivo |
|---|---|---|---|---|
| TG-01 | `/start` con Mini App | declarada por Lorenzo (fecha no registrada) | PASS | Bienvenida y botón de la Mini App; observación humana |
| TG-02 | `/reservar` | ídem | PASS | Instrucciones y botón; observación humana |
| TG-03 | `/mis_citas` | ídem | PASS (solo escenario sin citas próximas) | Escenario con citas: NOT RUN |
| TG-04 | Abrir Mini App como administrador (`initData` real) | ídem | PASS (apertura); verificación criptográfica **no evidenciada** | Lorenzo observó el panel de administración. Eso implica que `/api/me` respondió ADMIN, pero no hay log del backend. La validación HMAC/`auth_date` está comprobada solo por código y pruebas unitarias (`test_telegram_validation.py`, `test_auth_api.py`) con datos de prueba, no con `initData` real capturado |
| TG-05 | Abrir como cliente | — | NOT RUN | Requiere segunda cuenta real |
| TG-06 | Configurar negocio y vincular personal | ídem | PASS parcial | Negocio INDEPENDENT, horarios, zona, servicio «Manicure» y «Profesional Demo» configurados; vinculación de otro empleado: NOT RUN (segunda cuenta) |
| TG-07 | Solicitud de cita y avisos | — | NOT RUN | Requiere segunda cuenta real |
| TG-08 | Confirmación y aviso | — | NOT RUN | Requiere segunda cuenta real |
| TG-09 | Reprogramar y cancelar con avisos | — | NOT RUN | Requiere segunda cuenta real |
| TG-10 | Profesional completa / no asistió | — | NOT RUN | Requiere cuenta de profesional distinta |
| TG-11 | Recordatorio real | — | NOT RUN | Requiere cita confirmada y cuenta cliente real |
| TG-12 | Desactivar empleado | — | NOT RUN | Requiere segunda cuenta real |

## 4. Fase 6 — Ejecuciones automatizadas (2026-11-15)

| ID | Entorno | Acción | Esperado | Observado | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-F6-01 | Windows, `backend\.venv`, PostgreSQL 16 (`reservabelleza_test`) | `python -m pytest -v` completo (primera entrega) | Todo en verde | 163 passed (155 previas + 8 casos de TEST-124..129) | PASS | `docs/evidencias/pytest_fase6.txt` |
| QA-F6-00 | ídem | `pytest tests/test_phase6_qa.py -v` (primer intento) | Colección correcta | **Exit 2**: `ImportError: cannot import name 'Zone' from 'app.models'` (el modelo se llama `CoverageZone`). Error de colección en mi archivo nuevo, 0 pruebas ejecutadas; corregido el import y repetido (8 passed). No fue fallo de entorno ni de la aplicación | FAIL (corregido) | Registro de la sesión; sin archivo |
| QA-F6-04 | ídem | Auditoría: `pytest tests/test_phase6_qa.py -v`, `--collect-only -q`, `pytest -q` | Verde, conteos coherentes | 8 passed / 163 collected / 163 passed (exit 0 las tres) | PASS | `docs/evidencias/auditoria_fase6_backend.txt` |
| QA-F6-05 | ídem | Se añade `test_130` (mutaciones no autorizadas no alteran estado/historial en BD, con control positivo). Luego `pytest tests/test_phase6_qa.py -v`, `--collect-only -q`, `pytest -v` | Verde | 11 casos en el archivo; 166 collected; **166 passed** (exit 0) | PASS | `docs/evidencias/pytest_fase6_auditoria.txt` |
| QA-F6-02 | Frontend | `npm run typecheck`, `npm test`, `npm run build` | Sin errores | typecheck OK; Vitest 28 passed (3 archivos); build OK | PASS | `docs/evidencias/frontend_fase6.txt` |
| QA-F6-03 | Frontend | `npm audit`; `npm ls valibot` | 0 vulnerabilidades; valibot 1.5.0 | 0 vulnerabilidades; `valibot@1.5.0` | PASS | `docs/evidencias/frontend_fase6.txt` |
| QA-F6-06 | Frontend | Auditoría: las cinco órdenes repetidas con exit code | Igual que arriba | Todas exit 0; 28 passed; audit 0; `valibot@1.5.0` | PASS | `docs/evidencias/auditoria_fase6_frontend.txt` |

| QA-F6-07 | ídem | Ajustes finales: `test_131` (TEST-005, pausa propia del profesional) y `test_132` (TEST-010, MULTI_PROFESSIONAL); corrección de warnings propios. Primer intento de `test_132`: **FAIL** (exit 1, `NameError: week` por import omitido en mi prueba; corregido, no era defecto de la aplicación). Luego `test_phase6_qa.py -v`, `--collect-only -q`, `pytest -v -W default` | Verde | 13 casos en el archivo (exit 0); 168 collected; **168 passed** (exit 0); 1 warning de dependencia | PASS | `docs/evidencias/pytest_fase6_cierre.txt` |
| QA-F6-08 | Frontend | Validación final: typecheck, Vitest, build, `npm audit`, `npm ls valibot` | Sin errores | Todas exit 0; 28 passed; 0 vulnerabilidades; `valibot@1.5.0` | PASS | `docs/evidencias/frontend_fase6_cierre.txt` |

Los archivos `pytest_fase6.txt` y `frontend_fase6.txt` se leyeron: corresponden a Fase 6 (fecha 2026-11-15, 163 passed y cabeceras de comando/código de salida), no son copias de Fase 5.
Recuento final: `test_phase6_qa.py` tiene 9 funciones (TEST-124..132); 128 y 130 se parametrizan ×3 → 13 casos. (Recuentos intermedios: 8 casos/6 funciones en la primera entrega; 11 casos/7 funciones tras `test_130`.)

**Warnings de pytest** (ejecución con `-W default`; sin filtros generales). Antes: 9 apariciones, 4 orígenes:
| Origen | Tipo | Causa | Acción |
|---|---|---|---|
| `pytest-asyncio` (config de `pytest.ini`) | PytestDeprecationWarning | `asyncio_default_fixture_loop_scope` sin definir: nuestra configuración | Corregido: `asyncio_default_fixture_loop_scope = function` en `backend/pytest.ini` |
| `alembic/config.py:604` (por `alembic.ini`) | DeprecationWarning | Falta `path_separator`: nuestra configuración | Corregido: `path_separator = os` en `backend/alembic.ini` |
| `app/repositories/appointments.py:112` | SADeprecationWarning | `and_()` sin argumentos cuando no hay filtros: nuestro código | Corregido: `.where(*conditions)` (mismo comportamiento; suite en verde) |
| `fastapi/testclient.py:1` | StarletteDeprecationWarning | `starlette.testclient` con `httpx` está obsoleto (dependencia) | No corregido: exigiría cambiar dependencias; advertencia esperada, sin impacto funcional |
Resultado final: 1 warning (el de dependencia), visible en `pytest_fase6_cierre.txt`.
No se repitió la serie de 5 ejecuciones de concurrencia (`pytest_concurrencia_x5.txt`, Fase 4); la suite completa las incluyó en verde.
Defectos de Fase 6: (1) error de import en mi prueba nueva (corregido); (2) la matriz inicial citaba funciones equivocadas (reescrita en `docs/funcional/06`); (3) hueco de cobertura: `test_076` solo verificaba códigos HTTP, no la BD → cubierto con `test_130`. Ningún defecto en el código de la aplicación.

### Matriz de permisos (pruebas automatizadas con fixtures; no usuarios reales de Telegram)

| Rol | Acciones permitidas verificadas | Acciones denegadas verificadas | ¿Se comprueba que no se modifican datos? |
|---|---|---|---|
| ADMIN | `cat::test_034`, `test_043`; `app::test_073`; `p5::test_108`; `p4::test_095` | — | n/a |
| RECEPTIONIST | confirmar/cancelar/reprogramar (`app::test_073`, `p6::test_127`, control de `p6::test_130`); crear y confirmar (`app::test_083` reserva como recepcionista) | funciones de administración 403 (`p6::test_128`) | Sí: `test_128` (conteos de servicios/profesionales/zonas/usuarios y nombre del negocio) |
| PROFESSIONAL | agenda propia, disponibilidad propia, completar/no asistió propias (`app::test_076`, `test_082`, `cat::test_041`) | crear cita (`app::test_063`), confirmar/cancelar/reprogramar y funciones de administración (`app::test_076`, `p6::test_128`, `test_130`) | Sí: `test_128` y `test_130` (estado, fecha, profesional e historial en BD). `test_076` solo valida HTTP |
| CLIENT | reservar y ver sus citas (`app::test_081`) | citas ajenas 403 (`test_081`), mutaciones (`app::test_076`, `p6::test_130`), funciones de administración (`p6::test_128`) | Sí en `test_128` y `test_130`. Lecturas ajenas: sin escritura posible |

Sin sesión: `app::test_086_every_functional_endpoint_requires_session`.

Historial previo declarado por Lorenzo: probó el bot real con `/start`, `/help` y `/ayuda` en Fase 3 (sin Mini App). No hay captura en el repositorio; no se contabiliza aquí como evidencia.

## 5. Fase 7 — Seguridad (2026-11-15)

| ID | Entorno | Acción | Esperado | Observado | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-F7-01 | eservabelleza_test | pytest tests/test_phase7_security.py -v (primer intento) | Verde | 13 failed, 4 passed: 12 × HTTP 500 por enteros fuera de rango (defecto real) y 1 expectativa errónea de mi prueba (TEST-136) | FAIL (corregido) | Registro de la sesión |
| QA-F7-02 | ídem | Tras handler DataError→400 y ajuste de TEST-136: mismo archivo | Verde | 17 passed (exit 0) | PASS | docs/evidencias/pytest_fase7.txt |
| QA-F7-03 | ídem | Suite completa lanzada desde la raíz del repo por un subagente | Verde | 12 failed (async no soportado: no cargó ackend/pytest.ini). Error de directorio de ejecución, no de código; se repitió desde ackend | FAIL (entorno, corregido) | Sobrescrito por QA-F7-04 |
| QA-F7-04 | ídem | cd backend; python -m pytest -v -p no:cacheprovider | Verde | **185 passed**, 1 warning de dependencia, exit 0 | PASS | docs/evidencias/pytest_fase7.txt |
| QA-F7-05 | Frontend | typecheck, Vitest, build, 
pm audit, 
pm ls valibot | Sin errores | Todas exit 0; 28 passed; 0 vulnerabilidades | PASS | docs/evidencias/frontend_fase7.txt |
| QA-F7-06 | Repo | Escaneo de secretos y git check-ignore | Sin secretos reales | Sin valores reales; 2 falsos positivos (placeholder y clave de prueba) | PASS | docs/evidencias/escaneo_secretos_fase7.txt |
| QA-F7-07 | Python | pip-audit | — | No instalado; no se instaló | NOT RUN | docs/evidencias/pip_audit_fase7.txt |

## 6. Sprint de endurecimiento (2026-11-15)

| ID | Entorno | Acción | Esperado | Observado | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-F8-01 | reservabelleza_test | Suite completa tras bloques A–C | Verde | 231 passed, 1 failed: TEST-143 reveló una carrera real (reserva aceptada sobre profesional desactivado) | FAIL (defecto de aplicación, corregido) | Registro de la sesión |
| QA-F8-02 | ídem | `pytest -q -p no:cacheprovider` desde `backend` | Verde | **232 passed**, 1 warning de dependencia, exit 0 | PASS | docs/evidencias/pytest_fase8.txt |
| QA-F9-01 | TEST-185 (variante determinista de TEST-143) y TEST-186 (migración 0003→head con datos) | `pytest -v -p no:cacheprovider` desde `backend` | Verde | **234 passed**, 1 warning de dependencia, exit 0 | PASS | docs/evidencias/pytest_fase9.txt |
| QA-F9-02 | Frontend y auditorías | typecheck, Vitest 31, build, `npm audit` 0, `npm ls valibot`, `pip-audit` | Verde | todos exit 0 | PASS | docs/evidencias/frontend_fase9.txt, pip_audit_fase9.txt |
| QA-F9-03 | D-2 en ambos órdenes: TEST-187 (cita pausada antes del COMMIT; el cambio de horario espera) y TEST-188 (cambio de horario con `FOR UPDATE`; la cita espera `FOR SHARE` y se rechaza a las 18:00 con el horario 17:00; incluye `Business` ya cargado en el identity map). Antes del arreglo: TEST-187 2 failed y TEST-188 con identity map 2 failed (defectos reproducidos); después: passed (6/6 en 5 repeticiones) | `pytest -v -p no:cacheprovider` desde `backend` | Verde | **240 passed**, exit 0; frontend 31, typecheck, build, `npm audit` 0, `pip-audit` limpio, exit 0 | PASS | docs/evidencias/pytest_fase9_d2.txt, frontend_fase9_d2.txt, pip_audit_fase9_d2.txt |
| QA-F8-03 | Frontend | typecheck, Vitest, build, `npm audit`, `npm ls valibot` | Sin errores | Todos exit 0; 31 tests passed; 0 vulnerabilidades | PASS | docs/evidencias/frontend_fase8.txt |
| QA-F8-04 | venv de desarrollo | `pip_audit` (pip-audit 2.10.1, instalado solo en el venv) | Sin vulnerabilidades | "No known vulnerabilities found", exit 0 | PASS | docs/evidencias/pip_audit_fase8.txt |
| QA-F8-05 | Repo | `git check-ignore .env`; `.env` no versionado | Ignorado | `.env` ignorado y ausente de `git ls-files` | PASS | Salida de la sesión |
| QA-F8-06 | Telegram real | TG-05, TG-07..12; envío real de notificaciones; revisión visual | — | No ejecutadas (una sola cuenta real) | NOT RUN | — |

La concurrencia de TEST-143 no tiene variante determinista: pasa con cualquier orden de hilos. Los diálogos D-1/D-2/D-8 solo se probaron con Vitest; no hay verificación manual en Telegram.

Detalle de controles: docs/evidencias_seguridad.md. Las pruebas de Telegram real siguen como en la sección 3 (TG-05 y TG-07..12 NOT RUN).
