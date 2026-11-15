import datetime as dt

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Time, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import OperationMode, sql_in


class Business(Base):
    """Único establecimiento de la instalación (BR: un negocio por instalación)."""

    __tablename__ = "business"
    __table_args__ = (
        CheckConstraint(sql_in("operation_mode", OperationMode), name="operation_mode"),
        CheckConstraint("singleton", name="single_row"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    singleton: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true"), unique=True
    )
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60))
    operation_mode: Mapped[str] = mapped_column(
        String(20), server_default=OperationMode.MULTI_PROFESSIONAL.value
    )
    address: Mapped[str | None] = mapped_column(String(255))
    contact: Mapped[str | None] = mapped_column(String(120))
    home_service_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))

    hours: Mapped[list["BusinessHours"]] = relationship(
        back_populates="business", cascade="all, delete-orphan"
    )


class BusinessHours(Base):
    """Intervalos semanales del establecimiento; varias filas por día representan pausas."""

    __tablename__ = "business_hours"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday"),
        CheckConstraint("start_time < end_time", name="interval"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("business.id", ondelete="CASCADE"))
    weekday: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[dt.time] = mapped_column(Time)
    end_time: Mapped[dt.time] = mapped_column(Time)

    business: Mapped[Business] = relationship(back_populates="hours")


class CoverageZone(Base):
    __tablename__ = "coverage_zone"
    __table_args__ = (CheckConstraint("travel_minutes >= 0", name="travel_minutes"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    travel_minutes: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
