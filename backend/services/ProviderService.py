from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.config.settings import Settings, get_settings
from core.db.models import Provider
from core.security.encryption import encrypt_provider_api_key
from providers.base import ProviderModel
from providers.registry import build_provider_registry

SHARED_OLLAMA_ID = "ollama"
SUPPORTED_CLOUD_PROVIDERS = {
    "opencode_zen": {
        "name": "OpenCode Zen",
    },
    "nvidia": {
        "name": "NVIDIA",
    },
    "ollama_cloud": {
        "name": "Ollama Cloud",
    },
}


class ProviderNotFoundError(Exception):
    pass


class ProviderSharedError(Exception):
    pass


class ProviderValidationError(Exception):
    pass


class ProviderConflictError(Exception):
    pass


async def list_available_models(db: Session, user_id: int) -> list[ProviderModel]:
    return await build_provider_registry(db, user_id).list_models()


def _shared_ollama(db: Session, settings: Settings) -> Provider:
    shared = db.scalar(
        select(Provider).where(
            Provider.provider_type == "ollama",
            Provider.owner_user_id.is_(None),
        )
    )
    if shared is not None:
        return shared
    # El registry siempre expone Ollama con este id aunque no haya fila propia.
    return Provider(
        id=SHARED_OLLAMA_ID,
        name="Ollama local",
        provider_type="ollama",
        base_url=settings.ollama_base_url,
        enabled=True,
    )


def list_providers(db: Session, user_id: int) -> list[Provider]:
    settings = get_settings()
    user_providers = db.scalars(
        select(Provider)
        .where(Provider.owner_user_id == user_id)
        .order_by(Provider.name, Provider.id)
    ).all()
    return [_shared_ollama(db, settings), *user_providers]


def _get_owned_provider(db: Session, provider_id: str, user_id: int) -> Provider:
    if provider_id == SHARED_OLLAMA_ID:
        raise ProviderSharedError(
            "El proveedor local compartido no se puede modificar."
        )
    provider = db.get(Provider, provider_id)
    if provider is None:
        raise ProviderNotFoundError("No se encontró el proveedor.")
    if provider.owner_user_id is None:
        raise ProviderSharedError(
            "El proveedor local compartido no se puede modificar."
        )
    if provider.owner_user_id != user_id:
        raise ProviderNotFoundError("No se encontró el proveedor.")
    return provider


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ProviderConflictError(
            "Ya existe un proveedor con ese nombre."
        ) from error


def create_provider(
    db: Session,
    user_id: int,
    provider_type: str,
    api_key: str,
) -> Provider:
    configuration = SUPPORTED_CLOUD_PROVIDERS.get(provider_type)
    if configuration is None:
        raise ProviderValidationError("El proveedor solicitado no está permitido.")
    if not api_key:
        raise ProviderValidationError("La API key es obligatoria.")
    settings = get_settings()
    base_urls = {
        "opencode_zen": settings.opencode_zen_base_url,
        "nvidia": settings.nvidia_base_url,
        "ollama_cloud": settings.ollama_cloud_base_url,
    }
    base_url = base_urls[provider_type]
    provider = Provider(
        owner_user_id=user_id,
        name=configuration["name"],
        provider_type=provider_type,
        base_url=base_url,
        api_key_encrypted=encrypt_provider_api_key(api_key),
    )
    db.add(provider)
    _commit(db)
    db.refresh(provider)
    return provider


def update_provider(
    db: Session,
    user_id: int,
    provider_id: str,
    *,
    name: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    enabled: bool | None = None,
) -> Provider:
    provider = _get_owned_provider(db, provider_id, user_id)
    if name is not None:
        if not name.strip():
            raise ProviderValidationError(
                "El nombre del proveedor no puede estar vacío."
            )
        provider.name = name.strip()
    if base_url is not None:
        provider.base_url = base_url
    if api_key is not None:
        if not api_key:
            raise ProviderValidationError("La API key no puede estar vacía.")
        provider.api_key_encrypted = encrypt_provider_api_key(api_key)
    if enabled is not None:
        provider.enabled = enabled
    _commit(db)
    db.refresh(provider)
    return provider


def delete_provider(db: Session, user_id: int, provider_id: str) -> None:
    provider = _get_owned_provider(db, provider_id, user_id)
    db.delete(provider)
    _commit(db)
