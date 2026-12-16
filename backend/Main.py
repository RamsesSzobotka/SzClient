import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config.settings import get_settings
from core.db.database import SessionLocal
from routes.AgentRoutes import router as agent_router
from routes.AttachmentRoutes import router as attachment_router
from routes.AuthRoutes import router as auth_router
from routes.ChatRoutes import router as chat_router
from routes.CommandRoutes import router as command_router
from routes.McpRoutes import router as mcp_router
from routes.ModelRoutes import router as model_router
from routes.ProviderRoutes import router as provider_router
from routes.WorkspaceRoutes import router as workspace_router
from services import CommandProcessService
from services.ChatService import interrupt_stale_streaming_messages
from services.McpClientService import mcp_manager

BACKEND_ROOT = Path(__file__).resolve().parent

# Setup logging to stderr
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stderr,
    force=True,
)
logger = logging.getLogger("szclient.startup")
logger.setLevel(logging.DEBUG)

settings = get_settings()


def _run_startup_tasks() -> None:
    logger.info("Startup: running alembic upgrade")
    import subprocess
    import sys
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(BACKEND_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            logger.error("Startup: alembic upgrade failed with return code %d", result.returncode)
            logger.error("STDOUT: %s", result.stdout)
            logger.error("STDERR: %s", result.stderr)
            raise RuntimeError(f"Alembic upgrade failed: {result.stderr}")
        logger.info("Startup: alembic upgrade done")
        logger.debug("Alembic stdout: %s", result.stdout)
    except subprocess.TimeoutExpired:
        logger.error("Startup: alembic upgrade TIMEOUT after 30 seconds")
        raise RuntimeError("Alembic upgrade timed out")
    except Exception as e:
        logger.exception("Startup: alembic upgrade failed: %s", e)
        raise
    
    try:
        with SessionLocal() as db:
            interrupted = interrupt_stale_streaming_messages(db)
        if interrupted:
            logger.warning(
                "Marked %s orphaned streaming messages as interrupted", interrupted
            )
    except Exception as e:
        logger.exception("Startup: interrupt check failed: %s", e)
        raise
    logger.info("Startup: tasks complete")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Lifespan: starting up")
    if settings.startup_tasks_enabled:
        logger.info("Lifespan: running startup tasks")
        _run_startup_tasks()
        logger.info("Lifespan: startup tasks done")
    logger.info("Lifespan: starting MCP manager")
    await mcp_manager.start()
    logger.info("Lifespan: MCP manager started, yielding")
    try:
        yield
    finally:
        logger.info("Lifespan: shutting down")
        await mcp_manager.stop()
        CommandProcessService.stop_all()
        logger.info("Lifespan: shutdown complete")


app = FastAPI(title="SzClient API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(agent_router)
app.include_router(attachment_router)
app.include_router(chat_router)
app.include_router(command_router)
app.include_router(model_router)
app.include_router(mcp_router)
app.include_router(provider_router)
app.include_router(workspace_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.app_host, port=settings.app_port)
