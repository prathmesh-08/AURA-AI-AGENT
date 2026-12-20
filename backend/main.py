
from fastapi import FastAPI

app = FastAPI(
    title="AURA AI Agent",
    description="Your Autonomous AI Personal Assistant",
    version="1.0.0"
)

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
