
from fastapi import APIRouter, Depends, HTTPException
from app.core.auth import AuthenticatedUser, get_authenticated_user

from app.schemas.chat import ChatRequest, ClearChatRequest
from app.agent.graph import run_agent

from app.services.memory_service import (
    add_user_message,
    add_ai_message,
    remove_last_user_message,
    clear_history,
)

from app.services.draft_service import (
    get_latest_pending_email_draft,
)

from app.services.calendar_event_service import (
    get_latest_pending_calendar_event,
)


router = APIRouter()


@router.post("/chat")
def chat(
    request: ChatRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):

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
        answer = run_agent(history, conversation_id)

        add_ai_message(conversation_id, answer)

        pending_draft = get_latest_pending_email_draft(
            conversation_id
        )

        pending_calendar_event = (
            get_latest_pending_calendar_event(conversation_id)
        )

        return {
            "conversation_id": conversation_id,
            "user_message": message,
            "aura_response": answer,
            "history_messages": len(history),
            "pending_draft": pending_draft,
            "pending_calendar_event": pending_calendar_event,
        }

    except Exception as error:
        print(
            f"AURA AGENT ERROR: {type(error).__name__}: {error}"
        )

        remove_last_user_message(conversation_id)

        raise HTTPException(
            status_code=502,
            detail="AI agent request failed. Please try again."
        ) from error


@router.post("/chat/clear")
def clear_chat(
    request: ClearChatRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):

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
