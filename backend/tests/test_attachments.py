from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select

from core.config.settings import Settings
from core.db.models import Attachment, Chat, Message, User
from providers.base import GenerationChunk, ModelProvider, ProviderError, ProviderModel
from providers.registry import ProviderRegistry


class RecordingProvider(ModelProvider):
    provider_id = "fake"
    provider_type = "local"

    def __init__(self) -> None:
        self.recorded: list[list] = []

    async def list_models(self) -> list[ProviderModel]:
        return []

    async def generate_stream(self, model, messages, *, num_ctx=None, think=None, tools=None):
        self.recorded.append(list(messages))
        yield GenerationChunk(kind="token", content="ok")

    async def embed(self, model, inputs):
        return []


@pytest.fixture
def attachments(tmp_path: Path, monkeypatch) -> Settings:
    settings = Settings(data_dir=tmp_path / "data")
    monkeypatch.setattr("services.AttachmentService.get_settings", lambda: settings)
    return settings


def _register(client, username: str = "alice") -> User:
    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201
    with client.app.state.testing_session() as db:
        return db.scalar(select(User).where(User.username == username))  # type: ignore[arg-type]


def _upload(client, name: str = "nota.txt", data: bytes = b"hola mundo", mime: str = "text/plain"):
    return client.post("/attachments", files={"file": (name, data, mime)})


def _create_chat(client, user: User) -> str:
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        return chat.id


def test_upload_download_and_delete_roundtrip(client, attachments) -> None:
    _register(client)

    upload = _upload(client)
    assert upload.status_code == 201
    body = upload.json()
    assert body["filename"] == "nota.txt"
    assert body["mime_type"] == "text/plain"
    assert body["size_bytes"] == len(b"hola mundo")
    assert "path" not in body
    assert Path(attachments.resolved_path(attachments.data_dir)).is_dir()

    download = client.get(f"/attachments/{body['id']}")
    assert download.status_code == 200
    assert download.content == b"hola mundo"

    assert client.delete(f"/attachments/{body['id']}").status_code == 204
    assert client.get(f"/attachments/{body['id']}").status_code == 404


def test_upload_rejects_unsupported_type_and_oversized_files(client, attachments, monkeypatch) -> None:
    _register(client)

    rejected = _upload(client, name="programa.exe", data=b"MZ", mime="application/octet-stream")
    assert rejected.status_code == 422
    assert "no está permitido" in rejected.json()["detail"]

    monkeypatch.setattr("services.AttachmentService.MAX_ATTACHMENT_BYTES", 4)
    too_big = _upload(client, data=b"12345")
    assert too_big.status_code == 422
    assert "supera el límite" in too_big.json()["detail"]


def test_upload_sanitizes_windows_invalid_filenames(client, attachments) -> None:
    _register(client)

    body = _upload(client, name="informe: final?.txt").json()

    assert body["filename"] == "informe_ final_.txt"


@pytest.mark.parametrize(
    ("name", "mime"),
    [
        ("datos.csv", "text/csv"),
        ("app.ts", "text/plain"),
        ("config.yml", "text/plain"),
        ("script.py", "text/plain"),
    ],
)
def test_upload_accepts_text_extensions_that_mimetypes_gets_wrong(
    client, attachments, name: str, mime: str
) -> None:
    _register(client)

    response = _upload(client, name=name, data=b"uno,dos", mime="application/octet-stream")

    assert response.status_code == 201
    assert response.json()["mime_type"] == mime


def test_attachment_of_another_user_is_not_visible(client, attachments) -> None:
    _register(client, "alice")
    attachment_id = _upload(client).json()["id"]

    _register(client, "bob")

    assert client.get(f"/attachments/{attachment_id}").status_code == 404
    assert client.delete(f"/attachments/{attachment_id}").status_code == 404


def test_stream_sends_attachment_content_to_the_provider(
    client, attachments, monkeypatch
) -> None:
    user = _register(client)
    chat_id = _create_chat(client, user)
    text_id = _upload(client, name="nota.txt", data=b"contenido secreto").json()["id"]
    image_id = _upload(client, name="foto.png", data=b"\x89PNG", mime="image/png").json()["id"]

    provider = RecordingProvider()
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={
            "content": "resume los adjuntos",
            "model": "fake:model",
            "attachment_ids": [text_id, image_id],
        },
    )
    assert response.status_code == 200

    user_turn = provider.recorded[0][-1]
    assert "<archivo nombre=\"nota.txt\">" in user_turn.content
    assert "contenido secreto" in user_turn.content
    assert user_turn.images == ("data:image/png;base64,iVBORw==",)

    history = client.get(f"/chats/{chat_id}/messages").json()
    assert history[0]["content"] == "resume los adjuntos"
    assert [item["filename"] for item in history[0]["metadata_json"]["attachments"]] == [
        "nota.txt",
        "foto.png",
    ]
    with client.app.state.testing_session() as db:
        attachment = db.get(Attachment, text_id)
        assert attachment is not None and attachment.chat_id == chat_id
        stored = db.scalar(select(Message).where(Message.chat_id == chat_id, Message.role == "user"))
        assert stored is not None and stored.id


def test_stream_accepts_an_attachment_without_text(client, attachments, monkeypatch) -> None:
    user = _register(client)
    chat_id = _create_chat(client, user)
    attachment_id = _upload(client).json()["id"]

    provider = RecordingProvider()
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "", "model": "fake:model", "attachment_ids": [attachment_id]},
    )
    assert response.status_code == 200
    assert "hola mundo" in provider.recorded[0][-1].content


def test_stream_failure_with_attachment_saves_visible_explanation(
    client, attachments, monkeypatch
) -> None:
    user = _register(client)
    chat_id = _create_chat(client, user)
    attachment_id = _upload(
        client, name="foto.png", data=b"\x89PNG", mime="image/png"
    ).json()["id"]

    class FailingProvider(RecordingProvider):
        async def generate_stream(self, model, messages, *, num_ctx=None, think=None, tools=None):
            raise ProviderError(
                "NVIDIA tardó más de 120 s en responder. Prueba de nuevo o elige otro modelo."
            )
            yield GenerationChunk(kind="token", content="inalcanzable")

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([FailingProvider()]),
    )

    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "¿Qué es esto?", "model": "fake:model", "attachment_ids": [attachment_id]},
    )

    assert response.status_code == 200
    assert "event: error" in response.text
    assert "NVIDIA tardó más de 120 s" in response.text

    history = client.get(f"/chats/{chat_id}/messages").json()
    assistant = next(item for item in history if item["role"] == "assistant")
    assert assistant["status"] == "error"
    assert "No se pudo completar la respuesta:" in assistant["content"]
    assert "tardó más de 120 s" in assistant["content"]
    assert "imágenes o documentos" in assistant["content"]
    assert "quita los adjuntos" in assistant["content"]
    assert assistant["content"] != ""


def test_stream_rejects_a_message_without_text_or_attachments(client, attachments) -> None:
    user = _register(client)
    chat_id = _create_chat(client, user)

    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "   ", "model": "fake:model"},
    )

    assert response.status_code == 422
    assert "adjunta un archivo" in response.json()["detail"]


def test_stream_rejects_more_than_five_attachments(client, attachments) -> None:
    user = _register(client)
    chat_id = _create_chat(client, user)
    ids = [_upload(client, name=f"nota{i}.txt").json()["id"] for i in range(6)]

    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "hola", "model": "fake:model", "attachment_ids": ids},
    )

    assert response.status_code == 422
    assert "5 archivos" in response.json()["detail"]


def test_stream_rejects_attachments_of_another_user_and_already_sent_ones(
    client, attachments
) -> None:
    _register(client, "alice")
    alice_attachment = _upload(client).json()["id"]

    user = _register(client, "bob")
    chat_id = _create_chat(client, user)

    foreign = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={
            "content": "hola",
            "model": "fake:model",
            "attachment_ids": [alice_attachment],
        },
    )
    assert foreign.status_code == 422
    assert "ya no está disponible" in foreign.json()["detail"]

    own = _upload(client).json()["id"]
    with client.app.state.testing_session() as db:
        attachment = db.get(Attachment, own)
        assert attachment is not None
        attachment.chat_id = chat_id
        db.commit()
    reused = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "hola", "model": "fake:model", "attachment_ids": [own]},
    )
    assert reused.status_code == 422
    assert client.delete(f"/attachments/{own}").status_code == 409


def _stored_path(client, attachment_id: str) -> Path:
    with client.app.state.testing_session() as db:
        attachment = db.get(Attachment, attachment_id)
        assert attachment is not None
        return Path(attachment.path)


def _set_created_at(client, attachment_id: str, created_at: datetime) -> None:
    with client.app.state.testing_session() as db:
        attachment = db.get(Attachment, attachment_id)
        assert attachment is not None
        attachment.created_at = created_at
        db.commit()


def test_list_attachments_returns_only_own_and_newest_first(client, attachments) -> None:
    user = _register(client, "alice")
    chat_id = _create_chat(client, user)
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    first = _upload(client, name="primero.txt", data=b"uno").json()["id"]
    second = _upload(client, name="segundo.txt", data=b"dos").json()["id"]
    sent = _upload(client, name="enviado.txt", data=b"tres").json()["id"]
    _set_created_at(client, first, base)
    _set_created_at(client, second, base + timedelta(minutes=1))
    _set_created_at(client, sent, base + timedelta(minutes=2))
    with client.app.state.testing_session() as db:
        stored = db.get(Attachment, sent)
        assert stored is not None
        stored.chat_id = chat_id
        db.commit()

    response = client.get("/attachments")
    assert response.status_code == 200
    body = response.json()
    assert [item["filename"] for item in body] == ["enviado.txt", "segundo.txt", "primero.txt"]
    assert all("path" not in item for item in body)

    _register(client, "bob")
    assert client.get("/attachments").json() == []
    _upload(client, name="de-bob.txt")
    assert [item["filename"] for item in client.get("/attachments").json()] == ["de-bob.txt"]


def test_force_delete_removes_a_sent_attachment(client, attachments) -> None:
    user = _register(client)
    chat_id = _create_chat(client, user)
    attachment_id = _upload(client).json()["id"]
    path = _stored_path(client, attachment_id)
    with client.app.state.testing_session() as db:
        stored = db.get(Attachment, attachment_id)
        assert stored is not None
        stored.chat_id = chat_id
        db.commit()

    assert client.delete(f"/attachments/{attachment_id}").status_code == 409

    response = client.delete(f"/attachments/{attachment_id}", params={"force": "true"})
    assert response.status_code == 204
    assert not path.exists()
    with client.app.state.testing_session() as db:
        assert db.get(Attachment, attachment_id) is None


def test_delete_all_attachments_removes_only_the_callers_files(client, attachments) -> None:
    _register(client, "alice")
    alice_ids = [_upload(client, name=f"alice{i}.txt").json()["id"] for i in range(2)]
    alice_paths = [_stored_path(client, attachment_id) for attachment_id in alice_ids]

    _register(client, "bob")
    bob_id = _upload(client, name="bob.txt").json()["id"]
    bob_path = _stored_path(client, bob_id)

    assert client.delete("/attachments").status_code == 204

    assert not bob_path.exists()
    with client.app.state.testing_session() as db:
        assert db.get(Attachment, bob_id) is None
        for attachment_id in alice_ids:
            assert db.get(Attachment, attachment_id) is not None
    assert all(path.exists() for path in alice_paths)
    assert client.get("/attachments").json() == []

