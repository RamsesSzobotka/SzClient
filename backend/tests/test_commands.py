from pathlib import Path

from Main import app
from core.db.models import AuthorizationRequest


def _register(
    client, username: str = "alice", email: str = "alice@example.test"
) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201


def _chat_with_workspace(client, tmp_path: Path) -> tuple[str, Path]:
    _register(client)
    root = tmp_path / "project"
    root.mkdir()
    workspace = client.post("/workspaces", json={"name": "Project", "path": str(root)})
    assert workspace.status_code == 201
    chat = client.post(
        "/chats",
        json={"title": "Comandos", "workspace_id": workspace.json()["id"]},
    )
    assert chat.status_code == 201
    return chat.json()["id"], root


def _run(client, chat_id: str, command: str, cwd: str = ""):
    return client.post(
        f"/chats/{chat_id}/commands",
        json={"command": command, "cwd": cwd},
    )


def test_command_is_not_executed_without_approval(client, tmp_path: Path) -> None:
    chat_id, root = _chat_with_workspace(client, tmp_path)

    response = _run(client, chat_id, "echo hola > marker.txt")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "pending_approval"
    assert body["cwd"] == "."
    assert body["output"] is None
    assert body["authorization_id"]
    assert not (root / "marker.txt").exists()

    repeated = _run(client, chat_id, "echo hola > marker.txt")
    assert repeated.json()["authorization_id"] == body["authorization_id"]

    with app.state.testing_session() as db:
        request = db.query(AuthorizationRequest).one()
        assert request.status == "pending"
        assert request.command == "echo hola > marker.txt"
        assert request.decided_at is None


def test_approved_command_executes_once(client, tmp_path: Path) -> None:
    chat_id, root = _chat_with_workspace(client, tmp_path)
    pending = _run(client, chat_id, "echo hola > marker.txt").json()

    decision = client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    assert decision.json()["decided_at"] is not None

    executed = _run(client, chat_id, "echo hola > marker.txt")
    assert executed.status_code == 200
    assert executed.json()["status"] == "executed"
    assert executed.json()["exit_code"] == 0
    assert (root / "marker.txt").exists()

    second_run = _run(client, chat_id, "echo hola > marker.txt").json()
    assert second_run["status"] == "pending_approval"
    assert second_run["authorization_id"] != pending["authorization_id"]

    with app.state.testing_session() as db:
        first = db.get(AuthorizationRequest, pending["authorization_id"])
        assert first is not None
        assert first.consumed_at is not None
        assert db.query(AuthorizationRequest).count() == 2


def test_different_command_creates_a_new_request(client, tmp_path: Path) -> None:
    chat_id, _ = _chat_with_workspace(client, tmp_path)

    first = _run(client, chat_id, "echo uno").json()
    other = _run(client, chat_id, "echo dos").json()

    assert other["status"] == "pending_approval"
    assert other["authorization_id"] != first["authorization_id"]
    with app.state.testing_session() as db:
        assert db.query(AuthorizationRequest).count() == 2


def test_denied_command_returns_the_reason_and_does_not_execute(
    client, tmp_path: Path
) -> None:
    chat_id, root = _chat_with_workspace(client, tmp_path)
    pending = _run(client, chat_id, "echo hola > marker.txt").json()

    decision = client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": False, "reason": "No se autoriza escribir archivos"},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "denied"
    assert decision.json()["denial_reason"] == "No se autoriza escribir archivos"

    denied = _run(client, chat_id, "echo hola > marker.txt").json()
    assert denied["status"] == "denied"
    assert denied["denial_reason"] == "No se autoriza escribir archivos"
    assert denied["output"] is None
    assert not (root / "marker.txt").exists()

    resolved_again = client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )
    assert resolved_again.status_code == 409


def test_command_directory_must_stay_inside_the_workspace(
    client, tmp_path: Path
) -> None:
    chat_id, root = _chat_with_workspace(client, tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "src").mkdir()

    for cwd in ("../outside", str(outside).replace("\\", "/")):
        response = _run(client, chat_id, "echo hola", cwd=cwd)
        assert response.status_code == 400

    with app.state.testing_session() as db:
        assert db.query(AuthorizationRequest).count() == 0


def test_command_runs_inside_the_requested_workspace_directory(
    client, tmp_path: Path
) -> None:
    chat_id, root = _chat_with_workspace(client, tmp_path)
    (root / "src").mkdir()

    pending = _run(client, chat_id, "echo hola > marker.txt", cwd="src").json()
    assert pending["cwd"] == "src"

    client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )
    executed = _run(client, chat_id, "echo hola > marker.txt", cwd="src").json()

    assert executed["status"] == "executed"
    assert (root / "src" / "marker.txt").exists()
    assert not (root / "marker.txt").exists()


def test_only_the_chat_owner_can_decide(client, tmp_path: Path) -> None:
    chat_id, _ = _chat_with_workspace(client, tmp_path)
    pending = _run(client, chat_id, "echo hola").json()

    _register(client, username="bob", email="bob@example.test")
    foreign = client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )
    assert foreign.status_code == 404

    assert client.post("/auth/logout").status_code == 204
    anonymous = client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )
    assert anonymous.status_code == 401

    with app.state.testing_session() as db:
        assert db.get(AuthorizationRequest, pending["authorization_id"]).status == "pending"


def test_command_requires_a_workspace(client, tmp_path: Path) -> None:
    _register(client)
    chat = client.post("/chats", json={"title": "Sin workspace"})
    assert chat.status_code == 201

    response = _run(client, chat.json()["id"], "echo hola")

    assert response.status_code == 422


def test_command_history_is_recorded_in_chat_messages(
    client, tmp_path: Path
) -> None:
    chat_id, _ = _chat_with_workspace(client, tmp_path)
    pending = _run(client, chat_id, "echo hola").json()
    client.post(
        f"/authorizations/{pending['authorization_id']}/decision",
        json={"approved": True},
    )
    _run(client, chat_id, "echo hola")

    messages = client.get(f"/chats/{chat_id}/messages").json()
    tool_messages = [message for message in messages if message["role"] == "tool"]

    assert [message["metadata_json"]["result"] for message in tool_messages] == [
        "pending_approval",
        "executed",
    ]
    for message in tool_messages:
        assert message["metadata_json"]["tool"] == "run_command"
        assert message["metadata_json"]["command"] == "echo hola"
        assert message["metadata_json"]["cwd"] == "."
    assert "hola" in tool_messages[1]["content"]
