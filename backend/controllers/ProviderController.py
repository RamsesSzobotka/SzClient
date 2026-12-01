from sqlalchemy.orm import Session

from providers.base import ProviderModel
from services.ProviderService import list_available_models


async def get_available_models(db: Session, user_id: int) -> list[ProviderModel]:
    return await list_available_models(db, user_id)
