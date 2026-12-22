
from fastapi import APIRouter, HTTPException

from app.schemas.chat import ChatRequest, ClearChatRequest
from app.services.ai_service import generate_ai_response
from app.services.memory_service import (
    add_user_message,
    add_ai_message,
    remove_last_user_message,
    clear_history,
)

router = APIRouter()


@router.post("/chat")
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

    history = add_user_message(conversation_id, message)

    try:
        answer = generate_ai_response(history)
        add_ai_message(conversation_id, answer)

        return {
            "conversation_id": conversation_id,
            "user_message": message,
            "aura_response": answer,
            "history_messages": len(history)
        }

    except Exception as error:
        print(
            f"AURA CHAT ERROR: {type(error).__name__}: {error}"
        )

        remove_last_user_message(conversation_id)

        raise HTTPException(
            status_code=502,
            detail="AI service request failed. Please try again."
        ) from error


@router.post("/chat/clear")
def clear_chat(request: ClearChatRequest):

    conversation_id = request.conversation_id.strip()

    if not conversation_id:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank"
        )

    clear_history(conversation_id)

    return {
        "message": "Conversation memory cleared successfully",
        "conversation_id": conversation_id
    }
