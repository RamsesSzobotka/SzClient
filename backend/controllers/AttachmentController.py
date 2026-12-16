from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from core.db.models import Attachment
from models.AttachmentModel import AttachmentResponse
from services import AttachmentService


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, AttachmentService.AttachmentNotFoundError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, AttachmentService.AttachmentConflictError):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, AttachmentService.AttachmentValidationError):
        return HTTPException(status_code=422, detail=str(error))
    raise error


async def upload_attachment(
    db: Session, user_id: int, upload: UploadFile
) -> AttachmentResponse:
    try:
        attachment = await AttachmentService.save_attachment(db, user_id, upload)
    except AttachmentService.AttachmentValidationError as error:
        raise _http_error(error) from error
    return AttachmentResponse.model_validate(attachment)


def list_attachments(db: Session, user_id: int) -> list[AttachmentResponse]:
    return [
        AttachmentResponse.model_validate(attachment)
        for attachment in AttachmentService.list_attachments(db, user_id)
    ]


def get_attachment(db: Session, user_id: int, attachment_id: str) -> Attachment:
    try:
        return AttachmentService.get_attachment(db, attachment_id, user_id)
    except AttachmentService.AttachmentNotFoundError as error:
        raise _http_error(error) from error


def reuse_attachment(
    db: Session, user_id: int, attachment_id: str
) -> AttachmentResponse:
    try:
        attachment = AttachmentService.reuse_attachment(db, attachment_id, user_id)
    except AttachmentService.AttachmentNotFoundError as error:
        raise _http_error(error) from error
    return AttachmentResponse.model_validate(attachment)


def delete_attachment(
    db: Session, user_id: int, attachment_id: str, *, allow_sent: bool = False
) -> None:
    try:
        AttachmentService.delete_attachment(
            db, attachment_id, user_id, allow_sent=allow_sent
        )
    except (
        AttachmentService.AttachmentNotFoundError,
        AttachmentService.AttachmentConflictError,
    ) as error:
        raise _http_error(error) from error


def delete_all_attachments(db: Session, user_id: int) -> None:
    AttachmentService.delete_all_attachments(db, user_id)
