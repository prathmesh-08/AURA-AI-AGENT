
from fastapi import FastAPI

from app.api.routes.chat import router as chat_router
from app.api.routes.gmail_drafts import router as gmail_drafts_router
from app.api.routes.calendar_events import router as calendar_events_router


app = FastAPI(
    title="AURA AI Agent",
    description="Your Autonomous AI Personal Assistant",
    version="1.0.0"
)

app.include_router(chat_router)
app.include_router(gmail_drafts_router)
app.include_router(calendar_events_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to AURA AI Agent!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }
