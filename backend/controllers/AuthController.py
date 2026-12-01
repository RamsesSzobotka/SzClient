from sqlalchemy.orm import Session

from core.db.models import User
from services.AuthService import login_user, register_user, revoke_session


def register(
    db: Session, username: str, email: str, password: str
) -> tuple[User, str]:
    return register_user(db, username, email, password)


def login(
    db: Session, username_or_email: str, password: str
) -> tuple[User, str] | None:
    return login_user(db, username_or_email, password)


def logout(db: Session, token: str | None) -> None:
    revoke_session(db, token)
