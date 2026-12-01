from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from controllers.ProviderController import get_available_models
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.ProviderModel import ProviderModelResponse
from providers.base import ProviderError


router = APIRouter(
    prefix="/models",
    tags=["models"],
)


@router.get("", response_model=list[ProviderModelResponse])
async def list_models_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProviderModelResponse]:
    try:
        models = await get_available_models(db, user.id)
    except ProviderError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return [
        ProviderModelResponse(
            id=model.id,
            provider_id=model.provider_id,
            provider_type=model.provider_type,
            model=model.model,
            provider_name=model.provider_name,
            context_length=model.context_length,
            capabilities=sorted(model.capabilities),
        )
        for model in models
    ]
