# Guion de demostración — ReservaBelleza

Preparación (una vez): Docker Desktop activo; `docker compose up -d db`; `alembic upgrade head`; `npm run build` en `frontend`; FastAPI en el puerto 8000; Tailscale Funnel al puerto 8000 (`.\scripts\dev-start.ps1`, que lo activa y verifica; `MINI_APP_URL` en `.env` sin mostrar el archivo); bot con `python -m app.bot` (lo lanza el mismo script). Datos de demo creados por Lorenzo: negocio INDEPENDENT, horarios, zona, Manicure, Profesional Demo. Una sola cuenta real de Telegram (administrador).

## Secuencia reproducible (15 pasos)

| # | Paso | Estado previo |
|---|---|---|
| 1 | `/start` en el bot → bienvenida y botón | Probado por Lorenzo (TG-01) |
| 2 | `/reservar` → instrucciones y botón | Probado (TG-02) |
| 3 | `/mis_citas` sin citas | Probado (TG-03) |
| 4 | Abrir la Mini App como administrador | Apertura observada (TG-04) |
| 5 | Ver configuración del negocio y horarios | Configurado (TG-06) |
| 6 | Ver servicio y profesional de demo | Configurado (TG-06) |
| 7 | Crear una cita (Crear y confirmar) para un cliente | Pendiente de ejecutar |
| 8 | Ver la cita en la agenda | Pendiente |
| 9 | Intentar reservar el mismo horario → rechazo por solapamiento | Pendiente |
| 10 | Reprogramar la cita | Pendiente |
| 11 | Vincular al profesional (staff) | Pendiente (requiere otra cuenta; si no, mostrar solo la pantalla) |
| 12 | Cambiar estado a COMPLETED tras la hora de inicio | Pendiente |
| 13 | Consultar el informe | Pendiente |
| 14 | Ver clientes y el historial de la cita | Pendiente |
| 15 | Mostrar pruebas: backend 232 passed, frontend 31 passed | Ejecutado |

Si una acción requiere un segundo usuario real, explicarlo como limitación (NOT RUN) y mostrar la prueba automatizada equivalente.

## Guion de 5–8 minutos

1. **(0:00–0:45) Problema y alcance:** gestión de citas de belleza por Telegram; MVP con cuatro roles.
2. **(0:45–1:30) Arquitectura:** FastAPI + PostgreSQL + bot aiogram + Mini App React; sesión emitida por el backend tras validar `initData`.
3. **(1:30–2:30) Bot y Mini App:** pasos 1–4.
4. **(2:30–4:30) Flujo de negocio:** pasos 5–10 (crear, solapamiento, reprogramar).
5. **(4:30–5:30) Cierre y reportes:** pasos 12–14.
6. **(5:30–6:30) Seguridad y calidad:** `docs/evidencias_seguridad.md`; el hallazgo F-01 (500 por enteros fuera de rango) y su corrección; la carrera hallada por TEST-143 (profesional desactivado en paralelo) y su corrección; 232 + 31 pruebas; `docs/matriz_defensa_fabio.md` para preguntas del profesor.
7. **(6:30–7:30) Limitaciones honestas:** L-01, L-02, L-03, L-05; Quick Tunnel temporal; sin certificación de producción; revisión visual y pruebas con otras cuentas NOT RUN.

Seguridad de la demo: no mostrar `.env`, el token del bot ni la URL del túnel en pantalla compartida más tiempo del necesario.
