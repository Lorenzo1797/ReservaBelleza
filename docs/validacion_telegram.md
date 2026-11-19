# Guía de validación humana en Telegram real (Fase 5)

Estado: **NOT RUN**. Estas pruebas debe ejecutarlas Lorenzo con cuentas de Telegram reales. Registre cada resultado en `docs/evidencias_pruebas_qa.md` (TG-01 a TG-12). Exposición HTTPS: Tailscale Funnel (`https://<TAILSCALE_FUNNEL_URL>`). La verificación de 2026-11-15 con Cloudflare (histórica) ya no aplica.

No pegue el contenido de `.env`, el token del bot ni la clave JWT en chats, capturas ni documentos.

## Preparación
1. PostgreSQL: `docker compose up -d db`; migraciones: `cd backend; .\.venv\Scripts\alembic upgrade head`.
2. Compilar la Mini App: `cd frontend; npm run build`.
3. Comprobar Tailscale: `tailscale status` (BackendState Running) y que Funnel esté habilitado en la consola de administración.
4. Iniciar FastAPI (terminal 1): `cd backend; .\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Comprobar `http://127.0.0.1:8000/health`.
5. Funnel (terminal 2): `.\scripts\dev-start.ps1` activa `tailscale funnel --bg 8000` y verifica `/health` público. Copie la URL `https://<TAILSCALE_FUNNEL_URL>` mostrada por `tailscale funnel status`.
6. Ponga esa URL en `MINI_APP_URL` de su `.env` (edite usted el archivo) y **reinicie** FastAPI y el bot para que la lean.
7. BotFather: `/mybots` → su bot → *Bot Settings* → *Menu Button* (o *Configure Mini App* / *Main Mini App*) → pegue la misma URL HTTPS.
8. Bot (terminal 3, una sola instancia): `cd backend; .\.venv\Scripts\python -m app.bot`.

## Pruebas (registrar PASS/FAIL en QA)
| ID | Prueba | Resultado esperado |
|---|---|---|
| TG-01 | `/start` | Mensaje de bienvenida y botón de la Mini App |
| TG-02 | `/reservar` | Botón para abrir la Mini App |
| TG-03 | `/mis_citas` sin y con citas | «No tienes citas próximas» o lista de próximas citas |
| TG-04 | Abrir la Mini App desde Telegram (cuenta de `TELEGRAM_ADMIN_IDS`) | Entra como Administrador; el backend validó el `initData` real (no datos sintéticos) |
| TG-05 | Cuenta cliente (otra cuenta, sin rol) | Entra como Cliente; ve Servicios y Reservar |
| TG-06 | Admin: configurar negocio, servicio, profesional, zona; vincular recepcionista y profesional con cuentas de prueba | Datos guardados; roles aplicados al reabrir |
| TG-07 | Cliente solicita cita | Cita PENDING; el cliente recibe «Recibimos tu solicitud» y admin/recepción el aviso |
| TG-08 | Admin/Recepción confirma | Cliente recibe «Tu cita está confirmada» |
| TG-09 | Reprogramar y cancelar | Cliente recibe los avisos correspondientes |
| TG-10 | Profesional: ver agenda, completar/no asistió (tras la hora de inicio) | Estados actualizados; antes de la hora, error |
| TG-11 | Recordatorio: cita confirmada para dentro de menos de 24 h | Llega un recordatorio (puede tardar un ciclo de escaneo; ver limitación L-01) |
| TG-12 | Desactivar un empleado en Personal | Ese usuario recibe «acceso desactivado» al usarla de nuevo |

Los clientes que nunca iniciaron el bot no reciben avisos (L-02).

## Cierre
Al terminar, detenga el túnel, el bot y FastAPI (Ctrl+C). La URL del túnel es temporal; no la deje en documentos versionados.
