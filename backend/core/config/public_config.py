import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any


CONFIG_PATH = Path(__file__).with_name("config.json")
ENV_PLACEHOLDER_PREFIX = "{env:"

DEFAULT_CONFIG: dict[str, Any] = {
    "mcp": {
        "timeout": {
            "startup": 30000,
            "catalog": 30000,
            "execution": 600000,
        },
        "servers": {},
    },
    "indexing": {
        "exclude_directories": [
            ".git",
            "node_modules",
            ".venv",
            "venv",
            "__pycache__",
            "dist",
            "build",
            ".pytest_cache",
            ".ruff_cache",
            ".mypy_cache",
        ],
        "exclude_extensions": [
            ".exe",
            ".dll",
            ".bin",
            ".dat",
            ".dylib",
            ".iso",
            ".so",
            ".zip",
            ".tar",
            ".gz",
            ".7z",
            ".rar",
            ".xlsx",
            ".png",
            ".jpg",
            ".jpeg",
            ".gif",
            ".bmp",
            ".ico",
            ".mp3",
            ".mp4",
            ".wav",
        ],
        "exclude_patterns": ["*.pem", "*.key", ".env", ".env*"],
    },
}


def ensure_config_file(path: Path | None = None) -> Path:
    """Crea un config.json genérico si todavía no existe."""
    config_path = path or CONFIG_PATH
    if config_path.exists():
        return config_path

    config_path.parent.mkdir(parents=True, exist_ok=True)
    content = (json.dumps(DEFAULT_CONFIG, indent=2, ensure_ascii=False) + "\n").encode(
        "utf-8"
    )
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="wb",
            prefix=f".{config_path.name}.",
            suffix=".tmp",
            dir=config_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, config_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()

    return config_path


def _resolve_placeholders(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _resolve_placeholders(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_resolve_placeholders(item) for item in value]
    if isinstance(value, str) and value.startswith(ENV_PLACEHOLDER_PREFIX) and value.endswith("}"):
        variable = value[len(ENV_PLACEHOLDER_PREFIX):-1]
        return os.getenv(variable, "")
    return value


def load_public_config(path: Path | None = None) -> dict[str, Any]:
    config_path = ensure_config_file(path)
    with config_path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)

    if not isinstance(config, dict):
        raise ValueError("config.json debe contener un objeto JSON")

    return _resolve_placeholders(config)


ensure_config_file()
