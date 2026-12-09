import difflib
import fnmatch
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path, PureWindowsPath
from typing import Literal

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from core.config.public_config import CONFIG_PATH, load_public_config
from core.db.models import Workspace, WorkspaceChange, WorkspaceState, utc_now


MAX_WORKSPACE_FILE_BYTES = 1_000_000
MAX_SEARCH_RESULTS = 500

_exclusions_cache: tuple[int, dict[str, set[str]]] | None = None


class WorkspaceNotFoundError(Exception):
    pass


class WorkspaceFileNotFoundError(Exception):
    pass


class WorkspaceFileConflictError(Exception):
    pass


class WorkspaceFileError(Exception):
    pass


class WorkspaceChangePersistenceError(WorkspaceFileError):
    pass


class WorkspaceConflictError(Exception):
    pass


class WorkspacePathError(Exception):
    pass


class UnsafeWorkspacePathError(WorkspacePathError):
    pass


def _file_exclusions() -> dict[str, set[str]]:
    global _exclusions_cache
    modified_ns = CONFIG_PATH.stat().st_mtime_ns
    if _exclusions_cache is not None and _exclusions_cache[0] == modified_ns:
        return _exclusions_cache[1]

    indexing = load_public_config().get("indexing", {})
    exclusions = {
        "directories": {
            directory.casefold()
            for directory in indexing.get("exclude_directories", [])
        },
        "extensions": {
            extension.casefold() for extension in indexing.get("exclude_extensions", [])
        },
        "patterns": set(indexing.get("exclude_patterns", [])),
    }
    _exclusions_cache = (modified_ns, exclusions)
    return exclusions


def _is_excluded(relative_path: str, exclusions: dict[str, set[str]]) -> bool:
    parts = Path(relative_path).parts
    if any(part.casefold() in exclusions["directories"] for part in parts):
        return True
    name = Path(relative_path).name
    if Path(name).suffix.casefold() in exclusions["extensions"]:
        return True
    return any(
        fnmatch.fnmatchcase(name.casefold(), pattern.casefold())
        for pattern in exclusions["patterns"]
    )


def _resolve_file_target(
    workspace: Workspace, relative_path: str, exclusions: dict[str, set[str]]
) -> tuple[Path, str]:
    if not relative_path or not relative_path.strip():
        raise UnsafeWorkspacePathError("La ruta del archivo no puede estar vacía.")
    target = resolve_workspace_path(workspace.path, relative_path)
    root = Path(workspace.path).resolve(strict=True)
    if target == root:
        raise UnsafeWorkspacePathError("La ruta debe apuntar a un archivo del workspace.")

    candidate = root
    for part in Path(relative_path).parts:
        if part in ("", "."):
            continue
        candidate = candidate / part
        if candidate.is_symlink():
            raise UnsafeWorkspacePathError(
                "Las operaciones de archivos no permiten atravesar symlinks."
            )

    normalized_path = target.relative_to(root).as_posix()
    if _is_excluded(normalized_path, exclusions):
        raise UnsafeWorkspacePathError(
            "El archivo está excluido de las operaciones del workspace."
        )
    return target, normalized_path


def _read_text_file(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_WORKSPACE_FILE_BYTES:
            raise WorkspaceFileError("El archivo supera el límite de 1 MB.")
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise WorkspaceFileNotFoundError("No se encontró el archivo.") from error
    except UnicodeDecodeError as error:
        raise WorkspaceFileError("El archivo no contiene texto UTF-8 válido.") from error
    except OSError as error:
        raise WorkspaceFileError("No se pudo leer el archivo.") from error


def _unified_diff(path: str, old_content: str, new_content: str) -> str:
    diff_lines = difflib.unified_diff(
        old_content.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile=f"a/{path}",
        tofile=f"b/{path}",
    )
    formatted_lines: list[str] = []
    for line in diff_lines:
        if line.startswith((" ", "+", "-")) and not line.endswith(("\n", "\r")):
            line = f"{line}\n\\ No newline at end of file\n"
        formatted_lines.append(line)
    return "".join(formatted_lines)


def _atomic_write(path: Path, content: str) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
    except OSError as error:
        raise WorkspaceFileError("No se pudo escribir el archivo de forma segura.") from error
    finally:
        if temporary_path is not None and temporary_path.exists():
            try:
                temporary_path.unlink()
            except OSError as error:
                raise WorkspaceFileError(
                    "No se pudo limpiar el archivo temporal de escritura."
                ) from error


def _add_change(
    db: Session,
    workspace_id: str,
    path: str,
    action: str,
    diff: str | None,
    chat_id: str | None = None,
    before_content: str | None = None,
) -> WorkspaceChange:
    change = WorkspaceChange(
        workspace_id=workspace_id,
        chat_id=chat_id,
        path=path,
        action=action,
        diff=diff,
        before_content=before_content,
    )
    db.add(change)
    try:
        db.flush()
    except SQLAlchemyError as error:
        db.rollback()
        raise WorkspaceChangePersistenceError(
            "No se pudo preparar el registro del cambio."
        ) from error
    return change


def _commit_file_change(
    db: Session,
    change: WorkspaceChange,
    rollback_file_change: Callable[[], None],
) -> None:
    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        try:
            rollback_file_change()
        except (OSError, WorkspaceFileError) as rollback_error:
            raise WorkspaceChangePersistenceError(
                "Falló el registro del cambio y no se pudo restaurar el archivo."
            ) from rollback_error
        raise WorkspaceChangePersistenceError(
            "No se pudo guardar el cambio en el historial; se restauró el archivo."
        ) from error


def _existing_directory(path: str) -> Path:
    try:
        resolved = Path(path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as error:
        raise WorkspacePathError("La carpeta del workspace no existe o no es accesible.") from error
    if not resolved.is_dir():
        raise WorkspacePathError("La ruta del workspace debe ser una carpeta.")
    return resolved


def resolve_workspace_path(root: str | Path, relative_path: str = "") -> Path:
    try:
        configured_root = Path(root).absolute()
        resolved_root = configured_root.resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as error:
        raise WorkspacePathError("La carpeta del workspace no existe o no es accesible.") from error
    if os.path.normcase(str(configured_root)) != os.path.normcase(str(resolved_root)):
        raise WorkspacePathError("La carpeta registrada ya no apunta a la raíz del workspace.")
    if not resolved_root.is_dir():
        raise WorkspacePathError("La ruta del workspace debe ser una carpeta.")
    if "\x00" in relative_path:
        raise UnsafeWorkspacePathError("La ruta contiene caracteres no permitidos.")
    windows_path = PureWindowsPath(relative_path)
    if (
        Path(relative_path).is_absolute()
        or windows_path.is_absolute()
        or windows_path.root
        or windows_path.drive
        or ".." in relative_path.replace("\\", "/").split("/")
    ):
        raise UnsafeWorkspacePathError("La ruta debe ser relativa y permanecer dentro del workspace.")

    try:
        target = (resolved_root / relative_path).resolve(strict=False)
        target.relative_to(resolved_root)
    except (OSError, RuntimeError, ValueError) as error:
        raise UnsafeWorkspacePathError(
            "La ruta resuelta queda fuera del workspace."
        ) from error
    return target


def workspace_is_available(path: str) -> bool:
    try:
        resolve_workspace_path(path)
    except WorkspacePathError:
        return False
    return True


def list_workspaces(db: Session) -> list[Workspace]:
    return list(db.scalars(select(Workspace).order_by(Workspace.name, Workspace.id)))


def _browse_roots() -> list[dict[str, str]]:
    if os.name == "nt":
        try:
            return [{"name": drive, "path": drive} for drive in os.listdrives()]
        except OSError:
            return []
    root = Path("/")
    return [{"name": str(root), "path": str(root)}]


def browse_directories(path: str | None) -> dict[str, object]:
    if path and path.strip():
        try:
            target = Path(path).expanduser().resolve(strict=True)
        except (OSError, RuntimeError, ValueError) as error:
            raise WorkspacePathError(
                "La carpeta no existe o no es accesible."
            ) from error
        if not target.is_dir():
            raise WorkspacePathError("La ruta debe ser una carpeta.")
    else:
        target = Path.home().resolve()

    try:
        children = sorted(target.iterdir(), key=lambda child: child.name.casefold())
        directories = [
            {"name": child.name, "path": str(child)}
            for child in children
            if child.is_dir()
        ]
    except OSError as error:
        raise WorkspacePathError("No se pudo leer la carpeta.") from error

    return {
        "path": str(target),
        "parent": None if target.parent == target else str(target.parent),
        "roots": _browse_roots(),
        "directories": directories,
    }


def create_workspace(
    db: Session,
    name: str,
    path: str,
    description: str | None,
    create_missing: bool = False,
) -> Workspace:
    if create_missing and not Path(path).expanduser().exists():
        try:
            Path(path).expanduser().mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise WorkspacePathError(
                "No se pudo crear la carpeta del workspace."
            ) from error
    resolved_path = _existing_directory(path)
    workspace = Workspace(
        name=name.strip(),
        description=description,
        path=os.path.normcase(str(resolved_path)),
    )
    if not workspace.name:
        raise WorkspacePathError("El nombre del workspace no puede estar vacío.")
    db.add(workspace)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise WorkspaceConflictError(
            "Ya existe un workspace registrado para esa carpeta."
        ) from error
    db.refresh(workspace)
    return workspace


def get_workspace(db: Session, workspace_id: str) -> Workspace:
    workspace = db.get(Workspace, workspace_id)
    if workspace is None:
        raise WorkspaceNotFoundError("No se encontró el workspace.")
    return workspace


def _write_active_workspace(db: Session, workspace_id: str | None) -> None:
    statement = sqlite_insert(WorkspaceState).values(
        id=1,
        active_workspace_id=workspace_id,
        updated_at=utc_now(),
    )
    statement = statement.on_conflict_do_update(
        index_elements=[WorkspaceState.id],
        set_={
            "active_workspace_id": workspace_id,
            "updated_at": utc_now(),
        },
    )
    db.execute(statement)


def get_active_workspace(db: Session) -> Workspace | None:
    state = db.get(WorkspaceState, 1)
    if state is None or state.active_workspace_id is None:
        return None
    return db.get(Workspace, state.active_workspace_id)


def select_active_workspace(
    db: Session, workspace_id: str | None
) -> Workspace | None:
    workspace = get_workspace(db, workspace_id) if workspace_id is not None else None
    _write_active_workspace(db, workspace_id)
    db.commit()
    return workspace


def open_workspace(db: Session, workspace_id: str) -> Workspace:
    workspace = get_workspace(db, workspace_id)
    resolve_workspace_path(workspace.path)
    _write_active_workspace(db, workspace.id)
    workspace.last_opened_at = utc_now()
    db.commit()
    db.refresh(workspace)
    return workspace


def reveal_workspace(db: Session, workspace_id: str) -> None:
    workspace = get_workspace(db, workspace_id)
    resolve_workspace_path(workspace.path)
    if sys.platform == "win32":
        command = ["explorer", workspace.path]
    elif sys.platform == "darwin":
        command = ["open", workspace.path]
    else:
        command = ["xdg-open", workspace.path]
    try:
        subprocess.Popen(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    except OSError as error:
        raise WorkspacePathError(
            "No se pudo abrir la carpeta en el explorador."
        ) from error


def reconnect_workspace(db: Session, workspace_id: str, path: str) -> Workspace:
    workspace = get_workspace(db, workspace_id)
    resolved_path = _existing_directory(path)
    workspace.path = os.path.normcase(str(resolved_path))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise WorkspaceConflictError(
            "Esa carpeta ya está registrada en otro workspace."
        ) from error
    db.refresh(workspace)
    return workspace


def delete_workspace(db: Session, workspace_id: str) -> None:
    workspace = get_workspace(db, workspace_id)
    db.delete(workspace)
    db.commit()


def list_workspace_tree(
    db: Session, workspace_id: str, relative_path: str
) -> list[dict[str, str]]:
    workspace = get_workspace(db, workspace_id)
    exclusions = _file_exclusions()
    if not relative_path or relative_path == ".":
        directory = resolve_workspace_path(workspace.path)
    else:
        directory, _ = _resolve_file_target(workspace, relative_path, exclusions)
    if not directory.is_dir():
        raise WorkspacePathError("La ruta solicitada no es una carpeta.")

    entries: list[dict[str, str]] = []
    try:
        children = sorted(directory.iterdir(), key=lambda child: child.name.casefold())
    except OSError as error:
        raise WorkspacePathError("No se pudo leer la carpeta del workspace.") from error

    root = Path(workspace.path).resolve(strict=True)
    for child in children:
        relative_child = child.relative_to(root).as_posix()
        if _is_excluded(relative_child, exclusions):
            continue
        if child.is_symlink():
            entry_type = "symlink"
        else:
            resolve_workspace_path(root, relative_child)
            entry_type = "directory" if child.is_dir() else "file"
        entries.append(
            {"name": child.name, "path": relative_child, "type": entry_type}
        )
    return entries


def list_workspace_files(
    db: Session, workspace_id: str, relative_path: str
) -> list[dict[str, str]]:
    workspace = get_workspace(db, workspace_id)
    exclusions = _file_exclusions()
    if not relative_path or relative_path == ".":
        directory = resolve_workspace_path(workspace.path)
    else:
        directory, _ = _resolve_file_target(workspace, relative_path, exclusions)
    if not directory.is_dir():
        raise WorkspacePathError("La ruta solicitada no es una carpeta.")

    root = Path(workspace.path).resolve(strict=True)
    try:
        children = sorted(directory.iterdir(), key=lambda child: child.name.casefold())
    except OSError as error:
        raise WorkspaceFileError("No se pudo leer la carpeta del workspace.") from error

    entries: list[dict[str, str]] = []
    for child in children:
        if child.is_symlink():
            continue
        relative_child = child.relative_to(root).as_posix()
        if _is_excluded(relative_child, exclusions):
            continue
        entries.append(
            {
                "name": child.name,
                "path": relative_child,
                "type": "directory" if child.is_dir() else "file",
            }
        )
    return entries


def read_workspace_file(
    db: Session, workspace_id: str, relative_path: str
) -> dict[str, str]:
    workspace = get_workspace(db, workspace_id)
    path, normalized_path = _resolve_file_target(
        workspace, relative_path, _file_exclusions()
    )
    if not path.is_file():
        if not path.exists():
            raise WorkspaceFileNotFoundError("No se encontró el archivo.")
        raise WorkspaceFileError("La ruta solicitada no es un archivo.")
    return {"path": normalized_path, "content": _read_text_file(path)}


def _write_workspace_content(
    db: Session,
    workspace: Workspace,
    path: Path,
    relative_path: str,
    content: str,
    action: str,
    chat_id: str | None = None,
) -> dict[str, str]:
    if len(content.encode("utf-8")) > MAX_WORKSPACE_FILE_BYTES:
        raise WorkspaceFileError("El contenido supera el límite de 1 MB.")
    if not path.parent.is_dir():
        raise WorkspacePathError("La carpeta de destino no existe.")
    if path.exists() and not path.is_file():
        raise WorkspaceFileError("La ruta de destino no es un archivo.")

    existed = path.exists()
    old_content = _read_text_file(path) if existed else ""
    diff = _unified_diff(relative_path, old_content, content)
    change = _add_change(
        db,
        workspace.id,
        relative_path,
        action,
        diff,
        chat_id=chat_id,
        before_content=old_content if existed else None,
    )
    try:
        _atomic_write(path, content)
    except WorkspaceFileError:
        db.rollback()
        raise

    def restore() -> None:
        if existed:
            _atomic_write(path, old_content)
        elif path.exists():
            path.unlink()

    _commit_file_change(db, change, restore)
    return {"path": relative_path, "content": content}


def write_workspace_file(
    db: Session,
    workspace_id: str,
    relative_path: str,
    content: str,
    chat_id: str | None = None,
) -> dict[str, str]:
    workspace = get_workspace(db, workspace_id)
    path, normalized_path = _resolve_file_target(
        workspace, relative_path, _file_exclusions()
    )
    return _write_workspace_content(
        db, workspace, path, normalized_path, content, "write", chat_id=chat_id
    )


def edit_workspace_file(
    db: Session,
    workspace_id: str,
    relative_path: str,
    old_text: str,
    new_text: str,
    chat_id: str | None = None,
) -> dict[str, str]:
    if not old_text:
        raise WorkspaceFileError("El texto que se reemplaza no puede estar vacío.")
    workspace = get_workspace(db, workspace_id)
    path, normalized_path = _resolve_file_target(
        workspace, relative_path, _file_exclusions()
    )
    if not path.is_file():
        raise WorkspaceFileNotFoundError("No se encontró el archivo.")
    original = _read_text_file(path)
    occurrences = original.count(old_text)
    if occurrences != 1:
        raise WorkspaceFileError(
            "El texto original debe aparecer exactamente una vez en el archivo."
        )
    updated = original.replace(old_text, new_text, 1)
    return _write_workspace_content(
        db, workspace, path, normalized_path, updated, "edit", chat_id=chat_id
    )


def delete_workspace_file(
    db: Session,
    workspace_id: str,
    relative_path: str,
    chat_id: str | None = None,
) -> None:
    workspace = get_workspace(db, workspace_id)
    path, normalized_path = _resolve_file_target(
        workspace, relative_path, _file_exclusions()
    )
    if not path.is_file():
        raise WorkspaceFileNotFoundError("No se encontró el archivo.")
    original = _read_text_file(path)
    diff = _unified_diff(normalized_path, original, "")
    change = _add_change(
        db,
        workspace.id,
        normalized_path,
        "delete",
        diff,
        chat_id=chat_id,
        before_content=original,
    )
    try:
        path.unlink()
    except OSError as error:
        db.rollback()
        raise WorkspaceFileError("No se pudo borrar el archivo.") from error

    _commit_file_change(
        db, change, lambda: _atomic_write(path, original)
    )


def create_workspace_directory(
    db: Session,
    workspace_id: str,
    relative_path: str,
    chat_id: str | None = None,
) -> dict[str, str]:
    workspace = get_workspace(db, workspace_id)
    path, normalized_path = _resolve_file_target(
        workspace, relative_path, _file_exclusions()
    )
    if not path.parent.is_dir():
        raise WorkspacePathError("La carpeta padre no existe.")
    if path.exists():
        raise WorkspaceFileConflictError("La ruta ya existe.")

    change = _add_change(
        db, workspace.id, normalized_path, "create_directory", None, chat_id=chat_id
    )
    try:
        path.mkdir()
    except FileExistsError as error:
        db.rollback()
        raise WorkspaceFileConflictError("La ruta ya existe.") from error
    except OSError as error:
        db.rollback()
        raise WorkspaceFileError("No se pudo crear la carpeta.") from error

    def restore() -> None:
        path.rmdir()

    _commit_file_change(db, change, restore)
    return {"path": normalized_path}


def search_workspace_files(
    db: Session,
    workspace_id: str,
    query: str,
    limit: int,
    mode: Literal["name", "content", "both"],
) -> dict[str, object]:
    if not query.strip():
        raise WorkspaceFileError("La búsqueda no puede estar vacía.")
    workspace = get_workspace(db, workspace_id)
    root = resolve_workspace_path(workspace.path)
    exclusions = _file_exclusions()
    results: list[dict[str, object]] = []
    query_folded = query.casefold()
    truncated = False

    def visit(directory: Path) -> None:
        nonlocal truncated
        if truncated:
            return
        try:
            children = sorted(directory.iterdir(), key=lambda child: child.name.casefold())
        except OSError as error:
            raise WorkspaceFileError("No se pudo buscar en el workspace.") from error

        for child in children:
            if child.is_symlink():
                continue
            relative_path = child.relative_to(root).as_posix()
            if _is_excluded(relative_path, exclusions):
                continue
            if child.is_dir():
                visit(child)
                if truncated:
                    return
                continue
            if not child.is_file():
                continue

            if mode in ("name", "both") and query_folded in child.name.casefold():
                results.append(
                    {
                        "path": relative_path,
                        "match_type": "name",
                        "line_number": None,
                        "line": None,
                    }
                )
                if len(results) > limit:
                    truncated = True
                    return
            if mode == "name":
                continue

            try:
                if child.stat().st_size > MAX_WORKSPACE_FILE_BYTES:
                    continue
                with child.open("r", encoding="utf-8") as file:
                    for line_number, line in enumerate(file, start=1):
                        if query_folded in line.casefold():
                            results.append(
                                {
                                    "path": relative_path,
                                    "match_type": "content",
                                    "line_number": line_number,
                                    "line": line.rstrip("\r\n"),
                                }
                            )
                            if len(results) > limit:
                                truncated = True
                                return
            except UnicodeDecodeError:
                continue
            except OSError as error:
                raise WorkspaceFileError(
                    f"No se pudo leer {relative_path} durante la búsqueda."
                ) from error

    visit(root)
    return {"results": results[:limit], "truncated": truncated}


def list_workspace_changes(
    db: Session,
    workspace_id: str,
    limit: int,
    chat_id: str | None = None,
) -> list[WorkspaceChange]:
    get_workspace(db, workspace_id)
    statement = select(WorkspaceChange).where(
        WorkspaceChange.workspace_id == workspace_id,
        WorkspaceChange.kept.is_(False),
    )
    if chat_id is not None:
        statement = statement.where(WorkspaceChange.chat_id == chat_id)
    statement = statement.order_by(
        WorkspaceChange.created_at.desc(), WorkspaceChange.id.desc()
    ).limit(limit)
    return list(db.scalars(statement))


def _revert_change_content(
    workspace: Workspace, change: WorkspaceChange
) -> None:
    target, _ = _resolve_file_target(workspace, change.path, _file_exclusions())
    if change.before_content is None:
        if target.is_dir():
            try:
                target.rmdir()
            except OSError as error:
                raise WorkspaceFileError(
                    "No se pudo deshacer el cambio: la carpeta no está vacía."
                ) from error
        elif target.exists():
            try:
                target.unlink()
            except OSError as error:
                raise WorkspaceFileError(
                    "No se pudo deshacer el cambio del archivo."
                ) from error
        return
    if target.exists() and not target.is_file():
        raise WorkspaceFileError("La ruta de destino no es un archivo.")
    if not target.parent.is_dir():
        raise WorkspacePathError("La carpeta de destino no existe.")
    _atomic_write(target, change.before_content)


def _changes_for_chat(
    db: Session, workspace_id: str, chat_id: str, path: str | None = None
) -> list[WorkspaceChange]:
    statement = select(WorkspaceChange).where(
        WorkspaceChange.workspace_id == workspace_id,
        WorkspaceChange.chat_id == chat_id,
        WorkspaceChange.kept.is_(False),
    )
    if path is not None:
        statement = statement.where(WorkspaceChange.path == path)
    statement = statement.order_by(
        WorkspaceChange.created_at.asc(), WorkspaceChange.id.asc()
    )
    return list(db.scalars(statement))


def revert_workspace_change(
    db: Session, workspace_id: str, chat_id: str, relative_path: str
) -> int:
    workspace = get_workspace(db, workspace_id)
    _, normalized_path = _resolve_file_target(
        workspace, relative_path, _file_exclusions()
    )
    changes = _changes_for_chat(db, workspace_id, chat_id, normalized_path)
    if not changes:
        raise WorkspaceFileNotFoundError(
            "No hay cambios para deshacer en ese archivo."
        )
    _revert_change_content(workspace, changes[0])
    for change in changes:
        db.delete(change)
    db.commit()
    return len(changes)


def revert_workspace_chat_changes(
    db: Session, workspace_id: str, chat_id: str
) -> int:
    workspace = get_workspace(db, workspace_id)
    changes = _changes_for_chat(db, workspace_id, chat_id)
    if not changes:
        raise WorkspaceFileNotFoundError(
            "No hay cambios para deshacer en esta conversación."
        )

    earliest: dict[str, WorkspaceChange] = {}
    for change in changes:
        earliest.setdefault(change.path, change)
    # Files inside a created folder go first so the folder can be removed empty.
    for path in sorted(earliest, key=lambda value: value.count("/"), reverse=True):
        _revert_change_content(workspace, earliest[path])

    for change in changes:
        db.delete(change)
    db.commit()
    return len(changes)


def keep_workspace_changes(db: Session, workspace_id: str, chat_id: str) -> int:
    get_workspace(db, workspace_id)
    changes = _changes_for_chat(db, workspace_id, chat_id)
    for change in changes:
        change.kept = True
    db.commit()
    return len(changes)
