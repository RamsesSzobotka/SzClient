import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select

from core.db.models import Chat, Message, User
from models.ChatModel import ChatStreamRequest
from providers.base import (
    GenerationChunk,
    ModelProvider,
    ProviderMessage,
    ProviderModel,
    ProviderToolCall,
)
from providers.registry import ProviderRegistry, SkippedProvider
from services.ChatService import (
    _bounded_history,
    _clean_title,
    _effective_agent_tools,
    _generate_title,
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
    assert events == ["thinking", "token", "uso", "fin", "titulo"]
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
        assert db.get(Chat, chat_id).title == "respuesta"


def test_chat_title_is_generated_only_from_the_first_message(
    client, monkeypatch
) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Título anterior")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([FakeProvider()]),
    )
    first = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "añade test", "model": "fake:model"},
    )
    assert first.status_code == 200
    assert "event: titulo" in first.text
    with client.app.state.testing_session() as db:
        assert db.get(Chat, chat_id).title == "respuesta"

    second = client.post(
        f"/chats/{chat_id}/messages/stream",
        json={"content": "otra cosa", "model": "fake:model"},
    )
    assert second.status_code == 200
    assert "event: titulo" not in second.text
    with client.app.state.testing_session() as db:
        assert db.get(Chat, chat_id).title == "respuesta"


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


def test_regenerating_after_tool_messages_is_allowed(client, monkeypatch) -> None:
    user = _register(client)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Prueba")
        db.add(chat)
        db.commit()
        chat_id = chat.id

    provider = RecordingProvider()
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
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
        db.add(
            Message(
                chat_id=chat_id,
                role="tool",
                content="resultado anterior",
                status="completed",
                created_at=assistant.created_at + timedelta(seconds=1),
            )
        )
        db.commit()

    regenerated = client.post(
        f"/chats/{chat_id}/messages/{assistant_id}/regenerate",
        json={"model": "fake:model"},
    )

    assert regenerated.status_code == 200
    assert "event: fin" in regenerated.text
    assert regenerated.text.count("event: token") == 1
    # Respuesta inicial, título del primer mensaje y regeneración.
    assert len(provider.calls) == 3
    assert all(
        "resultado anterior" not in message.content
        for message in provider.calls[-1]
    )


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
    assert events == ["aviso", "thinking", "token", "uso", "fin", "titulo"]
    aviso_data = response.text.splitlines()[1]
    assert '"tipo":"proveedor_omitido"' in aviso_data
    assert "Proveedor roto" in aviso_data


class RecordingProvider(FakeProvider):
    def __init__(self) -> None:
        self.calls: list[list] = []

    async def generate_stream(self, model, messages, *, num_ctx=None, think=None):
        self.calls.append(list(messages))
        async for chunk in super().generate_stream(model, messages):
            yield chunk


def _stream_with_history(
    client, chat_id: str, content: str, monkeypatch, provider: RecordingProvider
) -> list:
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    async def collect() -> list[str]:
        with client.app.state.testing_session() as db:
            user = db.scalar(select(User))
            return [
                event
                async for event in stream_chat(
                    db,
                    user,
                    db.get(Chat, chat_id),
                    ChatStreamRequest(content=content, model="fake:model"),
                    lambda: asyncio.sleep(0, result=False),
                )
            ]

    events = asyncio.run(collect())
    assert any(event.startswith("event: fin") for event in events)
    return provider.calls[0]


def test_long_history_is_truncated_keeping_the_newest_user_turn(
    client, monkeypatch
) -> None:
    user = _register(client)
    base = datetime.now(UTC)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Largo")
        db.add(chat)
        db.flush()
        db.add_all(
            [
                Message(
                    chat_id=chat.id,
                    role="user",
                    content="antiguo " + "a" * 200,
                    created_at=base,
                ),
                Message(
                    chat_id=chat.id,
                    role="assistant",
                    content="b" * 200,
                    created_at=base + timedelta(microseconds=1),
                ),
            ]
        )
        db.commit()
        chat_id = chat.id
    monkeypatch.setattr(
        "services.ChatService.get_settings",
        lambda: SimpleNamespace(history_max_chars=260),
    )
    provider = RecordingProvider()

    messages = _stream_with_history(
        client, chat_id, "pregunta final", monkeypatch, provider
    )

    contents = [message.content for message in messages]
    assert any("pregunta final" in content for content in contents)
    assert not any("antiguo " in content for content in contents)


def test_bounded_history_respects_budget_and_keeps_system_and_latest_user() -> None:
    bounded = _bounded_history(
        [
            ProviderMessage(role="system", content="instrucciones " + "s" * 300),
            ProviderMessage(role="user", content="consulta antigua"),
            ProviderMessage(role="assistant", content="respuesta " + "a" * 300),
            ProviderMessage(role="user", content="pregunta final " + "u" * 300),
        ],
        max_chars=120,
    )

    assert sum(
        len(message.role) + len(message.content) + 4 for message in bounded
    ) <= 120
    assert bounded[0].role == "system"
    assert bounded[-1].role == "user"
    assert bounded[-1].content.startswith("pregunta final")
    assert all("consulta antigua" not in message.content for message in bounded)


def test_bounded_history_keeps_tool_calls_with_all_results_or_drops_them() -> None:
    tool_call = ProviderToolCall(
        id="call-1", name="read_file", arguments='{"path":"readme.md"}'
    )
    history = [
        ProviderMessage(role="system", content="instrucciones"),
        ProviderMessage(role="user", content="lee el archivo"),
        ProviderMessage(
            role="assistant", content="", tool_calls=[tool_call]
        ),
        ProviderMessage(
            role="tool",
            content="contenido",
            name="read_file",
            tool_call_id="call-1",
        ),
        ProviderMessage(role="user", content="pregunta final"),
    ]

    bounded = _bounded_history(history, max_chars=1000)
    assert any(message.tool_calls for message in bounded)
    assert any(message.role == "tool" for message in bounded)

    truncated = _bounded_history(history, max_chars=80)
    assert all(not message.tool_calls for message in truncated)
    assert all(message.role != "tool" for message in truncated)
    assert truncated[-1].content == "pregunta final"


def test_clean_title_drops_label_quotes_and_extra_lines() -> None:
    assert _clean_title('Título: "Explicación de GraphQL".') == "Explicación de GraphQL"
    assert _clean_title("Título: Acceso a Engram\n\nExplicación") == "Acceso a Engram"
    assert _clean_title("   ") is None


def test_clean_title_cuts_on_a_word_boundary() -> None:
    title = _clean_title("una " * 40)

    assert title is not None
    assert len(title) <= 60
    assert title == ("una " * 40)[: len(title)]


def test_generate_title_sends_the_message_in_a_single_user_turn(monkeypatch) -> None:
    provider = RecordingProvider()
    monkeypatch.setattr(
        "services.ChatService.build_provider_registry",
        lambda db, user_id: ProviderRegistry([provider]),
    )

    asyncio.run(_generate_title(None, 1, "Explícame sobre GraphQL", "fake:model"))

    messages = provider.calls[0]
    assert len(messages) == 1
    assert messages[0].role == "user"
    assert "Explícame sobre GraphQL" in messages[0].content


def test_recent_tool_output_reaches_the_provider(client, monkeypatch) -> None:
    user = _register(client)
    base = datetime.now(UTC)
    with client.app.state.testing_session() as db:
        chat = Chat(user_id=user.id, title="Herramientas")
        db.add(chat)
        db.flush()
        db.add_all(
            [
                Message(
                    chat_id=chat.id,
                    role="user",
                    content="lee el archivo",
                    created_at=base,
                ),
                Message(
                    chat_id=chat.id,
                    role="assistant",
                    content="",
                    created_at=base + timedelta(microseconds=1),
                ),
                Message(
                    chat_id=chat.id,
                    role="tool",
                    content='{"content":"resultado-de-lectura"}',
                    metadata_json={"tool": "read_file", "tool_call_id": "call-1"},
                    created_at=base + timedelta(microseconds=2),
                ),
            ]
        )
        db.commit()
        chat_id = chat.id
    provider = RecordingProvider()

    messages = _stream_with_history(
        client, chat_id, "¿qué decía?", monkeypatch, provider
    )

    assert any("resultado-de-lectura" in message.content for message in messages)
    # Sin la llamada original, la respuesta de herramienta se pliega como sistema.
    assert all(message.role != "tool" for message in messages)


def test_search_documents_is_hidden_without_a_workspace() -> None:
    assert _effective_agent_tools(
        SimpleNamespace(workspace_id=None), ["search_documents", "read_file"]
    ) == ["read_file"]
    assert _effective_agent_tools(
        SimpleNamespace(workspace_id="workspace-1"), ["search_documents"]
    ) == ["search_documents"]


