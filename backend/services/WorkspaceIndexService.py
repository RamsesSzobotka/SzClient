import hashlib
import math
from functools import lru_cache
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import chromadb
from bs4 import BeautifulSoup
from chromadb.errors import NotFoundError
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config.settings import Settings, get_settings
from core.db.models import WorkspaceIndexFile
from providers.base import ModelProvider, ProviderError
from providers.registry import build_provider_registry
from services.WorkspaceService import (
    MAX_WORKSPACE_FILE_BYTES,
    WorkspaceFileError,
    _file_exclusions,
    _is_excluded,
    get_workspace,
    resolve_workspace_path,
)

CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200
EMBED_BATCH_SIZE = 64


def _model_key(model_id: str) -> str:
    return hashlib.sha256(model_id.encode("utf-8")).hexdigest()[:16]


def _collection_name(
    scope: str, model_id: str, workspace_id: str | None = None
) -> str:
    model_key = _model_key(model_id)
    if scope == "workspace":
        if workspace_id is None:
            raise ValueError(
                "workspace_id es obligatorio para la colección del workspace."
            )
        return f"ws_{_model_key(workspace_id)[:16]}_{model_key}"
    return f"{scope}_{model_key}"


@lru_cache(maxsize=4)
def _client_at(directory: str) -> Any:
    return chromadb.PersistentClient(path=directory)


def _client(settings: Settings) -> Any:
    return _client_at(str(settings.resolved_path(settings.chroma_dir)))


def _read_document(path: Path) -> str:
    suffix = path.suffix.casefold()
    if suffix == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    if suffix == ".docx":
        document = Document(str(path))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        paragraphs.extend(
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        )
        return "\n".join(paragraphs)
    if suffix in {".html", ".htm"}:
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        for element in soup(["script", "style", "noscript"]):
            element.decompose()
        return soup.get_text(separator="\n")
    return path.read_text(encoding="utf-8")


def _chunks(text: str) -> list[str]:
    normalized = text.strip()
    if not normalized:
        return []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    return [
        normalized[start : start + CHUNK_SIZE]
        for start in range(0, len(normalized), step)
    ]


async def _embed(
    provider: ModelProvider, model: str, texts: list[str]
) -> list[list[float]]:
    embeddings = await provider.embed(model, texts)
    if len(embeddings) != len(texts) or any(
        not vector
        or any(
            not isinstance(value, (int, float)) or not math.isfinite(value)
            for value in vector
        )
        for vector in embeddings
    ):
        raise ProviderError("El proveedor devolvió embeddings inválidos.")
    return embeddings


def _file_paths(root: Path) -> list[tuple[Path, str]]:
    exclusions = _file_exclusions()
    pending = [root]
    files: list[tuple[Path, str]] = []
    while pending:
        directory = pending.pop()
        try:
            children = sorted(
                directory.iterdir(), key=lambda child: child.name.casefold()
            )
        except OSError as error:
            raise WorkspaceFileError(
                "No se pudo recorrer el workspace para indexarlo."
            ) from error
        for child in children:
            if child.is_symlink():
                continue
            relative_path = child.relative_to(root).as_posix()
            if _is_excluded(relative_path, exclusions):
                continue
            if child.is_dir():
                pending.append(child)
            elif child.is_file():
                files.append((child, relative_path))
    return files


def _existing_ids(collection: Any, file_path: str) -> list[str]:
    return collection.get(where={"path": file_path}, include=[])["ids"]


async def index_workspace(
    db: Session,
    workspace_id: str,
    user_id: int,
    model_id: str,
    settings: Settings | None = None,
) -> dict[str, int]:
    workspace = get_workspace(db, workspace_id)
    root = resolve_workspace_path(workspace.path)
    provider, model = build_provider_registry(db, user_id).resolve(model_id)

    chroma = _client(settings or get_settings())
    collection_name = _collection_name("workspace", model_id, workspace.id)
    collection = chroma.get_or_create_collection(
        name=collection_name, metadata={"hnsw:space": "cosine"}
    )
    manifest = {
        record.file_path: record
        for record in db.scalars(
            select(WorkspaceIndexFile).where(
                WorkspaceIndexFile.workspace_id == workspace.id,
                WorkspaceIndexFile.embedding_model_id == model_id,
            )
        )
    }
    found: set[str] = set()
    indexed = unchanged = skipped = removed = chunks_indexed = 0

    for path, relative_path in _file_paths(root):
        found.add(relative_path)
        try:
            stat = path.stat()
        except OSError as error:
            raise WorkspaceFileError(f"No se pudo consultar {relative_path}.") from error
        previous = manifest.get(relative_path)
        if (
            previous
            and previous.file_size == stat.st_size
            and previous.modified_at_ns == stat.st_mtime_ns
        ):
            unchanged += 1
            continue
        if stat.st_size > MAX_WORKSPACE_FILE_BYTES:
            skipped += 1
            if previous:
                collection.delete(ids=_existing_ids(collection, relative_path))
                db.delete(previous)
            continue
        try:
            text = _read_document(path)
        except UnicodeDecodeError:
            skipped += 1
            if previous:
                collection.delete(ids=_existing_ids(collection, relative_path))
                db.delete(previous)
            continue
        except (
            BadZipFile,
            OSError,
            PackageNotFoundError,
            PdfReadError,
            ValueError,
        ) as error:
            raise WorkspaceFileError(
                f"No se pudo extraer texto de {relative_path}."
            ) from error

        document_chunks = _chunks(text)
        embeddings: list[list[float]] = []
        for start in range(0, len(document_chunks), EMBED_BATCH_SIZE):
            batch = document_chunks[start : start + EMBED_BATCH_SIZE]
            embeddings.extend(await _embed(provider, model, batch))

        old_ids = set(_existing_ids(collection, relative_path))
        ids = [
            hashlib.sha256(
                (
                    f"{workspace.id}:{model_id}:{relative_path}:{index}:{chunk}"
                ).encode()
            ).hexdigest()
            for index, chunk in enumerate(document_chunks)
        ]
        if document_chunks:
            collection.upsert(
                ids=ids,
                documents=document_chunks,
                embeddings=embeddings,
                metadatas=[
                    {
                        "source": "workspace",
                        "path": relative_path,
                        "chunk_index": index,
                        "embedding_model_id": model_id,
                    }
                    for index in range(len(document_chunks))
                ],
            )
        stale_ids = old_ids - set(ids)
        if stale_ids:
            collection.delete(ids=list(stale_ids))
        if previous is None:
            previous = WorkspaceIndexFile(
                workspace_id=workspace.id,
                file_path=relative_path,
                embedding_model_id=model_id,
                file_size=stat.st_size,
                modified_at_ns=stat.st_mtime_ns,
            )
            db.add(previous)
        else:
            previous.file_size = stat.st_size
            previous.modified_at_ns = stat.st_mtime_ns
        indexed += 1
        chunks_indexed += len(document_chunks)

    for relative_path, previous in manifest.items():
        if relative_path not in found:
            collection.delete(ids=_existing_ids(collection, relative_path))
            db.delete(previous)
            removed += 1
    db.commit()
    return {
        "files_indexed": indexed,
        "files_unchanged": unchanged,
        "files_skipped": skipped,
        "files_removed": removed,
        "chunks_indexed": chunks_indexed,
    }


def _query_collection(
    chroma: Any,
    name: str,
    embedding: list[float],
    limit: int,
) -> list[dict[str, object]]:
    try:
        collection = chroma.get_collection(name=name)
    except NotFoundError:
        return []
    result = collection.query(
        query_embeddings=[embedding],
        n_results=limit,
        include=["documents", "metadatas", "distances"],
    )
    documents = result["documents"][0]
    metadatas = result["metadatas"][0]
    distances = result["distances"][0]
    return [
        {
            "path": metadata["path"],
            "source": metadata["source"],
            "content": document,
            "distance": distance,
        }
        for document, metadata, distance in zip(documents, metadatas, distances, strict=True)
        if document is not None and metadata is not None and distance is not None
    ]


def workspace_has_index(
    workspace_id: str, model_id: str, settings: Settings | None = None
) -> bool:
    """Indica si el workspace tiene fragmentos indexados para ese modelo."""
    chroma = _client(settings or get_settings())
    try:
        collection = chroma.get_collection(
            name=_collection_name("workspace", model_id, workspace_id)
        )
    except NotFoundError:
        return False
    return collection.count() > 0


async def search_workspace(
    db: Session,
    workspace_id: str,
    user_id: int,
    query: str,
    model_id: str,
    limit: int,
    settings: Settings | None = None,
    include_shared: bool = True,
) -> list[dict[str, object]]:
    if not query.strip():
        raise WorkspaceFileError("La búsqueda no puede estar vacía.")
    workspace = get_workspace(db, workspace_id)
    provider, model = build_provider_registry(db, user_id).resolve(model_id)
    embedding = (await _embed(provider, model, [query]))[0]

    chroma = _client(settings or get_settings())
    names = [_collection_name("workspace", model_id, workspace.id)]
    if include_shared:
        names.extend(
            [
                _collection_name("global", model_id),
                _collection_name("memory", model_id),
            ]
        )
    results: list[dict[str, object]] = []
    for name in names:
        results.extend(_query_collection(chroma, name, embedding, limit))
    results.sort(key=lambda result: float(str(result["distance"])))
    return results[:limit]
