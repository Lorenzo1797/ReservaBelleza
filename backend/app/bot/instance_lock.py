"""Protección de instancia única del bot mediante un advisory lock de PostgreSQL.

Dos procesos con long polling sobre el mismo token provocan conflictos en Telegram y envíos duplicados.
El bloqueo vive mientras la conexión dedicada siga abierta; si el proceso muere, PostgreSQL lo libera.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

BOT_LOCK_KEY = 7_262_001  # constante arbitraria propia de este proyecto


def acquire_bot_lock(engine: Engine, key: int = BOT_LOCK_KEY) -> Connection | None:
    """Devuelve la conexión que sostiene el bloqueo, o None si otra instancia ya lo tiene."""
    conn = engine.connect()
    got = conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": key}).scalar()
    if not got:
        conn.close()
        return None
    return conn


def release_bot_lock(conn: Connection, key: int = BOT_LOCK_KEY) -> None:
    conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
    conn.close()
