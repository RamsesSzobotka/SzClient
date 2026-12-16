"""Adjuntos del chat: almacenamiento en disco y contenido para los modelos."""

import base64
import hashlib
import mimetypes
import re
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config.settings import get_settings
from core.db.models import Attachment

MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
MAX_ATTACHMENTS_PER_MESSAGE = 5
IMAGE_MIME_BY_EXTENSION = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
IMAGE_MIME_TYPES = frozenset(IMAGE_MIME_BY_EXTENSION.values())
DOCUMENT_MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
# mimetypes no sirve en Windows: .csv sale como Excel y .ts como video.
TEXT_MIME_BY_EXTENSION = {
    ".csv": "text/csv",
    ".htm": "text/html",
    ".html": "text/html",
    ".json": "application/json",
    ".xml": "application/xml",
}
TEXT_EXTENSIONS = frozenset(
    {
        *TEXT_MIME_BY_EXTENSION,
        ".bat",
    ".c",
    ".cfg",
    ".cjs",
    ".cpp",
    ".cs",
    ".css",
    ".go",
    ".h",
    ".hpp",
    ".ini",
    ".ipynb",
    ".java",
    ".js",
    ".jsx",
    ".log",
    ".md",
    ".markdown",
    ".mjs",
    ".php",
    ".ps1",
    ".py",
    ".rb",
    ".rs",
    ".scss",
    ".sh",
    ".sql",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".vue",
    ".yaml",
    ".yml",
    }
)
ALLOWED_MIME_TYPES = (
    IMAGE_MIME_TYPES
    | frozenset(TEXT_MIME_BY_EXTENSION.values())
    | frozenset(DOCUMENT_MIME_BY_EXTENSION.values())
)


class AttachmentNotFoundError(Exception):
    pass


class AttachmentConflictError(Exception):
    pass


class AttachmentValidationError(Exception):
    pass


_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MAX_FILENAME_CHARS = 120


def _safe_filename(raw: str) -> str:
    """Nombre sin rutas ni caracteres que Windows no admite, con espacio para el uuid."""
    name = _INVALID_FILENAME_CHARS.sub("_", Path(raw).name).strip(" .")
    path = Path(name)
    suffix = path.suffix[:20]
    stem = path.stem[: MAX_FILENAME_CHARS - len(suffix)].strip(" .") or "archivo"
    return f"{stem}{suffix}"


def _mime_type(filename: str, declared: str | None) -> str:
    suffix = Path(filename).suffix.casefold()
    if suffix in IMAGE_MIME_BY_EXTENSION:
        return IMAGE_MIME_BY_EXTENSION[suffix]
    if suffix in DOCUMENT_MIME_BY_EXTENSION:
        return DOCUMENT_MIME_BY_EXTENSION[suffix]
    if suffix in TEXT_EXTENSIONS:
        return TEXT_MIME_BY_EXTENSION.get(suffix, "text/plain")
    guessed, _ = mimetypes.guess_type(filename)
    return (guessed or declared or "application/octet-stream").casefold()


def _is_image(mime_type: str) -> bool:
    return mime_type in IMAGE_MIME_TYPES


def _check_kind(filename: str, mime_type: str) -> None:
    if mime_type.startswith("text/") or mime_type in ALLOWED_MIME_TYPES:
        return
    raise AttachmentValidationError(
        f"El tipo del archivo «{filename}» no está permitido. "
        "Adjunta imágenes o documentos de texto."
    )


def _file_digest(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def _find_duplicate(
    db: Session, user_id: int, size: int, digest: str
) -> Attachment | None:
    """Busca el mismo contenido ya guardado; evita duplicar archivos en disco."""
    candidates = db.scalars(
        select(Attachment).where(
            Attachment.user_id == user_id,
            Attachment.size_bytes == size,
        )
    )
    matches = [
        attachment
        for attachment in candidates
        if _file_digest(Path(attachment.path)) == digest
    ]
    if not matches:
        return None
    return next(
        (attachment for attachment in matches if attachment.chat_id is None),
        matches[0],
    )


async def save_attachment(
    db: Session, user_id: int, upload: UploadFile
) -> Attachment:
    if not (upload.filename or "").strip():
        raise AttachmentValidationError("El archivo necesita un nombre.")
    filename = _safe_filename(upload.filename or "")
    mime_type = _mime_type(filename, upload.content_type)
    # El tipo se valida antes de escribir nada en disco.
    _check_kind(filename, mime_type)

    directory = (
        get_settings().resolved_path(get_settings().data_dir) / "attachments" / str(user_id)
    )
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{uuid4().hex}-{filename}"
    size = 0
    digest = hashlib.sha256()
    try:
        with target.open("wb") as handle:
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_ATTACHMENT_BYTES:
                    raise AttachmentValidationError(
                        f"«{filename}» supera el límite de 20 MB."
                    )
                digest.update(chunk)
                handle.write(chunk)
        if size == 0:
            raise AttachmentValidationError(f"«{filename}» está vacío.")
    except BaseException:
        target.unlink(missing_ok=True)
        raise

    duplicate = _find_duplicate(db, user_id, size, digest.hexdigest())
    if duplicate is not None:
        target.unlink(missing_ok=True)
        # Reutilizarlo como pendiente permite adjuntarlo a otro chat sin duplicar el archivo.
        if duplicate.chat_id is not None:
            duplicate.chat_id = None
            db.commit()
            db.refresh(duplicate)
        return duplicate

    attachment = Attachment(
        user_id=user_id,
        filename=filename,
        mime_type=mime_type,
        size_bytes=size,
        path=str(target),
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


def get_attachment(db: Session, attachment_id: str, user_id: int) -> Attachment:
    attachment = db.scalar(
        select(Attachment).where(
            Attachment.id == attachment_id,
            Attachment.user_id == user_id,
        )
    )
    if attachment is None:
        raise AttachmentNotFoundError("No se encontró el archivo adjunto.")
    return attachment


def list_attachments(db: Session, user_id: int) -> list[Attachment]:
    return list(
        db.scalars(
            select(Attachment)
            .where(Attachment.user_id == user_id)
            .order_by(Attachment.created_at.desc(), Attachment.id.desc())
        )
    )


def delete_attachment(
    db: Session, attachment_id: str, user_id: int, *, allow_sent: bool = False
) -> None:
    attachment = get_attachment(db, attachment_id, user_id)
    if attachment.chat_id is not None and not allow_sent:
        raise AttachmentConflictError("El archivo ya se envió con un mensaje.")
    Path(attachment.path).unlink(missing_ok=True)
    db.delete(attachment)
    db.commit()


def reuse_attachment(db: Session, attachment_id: str, user_id: int) -> Attachment:
    """Deja un adjunto guardado listo para enviarse en otro chat."""
    attachment = get_attachment(db, attachment_id, user_id)
    if attachment.chat_id is not None:
        attachment.chat_id = None
        db.commit()
        db.refresh(attachment)
    return attachment


def delete_all_attachments(db: Session, user_id: int) -> int:
    """Borra los archivos y las filas del usuario; devuelve cuántos eliminó."""
    attachments = list(
        db.scalars(select(Attachment).where(Attachment.user_id == user_id))
    )
    for attachment in attachments:
        Path(attachment.path).unlink(missing_ok=True)
        db.delete(attachment)
    db.commit()
    return len(attachments)


def resolve_pending(
    db: Session, user_id: int, attachment_ids: Sequence[str]
) -> list[Attachment]:
    """Carga los adjuntos del envío en el orden indicado y valida que sigan libres."""
    if not attachment_ids:
        return []
    if len(attachment_ids) > MAX_ATTACHMENTS_PER_MESSAGE:
        raise AttachmentValidationError(
            f"Se permiten hasta {MAX_ATTACHMENTS_PER_MESSAGE} archivos por mensaje."
        )
    if len(set(attachment_ids)) != len(attachment_ids):
        raise AttachmentValidationError("Hay archivos repetidos en el mensaje.")

    found = {
        attachment.id: attachment
        for attachment in db.scalars(
            select(Attachment).where(
                Attachment.id.in_(attachment_ids),
                Attachment.user_id == user_id,
            )
        )
    }
    attachments: list[Attachment] = []
    for attachment_id in attachment_ids:
        attachment = found.get(attachment_id)
        if attachment is None or attachment.chat_id is not None:
            raise AttachmentValidationError(
                "Uno de los archivos adjuntos ya no está disponible."
            )
        attachments.append(attachment)
    return attachments


def message_metadata(attachments: Sequence[Attachment]) -> list[dict[str, object]]:
    return [
        {
            "id": attachment.id,
            "filename": attachment.filename,
            "mime_type": attachment.mime_type,
            "size_bytes": attachment.size_bytes,
        }
        for attachment in attachments
    ]


def attachment_blocks(
    attachments: Sequence[Attachment],
) -> tuple[list[str], str]:
    """Devuelve (imágenes como data URL, texto agregado para el turno del usuario)."""
    # Import perezoso: el lector de documentos arrastra el índice semántico.
    from services.WorkspaceIndexService import read_document

    images: list[str] = []
    parts: list[str] = []
    for attachment in attachments:
        path = Path(attachment.path)
        if not path.is_file():
            parts.append(f"[El archivo adjunto «{attachment.filename}» ya no está disponible]")
            continue
        if _is_image(attachment.mime_type):
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            images.append(f"data:{attachment.mime_type};base64,{data}")
            continue
        try:
            text = read_document(path).strip()
        except Exception:
            parts.append(f"[No se pudo leer el contenido de «{attachment.filename}»]")
            continue
        parts.append(f'<archivo nombre="{attachment.filename}">\n{text}\n</archivo>')
    return images, "\n\n".join(parts)
