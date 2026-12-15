import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from core.config.settings import Settings
from core.db.base import Base
from core.db.database import create_sqlite_engine
from core.db.models import Provider, User
from core.security import encryption
from providers.base import (
    ModelProvider,
    ProviderError,
    ProviderMessage,
    ProviderModel,
    ProviderToolCall,
)
from providers.ollama_provider import OllamaProvider
from providers.openai_compatible import OpenAICompatibleProvider
from providers.registry import ProviderRegistry, build_provider_registry


def test_ollama_lists_models_as_local() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"models": [{"name": "luna:latest"}]},
        )
    )
    provider = OllamaProvider("http://ollama.test", transport=transport)

    models = asyncio.run(provider.list_models())

    assert models[0].id == "ollama:luna:latest"
    assert models[0].provider_type == "local"


def test_model_catalog_includes_provider_context_length_when_available() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "luna:latest"}]},
            )
        return httpx.Response(
            200,
            json={
                "model_info": {"llama.context_length": 32768},
                "parameters": "num_ctx 8192\ntemperature 0.6",
            },
        )

    registry = ProviderRegistry(
        [
            OllamaProvider(
                "http://ollama.test",
                transport=httpx.MockTransport(handle),
            )
        ]
    )

    models = asyncio.run(registry.list_models())

    assert models[0].context_length == 32768
    assert models[0].num_ctx == 8192


def test_provider_registry_keeps_models_when_one_provider_fails() -> None:
    class FailingProvider(ModelProvider):
        provider_id = "broken"
        provider_type = "local"

        async def list_models(self) -> list[ProviderModel]:
            raise ProviderError("Ollama no está disponible")

        def generate_stream(self, *args, **kwargs):
            raise NotImplementedError

        async def embed(self, model, inputs):
            raise NotImplementedError

    class WorkingProvider(ModelProvider):
        provider_id = "good"
        provider_type = "cloud"

        async def list_models(self) -> list[ProviderModel]:
            return [
                ProviderModel(
                    id="good:model",
                    provider_id="good",
                    provider_type="cloud",
                    model="model",
                )
            ]

        def generate_stream(self, *args, **kwargs):
            raise NotImplementedError

        async def embed(self, model, inputs):
            raise NotImplementedError

    registry = ProviderRegistry([FailingProvider(), WorkingProvider()])

    models = asyncio.run(registry.list_models())

    assert [model.id for model in models] == ["good:model"]


def test_ollama_embeddings_use_normalized_response() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2]]})

    provider = OllamaProvider(
        "http://ollama.test",
        transport=httpx.MockTransport(handle),
    )

    embeddings = asyncio.run(provider.embed("nomic-embed-text", ["hello"]))

    assert embeddings == [[0.1, 0.2]]
    assert json.loads(requests[0].content)["input"] == ["hello"]


def test_ollama_streams_thinking_and_tokens_separately_with_num_ctx() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        events = [
            {"message": {"thinking": "reason"}},
            {"message": {"content": "answer"}},
            {"done": True, "prompt_eval_count": 8, "eval_count": 2},
        ]
        body = "".join(json.dumps(event) + "\n" for event in events)
        return httpx.Response(200, text=body)

    provider = OllamaProvider(
        "http://ollama.test",
        transport=httpx.MockTransport(handle),
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "luna:latest",
                [ProviderMessage(role="user", content="hello")],
                num_ctx=4096,
                think=True,
            )
        ]

    chunks = asyncio.run(collect())

    assert [(chunk.kind, chunk.content) for chunk in chunks] == [
        ("thinking", "reason"),
        ("token", "answer"),
        ("usage", ""),
    ]
    assert (chunks[-1].prompt_tokens, chunks[-1].completion_tokens) == (8, 2)
    assert json.loads(requests[0].content)["options"] == {"num_ctx": 4096}
    assert json.loads(requests[0].content)["think"] is True


def test_openai_compatible_stream_separates_reasoning_without_exposing_key() -> None:
    api_key = "private-test-key"
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        payload = [
            {"choices": [{"delta": {"reasoning_content": "reason"}}]},
            {"choices": [{"delta": {"content": "answer"}}]},
            {
                "choices": [],
                "usage": {"prompt_tokens": 9, "completion_tokens": 4},
            },
        ]
        body = "".join(f"data: {json.dumps(item)}\n\n" for item in payload)
        body += "data: [DONE]\n\n"
        return httpx.Response(200, text=body)

    provider = OpenAICompatibleProvider(
        "opencode_zen",
        "https://cloud.test/v1",
        api_key,
        transport=httpx.MockTransport(handle),
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "cloud-model",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    chunks = asyncio.run(collect())

    assert [(chunk.kind, chunk.content) for chunk in chunks] == [
        ("thinking", "reason"),
        ("token", "answer"),
        ("usage", ""),
    ]
    assert (chunks[-1].prompt_tokens, chunks[-1].completion_tokens) == (9, 4)
    assert requests[0].headers["authorization"] == f"Bearer {api_key}"
    assert api_key not in repr(chunks)


def test_openai_compatible_lists_cloud_models() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={"data": [{"id": "cloud-model"}]},
        )
    )
    provider = OpenAICompatibleProvider(
        "opencode_zen",
        "https://cloud.test/v1",
        "private-test-key",
        transport=transport,
    )

    models = asyncio.run(provider.list_models())

    assert models[0].id == "opencode_zen:cloud-model"
    assert models[0].provider_type == "cloud"


def test_openai_compatible_embeddings_are_returned_in_input_order() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": [0.2]},
                    {"index": 0, "embedding": [0.1]},
                ]
            },
        )
    )
    provider = OpenAICompatibleProvider(
        "opencode_zen",
        "https://cloud.test/v1",
        "private-test-key",
        transport=transport,
    )

    embeddings = asyncio.run(
        provider.embed("embedding-model", ["first", "second"])
    )

    assert embeddings == [[0.1], [0.2]]


def test_openai_compatible_ignores_ollama_only_options() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        body = (
            'data: {"choices":[{"delta":{"content":"answer"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=body)

    provider = OpenAICompatibleProvider(
        "opencode_zen",
        "https://cloud.test/v1",
        "private-test-key",
        transport=httpx.MockTransport(handle),
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "cloud-model",
                [ProviderMessage(role="user", content="hello")],
                num_ctx=8192,
                think=True,
            )
        ]

    chunks = asyncio.run(collect())

    assert [(chunk.kind, chunk.content) for chunk in chunks] == [("token", "answer")]
    payload = json.loads(requests[0].content)
    assert "options" not in payload
    assert "think" not in payload


def test_openai_compatible_streams_tool_call_deltas_and_round_trip_messages() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        events = [
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "call-1",
                                    "type": "function",
                                    "function": {
                                        "name": "read_file",
                                        "arguments": '{"path":',
                                    },
                                }
                            ]
                        }
                    }
                ]
            },
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "function": {"arguments": '"README.md"}'},
                                }
                            ]
                        }
                    }
                ]
            },
        ]
        body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        body += "data: [DONE]\n\n"
        return httpx.Response(200, text=body)

    provider = OpenAICompatibleProvider(
        "cloud",
        "https://cloud.test/v1",
        "test-key",
        transport=httpx.MockTransport(handle),
    )
    tools = [
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read a file.",
                "parameters": {"type": "object"},
            },
        }
    ]

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "model",
                [
                    ProviderMessage(
                        role="assistant",
                        content="",
                        tool_calls=[
                            ProviderToolCall(
                                id="call-0",
                                name="read_file",
                                arguments='{"path":"README.md"}',
                            )
                        ],
                    ),
                    ProviderMessage(
                        role="tool",
                        content='{"content":"ok"}',
                        name="read_file",
                        tool_call_id="call-0",
                    ),
                ],
                tools=tools,
            )
        ]

    chunks = asyncio.run(collect())

    assert [
        (chunk.tool_call_id, chunk.tool_name, chunk.content) for chunk in chunks
    ] == [
        ("call-1", "read_file", '{"path":'),
        (None, None, '"README.md"}'),
    ]
    payload = json.loads(requests[0].content)
    assert payload["tools"] == tools
    assert payload["messages"][0]["tool_calls"][0]["id"] == "call-0"
    assert payload["messages"][1]["tool_call_id"] == "call-0"


def test_ollama_streams_tool_calls() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            text=(
                json.dumps(
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "read_file",
                                        "arguments": {"path": "README.md"},
                                    }
                                }
                            ]
                        }
                    }
                )
                + "\n"
            ),
        )

    provider = OllamaProvider(
        "http://ollama.test",
        transport=httpx.MockTransport(handle),
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "luna:latest",
                [ProviderMessage(role="user", content="Read the README.")],
                tools=[
                    {
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "description": "Read a file.",
                            "parameters": {"type": "object"},
                        },
                    }
                ],
            )
        ]

    chunks = asyncio.run(collect())

    assert len(chunks) == 1
    assert chunks[0].kind == "tool_call"
    assert chunks[0].tool_name == "read_file"
    assert json.loads(chunks[0].content) == {"path": "README.md"}
    assert (
        json.loads(requests[0].content)["tools"][0]["function"]["name"]
        == "read_file"
    )


def test_openai_compatible_errors_do_not_include_response_body() -> None:
    api_key = "private-test-key"
    transport = httpx.MockTransport(
        lambda request: httpx.Response(401, text=f"invalid {api_key}")
    )
    provider = OpenAICompatibleProvider(
        "opencode_zen",
        "https://cloud.test/v1",
        api_key,
        transport=transport,
    )

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.list_models())

    assert api_key not in str(error.value)
    assert "HTTP 401" in str(error.value)


def test_nvidia_rate_limit_error_explains_retry_without_exposing_body() -> None:
    api_key = "private-test-key"
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            429,
            text=f"rate limit for {api_key}",
            headers={"Retry-After": "30"},
        )
    )
    provider = OpenAICompatibleProvider(
        "nvidia-provider",
        "https://cloud.test/v1",
        api_key,
        transport=transport,
        provider_name="NVIDIA",
    )

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.list_models())

    assert "NVIDIA" in str(error.value)
    assert "HTTP 429" in str(error.value)
    assert "30 segundos" in str(error.value)
    assert "cuota" in str(error.value)
    assert api_key not in str(error.value)
    assert "rate limit" not in str(error.value)


def test_nvidia_chat_rate_limit_error_explains_retry() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(429, headers={"Retry-After": "15"})
    )
    provider = OpenAICompatibleProvider(
        "nvidia-provider",
        "https://cloud.test/v1",
        "private-test-key",
        transport=transport,
        provider_name="NVIDIA",
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "meta/model",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    with pytest.raises(ProviderError) as error:
        asyncio.run(collect())

    assert "NVIDIA respondió con HTTP 429 al generar texto." in str(error.value)
    assert "15 segundos" in str(error.value)


def test_stream_http_error_surfaces_provider_detail_without_leaking_key() -> None:
    api_key = "private-test-key"
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            400,
            json={"error": {"message": f"image input not supported for {api_key}"}},
        )
    )
    provider = OpenAICompatibleProvider(
        "nvidia-provider",
        "https://cloud.test/v1",
        api_key,
        transport=transport,
        provider_name="NVIDIA",
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "meta/model",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    with pytest.raises(ProviderError) as error:
        asyncio.run(collect())

    message = str(error.value)
    assert "HTTP 400" in message
    assert "image input not supported" in message
    assert api_key not in message
    assert "[oculta]" in message


def test_stream_sse_error_event_is_reported_as_provider_error() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text='data: {"error":{"message":"invalid image payload"}}\n\ndata: [DONE]\n\n',
            headers={"Content-Type": "text/event-stream"},
        )
    )
    provider = OpenAICompatibleProvider(
        "nvidia-provider",
        "https://cloud.test/v1",
        "private-test-key",
        transport=transport,
        provider_name="NVIDIA",
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "meta/model",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    with pytest.raises(ProviderError) as error:
        asyncio.run(collect())

    assert "NVIDIA rechazó la solicitud: invalid image payload" in str(error.value)


def test_stream_timeout_explains_elapsed_time_and_alternative() -> None:
    def raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    transport = httpx.MockTransport(raise_timeout)
    provider = OpenAICompatibleProvider(
        "nvidia-provider",
        "https://cloud.test/v1",
        "private-test-key",
        timeout=5,
        transport=transport,
        provider_name="NVIDIA",
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "meta/model",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    with pytest.raises(ProviderError) as error:
        asyncio.run(collect())

    message = str(error.value)
    assert "NVIDIA tardó más de 5 s en responder." in message
    assert "otro modelo" in message


def test_stream_without_content_or_tool_calls_is_an_error() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text="data: [DONE]\n\n",
            headers={"Content-Type": "text/event-stream"},
        )
    )
    provider = OpenAICompatibleProvider(
        "nvidia-provider",
        "https://cloud.test/v1",
        "private-test-key",
        transport=transport,
        provider_name="NVIDIA",
    )

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "meta/model",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    with pytest.raises(ProviderError) as error:
        asyncio.run(collect())

    assert "NVIDIA no devolvió ninguna respuesta." in str(error.value)


def test_ollama_stream_error_event_surfaces_detail() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            text='{"error":"model requires a vision projector"}\n',
        )
    )
    provider = OllamaProvider("http://ollama.test", transport=transport)

    async def collect():
        return [
            chunk
            async for chunk in provider.generate_stream(
                "luna:latest",
                [ProviderMessage(role="user", content="hello")],
            )
        ]

    with pytest.raises(ProviderError) as error:
        asyncio.run(collect())

    assert "Ollama no pudo generar la respuesta: model requires a vision projector" in str(
        error.value
    )


def test_provider_registry_loads_only_authenticated_users_encrypted_providers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_sqlite_engine("sqlite://")
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    encryption_key = encryption.Fernet.generate_key().decode("ascii")
    settings = Settings(
        _env_file=None,
        provider_encryption_key=SecretStr(encryption_key),
    )
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)
    api_key = "temporary-provider-test-key"

    with test_sessions() as db:
        owner = User(
            username="ramses",
            email="ramses@example.test",
            password_hash="test-hash",
        )
        other_user = User(
            username="other",
            email="other@example.test",
            password_hash="test-hash",
        )
        db.add_all([owner, other_user])
        db.flush()
        shared_ollama = Provider(
            name="Ollama",
            provider_type="ollama",
            owner_user_id=None,
            base_url="http://ollama.test",
        )
        owner_provider = Provider(
            owner_user_id=owner.id,
            name="OpenCode Zen",
            provider_type="opencode_zen",
            base_url="https://cloud.test/v1",
            api_key_encrypted=encryption.encrypt_provider_api_key(api_key),
        )
        other_provider = Provider(
            owner_user_id=other_user.id,
            name="Other cloud",
            provider_type="opencode_zen",
            base_url="https://other.test/v1",
            api_key_encrypted=encryption.encrypt_provider_api_key("other-key"),
        )
        db.add_all([shared_ollama, owner_provider, other_provider])
        db.commit()
        db.refresh(owner_provider)
        db.refresh(shared_ollama)

        registry = build_provider_registry(db, owner.id, settings)
        cloud_provider, model_name = registry.resolve(
            f"{owner_provider.id}:cloud-model"
        )
        ollama_provider, _ = registry.resolve(f"{shared_ollama.id}:Luna:latest")

        assert model_name == "cloud-model"
        assert isinstance(cloud_provider, OpenAICompatibleProvider)
        assert cloud_provider.api_key == api_key
        assert isinstance(ollama_provider, OllamaProvider)
        with pytest.raises(ProviderError, match="no está configurado"):
            registry.resolve(f"{other_provider.id}:secret-model")
        stored_key = db.scalar(
            select(Provider.api_key_encrypted).where(Provider.id == owner_provider.id)
        )
        assert stored_key != api_key

    engine.dispose()


def test_provider_registry_skips_invalid_provider_instead_of_failing() -> None:
    engine = create_sqlite_engine("sqlite://")
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with test_sessions() as db:
        owner = User(
            username="ramses",
            email="ramses@example.test",
            password_hash="test-hash",
        )
        db.add(owner)
        db.flush()
        db.add(
            Provider(
                owner_user_id=owner.id,
                name="Proveedor roto",
                provider_type="openai_compatible",
                base_url=None,
                api_key_encrypted=None,
            )
        )
        db.commit()

        registry = build_provider_registry(db, owner.id, Settings(_env_file=None))

        provider, model = registry.resolve("ollama:luna:latest")
        assert isinstance(provider, OllamaProvider)
        assert model == "luna:latest"
        assert [skipped.name for skipped in registry.skipped_providers] == [
            "Proveedor roto"
        ]
        assert registry.skipped_providers[0].reason

    engine.dispose()
