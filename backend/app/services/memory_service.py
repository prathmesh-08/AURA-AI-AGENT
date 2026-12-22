
from app.services.database_service import get_database
from app.core.config import MAX_HISTORY_MESSAGES


supabase = get_database()


def get_conversation(conversation_id: str) -> str:
    """Get or create a conversation in Supabase."""

    result = supabase.table("conversations").upsert(
        {"conversation_key": conversation_id},
        on_conflict="conversation_key"
    ).execute()

    return str(result.data[0]["id"])


def get_history(conversation_id: str) -> list[dict]:
    """Retrieve conversation history from Supabase."""

    db_id = get_conversation(conversation_id)

    result = (
        supabase.table("messages")
        .select("role, content")
        .eq("conversation_id", db_id)
        .order("created_at")
        .execute()
    )

    history = [
        {
            "role": item["role"],
            "parts": [{"text": item["content"]}]
        }
        for item in result.data
    ]

    return history[-MAX_HISTORY_MESSAGES:]


def add_user_message(conversation_id: str, message: str) -> list[dict]:
    """Save user message permanently."""

    db_id = get_conversation(conversation_id)

    supabase.table("messages").insert({
        "conversation_id": db_id,
        "role": "user",
        "content": message
    }).execute()

    return get_history(conversation_id)


def add_ai_message(conversation_id: str, answer: str) -> list[dict]:
    """Save AI response permanently."""

    db_id = get_conversation(conversation_id)

    supabase.table("messages").insert({
        "conversation_id": db_id,
        "role": "model",
        "content": answer
    }).execute()

    return get_history(conversation_id)


def remove_last_user_message(conversation_id: str) -> None:
    """Remove the latest user message after an AI failure."""

    db_id = get_conversation(conversation_id)

    result = (
        supabase.table("messages")
        .select("id")
        .eq("conversation_id", db_id)
        .eq("role", "user")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    if result.data:
        supabase.table("messages").delete().eq(
            "id", result.data[0]["id"]
        ).execute()


def clear_history(conversation_id: str) -> None:
    """Delete a conversation and its messages."""

    supabase.table("conversations").delete().eq(
        "conversation_key", conversation_id
    ).execute()
