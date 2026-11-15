import datetime as dt
import enum

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy import text as sql_text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.enums import sql_in


class NotificationEvent(str, enum.Enum):
    REQUEST_RECEIVED = "REQUEST_RECEIVED"  # al cliente: solicitud recibida
    REQUEST_FOR_STAFF = "REQUEST_FOR_STAFF"  # al personal: nueva solicitud pendiente
    CONFIRMED = "CONFIRMED"
    RESCHEDULED = "RESCHEDULED"
    CANCELLED = "CANCELLED"
    REMINDER = "REMINDER"


class NotificationStatus(str, enum.Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"  # reintentos agotados
    SKIPPED = "SKIPPED"  # no corresponde enviar (bot no iniciado, cita cancelada, etc.)


class Notification(Base):
    """Cola de salida: se escribe en la misma transacción que la cita y la entrega un proceso aparte."""

    __tablename__ = "notification"
    __table_args__ = (
        CheckConstraint(sql_in("status", NotificationStatus), name="status"),
        CheckConstraint(sql_in("event_type", NotificationEvent), name="event_type"),
        Index("ix_notification_status_next_attempt_at", "status", "next_attempt_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(20))
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointment.id", ondelete="CASCADE"))
    recipient_telegram_id: Mapped[int] = mapped_column(BigInteger)
    text: Mapped[str] = mapped_column(Text)
    # Un mismo hecho (cambio de estado, recordatorio de un horario) produce como mucho un mensaje.
    dedupe_key: Mapped[str] = mapped_column(String(160), unique=True)
    status: Mapped[str] = mapped_column(String(10), server_default=sql_text("'PENDING'"))
    attempts: Mapped[int] = mapped_column(Integer, server_default=sql_text("0"))
    appointment_start_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    next_attempt_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(120))
