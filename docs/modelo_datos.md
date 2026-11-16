# Modelo de datos — ReservaBelleza

PostgreSQL 16, migraciones Alembic 0001–0005. Tablas reales según `backend/app/models/`.

`business` es una fila única (D-11): `service`, `professional`, `client` y `coverage_zone` no llevan clave foránea a ella. `client.telegram_user_id` y `professional.telegram_user_id` son columnas únicas anulables (sin FK a `app_user`); el vínculo personal–usuario se hace en `business_role`.

```mermaid
erDiagram
    business ||--o{ business_hours : tiene
    business ||--o{ business_role : asigna
    app_user ||--o{ business_role : "rol"
    professional ||--o| business_role : "vinculado (opcional)"
    app_user ||--o{ appointment : "created_by"
    app_user ||--o{ appointment_history : "actor"
    professional ||--o{ availability : define
    professional ||--o{ professional_service : habilita
    service ||--o{ professional_service : "habilitado en"
    client ||--o{ appointment : reserva
    professional ||--o{ appointment : atiende
    service ||--o{ appointment : "de"
    coverage_zone ||--o{ appointment : "domicilio en"
    appointment ||--o{ appointment_history : registra
    appointment ||--o{ notification : genera
```

## Tablas
| Tabla | Propósito |
|---|---|
| `business` | Establecimiento único (D-11), modo INDEPENDENT / MULTI_PROFESSIONAL |
| `business_hours` | Intervalos de horario por día; varios por día para pausas |
| `coverage_zone` | Zonas de domicilio y `travel_minutes` (estimación manual) |
| `service` | Catálogo, duración, modalidad domicilio |
| `professional`, `professional_service` | Profesionales y servicios habilitados |
| `availability` | Intervalos semanales del profesional (con pausas) |
| `app_user`, `business_role` | Usuarios Telegram y roles ADMIN / RECEPTIONIST / PROFESSIONAL / CLIENT |
| `client` | Clientes (teléfono normalizado para detección D-8) |
| `appointment` | Cita; incluye snapshots históricos y `blocked_start_at` |
| `appointment_history` | Bitácora de cambios de estado y notas (p. ej. D-2) |
| `notification` | Cola de notificaciones/recordatorios |

## Restricciones relevantes
- `appointment.blocked_start_at` NOT NULL, `ck_appointment_blocked_start`: `blocked_start_at <= start_at` (migración 0004; D-3, traslado previo; la 0005 normaliza su nombre, ya que 0004 lo creó duplicando el prefijo).
- Intervalo bloqueado: `[blocked_start_at, blocked_end_at)`; en domicilio incluye traslado antes y después.
- Claves foráneas y checks de dominio en todas las tablas.
- **No existe** restricción de exclusión `btree_gist` (D-6, riesgo aceptado): el no‑solapamiento lo garantiza la aplicación con `FOR UPDATE` sobre el profesional.
- Estados de cita: PENDING, CONFIRMED, COMPLETED, CANCELLED, NO_SHOW.
