import subprocess
import time
from uuid import uuid4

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
from services.ChatService import get_user_chat
from services.WorkspaceService import (
    get_workspace,
    resolve_workspace_path,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

TOOL_NAME = "run_command"
MAX_COMMAND_OUTPUT_CHARS = 20_000
COMMAND_TIMEOUT_SECONDS = 120


class CommandNotFoundError(Exception):
    pass


class CommandConflictError(Exception):
    pass


class CommandValidationError(Exception):
    pass


class CommandExecutionError(Exception):
    pass


def _latest_authorization(
    db: Session, chat_id: str, command: str, cwd: str
) -> AuthorizationRequest | None:
    return db.scalar(
        select(AuthorizationRequest)
        .where(
            AuthorizationRequest.chat_id == chat_id,
            AuthorizationRequest.command == command,
            AuthorizationRequest.cwd == cwd,
        )
        .order_by(AuthorizationRequest.created_at.desc())
        .limit(1)
    )


def _record_tool_message(
    db: Session,
    chat: Chat,
    request: AuthorizationRequest,
    status: str,
    output: str | None = None,
    exit_code: int | None = None,
    duration_ms: int | None = None,
) -> None:
    if status == "pending_approval":
        content = (
            f"Pendiente de aprobación: {request.command} en {request.cwd}."
        )
    elif status == "denied":
        content = request.denial_reason or "El usuario denegó la ejecución del comando."
    else:
        content = output or ""
    db.add(
        Message(
            chat_id=chat.id,
            role="tool",
            content=content,
            status="completed",
            metadata_json={
                "tool": TOOL_NAME,
                "authorization_id": request.id,
                "tool_call_id": request.tool_call_id,
                "agent_run_id": request.agent_run_id,
                "command": request.command,
                "cwd": request.cwd,
                "result": status,
                "exit_code": exit_code,
                "duration_ms": duration_ms,
            },
        )
    )
    chat.updated_at = utc_now()
    db.commit()


def _execute(
    db: Session, chat: Chat, request: AuthorizationRequest, cwd: str
) -> CommandRunResponse:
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

    request.consumed_at = utc_now()
    db.commit()
    db.refresh(request)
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
        if latest.status == "denied":
            _record_tool_message(db, chat, latest, "denied")
            return CommandRunResponse(
                status="denied",
                authorization_id=latest.id,
                command=latest.command,
                cwd=latest.cwd,
                denial_reason=latest.denial_reason,
            )
        if latest.status == "pending":
            return CommandRunResponse(
                status="pending_approval",
                authorization_id=latest.id,
                command=latest.command,
                cwd=latest.cwd,
            )
        if latest.consumed_at is None:
            return _execute(db, chat, latest, str(target))

    request = AuthorizationRequest(
        chat_id=chat.id,
        tool_call_id=f"{TOOL_NAME}-{uuid4()}",
        agent_run_id=agent_run_id,
        command=payload.command,
        cwd=payload.cwd,
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    _record_tool_message(db, chat, request, "pending_approval")
    return CommandRunResponse(
        status="pending_approval",
        authorization_id=request.id,
        command=request.command,
        cwd=request.cwd,
    )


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
        else payload.reason or "El usuario denegó la ejecución del comando."
    )
    request.decided_by_user_id = user.id
    request.decided_at = utc_now()
    db.commit()
    db.refresh(request)
    return request
