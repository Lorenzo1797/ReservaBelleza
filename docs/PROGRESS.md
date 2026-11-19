# PROGRESS — ReservaBelleza

## Estado actual
- **Fase actual:** 5 (Mini App, bot, notificaciones, recordatorios e informes) implementada y verificada localmente; **pendiente de revisión de Lorenzo y de las pruebas reales por HTTPS (paso humano)**. Fase 6: ejecutada. Fase 7: ejecutada, en revisión (ver sección Fase 7). Sprint de endurecimiento posterior: ejecutado, en revisión (backend 232 passed, frontend 31 passed). **Fase 9 (cumplimiento del enunciado): ejecutada, en revisión** (ver sección Fase 9).
- **Fases completadas:** 1, 2, 3, 4 (aprobadas) y 5 (implementada, en revisión).
- **Configuración C (Docker):** resuelta; PostgreSQL 16 operativo en Docker Compose.
- **Configuración A (Telegram):** `TELEGRAM_BOT_TOKEN` y `TELEGRAM_ADMIN_IDS` configurados por Lorenzo en `.env`; bot real probado por él (`/start`, `/help`, `/ayuda`) y detenido.
- **Configuración B (HTTPS / `MINI_APP_URL`):** pendiente; corresponde a la Fase 5.

## Sprint de endurecimiento y preparación de entrega (2026-11-15; en revisión de Lorenzo; sin commits)
Tras la auditoría adversarial (hallazgos D-1..D-11 de la auditoría; serie distinta de las decisiones D-01..D-10 de la Fase 2).
- **Corregido y verificado con pruebas** (`backend/tests/test_phase8_hardening.py`, TEST-139..184, 47 casos): D-1 (baja de profesional con citas futuras → 409 `professional_has_future_appointments`), D-2 (cambio de horario que deja citas fuera → 409 `schedule_change_affects_appointments`, confirmación explícita `confirm_impact`, nota en historial), D-3 (traslado antes y después en domicilio; migración 0004 `blocked_start_at`), D-7 (reprogramar valida como crear), D-5 (definiciones de informes y etiquetas), D-8 (aviso de cliente posible duplicado, 409 `possible_duplicate_client`, `allow_duplicate_client`), D-9 (escape de `%` y `_`), D-10 (límites: día hasta 23:59, sin turnos nocturnos), F-01 (`DataError`: 400 solo SQLSTATE de dato de cliente, resto 500 genérico), cabeceras de seguridad, `ENABLE_API_DOCS`, CORS, instancia única del bot (advisory lock).
- **Defecto real hallado por la nueva prueba (TEST-143):** una reserva podía aceptarse sobre un profesional desactivado en paralelo; se corrigió re-comprobando `active` tras el bloqueo de fila (`appointment_service.create_appointment`).
- **Frontend:** diálogos de confirmación D-1/D-2/D-8, etiquetas de informes (D-5); 31 pruebas Vitest.
- **Resultados reales:** backend **232 passed** (185 + 47), 1 warning de dependencia, exit 0 (`pytest_fase8.txt`); frontend typecheck, Vitest 31, build, `npm audit` 0 y `npm ls valibot` todos exit 0 (`frontend_fase8.txt`); `pip-audit` 2.10.1 instalado solo en el venv de desarrollo: sin vulnerabilidades conocidas, exit 0 (`pip_audit_fase8.txt`). `.env` ignorado y no versionado.
- **Riesgos aceptados / decisiones de alcance:** D-6 (sin `btree_gist`; el no solapamiento depende del bloqueo `FOR UPDATE`), D-4 (el cliente no cancela), D-11 (un establecimiento por instalación), traslado = estimación manual por zona.
- **Documentos nuevos:** `docs/arquitectura_tecnica.md`, `docs/modelo_datos.md`, `docs/matriz_defensa_fabio.md`.
- **Siguen NOT RUN / abiertos:** TG-05 y TG-07..12, revisión visual, envío real de notificaciones (TEST-018), recorrido móvil (TEST-020); L-01, L-02, L-03, L-05. Ninguna decisión `[PROPUESTO]` se marcó como aprobada.

## Fase 9 — Cumplimiento del enunciado de Fabio (ejecutada 2026-11-15; en revisión de Lorenzo; sin commit)
- **Entregable:** `docs/matriz_cumplimiento_fabio.md` (43 requisitos del PDF: PASS, PARTIAL y NOT RUN; ningún FAIL).
- **Pruebas añadidas:** TEST-185 (variante determinista de TEST-143, verificada por mutación) y TEST-186 (migración 0003→head con datos).
- **Defectos corregidos:** migración 0004 creó el check con nombre duplicado → migración 0005 (renombrado reversible); ER erróneo en `docs/modelo_datos.md`. Sin cambios en `backend/app`.
- **Resultados reales:** backend **234 passed**, exit 0 (`pytest_fase9.txt`); typecheck, Vitest 31, build, `npm audit` 0, `npm ls valibot` exit 0 (`frontend_fase9.txt`); `pip-audit` sin vulnerabilidades, exit 0 (`pip_audit_fase9.txt`).
- **D-2 cerrado (2026-11-15):** defecto reproducido y corregido en ambos órdenes de bloqueo (TEST-187 y TEST-188; `business FOR SHARE` antes de `professional FOR UPDATE` y `populate_existing`). Backend **240 passed**, frontend 31, build, `npm audit` 0, `pip-audit` limpio, todos exit 0 (`*_fase9_d2.txt`).
- **Riesgos aceptados:** D-6, L-01, L-02, L-03, L-05. **Pendiente de Lorenzo:** evidencias de IA del primer proyecto, TG-05/TG-07..12, TEST-018 real, TEST-020, revisión visual, demo, decisiones `[PROPUESTO]`.

## Fase 7 — Seguridad y entrega (ejecutada 2026-11-15; en revisión de Lorenzo; NO es certificación de producción)
- Auditoría SEC-001..007 en `docs/evidencias_seguridad.md`; `docs/checklist_entrega.md` y `docs/guion_demostracion.md` creados; README actualizado.
- Pruebas nuevas TEST-133..138 (`backend/tests/test_phase7_security.py`: 6 funciones, 17 casos). Backend: **185 passed** (168 + 17), 1 warning de dependencia (`docs/evidencias/pytest_fase7.txt`). Frontend: typecheck, Vitest 28, build, `npm audit` 0 (`frontend_fase7.txt`). `pip-audit` no instalado: NOT RUN.
- Defecto hallado y corregido: IDs/`telegram_user_id` fuera de rango entero → HTTP 500; ahora 400 `invalid_input` (`backend/app/errors.py`). Sin cambios de reglas de negocio.
- Secretos: `.env` ignorado y nunca versionado; sin valores reales en repo, historial, docs ni `frontend/dist` (`escaneo_secretos_fase7.txt`).
- Incidencia de proceso: una primera corrida de pytest lanzada desde la raíz dio 12 fallos por no cargar `backend/pytest.ini` (modo asyncio); se repitió desde `backend` y el archivo de evidencia se reemplazó con la ejecución correcta.
- Abiertas: L-01, L-02, L-03, L-05; revisión visual y TG-05/TG-07..12 NOT RUN; Fase 7 pendiente de aprobación; sin commits de Fase 7.

## Fase 6 — Aseguramiento de calidad (ejecutada 2026-11-15; en revisión de Lorenzo)
- Auditoría de pruebas y matriz TEST-001..020 en `docs/funcional/06_matriz_cobertura_qa.md`; TEST-020 parcial/NOT RUN (una sola cuenta real de Telegram).
- Pruebas nuevas TEST-124..132 (`backend/tests/test_phase6_qa.py`: 9 funciones, 13 casos por parametrización). Backend: **168 passed**, 1 warning de dependencia (`docs/evidencias/pytest_fase6_cierre.txt`). Frontend: typecheck OK, Vitest 28 passed, build OK, `npm audit` 0, `valibot@1.5.0` (`frontend_fase6_cierre.txt`). Evidencias previas: `pytest_fase6.txt` (163), `pytest_fase6_auditoria.txt` (166).
- Ajuste final: TEST-005 (pausa del profesional, `test_131`) y TEST-010 (multi-profesional, `test_132`) completados; 3 warnings propios corregidos (`pytest.ini`, `alembic.ini`, `and_()` vacío en `repositories/appointments.py`); el warning de Starlette/httpx es de dependencia.
- TEST-018 solo con emisor simulado (envío real NOT RUN); TEST-020 parcial/NOT RUN. La integración completa con Telegram **no está aprobada**.
- Auditoría de cierre: el exit code 2 inicial fue un `ImportError` (`Zone` en lugar de `CoverageZone`) en mi archivo nuevo; la matriz inicial tenía referencias erróneas y se reescribió; se añadió `test_130` por un hueco real (mutaciones no autorizadas sin verificación en BD). Ningún defecto en el código de la aplicación.
- Defectos nuevos de aplicación: ninguno. L-01, L-02, L-03 y L-05 siguen abiertas; L-04 resuelta en lo técnico (pendiente certificación de Lorenzo).
- Telegram real: TG-01..03 PASS, TG-04 apertura observada (sin verificación criptográfica evidenciada), TG-06 parcial; TG-05 y TG-07..12 NOT RUN (requieren otras cuentas). Revisión visual (recepcionista, escritorio, tema oscuro, flujo a COMPLETED + informe): NOT RUN.
- Fase 7: **no iniciada**. Esperando autorización de Lorenzo.

## Fase 5 — Mini App, bot, notificaciones e informes (implementada, en revisión)

### Cierre técnico y documental (2026-11-15)
- Estado: **implementada; validación integral NO cerrada** hasta ejecutar la prueba real de Telegram (TG-01 a TG-12, `NOT RUN`).
- Suites re-ejecutadas sobre el commit `9fb3583`: backend 155 passed; frontend typecheck OK, Vitest 28 passed, build OK, `npm audit` 0, `valibot@1.5.0`. Evidencia regenerada en UTF-8.
- Documentos completados: `docs/manual_usuario.md`, `docs/evidencias_pruebas_qa.md`, `docs/evidencias_uso_ia.md` (con campos pendientes de Lorenzo), `docs/validacion_telegram.md`; sincronizados `docs/funcional/01`–`05`.
- BD temporal `reservabelleza_visual`: existía (usuario de PostgreSQL `reserva`) y se eliminó conectando a la base `postgres`; `reservabelleza`, `reservabelleza_test` y los volúmenes no se tocaron. `backend/_visual.py` ya no existe.
- Limitaciones abiertas, propuestas para Fase 6 (L-01 a L-05 en `docs/funcional/05`): recordatorio con menos de 24 h en el siguiente escaneo; `bot_not_started` no se reencola; negocio sin configurar muestra error genérico; mapeo TEST-001..033 ↔ suite sin certificar; Telegram real sin ejecutar.
- Fase 6 ejecutada posteriormente (ver arriba); Fase 7: **no iniciada**.

### Entregado
- **Mini App (React, sin librerías nuevas):** experiencias de cliente (inicio, servicios, asistente de reserva, mis citas, detalle, perfil), administrador/recepcionista (panel, agenda, solicitudes, crear y confirmar, gestión de servicios, profesionales, personal, clientes, configuración, informes) y profesional (agenda, disponibilidad, completar/no asistió). Rutas protegidas por rol, tema claro/oscuro de Telegram y áreas seguras.
- **Backend:** outbox de notificaciones (migración 0003), despachador y recordatorios 24 h, `GET /api/reports/summary`, comandos del bot `/reservar` y `/mis_citas`, FastAPI sirve `frontend/dist`.
- **Pruebas nuevas:** TEST-106..123 (backend, `tests/test_phase5.py`) y 17 pruebas de frontend (`phase5.test.tsx`).
- Se adaptó la prueba de inicio de `app.test.tsx` a la nueva home de cliente (no se tocaron pruebas de Fase 4 del backend).

### Verificación (ejecutada)
- Backend: `155 passed` → `docs/evidencias/pytest_fase5.txt`.
- Frontend: typecheck OK, Vitest 28 passed, build OK, `npm audit` 0 vulnerabilidades, `valibot@1.5.0` → `docs/evidencias/frontend_fase5.txt`.
- Verificación visual en navegador real (servidor demo local con initData firmado de prueba): flujos CLIENT, ADMIN y PROFESSIONAL; defectos de CSS corregidos.
- Secretos: `.env` ignorado por Git; sin tokens en docs/evidencias.

### NOT RUN
- Pruebas reales en Telegram por HTTPS (abrir Mini App, `/api/me`, rol admin, navegación, notificaciones reales): requieren el túnel y BotFather (paso humano de Lorenzo).
- Recordatorios y notificaciones contra Telegram real (solo probados con cliente simulado).

### Limitaciones conocidas
- Una cita confirmada con menos de 24 h de antelación recibe el recordatorio en el siguiente escaneo.
- Filas omitidas por `bot_not_started` no se reencolan.
- Un negocio sin configurar muestra un error genérico en pantallas de cliente.

### Configuración humana pendiente (B)
1. `tailscale funnel --bg 8000` (Tailscale Funnel; `.\scripts\dev-start.ps1` lo gestiona); copiar la URL HTTPS `https://<TAILSCALE_FUNNEL_URL>` a `MINI_APP_URL` en `.env`.
2. BotFather: configurar Main Mini App / botón de menú con esa URL.
3. Iniciar backend (uvicorn, puerto 8000) y `python -m app.bot` (verificar que no haya otra instancia).
4. Probar `/start`, abrir la Mini App y recorrer los roles.

### Próxima tarea
Esperar autorización de Lorenzo. Fase 6 pendiente de su revisión; Fase 7 pendiente.

## Fase 4 — Backend business core (completada, en revisión)

### Entregado
- **Migración `0002` (cierre de Fase 4):** `appointment.service_name_snapshot`, `price_snapshot`, `duration_minutes_snapshot` (NOT NULL, con checks; relleno de citas previas con los valores del servicio) y `business_role.active`. Verificada: `downgrade 0001` → `upgrade head` y sin deriva modelos↔migración.
- **Datos históricos congelados:** al crear la cita, nombre, precio y duración se copian del servicio en BD dentro de la misma transacción (React no los envía). Las respuestas usan los snapshots; la FK al servicio se conserva. Cambios posteriores del servicio no alteran citas anteriores. Sin pagos ni facturación.
- **Administración mínima de personal (solo ADMIN):** `GET/POST /api/staff/roles` y `PATCH /api/staff/roles/{user_id}` (rol RECEPTIONIST/PROFESSIONAL, `professional_id`, `active`). Un usuario interno desactivado recibe 403 `access_disabled` al autenticarse y con tokens ya emitidos; sus citas e historial se conservan. ADMIN no es asignable; los administradores de `TELEGRAM_ADMIN_IDS` no se almacenan y no pueden revocarse (400/409 `admin_protected`). No hay borrado de personal.
- **Regla MVP (confirmaciones tardías):** una cita PENDING con `start_at` ya pasado no puede pasar a CONFIRMED (409 `appointment_started`); «Crear y confirmar» por ADMIN/RECEPTIONIST no cambia. Es una regla técnica del MVP; los requisitos oficiales de Fabio no se modificaron.
- **Auditoría de concurrencia:** `create/update/update_status` pasan por un envoltorio `_atomic` (rollback explícito ante cualquier excepción); al cambiar de profesional se bloquean ambos filas en orden ascendente de id (TEST-105) sin interbloqueo en cruces A↔B (TEST-104); la disponibilidad se revalida tras el bloqueo; un conflicto no deja registros parciales (TEST-102); solo `appointment_service` construye `Appointment` (TEST-103). Sin restricciones de exclusión en PostgreSQL.
- **Motor de franjas** (`app/services/scheduling.py`, puro): intervalos `[inicio, fin)`, cuadrícula de 30 min, duración real conservada, pausas por varios intervalos/día, intersección negocio ∩ profesional, el intervalo bloqueado (servicio + desplazamiento) debe caber completo.
- **Servicios de dominio:** `business_service`, `catalog_service`, `booking_rules`, `availability_service`, `appointment_service`; repositorios `catalog` y `appointments`; routers `api/catalog.py` y `api/appointments.py`; `app/timeutil.py` (America/Bogotá, 60 días).
- **Endpoints:** `GET/PUT /api/business`; `GET/POST/PATCH /api/services`; `GET/POST/PATCH /api/professionals`; `GET/PUT /api/professionals/{id}/availability`; `GET/POST/PATCH /api/zones`; `GET /api/availability`; `POST/GET /api/appointments`, `GET /api/appointments/{id}`, `PATCH /api/appointments/{id}` (CONFIRM/CANCEL/RESCHEDULE), `PATCH /api/appointments/{id}/status` (COMPLETED/NO_SHOW); `GET /api/clients`, `GET/PATCH /api/clients/{id}`; `GET/POST /api/staff/roles`. Todos exigen sesión salvo `POST /api/auth/telegram` y `GET /health`.
- **Concurrencia:** `SELECT … FOR UPDATE` sobre la fila del profesional (orden por id) antes de verificar y escribir; una sola transacción; 409 `slot_conflict` / `outside_schedule`. No se añade restricción de exclusión (requeriría `btree_gist`; el bloqueo por profesional es suficiente para el MVP).
- **Reglas aplicadas:** cliente solicita en PENDING; «Crear y confirmar» (`confirm=true`) solo Admin/Recepción (403 al cliente); COMPLETED/NO_SHOW solo desde CONFIRMED y no antes de `start_at`; el profesional solo cierra sus citas y no confirma/modifica/cancela; sin reservas en el pasado, horizonte 60 días; domicilio exige habilitación del negocio y del servicio, zona activa y dirección, con desplazamiento tras el servicio; INDEPENDENT asigna al único profesional activo; reprogramar conserva el estado, registra historial `old == new` con nota y reinicia `reminder_sent_at`; acceso a citas ajenas → 403; el profesional ve nombre y teléfono del cliente, no las notas.

### Verificación (ejecutada)
| Comprobación | Resultado |
|---|---|
| `pytest` backend completo, ejecutado de nuevo desde `backend` (PostgreSQL real) | **137 pasan, 0 fallan** — `docs/evidencias/pytest_fase4_cierre.txt` (122 del informe inicial + 15 de cierre: TEST-091…105) |
| Concurrencia real (`test_concurrency.py`, 7 pruebas), 5 ejecuciones consecutivas | 5/5 con código 0 — `docs/evidencias/pytest_concurrencia_x5.txt` |
| Migración `0002`: `downgrade 0001` → `upgrade head` | OK |
| Frontend: `tsc`, `vitest` (11), `vite build`, `npm audit` | OK / 0 vulnerabilidades — `docs/evidencias/frontend_fase4_cierre.txt` |
| Revisión de secretos | `.env` ignorado por Git (`.gitignore`); sin tokens de Telegram ni claves JWT en código, docs ni evidencias. Telegram: configurado y probado |

**Discrepancia de cierre (re-verificación):** una suite completa lanzada desde `backend` terminó con código 1 por `test_104` (un defecto del propio test, no de la aplicación): en la segunda ronda una cita podía estar ya en el destino pedido y la respuesta legítima `no_change` se trataba como fallo. Se corrigió la aserción para admitir solo `slot_conflict` y `no_change` (cualquier otro error, excepción o solape final sigue fallando). Resultado posterior: `test_104` 8/8, `test_concurrency.py` 5/5 y suite completa 137/137 en dos ejecuciones consecutivas; evidencias regeneradas en `docs/evidencias/`. Los documentos `docs/funcional/` 02–05 se sincronizaron (TEST-091…105; sin cambios en los requisitos de Fabio). `npm ls valibot` → 1.5.0.

**Reconciliación de ejecuciones fallidas del informe inicial:** (1) una invocación lanzada desde la raíz con la ruta `backend\.venv\Scripts\python.exe` falló con «ejecutable no encontrado» (código 1) antes de arrancar pytest; se repitió desde `backend` y pasó; (2) la corrida de mutación (bloqueo debilitado a `FOR KEY SHARE`) falló a propósito en `test_087`/`test_089`, y el bloqueo fue restaurado. Ninguna prueba de concurrencia o migración quedó fallida en la ejecución limpia final.
| Mutación (se debilita el bloqueo a `FOR KEY SHARE`) | `test_087` y `test_089` fallan → las pruebas detectan la ausencia de bloqueo. `test_008` no falló en esa corrida (la carrera natural es muy corta); la prueba determinista `test_087` es la que lo demuestra |
| Persistencia | tras la carrera se cuenta desde una sesión nueva: 1 sola fila |
| Frontend (`tsc`, `vitest` 11, `vite build`) y `npm audit` | OK / 0 vulnerabilidades (tras el cierre de Fase 3) |

IDs de prueba nuevos: TEST-034…TEST-090 (TEST-008 = concurrencia real, TEST-030 = 401 sin sesión en `test_086`). No se reutilizó ningún ID existente.

### NOT RUN / fuera de alcance
- Informes (`GET /api/reports/summary`; TEST-018, TEST-019, TEST-024), notificaciones y recordatorios: Fase 5.
- Apertura de la Mini App en Telegram con HTTPS: Fase 5.
- Autenticación con `initData` real desde la Mini App: no ejecutada (solo con firmas de prueba y el bot real probado por comandos).

### Decisiones y limitaciones (propuestas, NO aprobadas por Lorenzo salvo las ya registradas en la Fase 2)
- G-01, G-06, G-07, G-12, G-13, G-15, D-02…D-07, D-09, D-10 y OPEN-001…005 se implementaron con la opción más simple y conservadora; siguen siendo propuestas pendientes de revisión.
- Confirmar una cita PENDING cuyo inicio ya pasó se rechaza (409): regla MVP confirmada por Lorenzo.
- Las citas anteriores a `0002` se rellenaron con los valores vigentes del servicio en ese momento.
- Sin borrado de personal (solo desactivación).
- Reprogramar usa la duración y el desplazamiento almacenados en la cita.
- Cierre por parte de Fase 3: 4 vulnerabilidades altas de `npm audit` (todas `valibot <=1.4.1`, transitiva de `@telegram-apps/sdk`) corregidas con `overrides` a `^1.5.0` → 0 vulnerabilidades. Riesgo residual: el SDK está simulado en las pruebas unitarias; su comportamiento en ejecución con valibot 1.5.0 solo se comprobó por compilación y tipos.

### Próxima tarea
Revisión de la Fase 4 por Lorenzo; Fase 5 (Mini App, notificaciones, recordatorios, informes, túnel HTTPS) solo con autorización expresa.

## Fase 3 — Technical Architecture & Foundation (completada; cerrada técnicamente en el ciclo de Fase 4)

### Entregado
- **Backend** (`backend/app`): FastAPI, config central (`.env`, validada), CORS por lista, errores JSON `{code,message}`, `GET /health` (200 `ok` / 503 `degraded` distinguiendo app y BD), `POST /api/auth/telegram`, `GET /api/me`, dependencias `get_current_context` y `require_roles`.
- **Auth:** validación HMAC-SHA256 real de `initData` (`app/auth/telegram.py`): firma, `auth_date` máx. 10 min, futuro rechazado, claves duplicadas rechazadas. Sesión JWT HS256 de 8 h emitida por el backend. Rol: ADMIN solo por `TELEGRAM_ADMIN_IDS`; RECEPTIONIST/PROFESSIONAL desde `business_role`; resto CLIENT. Sin cuentas por defecto.
- **BD:** PostgreSQL 16 (`docker-compose.yml`, volumen `reservabelleza_pgdata`, solo 127.0.0.1). 12 modelos + migración Alembic `0001` (checks nombrados, FK, únicos, ADMIN no almacenable, negocio singleton, `business_hours` con varios intervalos/día). Sin CRUD.
- **Bot** (`backend/app/bot`, aiogram 3): `/start`, `/help`, alias `/ayuda`, menú con botón Mini App solo si `MINI_APP_URL` es HTTPS. Handlers separados del arranque (`python -m app.bot`).
- **Frontend** (`frontend/`): React + TS + Vite + `@telegram-apps/sdk`; rutas, `ProtectedRoute` (con roles), cliente HTTP central, token solo en memoria, estados carga/error, página «fuera de Telegram» (sin identidad simulada), proxy Vite a `/api` y `/health`.

### Verificación (ejecutada)
| Comprobación | Resultado |
|---|---|
| `pytest` backend (BD `reservabelleza_test` en Docker) | 60 pasan, 0 fallan |
| Migración `upgrade head`, `downgrade base`→`upgrade head`, sin deriva modelos↔migración | OK |
| Persistencia tras `docker compose restart db` | OK (fila y `alembic_version` intactas) |
| `tsc --noEmit`, `vitest run`, `vite build` | OK; 11 pruebas pasan |
| Humo extremo a extremo vía proxy Vite (health, 401 sin token, login firmado, `/api/me`, initData alterado) | OK con token de bot de prueba solo en el entorno del proceso |

### NOT RUN
- Autenticación con initData real de Telegram y arranque real del bot (`get_me`/polling): requieren `TELEGRAM_BOT_TOKEN` real.
- Apertura de la Mini App dentro de Telegram: requiere túnel HTTPS y `MINI_APP_URL`.
- Navegación por rol: se aplaza a la Fase 5 (solo existe el guard).

### Decisiones técnicas
- SQLAlchemy síncrono + psycopg 3; columnas `String` + CHECK en lugar de enums nativos de PG.
- Sin `created_at` ni restricción de exclusión de solapes en BD (el solapamiento lo resolverá el motor de reservas, Fase 4).
- Clientes (`client`) no se crean al autenticar; llegan con la reserva (Fase 4).
- `localhost` tarda ~8 s en Windows (IPv6): `DATABASE_URL` usa `127.0.0.1`.
- `npm audit` reporta 4 vulnerabilidades altas en dependencias (no revisadas aún).

### Configuraciones humanas pendientes
- **A — Telegram:** escribir `TELEGRAM_BOT_TOKEN` y `TELEGRAM_ADMIN_IDS` directamente en `.env` (el `.env` local ya existe, con JWT y contraseña de BD aleatorios; no se versiona).
- **B — HTTPS:** túnel público y `MINI_APP_URL` en `.env`.

### Próxima tarea
Revisión de la Fase 3 por Lorenzo; Fase 4 solo con autorización expresa.

### Revisión de Fase 2 (2026-11-14)
- Resueltas por Lorenzo: G-03, G-04, G-05, G-08, G-09, G-10, G-11, G-14, D-01, D-08; G-02 cerrada asignando AC-017/TEST-023 a RF-018. Detalle en `docs/funcional/05_hallazgos_y_decisiones_pendientes.md`, sección E.
- Trazabilidad: criterios adicionales renumerados AC-017 a AC-024; pruebas adicionales TEST-021 a TEST-033; eliminados los prefijos `P-xx`/`AC-Pxx`.
- Validación por script: 24 AC definidos; 19 de 19 RF con AC y prueba (RF-019 transversal); 0 prefijos antiguos; todos los AC y TEST referenciados existen.
- Siguen `[PROPUESTO]` y sin revisar: G-01, G-06, G-07, G-12, G-13, G-15, D-02 a D-07, D-09, D-10, OPEN-001 a OPEN-005, rejilla de 30 min.
- Comandos: scripts PowerShell de validación (solo lectura). Sin código de aplicación.

## Fase 2 — Functional Specification (completada, en revisión)

Documentos en `docs/funcional/`:
1. `01_matriz_requisitos_y_trazabilidad.md` — RF/RNF con módulo, endpoint, AC y TEST; trazabilidad extendida.
2. `02_reglas_estados_permisos.md` — 12 BR, matriz de transiciones, roles y matriz de permisos por operación.
3. `03_contratos_y_validaciones.md` — contratos de auth, disponibilidad, citas, negocio, personal, notificaciones y errores.
4. `04_criterios_aceptacion_verificables.md` — 16 AC traducidos a pruebas + 8 AC propuestos.
5. `05_hallazgos_y_decisiones_pendientes.md` — 15 hallazgos (G-01 a G-15) y 10 decisiones (D-01 a D-10), todos `[PROPUESTO]`.

Validaciones: inventario por script (19 RF, 6 RNF, 12 BR, 16 AC, 20 TEST); la tabla 2.10 del plan omite 6 RF y 4 AC; RF-018 no tiene AC. No se escribió código de aplicación. Comandos: `docker info`, script PowerShell de inventario.

Pendiente: tu revisión y aprobación de los ítems G/D antes de la Fase 3.

## Fase 1 — Product Discovery y preparación (completada)

### Alcance congelado (Sección 1 del plan)
- **Un solo establecimiento por instalación.** Modos: `INDEPENDENT` (un profesional = titular) y `MULTI_PROFESSIONAL`.
- **Actores:** Administrador, Recepcionista, Profesional, Cliente, Telegram (canal).
- **MUST:** bot `/start`+Mini App, validación `initData`, perfil/modo, servicios, profesionales, horarios, disponibilidad, solicitud de cita, gestión por admin/recepción, agenda del profesional, domicilio opcional, clientes/historial, notificaciones, un recordatorio, reportes básicos, pruebas, demo.
- **SIMPLIFICADO:** franjas de 30 min, recordatorio único 24 h, zona `America/Bogota`, sin excepciones/festivos, reportes en tablas, vinculación de personal por Telegram ID, margen de desplazamiento por zona.
- **POST-MVP (no construir):** multi-tenant, sucursales, pagos, calendarios externos, mapas/GPS, analítica avanzada, permisos configurables, apps nativas.

### Entorno auditado
| Herramienta | Resultado |
|---|---|
| Python | 3.12.10 |
| Node.js / npm | v24.17.0 / 11.13.0 |
| Git | 2.54.0 |
| Docker / Compose | 29.9.2 / v5.6.1 — **daemon NO está en ejecución** (pipe del motor Linux no encontrado) |

### Archivos creados
`docs/spec/ReservaBelleza_Plan_SDD_MVP_4_dias.md` (copia íntegra, hash SHA-256 idéntico al original), `.gitignore`, `.env.example`, `README.md`, `docs/PROGRESS.md`, estructura `backend/{app/{models,schemas,api,services,repositories,bot,jobs},migrations,tests}`, `frontend/`, `docs/`.

### Comandos ejecutados
`python/node/npm/docker/git --version`, `docker info`, `docker compose version`, creación de directorios, `Copy-Item` + `Get-FileHash`, `git init`.

### Decisiones
- D-001: el plan original permanece en la raíz; la copia en `docs/spec/` es la fuente de verdad.
- D-002: el plan (5.7) nombra el comando `/ayuda`; la orden maestra pide `/help`. Se implementarán ambos como alias.
- D-003: los directorios vacíos se versionarán al añadir código (Git no rastrea carpetas vacías).

### Decisiones pendientes del plan (siguen `[PROPUESTO]`, no confirmadas)
- OPEN-001 cliente solicita / personal confirma; OPEN-002 desplazamiento en minutos por zona; OPEN-003 recordatorio 24 h; OPEN-004 personal por Telegram ID; OPEN-005 cliente no cancela/reprograma en MVP.
- BR-009: margen de desplazamiento sumado después del servicio (`blocked_end_at`) — pendiente de validación.
- Intervalos candidatos de 30 min `[PROPUESTO]`.

### Configuraciones humanas pendientes
- **C — Docker:** iniciar Docker Desktop (el motor no responde). Requerido antes de la Fase 3 (PostgreSQL). No se sustituirá por SQLite.
- **A — Telegram:** `TELEGRAM_BOT_TOKEN` y `TELEGRAM_ADMIN_IDS` (Fase 3/5; las pruebas automatizadas usan credenciales simuladas).
- **B — HTTPS:** túnel y `MINI_APP_URL` (cuando el frontend esté listo).

### Errores conocidos
Ninguno.

### Próxima tarea concreta
Revisión de la Fase 2 por Lorenzo; después, Fase 3 solo con autorización expresa.
