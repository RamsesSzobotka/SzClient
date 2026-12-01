import asyncio

from sqlalchemy import select

from core.db.models import Chat, Message, User
from models.ChatModel import ChatStreamRequest
from providers.base import GenerationChunk, ModelProvider, ProviderModel
from providers.registry import ProviderRegistry
from services.ChatService import stream_chat


class FakeProvider(ModelProvider):
    provider_id = "fake"
    provider_type = "local"

    async def list_models(self) -> list[ProviderModel]:
        return []

    async def generate_stream(self, model, messages, *, num_ctx=None, think=None):
        yield GenerationChunk(kind="thinking", content="pensando")
        yield GenerationChunk(kind="token", content="respuesta")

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
    with client.app.state.testing_session() as db:
        messages = list(
            db.scalars(select(Message).where(Message.chat_id == chat_id).order_by(Message.created_at))
        )
        assert [message.status for message in messages] == ["completed", "completed"]
        assert messages[1].thinking == "pensando"
        assert messages[1].content == "respuesta"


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

    class DisconnectingRequest:
        def __init__(self) -> None:
            self.checks = 0

        async def is_disconnected(self) -> bool:
            self.checks += 1
            return self.checks > 1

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
                    DisconnectingRequest(),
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

