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

Requisitos: Windows con PowerShell, Python 3.12 (o `python` en el PATH), Node.js, Docker Desktop y `.env` configurado (ver [Configuración](#configuración)).

### Arranque local (un comando)

Desde la raíz del repositorio, en la terminal de VS Code:

```powershell
.\scripts\dev-start.ps1
```

El script: comprueba `.env` (placeholders y variables obligatorias), abre Docker Desktop si está instalado pero cerrado, crea `.venv` e instala dependencias Python y npm cuando faltan o cambiaron, levanta PostgreSQL (Docker Compose) y espera a que esté sano, aplica migraciones Alembic (con copia de seguridad previa solo si hay que migrar), compila el frontend, inicia FastAPI y comprueba `/health` y la Mini App, e inicia el bot de Telegram (una sola instancia). Opción `-SkipBuild` omite la compilación del frontend.

### Arranque con HTTPS (Tailscale Funnel)

```powershell
.\scripts\dev-start.ps1 -WithTunnel
```

Expone FastAPI con Tailscale Funnel y comprueba la URL pública (`/health` y Mini App). Requiere Tailscale instalado y sesión iniciada, Funnel habilitado para la cuenta y `MINI_APP_URL` apuntando a la URL HTTPS. Exige `ENABLE_API_DOCS=false` (Swagger público); si se necesita forzarlo para pruebas, usar `-AllowPublicDocs`.

### Estado y apagado

```powershell
.\scripts\dev-status.ps1   # PostgreSQL, FastAPI, bot, Mini App y Funnel
.\scripts\dev-stop.ps1     # detiene bot, FastAPI y el contenedor db
```

`dev-stop.ps1` solo detiene procesos creados por `dev-start.ps1` (identificados por PID y marcador) y nunca elimina volúmenes ni datos (no usa `docker compose down -v`). Solo desactiva el Funnel si lo creó `dev-start.ps1`.

### Pruebas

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

Fases 1–6 completadas; Fase 7 (seguridad y entrega) y un sprint posterior de endurecimiento ejecutados, pendientes de revisión de Lorenzo. Pruebas automatizadas verificadas en la última ejecución: backend **240 passed** (pytest), frontend **31 passed** (Vitest), `npm run typecheck` y `npm run build` sin errores. El MVP **no está certificado para producción**. La integración real con Telegram por HTTPS está parcialmente validada (TG-01..03 PASS, TG-04 apertura observada; el resto NOT RUN). La exposición pública usa Tailscale Funnel (la URL es estable mientras Funnel esté activo; el Cloudflare Quick Tunnel de la Fase 7 queda como histórico). Limitaciones conocidas (L-01, L-02, L-03, L-05) en `docs/funcional/05_hallazgos_y_decisiones_pendientes.md` y `docs/evidencias_seguridad.md`. Documentos técnicos: `docs/arquitectura_tecnica.md`, `docs/modelo_datos.md`, `docs/matriz_defensa_fabio.md`. Solo debe ejecutarse una instancia del bot (`python -m app.bot`; `dev-start.ps1` ya lo controla).

## Configuración

Copiar `.env.example` a `.env` y completar los valores localmente. `.env` está excluido de Git y nunca debe publicarse.

Variables obligatorias (comprobadas por `dev-start.ps1`; si siguen con `REEMPLAZAR_...` el script se detiene):

- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`: credenciales del contenedor PostgreSQL (Docker).
- `DATABASE_URL`: cadena de conexión a la base (usar `127.0.0.1`, no `localhost`, en Windows).
- `JWT_SECRET_KEY`: mínimo 32 caracteres.
- `TELEGRAM_BOT_TOKEN`: token de @BotFather (solo en `.env`).
- `TELEGRAM_ADMIN_IDS`: IDs de Telegram de los administradores.

Opcionales: `POSTGRES_PORT`, `MINI_APP_URL` (URL HTTPS pública del túnel; vacía = el bot no muestra el botón de la Mini App), `ENABLE_API_DOCS` (`false` con Funnel), `NOTIFICATIONS_ENABLED`, `APP_TIMEZONE`, `CORS_ORIGINS`.

Dependencias externas: **Docker Desktop** es necesario para PostgreSQL (`db`); sin Docker no arranca la base. **Tailscale** solo es necesario para `-WithTunnel` (HTTPS público con Funnel).

