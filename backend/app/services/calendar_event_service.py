
from datetime import datetime, timezone

from app.services.database_service import get_database


supabase = get_database()
TABLE_NAME = "pending_calendar_events"


def _validate_event_times(start_time: str, end_time: str):
    """Validate timezone-aware ISO 8601 event times."""

    start = datetime.fromisoformat(
        start_time.replace("Z", "+00:00")
    )
    end = datetime.fromisoformat(
        end_time.replace("Z", "+00:00")
    )

    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError(
            "Start and end times must include timezone offsets."
        )

    if end <= start:
        raise ValueError(
            "Event end time must be after start time."
        )

    return start, end


def create_pending_calendar_event(
    conversation_key: str,
    summary: str,
    start_time: str,
    end_time: str,
    description: str = "",
    location: str = "",
):
    """Save an event preview. Does not create a Google Calendar event."""

    if not conversation_key or not conversation_key.strip():
        raise ValueError("Conversation ID is required.")

    if not summary or not summary.strip():
        raise ValueError("Event title is required.")

    start, end = _validate_event_times(
        start_time,
        end_time,
    )

    payload = {
        "conversation_key": conversation_key.strip(),
        "summary": summary.strip(),
        "description": description or "",
        "location": location or "",
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "status": "pending",
    }

    response = (
        supabase.table(TABLE_NAME)
        .insert(payload)
        .execute()
    )

    if not response.data:
        raise RuntimeError(
            "Could not save the Calendar event preview."
        )

    return response.data[0]


def get_pending_calendar_event(
    event_id: str,
    conversation_key: str,
):
    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("id", event_id)
        .eq("conversation_key", conversation_key)
        .eq("status", "pending")
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


def get_latest_pending_calendar_event(conversation_key: str):
    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("conversation_key", conversation_key)
        .eq("status", "pending")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


def _update_event_status(
    event_id: str,
    expected_status: str,
    new_status: str,
    extra_values: dict | None = None,
):
    values = {
        "status": new_status,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    if extra_values:
        values.update(extra_values)

    response = (
        supabase.table(TABLE_NAME)
        .update(values)
        .eq("id", event_id)
        .eq("status", expected_status)
        .execute()
    )

    return response.data[0] if response.data else None


def approve_pending_calendar_event(
    event_id: str,
    conversation_key: str,
):
    response = (
        supabase.table(TABLE_NAME)
        .update({
            "status": "approved",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        .eq("id", event_id)
        .eq("conversation_key", conversation_key)
        .eq("status", "pending")
        .execute()
    )

    return response.data[0] if response.data else None


def mark_calendar_event_created(
    event_id: str,
    google_event_id: str,
    html_link: str,
):
    return _update_event_status(
        event_id,
        "approved",
        "created",
        {
            "google_event_id": google_event_id,
            "html_link": html_link,
        },
    )


def mark_calendar_event_failed(event_id: str):
    return _update_event_status(
        event_id,
        "approved",
        "failed",
    )


def reject_pending_calendar_event(
    event_id: str,
    conversation_key: str,
):
    response = (
        supabase.table(TABLE_NAME)
        .update({
            "status": "rejected",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        .eq("id", event_id)
        .eq("conversation_key", conversation_key)
        .eq("status", "pending")
        .execute()
    )

    return response.data[0] if response.data else None
