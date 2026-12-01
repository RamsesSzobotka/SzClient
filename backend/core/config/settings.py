from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    data_dir: Path = Path("./data")
    sqlite_path: Path = Path("./core/db/storage/szclient.db")
    chroma_dir: Path = Path("./core/db/storage/chroma")
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_timeout: int = Field(default=120, ge=1)
    session_cookie_secure: bool = False
    session_max_age_seconds: int = Field(default=604800, ge=60)
    provider_encryption_key: SecretStr | None = None

    @property
    def parsed_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def resolved_path(self, path: Path) -> Path:
        resolved = path if path.is_absolute() else BACKEND_ROOT / path
        return resolved.resolve()

    def create_data_directories(self) -> None:
        self.resolved_path(self.data_dir).mkdir(parents=True, exist_ok=True)
        self.resolved_path(self.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        self.resolved_path(self.chroma_dir).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.create_data_directories()
    return settings
