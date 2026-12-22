
from fastapi import FastAPI

from app.api.routes.chat import router as chat_router
from app.core.logging_config import setup_logging

setup_logging()

app = FastAPI(
    title="AURA AI Agent",
    description="Your Autonomous AI Personal Assistant",
    version="1.0.0"
)

app.include_router(chat_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to AURA AI Agent!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}
