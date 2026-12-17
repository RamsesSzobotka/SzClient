from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]

# El .env se carga una sola vez en os.environ; Settings y public_config leen de ahí.
load_dotenv(BACKEND_ROOT / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        extra="ignore",
    )

    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    data_dir: Path = Path("./data")
    sqlite_path: Path = Path("./core/db/storage/szclient.db")
    chroma_dir: Path = Path("./core/db/storage/chroma")
    ollama_base_url: str = "http://127.0.0.1:11434"
    opencode_zen_base_url: str = "https://opencode.ai/zen/v1"
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    ollama_cloud_base_url: str = "https://ollama.com/v1"
    ollama_timeout: int = Field(default=120, ge=1)
    cloud_provider_timeout: int = Field(default=120, ge=1)
    startup_tasks_enabled: bool = True
    session_cookie_secure: bool = False
    session_max_age_seconds: int = Field(default=604800, ge=60)
    provider_encryption_key: SecretStr | None = None
    agents_prompts_dir: Path = Path("./core/config/agents")
    approval_timeout_seconds: int = Field(default=300, ge=1)
    # Presupuesto en caracteres del historial enviado al proveedor (~4 chars/token).
    history_max_chars: int = Field(default=48000, ge=1000)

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
