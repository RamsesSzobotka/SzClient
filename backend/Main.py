import logging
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
logger = logging.getLogger("szclient.startup")

settings = get_settings()


def _run_startup_tasks() -> None:
    command.upgrade(Config(str(BACKEND_ROOT / "alembic.ini")), "head")
    with SessionLocal() as db:
        interrupted = interrupt_stale_streaming_messages(db)
    if interrupted:
        logger.warning(
            "Marked %s orphaned streaming messages as interrupted", interrupted
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.startup_tasks_enabled:
        _run_startup_tasks()
    await mcp_manager.start()
    try:
        yield
    finally:
        await mcp_manager.stop()
        CommandProcessService.stop_all()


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
