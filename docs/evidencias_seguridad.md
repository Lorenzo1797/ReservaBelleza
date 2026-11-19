# Evidencias de seguridad — Fase 7 (ReservaBelleza)

Fecha de ejecución: 2026-11-15 · Entorno: Windows, Python 3.12, PostgreSQL 16 (Docker, base `reservabelleza_test`), Node 24.
Alcance: MVP universitario de demostración. **No es una certificación de producción.** Auditoría realizada por revisión de código + pruebas automatizadas; no se hizo pentest externo.

Estados: PASS (probado por prueba ejecutada) · PARTIAL · NOT RUN · FAIL. Pruebas nuevas: `backend/tests/test_phase7_security.py` (TEST-133..138, 17 casos). Evidencias: `docs/evidencias/pytest_fase7.txt`, `frontend_fase7.txt`, `escaneo_secretos_fase7.txt`, `pip_audit_fase7.txt`.

## Controles SEC-001..007

| ID | Riesgo | Archivo / endpoint | Prueba | Resultado | Limitación |
|---|---|---|---|---|---|
| SEC-001a | `initData` falsificado, caducado o malformado | `auth/telegram.py`, `POST /api/auth/telegram` | `test_telegram_validation.py` (vector conocido, manipulado, token ajeno, sin hash, >10 min, futuro, claves duplicadas, basura, `user.id` inválido); `test_auth_api.py` (401/400/503) | PASS | La verificación con `initData` **real** de Telegram no tiene captura de log de backend (TG-04 solo apertura observada) |
| SEC-001b | Sesión: firma, expiración, manipulación, `alg=none`, vigencia 8 h | `auth/security.py`, `auth/dependencies.py` | `test_auth_api.py::test_me_rejects_*`, `test_token_rejects_alg_none_and_missing_claims`, `test_token_lifetime_is_8_hours` | PASS | HS256 con clave única; sin revocación de tokens salvo desactivar al usuario |
| SEC-001c | Personal desactivado conserva token | `auth/dependencies.py` | `test_096` (403 `access_disabled` en `/me`, citas, clientes y nuevo login) | PASS | — |
| SEC-002 | Acceso sin sesión o con rol insuficiente | `require_roles` en `api/*.py` | `test_086` (sesión obligatoria), `test_095`, `test_phase6_qa.py::test_128/130` (cuatro roles, sin mutaciones en BD) | PASS | Matriz de roles en `docs/evidencias_pruebas_qa.md` |
| SEC-003 | IDOR: ver o cancelar citas/clientes ajenos | `services/appointment_service.py`, `api/clients.py` | `test_137` (CLIENT2 no ve, no cancela, no filtra por `client_id`, no lee cliente; la cita sigue PENDING) + `test_076/081/082/084` | PASS | — |
| SEC-003b | Rol enviado por el cliente / autoasignación | `services/auth_service.py` | `test_auth_api.py::test_client_cannot_self_assign_role`, `test_role_comes_from_db`, `test_099/100` | PASS | — |
| SEC-004 | Secretos en repo, respuestas, bundle, docs | `.gitignore`, `.env.example`, `frontend/dist` | `test_138` (token/JWT ausentes en respuestas y OpenAPI); escaneo `escaneo_secretos_fase7.txt` | PASS | Escaneo por regex y por valor real (solo booleanos); no garantiza ausencia en copias externas |
| SEC-005 | `.env` versionado | `.gitignore:2` | `git check-ignore` (`.env`, `backend/.env`, `frontend/.env` ignorados); `git ls-files` solo `.env.example`; `git log -- .env` vacío; valores reales ausentes en historial, docs, tracked y dist | PASS | 2 coincidencias de regex son falsos positivos: placeholder de `.env.example` y clave de prueba `conftest.py` (no real) |
| SEC-006 | Exposición de datos (notas, teléfonos, historial) | `appointment_service._build`, `ProfessionalOut`, `api/clients.py` | `test_136`: ni cliente ni otro profesional ven notas ni historial; el profesional asignado ve el historial de su cita (diseño) pero no las notas del cliente; `/api/clients/{id}` 403 | PASS | El profesional asignado ve el teléfono del cliente de sus citas (necesidad operativa, decisión de diseño existente) |
| SEC-007a | Enteros fuera de rango → 500 | `errors.py` | `test_133` (12 casos: IDs de ruta/consulta/cuerpo y `telegram_user_id` = 10^30) | **PASS tras corrección** (antes FAIL: 12 × HTTP 500) | Se corrigió con un handler de `DataError` → 400 `invalid_input` |
| SEC-007b | Fuga de errores internos | `errors.py` | `test_134` (500 genérico sin traza, ruta, token ni contraseña) | PASS | — |
| SEC-007c | Inyección SQL / XSS | Repositorios ORM; React | Revisión de código: solo `text("SELECT 1")` como SQL crudo; sin `dangerouslySetInnerHTML`/`innerHTML`/`eval`; token solo en memoria | PARTIAL | Revisión estática, sin prueba dinámica de inyección ni XSS |
| SEC-007d | Límites de entrada | `schemas/*.py` | Pruebas de validación previas (`max_length`, rangos) | PARTIAL | `ILIKE` de búsqueda de clientes: `%` y `_` actúan como comodín (parametrizado; severidad baja) |
| CORS | `*` o credenciales | `main.py` | `test_135` y `test_health_and_schema::test_cors_allows_configured_origin_only` | PASS | — |
| Dependencias | Vulnerabilidades conocidas | `frontend/package.json`, `backend/requirements*.txt` | `npm audit`: 0 vulnerabilidades; `valibot@1.5.0` | PASS (frontend) / NOT RUN (Python) | `pip-audit` no está instalado; no se instaló (limitación documentada) |
| Operación | Un fallo de notificación no revierte la cita; sin recordatorios duplicados | `notification_service.py` | `test_113`, `test_116` | PASS | Ver L-01 y L-02 |
| Operación | Varias instancias del bot | `app/bot/__main__.py` | — | NOT RUN | No hay guarda propia; Telegram rechaza un segundo long polling con el mismo token (no probado aquí) |
| Operación | Config. inválida del bot imprime datos | `bot/__main__.py` | — | PARTIAL | El mensaje de `BotConfigError` no incluye valores; un `ValidationError` de pydantic en `get_settings()` podría mostrar el valor inválido (no probado) |

## Hallazgos y correcciones

1. **F-01 (media, corregido):** IDs o `telegram_user_id` mayores al rango entero de PostgreSQL provocaban HTTP 500 (`DataError`). Corrección mínima: handler en `backend/app/errors.py` que devuelve 400 `invalid_input` sin detalles. Regresión: TEST-133 (12 casos).
2. **Corrección de una prueba mía:** la primera versión de TEST-136 asumía que el profesional asignado no veía el historial de su cita; el código lo permite por diseño. Se ajustó la expectativa (no se cambió el comportamiento).
3. **Observaciones sin cambio de código (riesgo bajo, documentadas):** `/docs`, `/redoc` y `/openapi.json` son públicos; no hay cabeceras de seguridad HTTP (p. ej. `X-Content-Type-Options`); comodines `%`/`_` en la búsqueda de clientes; sin guarda de instancia única del bot.

## Transporte

La exposición HTTPS se realiza con **Tailscale Funnel** (Fase 10). En la Fase 7 se usó Cloudflare Quick Tunnel, temporal y solo para demostración (histórico); no se añadió proxy ni infraestructura nueva. CORS usa orígenes explícitos, sin `*` y sin credenciales; el token viaja como Bearer.

## Limitaciones operativas abiertas (no resueltas)

- L-01: recordatorio de una cita confirmada con <24 h de antelación sale en el siguiente ciclo de escaneo.
- L-02: notificaciones omitidas por `bot_not_started` no se reencolan.
- L-03: negocio sin configurar muestra un mensaje genérico al cliente.
- L-05: pruebas reales de Telegram incompletas (una sola cuenta; TG-05 y TG-07..12 NOT RUN).

## Veredicto

Controles automatizados SEC-001..007 verificados con pruebas ejecutadas, salvo los marcados PARTIAL/NOT RUN. Sin certificación de producción.
