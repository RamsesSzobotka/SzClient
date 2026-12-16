import subprocess
import time
from datetime import UTC
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from core.config.settings import get_settings
from core.db.models import (
    AuthorizationRequest,
    Chat,
    Message,
    User,
    Workspace,
    utc_now,
)
from models.CommandModel import (
    AuthorizationDecisionRequest,
    CommandRunRequest,
    CommandRunResponse,
)
from services import CommandProcessService
from services.ChatService import get_user_chat
from services.WorkspaceService import (
    delete_workspace_file,
    get_workspace,
    resolve_workspace_path,
)

TOOL_NAME = "run_command"
FILE_DELETE_TOOL = "delete_file"
MAX_COMMAND_OUTPUT_CHARS = 20_000
COMMAND_TIMEOUT_SECONDS = 120
APPROVAL_EXPIRED_MESSAGE = "La solicitud de aprobación expiró. Vuelve a intentarlo."
APPROVAL_REPLAY_MESSAGE = "La aprobación ya fue usada o expiró."


class CommandNotFoundError(Exception):
    pass


class CommandConflictError(Exception):
    pass


class CommandValidationError(Exception):
    pass


class CommandExecutionError(Exception):
    pass


def _latest_authorization(
    db: Session,
    chat_id: str,
    command: str,
    cwd: str,
    kind: str = "command",
) -> AuthorizationRequest | None:
    return db.scalar(
        select(AuthorizationRequest)
        .where(
            AuthorizationRequest.chat_id == chat_id,
            AuthorizationRequest.kind == kind,
            AuthorizationRequest.command == command,
            AuthorizationRequest.cwd == cwd,
        )
        .order_by(AuthorizationRequest.created_at.desc())
        .limit(1)
    )


def _is_expired(request: AuthorizationRequest) -> bool:
    # Una aprobación ya consumida (ejecutada o denegada) no caduca: si no,
    # un borrado exitoso se reescribe a "denied" pasados 300s y el mismo
    # comando o ruta queda bloqueado para siempre en ese chat.
    if request.consumed_at is not None:
        return False
    created_at = request.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    timeout = get_settings().approval_timeout_seconds
    return (utc_now() - created_at).total_seconds() > timeout


def _expire_request(db: Session, request: AuthorizationRequest) -> None:
    request.status = "denied"
    request.denial_reason = APPROVAL_EXPIRED_MESSAGE
    db.commit()
    db.refresh(request)


def _consume_approval(db: Session, authorization_id: str) -> bool:
    result = db.execute(
        update(AuthorizationRequest)
        .where(
            AuthorizationRequest.id == authorization_id,
            AuthorizationRequest.status == "approved",
            AuthorizationRequest.consumed_at.is_(None),
        )
        .values(consumed_at=utc_now())
    )
    db.commit()
    return getattr(result, "rowcount", 0) == 1


def _record_denial_once(
    db: Session, chat: Chat, request: AuthorizationRequest
) -> None:
    if request.consumed_at is None:
        request.consumed_at = utc_now()
        _record_tool_message(db, chat, request, "denied")


def _record_tool_message(
    db: Session,
    chat: Chat,
    request: AuthorizationRequest,
    status: str,
    output: str | None = None,
    exit_code: int | None = None,
    duration_ms: int | None = None,
    process_id: str | None = None,
    pid: int | None = None,
) -> None:
    tool_name = FILE_DELETE_TOOL if request.kind == FILE_DELETE_TOOL else TOOL_NAME
    if status == "pending_approval":
        content = (
            f"Pendiente de aprobación: eliminar {request.command}."
            if request.kind == FILE_DELETE_TOOL
            else f"Pendiente de aprobación: {request.command} en {request.cwd}."
        )
    elif status == "denied":
        content = request.denial_reason or (
            "El usuario denegó la eliminación del archivo."
            if request.kind == FILE_DELETE_TOOL
            else "El usuario denegó la ejecución del comando."
        )
    else:
        content = output or ""
    metadata: dict[str, object] = {
        "tool": tool_name,
        "authorization_id": request.id,
        "tool_call_id": request.tool_call_id,
        "agent_run_id": request.agent_run_id,
        "command": request.command,
        "cwd": request.cwd,
        "result": status,
        "exit_code": exit_code,
        "duration_ms": duration_ms,
    }
    if process_id is not None:
        metadata["process_id"] = process_id
    if pid is not None:
        metadata["pid"] = pid
    db.add(
        Message(
            chat_id=chat.id,
            role="tool",
            content=content,
            status="completed",
            metadata_json=metadata,
        )
    )
    chat.updated_at = utc_now()
    db.commit()


def _execute(
    db: Session,
    chat: Chat,
    request: AuthorizationRequest,
    cwd: str,
    background: bool = False,
) -> CommandRunResponse:
    if background:
        try:
            started_process = CommandProcessService.start(
                chat.id, request.command, cwd, MAX_COMMAND_OUTPUT_CHARS
            )
        except OSError as error:
            raise CommandExecutionError("No se pudo ejecutar el comando.") from error
        output = (
            "Comando iniciado en segundo plano "
            f"(id: {started_process.process_id}, pid: {started_process.pid}). "
            "Usa command_status para consultar la salida y stop_command para detenerlo."
        )
        _record_tool_message(
            db,
            chat,
            request,
            "background",
            output=output,
            process_id=started_process.process_id,
            pid=started_process.pid,
        )
        return CommandRunResponse(
            status="background",
            authorization_id=request.id,
            command=request.command,
            cwd=request.cwd,
            output=output,
            process_id=started_process.process_id,
            pid=started_process.pid,
        )

    started = time.monotonic()
    try:
        completed = subprocess.run(
            request.command,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        # shortcut: el timeout mata el shell, no necesariamente sus procesos hijos.
        output = (
            f"El comando excedió el límite de {COMMAND_TIMEOUT_SECONDS} segundos "
            "y se canceló."
        )
        exit_code = None
    except OSError as error:
        raise CommandExecutionError("No se pudo ejecutar el comando.") from error
    else:
        output = f"{completed.stdout}{completed.stderr}"
        exit_code = completed.returncode

    duration_ms = int((time.monotonic() - started) * 1000)
    if len(output) > MAX_COMMAND_OUTPUT_CHARS:
        output = f"{output[:MAX_COMMAND_OUTPUT_CHARS]}\n…salida truncada."

    _record_tool_message(
        db,
        chat,
        request,
        "executed",
        output=output,
        exit_code=exit_code,
        duration_ms=duration_ms,
    )
    return CommandRunResponse(
        status="executed",
        authorization_id=request.id,
        command=request.command,
        cwd=request.cwd,
        output=output,
        exit_code=exit_code,
        duration_ms=duration_ms,
    )


def _pending_response(request: AuthorizationRequest) -> CommandRunResponse:
    return CommandRunResponse(
        status="pending_approval",
        authorization_id=request.id,
        command=request.command,
        cwd=request.cwd,
    )


def _denied_response(request: AuthorizationRequest) -> CommandRunResponse:
    return CommandRunResponse(
        status="denied",
        authorization_id=request.id,
        command=request.command,
        cwd=request.cwd,
        denial_reason=request.denial_reason,
    )


def _create_authorization(
    db: Session,
    chat: Chat,
    command: str,
    cwd: str,
    kind: str,
    agent_run_id: str | None = None,
) -> AuthorizationRequest:
    tool_name = TOOL_NAME if kind == "command" else kind
    request = AuthorizationRequest(
        chat_id=chat.id,
        tool_call_id=f"{tool_name}-{uuid4()}",
        agent_run_id=agent_run_id,
        kind=kind,
        command=command,
        cwd=cwd,
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    _record_tool_message(db, chat, request, "pending_approval")
    return request


def run_command(
    db: Session,
    user: User,
    chat_id: str,
    payload: CommandRunRequest,
    agent_run_id: str | None = None,
) -> CommandRunResponse:
    chat = get_user_chat(db, chat_id, user.id)
    if chat.workspace_id is None:
        raise CommandValidationError("El chat no tiene un workspace asociado.")
    workspace: Workspace = get_workspace(db, chat.workspace_id)
    target = resolve_workspace_path(workspace.path, payload.cwd)
    if not target.is_dir():
        raise CommandValidationError(
            "El directorio de ejecución no existe en el workspace."
        )

    latest = _latest_authorization(db, chat.id, payload.command, payload.cwd)
    if latest is not None:
        expired_now = latest.status != "denied" and _is_expired(latest)
        if expired_now:
            _expire_request(db, latest)
        if latest.status == "denied":
            if not expired_now and latest.denial_reason == APPROVAL_EXPIRED_MESSAGE:
                latest = None
            else:
                _record_denial_once(db, chat, latest)
                return _denied_response(latest)
        if latest is not None:
            if latest.status == "pending":
                return _pending_response(latest)
            if latest.consumed_at is None and _consume_approval(db, latest.id):
                db.refresh(latest)
                return _execute(
                    db, chat, latest, str(target), background=payload.background
                )

    request = _create_authorization(
        db, chat, payload.command, payload.cwd, "command", agent_run_id
    )
    return _pending_response(request)


def _process_payload(
    status: CommandProcessService.BackgroundProcessStatus,
) -> dict[str, object]:
    return {
        "process_id": status.process_id,
        "pid": status.pid,
        "command": status.command,
        "cwd": status.cwd,
        "state": status.state,
        "exit_code": status.exit_code,
        "output": status.output,
    }


def command_status(
    db: Session,
    user: User,
    chat_id: str,
    process_id: str,
) -> dict[str, object]:
    get_user_chat(db, chat_id, user.id)
    status = CommandProcessService.get_status(
        chat_id, process_id, MAX_COMMAND_OUTPUT_CHARS
    )
    if status is None:
        raise CommandNotFoundError("No se encontró el proceso indicado.")
    return _process_payload(status)


def stop_command(
    db: Session,
    user: User,
    chat_id: str,
    process_id: str,
) -> dict[str, object]:
    get_user_chat(db, chat_id, user.id)
    status = CommandProcessService.stop(
        chat_id, process_id, MAX_COMMAND_OUTPUT_CHARS
    )
    if status is None:
        raise CommandNotFoundError("No se encontró el proceso indicado.")
    return _process_payload(status)


def request_file_deletion(
    db: Session,
    user: User,
    chat_id: str,
    path: str,
    agent_run_id: str | None = None,
) -> AuthorizationRequest:
    chat = get_user_chat(db, chat_id, user.id)
    if chat.workspace_id is None:
        raise CommandValidationError("El chat no tiene un workspace asociado.")
    workspace = get_workspace(db, chat.workspace_id)
    normalized_path = path.strip().replace("\\", "/")
    target = resolve_workspace_path(workspace.path, normalized_path)
    if not target.is_file():
        raise CommandValidationError(
            "El archivo indicado no existe en el workspace."
        )

    latest = _latest_authorization(
        db, chat.id, normalized_path, ".", FILE_DELETE_TOOL
    )
    if latest is not None:
        expired_now = latest.status != "denied" and _is_expired(latest)
        if expired_now:
            _expire_request(db, latest)
        if latest.status == "denied":
            if not expired_now and latest.denial_reason == APPROVAL_EXPIRED_MESSAGE:
                latest = None
            else:
                _record_denial_once(db, chat, latest)
                return latest
        if latest is not None:
            if latest.status == "pending":
                return latest
            if latest.status == "approved" and latest.consumed_at is None:
                return latest

    return _create_authorization(
        db, chat, normalized_path, ".", FILE_DELETE_TOOL, agent_run_id
    )


def execute_file_deletion(
    db: Session,
    user: User,
    chat_id: str,
    authorization_id: str,
) -> dict[str, object]:
    chat = get_user_chat(db, chat_id, user.id)
    request = db.get(AuthorizationRequest, authorization_id)
    if request is None or request.kind != FILE_DELETE_TOOL:
        raise CommandNotFoundError(
            "No se encontró la solicitud de eliminación del archivo."
        )
    if _is_expired(request):
        _expire_request(db, request)
        raise CommandConflictError(APPROVAL_EXPIRED_MESSAGE)
    if not _consume_approval(db, request.id):
        raise CommandConflictError(APPROVAL_REPLAY_MESSAGE)
    db.refresh(request)
    if chat.workspace_id is None:
        raise CommandValidationError("El chat no tiene un workspace asociado.")
    delete_workspace_file(
        db, chat.workspace_id, request.command, chat_id=chat.id
    )
    _record_tool_message(
        db,
        chat,
        request,
        "executed",
        output=f"Archivo eliminado: {request.command}.",
    )
    return {"deleted": True, "path": request.command}


def decide_authorization(
    db: Session,
    user: User,
    authorization_id: str,
    payload: AuthorizationDecisionRequest,
) -> AuthorizationRequest:
    request = db.get(AuthorizationRequest, authorization_id)
    if request is None:
        raise CommandNotFoundError("No se encontró la solicitud de aprobación.")
    chat = db.get(Chat, request.chat_id)
    if chat is None or chat.user_id != user.id:
        raise CommandNotFoundError("No se encontró la solicitud de aprobación.")
    if request.status != "pending":
        raise CommandConflictError("La solicitud de aprobación ya fue resuelta.")

    request.status = "approved" if payload.approved else "denied"
    request.denial_reason = (
        None
        if payload.approved
        else payload.reason
        or (
            "El usuario denegó la eliminación del archivo."
            if request.kind == FILE_DELETE_TOOL
            else "El usuario denegó la ejecución del comando."
        )
    )
    request.decided_by_user_id = user.id
    request.decided_at = utc_now()
    db.commit()
    db.refresh(request)
    return request
