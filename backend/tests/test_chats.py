from pathlib import Path

from sqlalchemy import select

from core.db.models import Chat, Message, User


def _register(client, username: str) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201


def test_chat_crud_and_workspace_association(client, tmp_path: Path) -> None:
    _register(client, "alice")
    workspace_path = tmp_path / "workspace"
    workspace_path.mkdir()
    workspace_response = client.post(
        "/workspaces",
        json={"name": "Proyecto", "path": str(workspace_path)},
    )
    assert workspace_response.status_code == 201
    workspace_id = workspace_response.json()["id"]

    created = client.post(
        "/chats",
        json={"title": "  Revisión  ", "workspace_id": workspace_id},
    )
    assert created.status_code == 201
    chat_id = created.json()["id"]
    assert created.json()["title"] == "Revisión"
    assert created.json()["workspace_id"] == workspace_id

    listed = client.get("/chats")
    assert listed.status_code == 200
    assert [chat["id"] for chat in listed.json()] == [chat_id]
    assert client.get(f"/chats/{chat_id}/messages").json() == []

    updated = client.patch(
        f"/chats/{chat_id}",
        json={"title": "Nuevo título", "workspace_id": None},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Nuevo título"
    assert updated.json()["workspace_id"] is None

    deleted = client.delete(f"/chats/{chat_id}")
    assert deleted.status_code == 204
    assert client.get("/chats").json() == []


def test_chats_are_private_and_delete_is_logical(client) -> None:
    _register(client, "alice")
    owner_cookies = dict(client.cookies)
    with client.app.state.testing_session() as db:
        owner = db.scalar(select(User).where(User.username == "alice"))
        assert owner is not None
        chat = Chat(user_id=owner.id, title="Privado")
        db.add(chat)
        db.flush()
        chat_id = chat.id
        message = Message(
            chat_id=chat.id,
            role="user",
            content="hola",
            status="completed",
        )
        db.add(message)
        db.commit()
        message_id = message.id

    _register(client, "bob")
    assert client.get(f"/chats/{chat_id}/messages").status_code == 404
    assert client.patch(f"/chats/{chat_id}", json={"title": "No"}).status_code == 404
    assert client.delete(f"/chats/{chat_id}").status_code == 404

    client.cookies.clear()
    client.cookies.update(owner_cookies)
    assert client.delete(f"/chats/{chat_id}").status_code == 204
    with client.app.state.testing_session() as db:
        chat = db.get(Chat, chat_id)
        assert chat is not None
        assert chat.deleted_at is not None
        assert db.get(Message, message_id) is not None
    assert client.get(f"/chats/{chat_id}/messages").status_code == 404
