from cryptography.fernet import Fernet, InvalidToken

from core.config.settings import get_settings


def _provider_key_cipher() -> Fernet:
    encryption_key = get_settings().provider_encryption_key
    if encryption_key is None or not encryption_key.get_secret_value():
        raise RuntimeError(
            "PROVIDER_ENCRYPTION_KEY es necesaria para guardar o leer API keys de proveedores"
        )

    return Fernet(encryption_key.get_secret_value().encode("ascii"))


def encrypt_provider_api_key(api_key: str) -> str:
    if not api_key:
        raise ValueError("La API key no puede estar vacía")

    return _provider_key_cipher().encrypt(api_key.encode("utf-8")).decode("ascii")


def decrypt_provider_api_key(encrypted_api_key: str) -> str:
    try:
        decrypted = _provider_key_cipher().decrypt(encrypted_api_key.encode("ascii"))
    except InvalidToken as error:
        raise ValueError("No se pudo descifrar la API key del proveedor") from error

    return decrypted.decode("utf-8")
