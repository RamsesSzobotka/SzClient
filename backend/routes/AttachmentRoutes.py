from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from controllers.AttachmentController import (
    delete_all_attachments,
    delete_attachment,
    get_attachment,
    list_attachments,
    reuse_attachment,
    upload_attachment,
)
from core.db.database import get_db
from core.db.models import User
from core.security.auth import get_current_user
from models.AttachmentModel import AttachmentResponse

router = APIRouter(prefix="/attachments", tags=["attachments"])


@router.post("", response_model=AttachmentResponse, status_code=status.HTTP_201_CREATED)
async def upload_attachment_endpoint(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttachmentResponse:
    return await upload_attachment(db, user.id, file)


# Las rutas de colección van antes de /{attachment_id}.
@router.get("", response_model=list[AttachmentResponse])
def list_attachments_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AttachmentResponse]:
    return list_attachments(db, user.id)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_attachments_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_all_attachments(db, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{attachment_id}/reuse", response_model=AttachmentResponse)
def reuse_attachment_endpoint(
    attachment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttachmentResponse:
    return reuse_attachment(db, user.id, attachment_id)


@router.get("/{attachment_id}")
def download_attachment_endpoint(
    attachment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    attachment = get_attachment(db, user.id, attachment_id)
    return FileResponse(
        attachment.path,
        media_type=attachment.mime_type,
        filename=attachment.filename,
    )


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment_endpoint(
    attachment_id: str,
    force: bool = Query(False, description="Borra también los adjuntos ya enviados."),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_attachment(db, user.id, attachment_id, allow_sent=force)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
