import datetime as dt
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.enums import AppointmentStatus, Modality, sql_in


class Appointment(Base):
    __tablename__ = "appointment"
    __table_args__ = (
        CheckConstraint(sql_in("status", AppointmentStatus), name="status"),
        CheckConstraint(sql_in("modality", Modality), name="modality"),
        CheckConstraint("start_at < service_end_at", name="service_interval"),
        CheckConstraint("service_end_at <= blocked_end_at", name="blocked_interval"),
        CheckConstraint("blocked_start_at <= start_at", name="blocked_start"),
        CheckConstraint(
            "(modality = 'HOME') = (zone_id IS NOT NULL AND address IS NOT NULL)",
            name="home_requires_zone_and_address",
        ),
        CheckConstraint("price_snapshot >= 0", name="price_snapshot"),
        CheckConstraint("duration_minutes_snapshot > 0", name="duration_snapshot"),
        Index("ix_appointment_professional_start", "professional_id", "start_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("client.id", ondelete="RESTRICT"))
    professional_id: Mapped[int] = mapped_column(
        ForeignKey("professional.id", ondelete="RESTRICT")
    )
    service_id: Mapped[int] = mapped_column(ForeignKey("service.id", ondelete="RESTRICT"))
    service_name_snapshot: Mapped[str] = mapped_column(String(120))
    price_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    duration_minutes_snapshot: Mapped[int] = mapped_column(Integer)
    blocked_start_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    start_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    service_end_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    blocked_end_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    modality: Mapped[str] = mapped_column(String(10))
    zone_id: Mapped[int | None] = mapped_column(
        ForeignKey("coverage_zone.id", ondelete="RESTRICT")
    )
    address: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    reminder_sent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class AppointmentHistory(Base):
    __tablename__ = "appointment_history"
    __table_args__ = (
        CheckConstraint(
            "old_status IS NULL OR " + sql_in("old_status", AppointmentStatus), name="old_status"
        ),
        CheckConstraint(sql_in("new_status", AppointmentStatus), name="new_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(
        ForeignKey("appointment.id", ondelete="CASCADE"), index=True
    )
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20))
    changed_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    note: Mapped[str | None] = mapped_column(Text)
