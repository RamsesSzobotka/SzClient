from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import Any

from pydantic import ValidationError

from core.config.public_config import CONFIG_PATH
from models.McpModel import (
    McpLocalServer,
    McpRemoteServer,
    McpTimeout,
    parse_mcp_server,
    validate_server_name,
)


_SENSITIVE_NAME = re.compile(
    r"(api[_-]?key|auth|credential|password|secret|token)", re.IGNORECASE
)
_ENV_REFERENCE = re.compile(r"\{env:[A-Za-z_][A-Za-z0-9_]*\}")


class McpConfigError(Exception):
    pass


class McpConfigValidationError(McpConfigError):
    pass


class McpConfigNotFoundError(McpConfigError):
    pass


class McpConfigConflictError(McpConfigError):
    pass


class McpConfigIOError(McpConfigError):
    pass


def _validate_mcp_section(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise McpConfigValidationError("La sección mcp debe ser un objeto JSON.")
    if set(value) - {"timeout", "servers"}:
        raise McpConfigValidationError("La sección mcp contiene campos no admitidos.")
    timeout = value.get("timeout")
    if timeout is not None:
        try:
            McpTimeout.model_validate(timeout)
        except ValidationError as error:
            raise McpConfigValidationError(
                "La configuración de timeout MCP no es válida."
            ) from error
    servers = value.get("servers", {})
    if not isinstance(servers, dict):
        raise McpConfigValidationError(
            "La lista de servidores MCP debe ser un objeto JSON."
        )
    for name, server in servers.items():
        try:
            validate_server_name(name)
            parsed = parse_mcp_server(server)
            _validate_secret_references(parsed)
        except ValueError as error:
            raise McpConfigValidationError(
                f"El servidor MCP «{name}» no es válido: {error}"
            ) from error
    result = dict(value)
    result["servers"] = servers
    return result


def _validate_configuration(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise McpConfigValidationError("config.json debe contener un objeto JSON.")
    config = deepcopy(value)
    mcp = config.get("mcp", {})
    config["mcp"] = _validate_mcp_section(mcp)
    return config


def _validate_secret_references(
    server: McpLocalServer | McpRemoteServer,
) -> None:
    values = server.environment if isinstance(server, McpLocalServer) else server.headers
    for key, value in values.items():
        if _SENSITIVE_NAME.search(key) and not _ENV_REFERENCE.search(value):
            raise McpConfigValidationError(
                f"El campo «{key}» debe usar una referencia {{env:NOMBRE}}."
            )


class McpConfigStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = RLock()
        self._snapshot: tuple[str, int | None, dict[str, Any]] | None = None

    def get_timeouts(self) -> dict[str, int]:
        with self._lock:
            config = self._load_locked()
            timeout = config["mcp"].get("timeout") or {}
            return {key: value for key, value in timeout.items() if value is not None}

    def list_servers(self) -> list[dict[str, Any]]:
        with self._lock:
            config = self._load_locked()
            return [
                {"name": name, "server": deepcopy(server)}
                for name, server in config["mcp"]["servers"].items()
            ]

    def create_server(
        self, name: str, server: McpLocalServer | McpRemoteServer
    ) -> dict[str, Any]:
        with self._lock:
            config = self._load_locked()
            servers = config["mcp"]["servers"]
            if name in servers:
                raise McpConfigConflictError("Ya existe un servidor con ese nombre.")
            server_data = server.model_dump(mode="json", exclude_none=True)
            _validate_secret_references(server)
            servers[name] = server_data
            self._write_locked(config)
            return {"name": name, "server": deepcopy(server_data)}

    def update_server(
        self, name: str, server: McpLocalServer | McpRemoteServer
    ) -> dict[str, Any]:
        with self._lock:
            config = self._load_locked()
            servers = config["mcp"]["servers"]
            if name not in servers:
                raise McpConfigNotFoundError("No se encontró el servidor MCP.")
            server_data = server.model_dump(mode="json", exclude_none=True)
            _validate_secret_references(server)
            servers[name] = server_data
            self._write_locked(config)
            return {"name": name, "server": deepcopy(server_data)}

    def delete_server(self, name: str) -> None:
        with self._lock:
            config = self._load_locked()
            servers = config["mcp"]["servers"]
            if name not in servers:
                raise McpConfigNotFoundError("No se encontró el servidor MCP.")
            del servers[name]
            self._write_locked(config)

    def _load_locked(self) -> dict[str, Any]:
        try:
            raw = self.path.read_bytes()
            modified_ns = self.path.stat().st_mtime_ns
        except FileNotFoundError:
            raw = b'{"mcp":{"servers":{}}}'
            modified_ns = None
        except OSError as error:
            raise McpConfigIOError("No se pudo leer la configuración MCP.") from error

        digest = sha256(raw).hexdigest()
        if self._snapshot is not None and digest == self._snapshot[0]:
            if modified_ns != self._snapshot[1]:
                self._snapshot = (digest, modified_ns, self._snapshot[2])
            return deepcopy(self._snapshot[2])

        try:
            decoded = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise McpConfigValidationError(
                "El archivo config.json no contiene JSON válido."
            ) from error
        config = _validate_configuration(decoded)
        self._snapshot = (digest, modified_ns, config)
        return deepcopy(config)

    def _write_locked(self, config: dict[str, Any]) -> None:
        validated = _validate_configuration(config)
        content = (json.dumps(validated, indent=2, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
        temporary_path: Path | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="wb",
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                dir=self.path.parent,
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(content)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.replace(temporary_path, self.path)
        except OSError as error:
            raise McpConfigIOError("No se pudo guardar la configuración MCP.") from error
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

        modified_ns = self.path.stat().st_mtime_ns
        self._snapshot = (sha256(content).hexdigest(), modified_ns, validated)


mcp_config_store = McpConfigStore(CONFIG_PATH)


def list_mcp_servers() -> list[dict[str, Any]]:
    return mcp_config_store.list_servers()


def get_mcp_timeouts() -> dict[str, int]:
    return mcp_config_store.get_timeouts()


def create_mcp_server(
    name: str, server: McpLocalServer | McpRemoteServer
) -> dict[str, Any]:
    return mcp_config_store.create_server(name, server)


def update_mcp_server(
    name: str, server: McpLocalServer | McpRemoteServer
) -> dict[str, Any]:
    return mcp_config_store.update_server(name, server)


def delete_mcp_server(name: str) -> None:
    mcp_config_store.delete_server(name)
