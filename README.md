# ReservaBelleza

MVP universitario (Ingeniería de Software 3, Universidad de Caldas) de gestión de citas para negocios de belleza y bienestar. Canal principal: Telegram Bot + Mini App.

- Autor: Lorenzo López Gómez
- Fuente de verdad: [docs/spec/ReservaBelleza_Plan_SDD_MVP_4_dias.md](docs/spec/ReservaBelleza_Plan_SDD_MVP_4_dias.md)
- Progreso: [docs/PROGRESS.md](docs/PROGRESS.md)

## Stack

Python + FastAPI + SQLAlchemy + Alembic · PostgreSQL (Docker Compose) · aiogram 3 · React + TypeScript + Vite.

## Estructura

```text
backend/   API FastAPI, modelos, servicios, bot y jobs
frontend/  Mini App React
docs/      Especificación, progreso y evidencias
```

## Ejecución

Requisitos: Python 3.12, Node 24, Docker Desktop en ejecución. Desde la raíz del repositorio (PowerShell):

```powershell
# 1. Base de datos PostgreSQL
docker compose up -d db

# 2. Backend (primera vez: crear entorno e instalar)
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. Bot (otra terminal, requiere TELEGRAM_BOT_TOKEN en .env)
cd backend
.\.venv\Scripts\python -m app.bot

# 4. Mini App (otra terminal)
cd frontend
npm install
npm run dev
```

Pruebas:

```powershell
cd backend;  .\.venv\Scripts\python -m pytest      # usa la BD reservabelleza_test (se crea sola)
cd frontend; npm run typecheck; npm test; npm run build
```

Nota (Windows): usar `127.0.0.1` y no `localhost` en `DATABASE_URL` evita una espera de ~8 s por el intento IPv6.

## API (Fase 4)

Documentación interactiva en `http://127.0.0.1:8000/docs`. Todos los endpoints exigen `Authorization: Bearer <token>` (obtenido con `POST /api/auth/telegram`), salvo ese login y `GET /health`. Contratos: `docs/funcional/03_contratos_y_validaciones.md`.

Recursos: `/api/business`, `/api/services`, `/api/professionals` (+ `/{id}/availability`), `/api/zones`, `/api/availability`, `/api/appointments` (+ `/{id}`, `/{id}/status`), `/api/clients`, `/api/staff/roles` (+ `PATCH /{user_id}`: rol y activación, solo ADMIN). Cada cita guarda nombre, precio y duración del servicio al crearla (migración `0002`). Evidencias de pruebas en `docs/evidencias/`. Informes (`GET /api/reports/summary`), notificaciones (outbox, migración `0003`) y recordatorios 24 h se añadieron en la Fase 5; el bot ofrece `/reservar` y `/mis_citas`. Para producción local con HTTPS: `npm run build` en `frontend` (FastAPI sirve `frontend/dist`), Tailscale Funnel al puerto 8000 y `MINI_APP_URL` en `.env`. Arranque y parada automatizados: `.\scripts\dev-start.ps1`, `.\scripts\dev-stop.ps1` y estado con `.\scripts\dev-status.ps1` (ver `docs/arquitectura_tecnica.md`).

## Documentación

- Manual de usuario y operación: [docs/manual_usuario.md](docs/manual_usuario.md)
- Validación manual en Telegram real (pendiente de ejecutar): [docs/validacion_telegram.md](docs/validacion_telegram.md)
- Evidencias de pruebas: [docs/evidencias_pruebas_qa.md](docs/evidencias_pruebas_qa.md) · Uso de IA: [docs/evidencias_uso_ia.md](docs/evidencias_uso_ia.md)

- Seguridad: [docs/evidencias_seguridad.md](docs/evidencias_seguridad.md) · Entrega: [docs/checklist_entrega.md](docs/checklist_entrega.md) · Demostración: [docs/guion_demostracion.md](docs/guion_demostracion.md)

## Arquitectura

Telegram (bot aiogram 3 + Mini App React) → FastAPI (`/api`, sesión Bearer emitida tras validar `initData` con HMAC) → PostgreSQL 16 (SQLAlchemy + Alembic). El bot y un job de recordatorios envían notificaciones mediante una tabla outbox; FastAPI sirve `frontend/dist`. El rol se resuelve siempre en el servidor.

## Estado y pruebas

Fases 1–6 completadas; Fase 7 (seguridad y entrega) y un sprint posterior de endurecimiento ejecutados, pendientes de revisión de Lorenzo. Pruebas automatizadas: backend **240 passed**, frontend **31 passed**, `npm audit` 0 vulnerabilidades, `pip-audit` sin vulnerabilidades conocidas. El MVP **no está certificado para producción**. La integración real con Telegram por HTTPS está parcialmente validada (TG-01..03 PASS, TG-04 apertura observada; el resto NOT RUN). La exposición pública usa Tailscale Funnel (la URL es estable mientras Funnel esté activo; el Cloudflare Quick Tunnel de la Fase 7 queda como histórico). Limitaciones conocidas (L-01, L-02, L-03, L-05) en `docs/funcional/05_hallazgos_y_decisiones_pendientes.md` y `docs/evidencias_seguridad.md`. Documentos técnicos: `docs/arquitectura_tecnica.md`, `docs/modelo_datos.md`, `docs/matriz_defensa_fabio.md`. Con `ENABLE_API_DOCS=false` se desactivan Swagger/ReDoc/OpenAPI; solo debe ejecutarse una instancia del bot (`python -m app.bot`). La integración real con Telegram por HTTPS está parcialmente validada (TG-01..03 PASS, TG-04 apertura observada; el resto NOT RUN). Cloudflare Quick Tunnel es temporal, solo para demostración. Limitaciones conocidas (L-01, L-02, L-03, L-05) en `docs/funcional/05_hallazgos_y_decisiones_pendientes.md` y `docs/evidencias_seguridad.md`.

## Configuración

Copiar `.env.example` a `.env` y completar los valores localmente. `.env` está excluido de Git.
Variables: `DATABASE_URL`, `JWT_SECRET_KEY` (mínimo 32 caracteres), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_IDS`, `MINI_APP_URL`, `CORS_ORIGINS` (sin valores en este documento).
`TELEGRAM_BOT_TOKEN` (de @BotFather) y `TELEGRAM_ADMIN_IDS` se escriben solo en `.env`. `MINI_APP_URL` debe ser una URL HTTPS pública (túnel); mientras esté vacía, el bot no muestra el botón de la Mini App.
