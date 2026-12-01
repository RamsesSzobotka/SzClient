from fastapi import FastAPI
from routes.UserRoutes import router as user_router

app = FastAPI(title="SzClient API", version="0.1.0")

app.include_router(user_router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
