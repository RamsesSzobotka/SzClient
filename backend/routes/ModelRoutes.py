from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from controllers.ProviderController import get_available_models
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.ProviderModel import ProviderModelResponse


router = APIRouter(
    prefix="/models",
    tags=["models"],
)


@router.get("", response_model=list[ProviderModelResponse])
async def list_models_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProviderModelResponse]:
    return await get_available_models(db, user.id)
