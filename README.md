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

Recursos: `/api/business`, `/api/services`, `/api/professionals` (+ `/{id}/availability`), `/api/zones`, `/api/availability`, `/api/appointments` (+ `/{id}`, `/{id}/status`), `/api/clients`, `/api/staff/roles` (+ `PATCH /{user_id}`: rol y activación, solo ADMIN). Cada cita guarda nombre, precio y duración del servicio al crearla (migración `0002`). Evidencias de pruebas en `docs/evidencias/`. Informes (`GET /api/reports/summary`), notificaciones (outbox, migración `0003`) y recordatorios 24 h se añadieron en la Fase 5; el bot ofrece `/reservar` y `/mis_citas`. Para producción local con HTTPS: `npm run build` en `frontend` (FastAPI sirve `frontend/dist`), túnel Cloudflare al puerto 8000 y `MINI_APP_URL` en `.env`.

## Documentación

- Manual de usuario y operación: [docs/manual_usuario.md](docs/manual_usuario.md)
- Validación manual en Telegram real (pendiente de ejecutar): [docs/validacion_telegram.md](docs/validacion_telegram.md)
- Evidencias de pruebas: [docs/evidencias_pruebas_qa.md](docs/evidencias_pruebas_qa.md) · Uso de IA: [docs/evidencias_uso_ia.md](docs/evidencias_uso_ia.md)

Estado: Fase 5 implementada y con pruebas automatizadas aprobadas (backend 155, frontend 28); la integración real con Telegram por HTTPS **no se ha validado todavía**. Limitaciones conocidas en `docs/funcional/05_hallazgos_y_decisiones_pendientes.md` (E.4).

## Configuración

Copiar `.env.example` a `.env` y completar los valores localmente. `.env` está excluido de Git.
`TELEGRAM_BOT_TOKEN` (de @BotFather) y `TELEGRAM_ADMIN_IDS` se escriben solo en `.env`. `MINI_APP_URL` debe ser una URL HTTPS pública (túnel); mientras esté vacía, el bot no muestra el botón de la Mini App.
