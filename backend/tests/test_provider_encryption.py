import pytest
from pydantic import SecretStr

from core.config.settings import Settings
from core.security import encryption


def test_provider_api_key_round_trips_without_plaintext_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key = encryption.Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(
        encryption,
        "get_settings",
        lambda: Settings(provider_encryption_key=SecretStr(key)),
    )

    encrypted_key = encryption.encrypt_provider_api_key("secret-provider-key")

    assert encrypted_key != "secret-provider-key"
    assert encryption.decrypt_provider_api_key(encrypted_key) == "secret-provider-key"


def test_provider_api_key_encryption_requires_a_master_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        encryption,
        "get_settings",
        lambda: Settings(provider_encryption_key=None),
    )

    with pytest.raises(RuntimeError, match="PROVIDER_ENCRYPTION_KEY"):
        encryption.encrypt_provider_api_key("secret-provider-key")
