
from app.core.config import MAX_HISTORY_MESSAGES


# Temporary conversation storage
conversation_memory: dict[str, list[dict]] = {}


def get_history(conversation_id: str) -> list[dict]:
    """Get or create conversation history."""
    return conversation_memory.setdefault(conversation_id, [])


def add_user_message(conversation_id: str, message: str) -> list[dict]:
    """Add user message and maintain history limit."""
    history = get_history(conversation_id)

    history.append({
        "role": "user",
        "parts": [{"text": message}]
    })

    trim_history(history)
    return history


def add_ai_message(conversation_id: str, answer: str) -> list[dict]:
    """Add AI response and maintain history limit."""
    history = get_history(conversation_id)

    history.append({
        "role": "model",
        "parts": [{"text": answer}]
    })

    trim_history(history)
    return history


def trim_history(history: list[dict]) -> None:
    """Keep conversation history within configured limit."""
    while len(history) > MAX_HISTORY_MESSAGES:
        del history[:2]


def remove_last_user_message(conversation_id: str) -> None:
    """Remove user message if AI request fails."""
    history = get_history(conversation_id)

    if history and history[-1]["role"] == "user":
        history.pop()


def clear_history(conversation_id: str) -> None:
    """Clear selected conversation."""
    conversation_memory.pop(conversation_id, None)
