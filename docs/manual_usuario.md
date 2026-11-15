# Manual de usuario y operación — ReservaBelleza

Describe únicamente lo que existe en el código a 2026-11-15 (Fase 5). La validación real dentro de Telegram con HTTPS **aún no se ha ejecutado** (ver `docs/evidencias_pruebas_qa.md`); este manual describe el comportamiento implementado.

## 1. Requisitos previos
- Windows con PowerShell, Python 3.12, Node 24 y Docker Desktop en ejecución.
- Archivo `.env` en la raíz (copiar `.env.example` y completar localmente; `.env` no se versiona). Contiene, entre otros, `POSTGRES_*`, `DATABASE_URL`, `JWT_SECRET_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_IDS`, `MINI_APP_URL`.
- Un bot creado con @BotFather y los ID numéricos de Telegram de los administradores en `TELEGRAM_ADMIN_IDS`.

## 2. Puesta en marcha (desde la raíz del repositorio)
1. **PostgreSQL:** `docker compose up -d db` (contenedor `reservabelleza-db`).
2. **Migraciones y backend** (primera vez: `python -m venv .venv` y `.\.venv\Scripts\pip install -r requirements-dev.txt` dentro de `backend`):
   ```powershell
   cd backend
   .\.venv\Scripts\alembic upgrade head
   .\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Mini App compilada:** `cd frontend; npm install; npm run build`. FastAPI sirve `frontend/dist` en el puerto 8000. Para desarrollo con recarga: `npm run dev`.
4. **Bot** (otra terminal; ejecuta también el despachador de notificaciones y recordatorios): `cd backend; .\.venv\Scripts\python -m app.bot`. Debe haber una sola instancia en ejecución.
5. **Abrir la Mini App:** Telegram solo abre Mini Apps por HTTPS. Siga `docs/validacion_telegram.md` (túnel, `MINI_APP_URL`, BotFather) y abra el bot, `/start`, botón «Abrir ReservaBelleza». Fuera de Telegram la aplicación muestra la pantalla «Fuera de Telegram» y no permite operar.

Comandos del bot: `/start`, `/help` o `/ayuda`, `/reservar` (botón de la Mini App) y `/mis_citas` (lista de próximas citas). El bot solo puede enviar avisos a quien haya escrito alguno de esos comandos.

## 3. Roles
El rol lo decide el backend: los ID de `TELEGRAM_ADMIN_IDS` son **Administrador**; quienes el administrador vincule son **Recepcionista** o **Profesional**; cualquier otra persona es **Cliente**. Un usuario interno desactivado no puede usar la aplicación.

### 3.1 Administrador
Pestañas: Panel · Agenda · Solicitudes · Gestión · Perfil.
- **Panel:** citas de hoy, solicitudes pendientes, próximas citas, atajos «Crear cita» y «Ver informes».
- **Configuración (Gestión → Configuración):** nombre, categoría, modo de operación (Independiente o Varios profesionales), dirección, contacto, «Atiende a domicilio» y horario semanal del establecimiento (varios intervalos por día). Botón «Guardar configuración». En la misma pantalla, zonas a domicilio: nombre y minutos de desplazamiento («Añadir zona»), activar/desactivar. Hasta guardar la configuración, los clientes no pueden reservar.
- **Servicios (Gestión → Servicios):** «Nuevo servicio» con nombre, descripción, precio, duración y activo; edición posterior. Cambiar precio, nombre o duración no altera las citas ya creadas (conservan su copia histórica).
- **Profesionales (Gestión → Profesionales):** «Nuevo profesional», servicios que atiende y estado activo. En modo Independiente solo se permite un profesional activo.
- **Disponibilidad:** la configura el propio profesional (§3.3). El administrador puede modificarla por la API; la Mini App no ofrece esa pantalla al administrador.
- **Personal (Gestión → Personal):** «Dar acceso» con el ID de Telegram y el rol (Recepcionista o Profesional; un Profesional requiere elegir el profesional vinculado), «Registrar». En cada fila se cambia el rol y se activa/desactiva el acceso («Desactivar» pide confirmación). Desactivar conserva citas e historial. Un ID de `TELEGRAM_ADMIN_IDS` no se puede revocar.
- **Citas:** Solicitudes (Confirmar/Cancelar), Agenda diaria con filtro por profesional, detalle de cita (Confirmar cita, Reprogramar, Cancelar cita con confirmación, Marcar completada, No asistió, historial), Crear cita (§3.2).
- **Clientes (Gestión → Clientes):** búsqueda, edición de nombre, teléfono y notas, historial.
- **Informes:** rango de fechas; total por estado (Pendientes, Confirmadas, Atendidas = COMPLETED, Canceladas, Ausencias = NO_SHOW), "Tiempo comprometido" por profesional (no es tiempo atendido) y servicios más reservados (sin canceladas).
- **Avisos de confirmación (administrador):** al desactivar un profesional con citas futuras la aplicación lo rechaza y lista las citas; al guardar un horario que deja citas fuera pide confirmar con "Guardar de todos modos" (las citas no se cancelan y quedan anotadas en su historial).

### 3.2 Recepcionista
Pestañas: Agenda · Solicitudes · Crear cita · Clientes · Perfil. No tiene Gestión, Configuración, Personal ni Informes.
- **Solicitudes:** Confirmar o Cancelar solicitudes pendientes. Una solicitud cuya hora ya pasó no puede confirmarse (error de cita ya iniciada).
- **Crear cita:** asistente en pasos: servicio → modalidad (en el establecimiento o a domicilio con zona y dirección) → fecha y hora → cliente (buscar o registrar nuevo) → revisión. Al final: «Crear (pendiente)» o «Crear y confirmar». Si el cliente nuevo coincide por teléfono o nombre con uno existente, aparece una advertencia con «Crear de todos modos». En domicilio se reserva también el tiempo de traslado antes y después del servicio (estimación manual por zona).
- **Agenda y detalle:** consultar, reprogramar, cancelar, marcar completada o no asistió (solo citas confirmadas ya iniciadas).
- **Clientes:** buscar, editar y ver historial.

### 3.3 Profesional
Pestañas: Mi agenda · Disponibilidad · Perfil.
- **Mi agenda:** sus citas asignadas. Ve nombre y teléfono del cliente.
- **Disponibilidad:** edita su horario semanal (varios intervalos por día) y guarda.
- **Detalle de cita:** «Marcar completada» o «No asistió» sobre sus citas confirmadas, no antes de la hora de inicio (el sistema responde con error). No puede confirmar, modificar ni cancelar.
- Intentar abrir secciones de gestión muestra «Sin permiso».

### 3.4 Cliente
Pestañas: Inicio · Servicios · Reservar · Mis citas · Perfil.
- **Inicio:** saludo y próximas citas. **Servicios:** catálogo con precio y duración.
- **Reservar:** servicio → modalidad (a domicilio solo si el establecimiento y el servicio lo permiten; pide zona y dirección) → fecha (hasta 60 días, sin pasado) y hora (y profesional si hay varios) → revisión, teléfono opcional → «Solicitar cita». La cita nace **pendiente** y el establecimiento la confirma. Si el horario se ocupó, aparece «Ver horarios actualizados».
- **Mis citas / detalle:** estado, historial de su cita y contacto del establecimiento. El cliente **no** puede modificar ni cancelar: debe contactar al establecimiento.
- **Notificaciones por Telegram:** solicitud recibida, confirmada, modificada, cancelada y recordatorio 24 h antes (solo si el cliente ha iniciado el bot con `/start`).

## 4. Limitaciones conocidas
1. Una cita confirmada con menos de 24 h de antelación puede recibir el recordatorio en el siguiente ciclo del despachador.
2. Las notificaciones omitidas por `bot_not_started` no se reencolan.
3. Si el establecimiento no está configurado, el cliente ve un mensaje de error genérico.
4. No hay pagos, facturación, reseñas ni reportes exportables.
