import asyncio

from sqlalchemy import select

from core.db.models import Chat, Message, User
from models.ChatModel import ChatStreamRequest
from providers.base import GenerationChunk, ModelProvider, ProviderModel
from providers.registry import ProviderRegistry, SkippedProvider
from services.ChatService import (
    interrupt_stale_streaming_messages,
    stream_chat,
)


class FakeProvider(ModelProvider):
    provider_id = "fake"
    provider_type = "local"

    async def list_models(self) -> list[ProviderModel]:
        return []

    async def generate_stream(self, model, messages, *, num_ctx=None, think=None):
        yield GenerationChunk(kind="thinking", content="pensando")
        yield GenerationChunk(kind="token", content="respuesta")
        yield GenerationChunk(
            kind="usage",
            content="",
            prompt_tokens=12,
            completion_tokens=3,
        )

    async def embed(self, model, inputs):
        return []


def _register(client) -> User:
    response = client.post(
        "/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201
    with client.app.state.testing_session() as db:
        return db.scalar(select(User))


def test_chat_stream_emits_ordered_events_and_persists_message(client, monkeypatch) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([FakeProvider()]),
    )
    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "hola", "model": "fake:model", "num_ctx": 100},
    )

    assert response.status_code == 200
    events = [
        line.removeprefix("event: ")
        for line in response.text.splitlines()
        if line.startswith("event:")
    ]
    assert events == ["thinking", "token", "uso", "fin"]
    usage_event = next(
        line.removeprefix("data: ")
        for line in response.text.splitlines()
        if line.startswith("data: ")
        and '"prompt_tokens"' in line
    )
    assert '"tokens":15' in usage_event
    assert '"percentage":15.0' in usage_event
    history = client.get(f"/chats/{chat_id}/messages")
    assert history.status_code == 200
    assert [message["role"] for message in history.json()] == ["user", "assistant"]
    assert history.json()[1]["thinking"] == "pensando"
    assert history.json()[1]["model"] == "fake:model"
    with client.app.state.testing_session() as db:
        messages = list(
            db.scalars(select(Message).where(Message.chat_id == chat_id).order_by(Message.created_at))
        )
        assert [message.status for message in messages] == ["completed", "completed"]
        assert messages[1].thinking == "pensando"
        assert messages[1].content == "respuesta"
        assert messages[1].metadata_json["usage"] == {
            "tokens": 15,
            "prompt_tokens": 12,
            "completion_tokens": 3,
            "num_ctx": 100,
        }
        assert db.get(Chat, chat_id).context_tokens == 15


def test_chat_stream_marks_partial_response_interrupted_on_disconnect(
    client, monkeypatch
) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([FakeProvider()]),
    )

    # El service ya no conoce FastAPI: recibe solo la función de desconexión.
    class DisconnectingRequest:
        def __init__(self) -> None:
            self.checks = 0

        async def is_disconnected(self) -> bool:
            self.checks += 1
            return self.checks > 1

    request = DisconnectingRequest()

    async def collect() -> list[str]:
        with client.app.state.testing_session() as db:
            chat = db.get(Chat, chat_id)
            assert chat is not None
            return [
                event
                async for event in stream_chat(
                    db,
                    user,
                    chat,
                    ChatStreamRequest(content="hola", model="fake:model"),
                    request.is_disconnected,
                )
            ]

    events = asyncio.run(collect())
    assert len(events) == 1
    assert events[0].startswith("event: thinking")
    with client.app.state.testing_session() as db:
        message = db.scalar(
            select(Message).where(
                Message.chat_id == chat_id, Message.role == "assistant"
            )
        )
        assert message is not None
        assert message.status == "interrupted"
        assert message.thinking == "pensando"


def test_regenerating_last_response_does_not_duplicate_user_message(
    client, monkeypatch
) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([FakeProvider()]),
    )
    first_response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "pregunta", "model": "fake:model", "num_ctx": 100},
    )
    assert first_response.status_code == 200
    with client.app.state.testing_session() as db:
        assistant = db.scalar(
            select(Message).where(
                Message.chat_id == chat_id,
                Message.role == "assistant",
            )
        )
        assert assistant is not None
        assistant_id = assistant.id

    regenerated = client.post(
        f"/chats/{chat_id}/messages/{assistant_id}/regenerate",
        json={"model": "fake:another-model"},
    )
    assert regenerated.status_code == 200
    assert "event: fin" in regenerated.text
    with client.app.state.testing_session() as db:
        messages = list(
            db.scalars(
                select(Message)
                .where(Message.chat_id == chat_id)
                .order_by(Message.created_at, Message.id)
            )
        )
        assert len(messages) == 2
        assert [message.role for message in messages] == ["user", "assistant"]
        assert messages[0].content == "pregunta"
        assert messages[1].id == assistant_id
        assert messages[1].model == "fake:another-model"
        assert messages[1].content == "respuesta"
        assert messages[1].metadata_json["usage"]["num_ctx"] is None


def test_context_usage_is_not_estimated_when_provider_omits_counts(
    client, monkeypatch
) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    class ProviderWithoutUsage(FakeProvider):
        async def generate_stream(self, model, messages, *, num_ctx=None, think=None):
            yield GenerationChunk(kind="token", content="respuesta con varias palabras")

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([ProviderWithoutUsage()]),
    )
    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "hola", "model": "fake:model", "num_ctx": 100},
    )
    assert response.status_code == 200
    usage_event = next(
        line.removeprefix("data: ")
        for line in response.text.splitlines()
        if line.startswith("data: ") and '"percentage"' in line
    )
    assert '"tokens":null' in usage_event
    assert '"percentage":null' in usage_event


def test_unexpected_stream_error_marks_message_error_without_leaking_details(
    client, monkeypatch
) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba", context_tokens=42)
        db.add(chat)
        db.commit()
        chat_id = chat.id

    class ExplodingProvider(FakeProvider):
        async def generate_stream(self, model, messages, *, num_ctx=None, think=None):
            yield GenerationChunk(kind="token", content="parcial")
            raise RuntimeError("fallo interno con sk-secreto-123")

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([ExplodingProvider()]),
    )
    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "hola", "model": "fake:model"},
    )

    assert response.status_code == 200
    events = [
        line.removeprefix("event: ")
        for line in response.text.splitlines()
        if line.startswith("event:")
    ]
    assert events == ["token", "error"]
    assert "sk-secreto-123" not in response.text
    with client.app.state.testing_session() as db:
        message = db.scalar(
            select(Message).where(
                Message.chat_id == chat_id, Message.role == "assistant"
            )
        )
        assert message is not None
        assert message.status == "error"
        assert message.content == "parcial"
        assert db.get(Chat, chat_id).context_tokens == 42


def test_stale_streaming_messages_are_interrupted_on_startup_sweep(client) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.flush()
        message = Message(
            chat_id=chat.id,
            role="assistant",
            content="a medias",
            status="streaming",
        )
        db.add(message)
        db.commit()
        chat_id = chat.id
        message_id = message.id

    with client.app.state.testing_session() as db:
        assert interrupt_stale_streaming_messages(db) == 1

    with client.app.state.testing_session() as db:
        message = db.get(Message, message_id)
        assert message is not None
        assert message.status == "interrupted"
        assert message.chat_id == chat_id


def test_chat_stream_emits_aviso_for_skipped_provider(client, monkeypatch) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry(
            [FakeProvider()],
            [SkippedProvider("Proveedor roto", "configuración incompleta")],
        ),
    )
    response = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "hola", "model": "fake:model"},
    )

    assert response.status_code == 200
    events = [
        line.removeprefix("event: ")
        for line in response.text.splitlines()
        if line.startswith("event:")
    ]
    assert events == ["aviso", "thinking", "token", "uso", "fin"]
    aviso_data = response.text.splitlines()[1]
    assert '"tipo":"proveedor_omitido"' in aviso_data
    assert "Proveedor roto" in aviso_data


