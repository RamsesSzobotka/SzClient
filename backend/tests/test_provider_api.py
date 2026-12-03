import inspect

import pytest
from pydantic import SecretStr

from core.config.settings import Settings
from core.db.models import Provider
from core.security import encryption
from core.security.encryption import decrypt_provider_api_key
from providers.base import ProviderError
from providers.registry import build_provider_registry
from services import ChatService


@pytest.fixture
def provider_encryption(monkeypatch: pytest.MonkeyPatch) -> Settings:
    key = encryption.Fernet.generate_key().decode("ascii")
    settings = Settings(_env_file=None, provider_encryption_key=SecretStr(key))
    monkeypatch.setattr(encryption, "get_settings", lambda: settings)
    return settings


def _register(client, username: str) -> int:
    response = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": f"{username}@example.test",
            "password": "a-strong-password",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _create_provider(
    client, provider_type: str = "opencode_zen", api_key: str = "sk-secret"
):
    return client.post(
        "/providers",
        json={
            "provider_type": provider_type,
            "api_key": api_key,
        },
    )


def test_create_cloud_provider_encrypts_key_and_never_returns_it(
    client, provider_encryption: Settings
) -> None:
    user_id = _register(client, "alice")
    api_key = "sk-provider-secret-123"

    response = _create_provider(client, api_key=api_key)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "OpenCode Zen"
    assert body["provider_type"] == "opencode_zen"
    assert body["base_url"] == "https://opencode.ai/zen/v1"
    assert body["shared"] is False
    assert body["has_api_key"] is True
    assert body["status"] == "ready"
    assert "api_key" not in body
    assert "api_key_encrypted" not in body
    assert api_key not in response.text

    with client.app.state.testing_session() as db:
        provider = db.get(Provider, body["id"])
        assert provider is not None
        assert provider.owner_user_id == user_id
        assert provider.api_key_encrypted != api_key
        assert decrypt_provider_api_key(provider.api_key_encrypted) == api_key


def test_providers_are_private_and_require_ownership(client) -> None:
    _register(client, "alice")
    owner_cookies = dict(client.cookies)
    created = _create_provider(client)
    assert created.status_code == 201
    provider_id = created.json()["id"]

    _register(client, "bob")
    listed = client.get("/providers")
    assert listed.status_code == 200
    assert provider_id not in [provider["id"] for provider in listed.json()]
    assert client.patch(
        f"/providers/{provider_id}", json={"name": "Robado"}
    ).status_code == 404
    assert client.delete(f"/providers/{provider_id}").status_code == 404

    client.cookies.clear()
    client.cookies.update(owner_cookies)
    assert client.delete(f"/providers/{provider_id}").status_code == 204


def test_shared_ollama_is_listed_but_cannot_be_created_or_modified(
    client, provider_encryption: Settings
) -> None:
    assert client.get("/providers").status_code == 401
    _register(client, "alice")

    listed = client.get("/providers")
    assert listed.status_code == 200
    ollama = next(
        provider
        for provider in listed.json()
        if provider["provider_type"] == "ollama"
    )
    assert ollama["shared"] is True
    assert ollama["has_api_key"] is False
    assert ollama["id"] == "ollama"

    assert client.patch(
        f"/providers/{ollama['id']}", json={"name": "Otro"}
    ).status_code == 403
    assert client.delete(f"/providers/{ollama['id']}").status_code == 403

    rejected = client.post(
        "/providers",
        json={
            "name": "Ollama del usuario",
            "provider_type": "ollama",
            "base_url": "http://127.0.0.1:11434",
            "api_key": "irrelevant",
        },
    )
    assert rejected.status_code == 422


def test_incomplete_provider_is_listed_as_incomplete_without_breaking_list(
    client,
) -> None:
    user_id = _register(client, "alice")
    with client.app.state.testing_session() as db:
        db.add(
            Provider(
                owner_user_id=user_id,
                name="Proveedor roto",
                provider_type="opencode_zen",
                base_url=None,
                api_key_encrypted=None,
            )
        )
        db.commit()

    response = client.get("/providers")

    assert response.status_code == 200
    by_name = {provider["name"]: provider for provider in response.json()}
    assert by_name["Proveedor roto"]["status"] == "incomplete"
    assert by_name["Proveedor roto"]["has_api_key"] is False
    assert by_name["Proveedor roto"]["warning"]
    assert "Ollama local" in by_name


def test_updating_provider_is_reflected_in_registry_without_restart(
    client, provider_encryption: Settings
) -> None:
    user_id = _register(client, "alice")
    created = _create_provider(client, api_key="old-key")
    provider_id = created.json()["id"]

    response = client.patch(
        f"/providers/{provider_id}",
        json={
            "name": "OpenAI nuevo",
            "base_url": "https://proxy.test/v1/",
            "api_key": "new-key",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "OpenAI nuevo"
    assert body["base_url"] == "https://proxy.test/v1"
    assert body["has_api_key"] is True
    assert "new-key" not in response.text

    with client.app.state.testing_session() as db:
        provider = db.get(Provider, provider_id)
        assert provider is not None
        assert decrypt_provider_api_key(provider.api_key_encrypted) == "new-key"
        registry = build_provider_registry(db, user_id, Settings(_env_file=None))
        resolved, _ = registry.resolve(f"{provider_id}:some-model")
        assert resolved.base_url == "https://proxy.test/v1"
        assert resolved.api_key == "new-key"

    disabled = client.patch(f"/providers/{provider_id}", json={"enabled": False})
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    with client.app.state.testing_session() as db:
        registry = build_provider_registry(db, user_id, Settings(_env_file=None))
        with pytest.raises(ProviderError):
            registry.resolve(f"{provider_id}:some-model")


def test_provider_creation_only_accepts_supported_providers_and_sets_nvidia_url(
    client, provider_encryption: Settings
) -> None:
    _register(client, "alice")

    nvidia = _create_provider(client, provider_type="nvidia", api_key="nv-secret")

    assert nvidia.status_code == 201
    body = nvidia.json()
    assert body["name"] == "NVIDIA"
    assert body["provider_type"] == "nvidia"
    assert body["base_url"] == "https://integrate.api.nvidia.com/v1"
    assert body["has_api_key"] is True
    assert "nv-secret" not in nvidia.text

    unsupported = client.post(
        "/providers",
        json={"provider_type": "openai_compatible", "api_key": "any-key"},
    )
    assert unsupported.status_code == 422
    custom_url = client.post(
        "/providers",
        json={
            "provider_type": "nvidia",
            "api_key": "another-key",
            "base_url": "https://custom.example/v1",
        },
    )
    assert custom_url.status_code == 422


def test_models_endpoint_returns_502_when_provider_fails(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client, "alice")

    async def failing_models(db, user_id: int):
        raise ProviderError("No se pudieron consultar los modelos del proveedor.")

    monkeypatch.setattr(
        "controllers.ProviderController.list_available_models", failing_models
    )

    response = client.get("/models")

    assert response.status_code == 502
    assert "No se pudieron consultar los modelos" in response.json()["detail"]


def test_chat_service_no_longer_depends_on_http_framework() -> None:
    source = inspect.getsource(ChatService)
    assert "fastapi" not in source
    assert "is_disconnected" in inspect.signature(ChatService.stream_chat).parameters
