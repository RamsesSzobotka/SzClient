from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from controllers.AuthController import login, logout, register
from core.config.settings import get_settings
from core.db.database import get_db
from core.db.models import User
from core.security.auth import SESSION_COOKIE_NAME, get_current_user
from models.UserModel import UserLogin, UserRegistration, UserResponse


router = APIRouter(prefix="/auth", tags=["authentication"])


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.session_max_age_seconds,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_endpoint(
    payload: UserRegistration,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    try:
        user, token = register(db, payload.username, payload.email, payload.password)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    _set_session_cookie(response, token)
    return user


@router.post("/login", response_model=UserResponse)
def login_endpoint(
    payload: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    result = login(db, payload.username_or_email, payload.password)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas.",
        )
    user, token = result
    _set_session_cookie(response, token)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_endpoint(
    response: Response,
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> Response:
    logout(db, token)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=get_settings().session_cookie_secure,
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserResponse)
def current_user_endpoint(
    user: User = Depends(get_current_user),
) -> User:
    return user
