from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from controllers.AttachmentController import (
    delete_attachment,
    get_attachment,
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
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    delete_attachment(db, user.id, attachment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
