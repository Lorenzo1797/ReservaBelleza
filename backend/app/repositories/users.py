from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import BusinessRole, User


def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_by_telegram_id(db: Session, telegram_user_id: int) -> User | None:
    return db.scalar(select(User).where(User.telegram_user_id == telegram_user_id))


def upsert_telegram_user(db: Session, telegram_user_id: int, display_name: str) -> User:
    user = get_by_telegram_id(db, telegram_user_id)
    if user is None:
        user = User(telegram_user_id=telegram_user_id, display_name=display_name)
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            # Inicio de sesión concurrente del mismo usuario: otro proceso lo creó primero.
            db.rollback()
            user = get_by_telegram_id(db, telegram_user_id)
            if user is None:
                raise
    elif user.display_name != display_name:
        user.display_name = display_name
        db.commit()
    return user


def get_business_role(db: Session, user_id: int) -> BusinessRole | None:
    return db.get(BusinessRole, user_id)
