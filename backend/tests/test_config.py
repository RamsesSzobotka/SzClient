import json
from pathlib import Path

from core.config.public_config import load_public_config
from core.config.settings import Settings


def test_environment_changes_settings(monkeypatch) -> None:
    monkeypatch.setenv("APP_PORT", "9123")
    monkeypatch.setenv("CORS_ORIGINS", "https://one.example, https://two.example")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.internal:11434")

    settings = Settings(_env_file=None)

    assert settings.app_port == 9123
    assert settings.parsed_cors_origins == ["https://one.example", "https://two.example"]
    assert settings.ollama_base_url == "http://ollama.internal:11434"


def test_settings_create_data_directories(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        sqlite_path=tmp_path / "db" / "szclient.db",
        chroma_dir=tmp_path / "chroma",
    )

    settings.create_data_directories()

    assert (tmp_path / "data").is_dir()
    assert (tmp_path / "db").is_dir()
    assert (tmp_path / "chroma").is_dir()


def test_public_config_exclusions_cover_required_patterns() -> None:
    config = load_public_config()
    indexing = config["indexing"]

    assert {".git", "node_modules", ".venv"} <= set(indexing["exclude_directories"])
    assert "*.pem" in indexing["exclude_patterns"]
    assert "*.key" in indexing["exclude_patterns"]
    assert ".env*" in indexing["exclude_patterns"]
    assert indexing["exclude_extensions"]


def test_public_config_creates_default_when_missing(tmp_path: Path) -> None:
    config_path = tmp_path / "config.json"

    config = load_public_config(config_path)

    assert config_path.is_file()
    assert config["mcp"]["servers"] == {}
    assert {".git", "node_modules", ".venv"} <= set(config["indexing"]["exclude_directories"])
    assert "*.pem" in config["indexing"]["exclude_patterns"]


def test_public_config_resolves_env_placeholders(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps({"mcp": {"servers": {"demo": {"headers": {"Authorization": "{env:TEST_TOKEN}"}}}}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("TEST_TOKEN", "secret-from-env")

    config = load_public_config(config_path)

    assert config["mcp"]["servers"]["demo"]["headers"]["Authorization"] == "secret-from-env"

