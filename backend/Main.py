from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config.settings import get_settings
from routes.AuthRoutes import router as auth_router
from routes.ChatRoutes import router as chat_router
from routes.ModelRoutes import router as model_router
from routes.WorkspaceRoutes import router as workspace_router

settings = get_settings()

app = FastAPI(title="SzClient API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.parsed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(model_router)
app.include_router(workspace_router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.app_host, port=settings.app_port)
