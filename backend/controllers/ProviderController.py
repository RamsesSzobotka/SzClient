from typing import NoReturn

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from core.db.models import Provider
from models.ProviderModel import (
    ProviderCreateRequest,
    ProviderModelResponse,
    ProviderResponse,
    ProviderUpdateRequest,
)
from providers.base import ProviderError, ProviderModel
from services.ProviderService import (
    ProviderConflictError,
    ProviderNotFoundError,
    ProviderSharedError,
    ProviderValidationError,
    list_available_models,
)
from services.ProviderService import create_provider as create_provider_record
from services.ProviderService import delete_provider as delete_provider_record
from services.ProviderService import list_providers as list_provider_records
from services.ProviderService import update_provider as update_provider_record


def _raise_provider_error(error: Exception) -> NoReturn:
    if isinstance(error, ProviderNotFoundError):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, ProviderSharedError):
        raise HTTPException(status_code=403, detail=str(error)) from error
    if isinstance(error, ProviderConflictError):
        raise HTTPException(status_code=409, detail=str(error)) from error
    if isinstance(error, ProviderValidationError):
        raise HTTPException(status_code=422, detail=str(error)) from error
    if isinstance(error, RuntimeError):
        # Falta la clave maestra de cifrado: es un problema de configuración.
        raise HTTPException(status_code=500, detail=str(error)) from error
    raise error


def _serialize_provider(provider: Provider) -> ProviderResponse:
    shared = provider.owner_user_id is None
    has_api_key = bool(provider.api_key_encrypted)
    warning: str | None = None
    if not provider.enabled:
        provider_status = "disabled"
        warning = "El proveedor está deshabilitado."
    elif provider.provider_type != "ollama" and (
        not provider.base_url or not has_api_key
    ):
        provider_status = "incomplete"
        warning = "Falta la URL base o la API key configurada."
    else:
        provider_status = "ready"
    return ProviderResponse(
        id=provider.id,
        name=provider.name,
        provider_type=provider.provider_type,
        base_url=provider.base_url,
        enabled=provider.enabled,
        shared=shared,
        has_api_key=has_api_key,
        status=provider_status,
        warning=warning,
    )


def list_providers(db: Session, user_id: int) -> list[ProviderResponse]:
    return [
        _serialize_provider(provider)
        for provider in list_provider_records(db, user_id)
    ]


def create_provider(
    db: Session, user_id: int, payload: ProviderCreateRequest
) -> ProviderResponse:
    try:
        provider = create_provider_record(
            db,
            user_id,
            payload.provider_type,
            payload.api_key.get_secret_value(),
        )
    except (
        ProviderNotFoundError,
        ProviderSharedError,
        ProviderConflictError,
        ProviderValidationError,
        RuntimeError,
    ) as error:
        _raise_provider_error(error)
    return _serialize_provider(provider)


def update_provider(
    db: Session, user_id: int, provider_id: str, payload: ProviderUpdateRequest
) -> ProviderResponse:
    fields = payload.model_dump(exclude_unset=True)
    api_key = payload.api_key.get_secret_value() if payload.api_key is not None else None
    try:
        provider = update_provider_record(
            db,
            user_id,
            provider_id,
            name=payload.name if "name" in fields else None,
            base_url=payload.base_url if "base_url" in fields else None,
            api_key=api_key,
            enabled=payload.enabled if "enabled" in fields else None,
        )
    except (
        ProviderNotFoundError,
        ProviderSharedError,
        ProviderConflictError,
        ProviderValidationError,
        RuntimeError,
    ) as error:
        _raise_provider_error(error)
    return _serialize_provider(provider)


def delete_provider(db: Session, user_id: int, provider_id: str) -> None:
    try:
        delete_provider_record(db, user_id, provider_id)
    except (
        ProviderNotFoundError,
        ProviderSharedError,
        ProviderConflictError,
        ProviderValidationError,
    ) as error:
        _raise_provider_error(error)


def _serialize_model(model: ProviderModel) -> ProviderModelResponse:
    return ProviderModelResponse(
        id=model.id,
        provider_id=model.provider_id,
        provider_type=model.provider_type,
        model=model.model,
        provider_name=model.provider_name,
        context_length=model.context_length,
        num_ctx=model.num_ctx,
        capabilities=sorted(model.capabilities),
    )


async def get_available_models(
    db: Session, user_id: int
) -> list[ProviderModelResponse]:
    try:
        models = await list_available_models(db, user_id)
    except ProviderError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(error)
        ) from error
    return [_serialize_model(model) for model in models]
