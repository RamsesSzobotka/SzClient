from providers.base import ProviderModel


def test_model_catalog_is_authenticated_and_does_not_expose_secrets(
    client, monkeypatch
) -> None:
    from routes import ModelRoutes

    async def fake_models(db, user_id: int) -> list[ProviderModel]:
        return _models()

    monkeypatch.setattr(ModelRoutes, "get_available_models", fake_models)

    assert client.get("/models").status_code == 401
    response = client.post(
        "/auth/register",
        json={
            "username": "model-user",
            "email": "model-user@example.test",
            "password": "a-strong-password",
        },
    )

    assert response.status_code == 201
    response = client.get("/models")

    assert response.status_code == 200
    assert [(model["id"], model["provider_type"]) for model in response.json()] == [
        ("ollama-provider-id:luna:latest", "local"),
        ("cloud-provider-id:cloud-model", "cloud"),
    ]
    assert "private-test-key" not in response.text


def _models() -> list[ProviderModel]:
    return [
        ProviderModel(
            id="ollama-provider-id:luna:latest",
            provider_id="ollama-provider-id",
            provider_type="local",
            model="luna:latest",
            provider_name="Ollama",
            capabilities=frozenset({"chat", "num_ctx", "embeddings"}),
        ),
        ProviderModel(
            id="cloud-provider-id:cloud-model",
            provider_id="cloud-provider-id",
            provider_type="cloud",
            model="cloud-model",
            provider_name="OpenCode Zen",
            capabilities=frozenset({"chat", "embeddings"}),
        ),
    ]
