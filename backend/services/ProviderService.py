from sqlalchemy.orm import Session

from providers.base import ProviderModel
from providers.registry import build_provider_registry


async def list_available_models(db: Session, user_id: int) -> list[ProviderModel]:
    return await build_provider_registry(db, user_id).list_models()
