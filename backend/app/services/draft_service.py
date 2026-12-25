
from datetime import datetime, timezone

from app.services.database_service import get_database


supabase = get_database()
TABLE_NAME = "pending_email_drafts"


def _get_draft(draft_id: str, conversation_key: str | None = None):
    """Fetch a draft by ID, optionally scoped to a conversation."""

    query = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("id", draft_id)
    )

    if conversation_key is not None:
        query = query.eq("conversation_key", conversation_key)

    result = query.limit(1).execute()

    return result.data[0] if result.data else None


def _update_and_fetch(
    draft_id: str,
    values: dict,
    expected_status: str,
    new_status: str,
    conversation_key: str | None = None,
):
    """Update a draft and fetch its persisted state."""

    query = (
        supabase.table(TABLE_NAME)
        .update(values)
        .eq("id", draft_id)
        .eq("status", expected_status)
    )

    if conversation_key is not None:
        query = query.eq("conversation_key", conversation_key)

    query.execute()

    draft = _get_draft(draft_id, conversation_key)

    if draft and draft["status"] == new_status:
        return draft

    return None


def create_pending_email_draft(
    conversation_key: str,
    recipient: str,
    subject: str,
    body: str,
    original_message_id: str | None = None,
) -> dict:
    """Save an email preview as a pending draft."""

    if not conversation_key.strip():
        raise ValueError("Conversation ID is required.")

    if not recipient.strip():
        raise ValueError("Recipient email is required.")

    if not subject.strip():
        raise ValueError("Email subject is required.")

    if not body.strip():
        raise ValueError("Email body is required.")

    draft_data = {
        "conversation_key": conversation_key,
        "recipient": recipient.strip(),
        "subject": subject.strip(),
        "body": body.strip(),
        "original_message_id": original_message_id,
        "status": "pending",
    }

    result = (
        supabase.table(TABLE_NAME)
        .insert(draft_data)
        .execute()
    )

    if not result.data:
        raise RuntimeError("Could not save the pending email draft.")

    return result.data[0]


def get_pending_email_draft(
    draft_id: str,
    conversation_key: str,
) -> dict | None:
    """Retrieve a pending draft belonging to a conversation."""

    draft = _get_draft(draft_id, conversation_key)

    if draft and draft["status"] == "pending":
        return draft

    return None


def get_latest_pending_email_draft(
    conversation_key: str,
) -> dict | None:
    """Get the latest pending draft for a conversation."""

    result = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("conversation_key", conversation_key)
        .eq("status", "pending")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    return result.data[0] if result.data else None


def approve_pending_email_draft(
    draft_id: str,
    conversation_key: str,
) -> dict | None:
    """Mark a pending draft as approved."""

    return _update_and_fetch(
        draft_id=draft_id,
        values={
            "status": "approved",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        expected_status="pending",
        new_status="approved",
        conversation_key=conversation_key,
    )


def mark_email_draft_saved(
    draft_id: str,
    gmail_draft_id: str,
) -> dict | None:
    """Mark an approved draft as successfully saved in Gmail."""

    if not gmail_draft_id:
        raise ValueError("Gmail draft ID is required.")

    return _update_and_fetch(
        draft_id=draft_id,
        values={
            "status": "saved",
            "gmail_draft_id": gmail_draft_id,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        expected_status="approved",
        new_status="saved",
    )


def reject_pending_email_draft(
    draft_id: str,
    conversation_key: str,
) -> dict | None:
    """Reject a pending email draft."""

    return _update_and_fetch(
        draft_id=draft_id,
        values={
            "status": "rejected",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        expected_status="pending",
        new_status="rejected",
        conversation_key=conversation_key,
    )


def mark_email_draft_failed(
    draft_id: str,
) -> dict | None:
    """Mark an approved draft as failed if Gmail creation fails."""

    return _update_and_fetch(
        draft_id=draft_id,
        values={
            "status": "failed",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        expected_status="approved",
        new_status="failed",
    )
