import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config.settings import Settings, get_settings
from core.db.models import Provider
from core.security.encryption import decrypt_provider_api_key
from providers.base import ModelProvider, ProviderError, ProviderModel
from providers.ollama_provider import OllamaProvider
from providers.openai_compatible import OpenAICompatibleProvider


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SkippedProvider:
    name: str
    reason: str


class ProviderRegistry:
    def __init__(
        self,
        providers: Sequence[ModelProvider],
        skipped_providers: Sequence[SkippedProvider] = (),
    ) -> None:
        self._providers = {provider.provider_id: provider for provider in providers}
        self.skipped_providers = list(skipped_providers)

    def resolve(self, model_id: str) -> tuple[ModelProvider, str]:
        provider_id, separator, model = model_id.partition(":")
        if not separator or not model:
            raise ProviderError("El identificador del modelo debe incluir proveedor y modelo.")
        provider = self._providers.get(provider_id)
        if provider is None:
            raise ProviderError(f"El proveedor '{provider_id}' no está configurado.")
        return provider, model

    async def list_models(self) -> list[ProviderModel]:
        models: list[ProviderModel] = []
        for provider in self._providers.values():
            try:
                provider_models = await provider.list_models()
            except ProviderError as error:
                logger.warning(
                    "Skipping models for provider %s: %s",
                    provider.provider_id,
                    error,
                )
                continue
            for model in provider_models:
                context_length = model.context_length
                num_ctx = model.num_ctx
                if context_length is None or num_ctx is None:
                    try:
                        discovered_context, discovered_num_ctx = (
                            await provider.get_model_context(model.model)
                        )
                    except ProviderError as error:
                        logger.warning(
                            "Could not retrieve context settings for model %s: %s",
                            model.id,
                            error,
                        )
                    else:
                        if context_length is None:
                            context_length = discovered_context
                        if num_ctx is None:
                            num_ctx = discovered_num_ctx
                models.append(
                    replace(model, context_length=context_length, num_ctx=num_ctx)
                )
        return models


def build_provider_registry(
    db: Session,
    user_id: int,
    settings: Settings | None = None,
) -> ProviderRegistry:
    active_settings = settings or get_settings()
    shared_ollama = db.scalar(
        select(Provider).where(
            Provider.provider_type == "ollama",
            Provider.owner_user_id.is_(None),
            Provider.enabled.is_(True),
        )
    )
    providers: list[ModelProvider] = [
        OllamaProvider(
            active_settings.ollama_base_url,
            timeout=active_settings.ollama_timeout,
            provider_id=shared_ollama.id if shared_ollama is not None else "ollama",
        )
    ]
    skipped_providers: list[SkippedProvider] = []
    user_providers = db.scalars(
        select(Provider).where(
            Provider.owner_user_id == user_id,
            Provider.enabled.is_(True),
            Provider.provider_type != "ollama",
        )
    ).all()
    for configured_provider in user_providers:
        if not configured_provider.base_url or not configured_provider.api_key_encrypted:
            logger.warning(
                "Skipping provider %s: missing base URL or API key",
                configured_provider.name,
            )
            skipped_providers.append(
                SkippedProvider(
                    configured_provider.name,
                    "configuración incompleta (falta la URL o las credenciales)",
                )
            )
            continue
        try:
            api_key = decrypt_provider_api_key(configured_provider.api_key_encrypted)
        except (RuntimeError, ValueError):
            logger.warning(
                "Skipping provider %s: could not decrypt credentials",
                configured_provider.name,
            )
            skipped_providers.append(
                SkippedProvider(
                    configured_provider.name,
                    "no se pudieron leer las credenciales",
                )
            )
            continue
        providers.append(
            OpenAICompatibleProvider(
                configured_provider.id,
                configured_provider.base_url,
                api_key,
                timeout=active_settings.cloud_provider_timeout,
                provider_name=configured_provider.name,
            )
        )
    return ProviderRegistry(providers, skipped_providers)
