from fastapi import FastAPI
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
)


@app.get("/")
def root():
    return {
        "message": "School Management System API",
        "status": "running",
    }


@app.get("/api/health")
def health():
    return {"status": "healthy"}