# Arquitectura técnica — ReservaBelleza

## 1. Componentes

```mermaid
flowchart LR
    U[Usuario en Telegram] --> TG[Telegram]
    TG -->|comandos| BOT[Bot aiogram 3<br/>python -m app.bot]
    TG -->|WebApp + initData| MA[Mini App React/TS/Vite]
    MA -->|HTTPS /api + Bearer| API[FastAPI]
    BOT --> SVC
    API --> SVC[Servicios de dominio]
    SVC --> REPO[Repositorios SQLAlchemy]
    REPO --> DB[(PostgreSQL 16)]
    SVC --> NOT[Cola de notificaciones]
    NOT --> DB
    BOT -->|envía| TG
```

## 2. Capas del backend

| Capa | Ruta | Responsabilidad |
|---|---|---|
| API | `backend/app/api/` | Rutas, autenticación, permisos por rol |
| Servicios | `backend/app/services/` | Reglas de negocio, transacciones, bloqueos |
| Repositorios | `backend/app/repositories/` | Consultas SQLAlchemy |
| Modelos | `backend/app/models/` | Tablas y restricciones |
| Esquemas | `backend/app/schemas/` | Validación Pydantic |
| Bot | `backend/app/bot/` | Comandos, worker de notificaciones, bloqueo de instancia única |
| Migraciones | `backend/migrations/` | Alembic (0001–0005) |

## 3. Autenticación
Telegram `initData` firmado → `POST /api/auth/telegram` valida firma y `auth_date` (máx. 10 min) → sesión emitida por el backend (8 h). Todos los endpoints funcionales exigen sesión, salvo `POST /api/auth/telegram` y `GET /health`.

## 4. Integridad y concurrencia (qué garantiza cada capa)

| Garantía | Mecanismo | Nivel |
|---|---|---|
| Sin solapamiento de citas por profesional | `SELECT ... FOR UPDATE` sobre el profesional y revisión de intervalos en la misma transacción | Aplicación + transacción |
| Profesional desactivado no recibe reservas (re-chequeo tras el bloqueo) | `create_appointment` | Aplicación |
| D-1 baja de profesional con citas futuras → 409 | `schedule_impact.ensure_no_future_appointments` | Aplicación |
| D-2 cambio de horario que deja citas fuera → confirmación explícita | `schedule_impact.require_confirmation` | Aplicación |
| `blocked_start_at <= start_at`, FKs, checks de dominio | Restricciones PostgreSQL | Base de datos |
| Una sola instancia del bot | `pg_try_advisory_lock` (clave 7262001) | Base de datos |

**Riesgo aceptado D-6:** no hay restricción de exclusión `btree_gist` sobre los intervalos; el no‑solapamiento depende del bloqueo de fila en la aplicación. **D-2 (resuelto en Fase 9):** crear y reprogramar citas toman primero `business FOR SHARE` y luego `professional FOR UPDATE`; `save_business` toma `business FOR UPDATE` (TEST-187). Orden de bloqueo uniforme: establecimiento → profesional(es, por id) → cita.

## 5. Decisiones de alcance
- **D-11:** un único establecimiento por instalación.
- **D-4:** el cliente no cancela por sí mismo; cancelan administrador/recepcionista.
- **D-3:** en domicilio se bloquea `[inicio − traslado, fin del servicio + traslado)`. El traslado es una estimación manual por zona.
- **D-10:** el día termina como máximo a las 23:59; no hay turnos nocturnos.

## 6. Seguridad HTTP
- Cabeceras: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` en `/api/`. Sin CSP ni `X-Frame-Options` (la Mini App se incrusta en Telegram).
- CORS con lista explícita de orígenes y sin credenciales.
- Swagger/ReDoc/OpenAPI controlados por `ENABLE_API_DOCS` (recomendado `false` en despliegue).
- `DataError`: 400 `invalid_input` solo para SQLSTATE de dato de cliente; el resto → 500 `internal_error` sin detalles internos.
- `.env` ignorado por Git y no versionado.

## 7. Despliegue de desarrollo
PostgreSQL por Docker Compose → `alembic upgrade head` → `uvicorn app.main:app` (8000) → `python -m app.bot` → Tailscale Funnel HTTPS (`tailscale funnel --bg 8000`) → `MINI_APP_URL`. Los scripts `scripts/dev-start.ps1`, `dev-stop.ps1` y `dev-status.ps1` automatizan este flujo; el estado y los logs viven en `.local/` (ignorado por Git). El arranque no ejecuta migraciones.
