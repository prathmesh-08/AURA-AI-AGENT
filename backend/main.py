
import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from google import genai

load_dotenv()

app = FastAPI(
    title="AURA AI Agent",
    description="Your Autonomous AI Personal Assistant",
    version="1.0.0"
)

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY not found in .env file")

client = genai.Client(api_key=api_key)

# Temporary conversation memory
conversation_memory: dict[str, list[dict]] = {}

# Maximum 20 messages per conversation
MAX_HISTORY_MESSAGES = 20


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class ClearChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)


@app.get("/")
def home():
    return {
        "message": "Welcome to AURA AI Agent!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/chat")
def chat(request: ChatRequest):

    conversation_id = request.conversation_id.strip()
    message = request.message.strip()

    if not conversation_id:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank"
        )

    if not message:
        raise HTTPException(
            status_code=422,
            detail="Message cannot be blank"
        )

    history = conversation_memory.setdefault(conversation_id, [])

    # Add user message
    history.append({
        "role": "user",
        "parts": [{"text": message}]
    })

    # Limit history BEFORE sending it to Gemini
    while len(history) > MAX_HISTORY_MESSAGES:
        del history[:2]

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=history
        )

        answer = response.text

        if not answer:
            raise ValueError("Empty response from AI")

        # Add AI response
        history.append({
            "role": "model",
            "parts": [{"text": answer}]
        })

        # Safety limit after receiving response
        while len(history) > MAX_HISTORY_MESSAGES:
            del history[:2]

        return {
            "conversation_id": conversation_id,
            "user_message": message,
            "aura_response": answer,
            "history_messages": len(history)
        }

    except Exception as e:

        # Remove failed user message
        if history and history[-1]["role"] == "user":
            history.pop()

        raise HTTPException(
            status_code=502,
            detail="AI service request failed. Please try again."
        ) from e


@app.post("/chat/clear")
def clear_chat(request: ClearChatRequest):

    conversation_id = request.conversation_id.strip()

    if not conversation_id:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank"
        )

    conversation_memory.pop(conversation_id, None)

    return {
        "message": "Conversation memory cleared successfully",
        "conversation_id": conversation_id
    }
