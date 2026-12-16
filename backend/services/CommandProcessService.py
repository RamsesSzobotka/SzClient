"""Registro en memoria de comandos ejecutados en segundo plano.

La salida se captura en un archivo temporal fuera del workspace para no
ensuciar los cambios del proyecto. Cada proceso pertenece a un chat.
"""

import os
import secrets
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

_OUTPUT_DIR = Path(tempfile.gettempdir()) / "szclient-command-outputs"
_LOCK = threading.Lock()


@dataclass(frozen=True)
class BackgroundProcessStatus:
    process_id: str
    pid: int
    command: str
    cwd: str
    state: str
    exit_code: int | None
    output: str


@dataclass
class _BackgroundProcess:
    process_id: str
    chat_id: str
    command: str
    cwd: str
    process: subprocess.Popen
    output_path: Path


# shortcut: los procesos terminados siguen en el registro hasta que se elimina
# el chat o se detiene el backend; añadir TTL si se acumulan muchas ejecuciones.
_PROCESSES: dict[str, _BackgroundProcess] = {}


def _new_process_id() -> str:
    with _LOCK:
        process_id = secrets.token_urlsafe(16)
        while process_id in _PROCESSES:
            process_id = secrets.token_urlsafe(16)
    return process_id


def _read_output(path: Path, limit: int) -> str:
    # Hasta 4 bytes por carácter UTF-8; se lee un poco más para detectar truncado.
    max_bytes = (limit + 1) * 4
    try:
        with path.open("rb") as handle:
            data = handle.read(max_bytes)
    except OSError:
        return ""
    output = data.decode("utf-8", errors="replace")
    if len(output) > limit:
        return f"{output[:limit]}\n…salida truncada."
    return output


def _status(record: _BackgroundProcess, limit: int) -> BackgroundProcessStatus:
    exit_code = record.process.poll()
    return BackgroundProcessStatus(
        process_id=record.process_id,
        pid=record.process.pid,
        command=record.command,
        cwd=record.cwd,
        state="running" if exit_code is None else "exited",
        exit_code=exit_code,
        output=_read_output(record.output_path, limit),
    )


def start(chat_id: str, command: str, cwd: str, limit: int) -> BackgroundProcessStatus:
    _OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    process_id = _new_process_id()
    output_path = _OUTPUT_DIR / f"{process_id}.log"
    creationflags = (
        getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    )
    try:
        with output_path.open("wb") as output_file:
            process = subprocess.Popen(
                command,
                shell=True,
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=output_file,
                stderr=subprocess.STDOUT,
                start_new_session=os.name != "nt",
                creationflags=creationflags,
            )
    except OSError:
        output_path.unlink(missing_ok=True)
        raise
    record = _BackgroundProcess(
        process_id=process_id,
        chat_id=chat_id,
        command=command,
        cwd=cwd,
        process=process,
        output_path=output_path,
    )
    with _LOCK:
        _PROCESSES[process_id] = record
    return _status(record, limit)


def get_status(
    chat_id: str, process_id: str, limit: int
) -> BackgroundProcessStatus | None:
    with _LOCK:
        record = _PROCESSES.get(process_id)
    if record is None or record.chat_id != chat_id:
        return None
    return _status(record, limit)


def _terminate_tree(record: _BackgroundProcess) -> None:
    process = record.process
    if process.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def _remove(record: _BackgroundProcess) -> None:
    with _LOCK:
        _PROCESSES.pop(record.process_id, None)
    try:
        record.output_path.unlink(missing_ok=True)
    except OSError:
        pass


def stop(
    chat_id: str, process_id: str, limit: int
) -> BackgroundProcessStatus | None:
    with _LOCK:
        record = _PROCESSES.get(process_id)
    if record is None or record.chat_id != chat_id:
        return None
    _terminate_tree(record)
    return _status(record, limit)


def stop_chat(chat_id: str) -> None:
    with _LOCK:
        records = [
            record for record in _PROCESSES.values() if record.chat_id == chat_id
        ]
    for record in records:
        _terminate_tree(record)
        _remove(record)


def stop_all() -> None:
    with _LOCK:
        records = list(_PROCESSES.values())
    for record in records:
        _terminate_tree(record)
        _remove(record)
