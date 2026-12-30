from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError

from app.core.errors import (
    request_validation_handler,
    unhandled_exception_handler,
)
from app.core.logging_config import setup_logging

from app.api.routes.chat import router as chat_router
from app.api.routes.gmail_drafts import router as gmail_drafts_router
from app.api.routes.calendar_events import router as calendar_events_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.activity import router as activity_router
from app.api.routes.documents import router as documents_router


app = FastAPI(
    title="AURA AI Agent",
    description="Your Autonomous AI Personal Assistant",
    version="1.0.0"
)

setup_logging()

app.add_exception_handler(
    RequestValidationError,
    request_validation_handler,
)
app.add_exception_handler(
    Exception,
    unhandled_exception_handler,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(gmail_drafts_router)
app.include_router(calendar_events_router)
app.include_router(tasks_router)
app.include_router(activity_router)
app.include_router(documents_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to AURA AI Agent!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}