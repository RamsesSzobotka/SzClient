from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.config.settings import get_settings
from core.db.models import User, UserSession, utc_now
from core.security.auth import (
    create_session,
    hash_password,
    hash_session_token,
    verify_password,
)


# Hash ficticio para que un usuario inexistente cueste lo mismo que una contraseña incorrecta.
_DUMMY_PASSWORD_HASH = hash_password("szclient-dummy-password")


def register_user(
    db: Session, username: str, email: str, password: str
) -> tuple[User, str]:
    user = User(
        username=username.strip().lower(),
        email=email.strip().lower(),
        password_hash=hash_password(password),
    )
    db.add(user)
    try:
        db.flush()
        token = create_session(
            db, user, get_settings().session_max_age_seconds
        )
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ValueError("El nombre de usuario o correo ya está registrado.") from error
    db.refresh(user)
    return user, token


def login_user(
    db: Session, username_or_email: str, password: str
) -> tuple[User, str] | None:
    identifier = username_or_email.strip().lower()
    user = db.scalar(
        select(User).where(
            or_(User.username == identifier, User.email == identifier)
        )
    )
    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        return None
    if not verify_password(password, user.password_hash):
        return None

    token = create_session(db, user, get_settings().session_max_age_seconds)
    db.commit()
    return user, token


def revoke_session(db: Session, token: str | None) -> None:
    if not token:
        return
    user_session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.revoked_at.is_(None),
        )
    )
    if user_session is not None:
        user_session.revoked_at = utc_now()
        db.commit()
