
from fastapi import APIRouter, Depends, HTTPException, Query
import logging
from app.core.auth import AuthenticatedUser, get_authenticated_user

from app.schemas.calendar_event import (
    CalendarEventApprovalRequest,
    CalendarEventRejectionRequest,
)

from app.services.calendar_event_service import (
    get_pending_calendar_event,
    approve_pending_calendar_event,
    mark_calendar_event_created,
    mark_calendar_event_failed,
    reject_pending_calendar_event,
)

from app.services.calendar_service import (
    create_calendar_event,
    get_upcoming_events,
)


router = APIRouter(
    prefix="/calendar/events",
    tags=["Calendar Events"],
)
logger = logging.getLogger(__name__)


@router.get("")
def list_upcoming_calendar_events(
    max_results: int = Query(default=20, ge=1, le=50),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Return upcoming events from the connected Google Calendar."""

    try:
        events = get_upcoming_events(max_results=max_results)
        return {
            "events": events,
            "count": len(events),
        }
    except Exception as error:
        logger.error("Calendar fetch failed", extra={"error_type": type(error).__name__})
        raise HTTPException(
            status_code=502,
            detail="Could not fetch Google Calendar events.",
        ) from error


@router.post("/{event_id}/approve")
def approve_calendar_event(
    event_id: str,
    request: CalendarEventApprovalRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Create a Google Calendar event after explicit approval."""

    conversation_key = request.conversation_key.strip()

    if not conversation_key:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank.",
        )

    pending_event = get_pending_calendar_event(
        event_id,
        conversation_key,
    )

    if not pending_event:
        raise HTTPException(
            status_code=404,
            detail="Pending Calendar event not found or already processed.",
        )

    approved_event = approve_pending_calendar_event(
        event_id,
        conversation_key,
    )

    if not approved_event:
        raise HTTPException(
            status_code=409,
            detail="Event is no longer pending approval.",
        )

    try:
        result = create_calendar_event(
            summary=approved_event["summary"],
            start_time=approved_event["start_time"],
            end_time=approved_event["end_time"],
            description=approved_event.get("description") or "",
            location=approved_event.get("location") or "",
        )

        google_event_id = result.get("event_id")

        if not google_event_id:
            raise RuntimeError(
                "Google Calendar did not return an event ID."
            )

        saved_event = mark_calendar_event_created(
            event_id,
            google_event_id,
            result.get("html_link") or "",
        )

        if not saved_event:
            raise RuntimeError(
                "Calendar event was created, but database status "
                "could not be updated. Check Google Calendar before retrying."
            )

        return {
            "message": "Calendar event successfully created.",
            "status": "created",
            "event_id": google_event_id,
            "summary": result.get("summary"),
            "html_link": result.get("html_link"),
            "start_time": approved_event["start_time"],
            "end_time": approved_event["end_time"],
        }

    except Exception as error:
        logger.error(
            "Calendar event approval failed",
            extra={"error_type": type(error).__name__},
        )

        mark_calendar_event_failed(event_id)

        raise HTTPException(
            status_code=502,
            detail=(
                "Approval was recorded, but Calendar event creation "
                "could not be confirmed. Check Google Calendar before "
                "attempting another event."
            ),
        ) from error


@router.post("/{event_id}/reject")
def reject_calendar_event(
    event_id: str,
    request: CalendarEventRejectionRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Reject a pending event without creating it."""

    conversation_key = request.conversation_key.strip()

    if not conversation_key:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank.",
        )

    rejected_event = reject_pending_calendar_event(
        event_id,
        conversation_key,
    )

    if not rejected_event:
        raise HTTPException(
            status_code=404,
            detail="Pending Calendar event not found or already processed.",
        )

    return {
        "message": "Calendar event rejected.",
        "status": "rejected",
        "event_id": event_id,
    }
