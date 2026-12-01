import json
import os
from pathlib import Path
from typing import Any


CONFIG_PATH = Path(__file__).with_name("config.json")
ENV_PLACEHOLDER_PREFIX = "{env:"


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
    config_path = path or CONFIG_PATH
    with config_path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)

    if not isinstance(config, dict):
        raise ValueError("config.json debe contener un objeto JSON")

    return _resolve_placeholders(config)
