import os
from pathlib import Path, PureWindowsPath

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.db.models import Workspace, WorkspaceState, utc_now


class WorkspaceNotFoundError(Exception):
    pass


class WorkspaceConflictError(Exception):
    pass


class WorkspacePathError(Exception):
    pass


class UnsafeWorkspacePathError(WorkspacePathError):
    pass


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


def create_workspace(
    db: Session, name: str, path: str, description: str | None
) -> Workspace:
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
    directory = resolve_workspace_path(workspace.path, relative_path)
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
        if child.is_symlink():
            entry_type = "symlink"
        else:
            resolve_workspace_path(root, relative_child)
            entry_type = "directory" if child.is_dir() else "file"
        entries.append(
            {"name": child.name, "path": relative_child, "type": entry_type}
        )
    return entries
