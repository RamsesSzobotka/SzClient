from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from controllers.ProviderController import (
    create_provider,
    delete_provider,
    list_providers,
    update_provider,
)
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.ProviderModel import (
    ProviderCreateRequest,
    ProviderResponse,
    ProviderUpdateRequest,
)


router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=list[ProviderResponse])
def list_providers_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProviderResponse]:
    return list_providers(db, user.id)


@router.post(
    "", response_model=ProviderResponse, status_code=status.HTTP_201_CREATED
)
def create_provider_endpoint(
    payload: ProviderCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProviderResponse:
    return create_provider(db, user.id, payload)


@router.patch("/{provider_id}", response_model=ProviderResponse)
def update_provider_endpoint(
    provider_id: str,
    payload: ProviderUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProviderResponse:
    return update_provider(db, user.id, provider_id, payload)


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_provider_endpoint(
    provider_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_provider(db, user.id, provider_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
