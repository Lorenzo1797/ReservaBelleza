import datetime as dt

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import Role, sql_in


class User(Base):
    __tablename__ = "app_user"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    display_name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(30))
    # Telegram solo permite escribirle al usuario cuando ha iniciado el bot o concedido permiso de escritura.
    bot_started_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    business_role: Mapped["BusinessRole | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Professional(Base):
    __tablename__ = "professional"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    telegram_user_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class BusinessRole(Base):
    """Rol interno de un usuario. ADMIN no se almacena: proviene de TELEGRAM_ADMIN_IDS."""

    __tablename__ = "business_role"
    __table_args__ = (
        CheckConstraint(
            sql_in("role", [Role.RECEPTIONIST.value, Role.PROFESSIONAL.value]), name="role"
        ),
        CheckConstraint(
            "(role = 'PROFESSIONAL') = (professional_id IS NOT NULL)",
            name="professional_link",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    business_id: Mapped[int] = mapped_column(ForeignKey("business.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(20))
    professional_id: Mapped[int | None] = mapped_column(
        ForeignKey("professional.id", ondelete="RESTRICT"), unique=True
    )
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))

    user: Mapped[User] = relationship(back_populates="business_role")


class Client(Base):
    __tablename__ = "client"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_user_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(30))
    notes: Mapped[str | None] = mapped_column(Text)
