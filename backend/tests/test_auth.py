from datetime import timedelta

from sqlalchemy import select

from core.config.settings import get_settings
from core.db.models import User, UserSession, utc_now
from core.security.auth import hash_session_token


def test_registration_creates_hashed_password_and_secure_session_cookie(client) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": "Alice",
            "email": "Alice@example.test",
            "password": "a-strong-password",
        },
    )

    assert response.status_code == 201
    assert response.json()["username"] == "alice"
    assert "password" not in response.json()
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    token = client.cookies.get("szclient_session")
    assert token

    with client.app.state.testing_session() as db:
        user = db.scalar(select(User))
        session = db.scalar(select(UserSession))
        assert user is not None
        assert user.password_hash != "a-strong-password"
        assert user.password_hash.startswith("scrypt$")
        assert session is not None
        assert session.token_hash == hash_session_token(token)
        assert token not in session.token_hash


def test_login_logout_and_protected_current_user(client) -> None:
    registration = client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.test",
            "password": "a-strong-password",
        },
    )
    assert registration.status_code == 201
    client.post("/auth/logout")
    assert client.get("/auth/me").status_code == 401

    login = client.post(
        "/auth/login",
        json={
            "username_or_email": "ALICE@example.test",
            "password": "a-strong-password",
        },
    )
    assert login.status_code == 200
    assert client.get("/auth/me").json()["email"] == "alice@example.test"

    logout = client.post("/auth/logout")
    assert logout.status_code == 204
    assert client.get("/auth/me").status_code == 401
    assert client.get("/workspaces").status_code == 401


def test_login_rejects_invalid_password(client) -> None:
    client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.test",
            "password": "a-strong-password",
        },
    )

    response = client.post(
        "/auth/login",
        json={"username_or_email": "alice", "password": "incorrect-password"},
    )

    assert response.status_code == 401


def test_login_with_unknown_user_still_verifies_a_dummy_hash(
    client, monkeypatch
) -> None:
    from services import AuthService

    verified_hashes: list[str] = []

    def fake_verify_password(password: str, password_hash: str) -> bool:
        verified_hashes.append(password_hash)
        return False

    monkeypatch.setattr(AuthService, "verify_password", fake_verify_password)

    with client.app.state.testing_session() as db:
        assert AuthService.login_user(db, "nobody", "anything") is None

    assert verified_hashes == [AuthService._DUMMY_PASSWORD_HASH]


def test_session_cookie_secure_flag_follows_configuration(client, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "session_cookie_secure", True)

    response = client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.test",
            "password": "a-strong-password",
        },
    )

    assert response.status_code == 201
    assert "Secure" in response.headers["set-cookie"]


def test_expired_session_is_rejected(client) -> None:
    client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.test",
            "password": "a-strong-password",
        },
    )
    with client.app.state.testing_session() as db:
        user_session = db.scalar(select(UserSession))
        assert user_session is not None
        user_session.expires_at = utc_now() - timedelta(seconds=1)
        db.commit()

    assert client.get("/auth/me").status_code == 401
