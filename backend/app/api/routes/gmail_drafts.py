
from fastapi import APIRouter, Depends, HTTPException
import logging
from app.core.auth import AuthenticatedUser, get_authenticated_user

from app.schemas.email_draft import (
    EmailDraftApprovalRequest,
    EmailDraftRejectionRequest,
)

from app.services.draft_service import (
    get_pending_email_draft,
    approve_pending_email_draft,
    mark_email_draft_saved,
    reject_pending_email_draft,
    mark_email_draft_failed,
)

from app.services.gmail_service import (
    create_gmail_draft,
    create_reply_draft,
)


router = APIRouter(prefix="/gmail/drafts", tags=["Gmail Drafts"])
logger = logging.getLogger(__name__)


@router.post("/{draft_id}/approve")
def approve_email_draft(
    draft_id: str,
    request: EmailDraftApprovalRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Save a pending email to Gmail only after explicit approval."""

    conversation_key = request.conversation_key.strip()

    if not conversation_key:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank."
        )

    pending_draft = get_pending_email_draft(
        draft_id,
        conversation_key,
    )

    if not pending_draft:
        raise HTTPException(
            status_code=404,
            detail="Pending draft not found or already processed."
        )

    approved_draft = approve_pending_email_draft(
        draft_id,
        conversation_key,
    )

    if not approved_draft:
        raise HTTPException(
            status_code=409,
            detail="Draft is no longer pending approval."
        )

    try:
        original_message_id = approved_draft.get(
            "original_message_id"
        )

        if original_message_id:
            gmail_result = create_reply_draft(
                original_message_id=original_message_id,
                body=approved_draft["body"],
            )
        else:
            gmail_result = create_gmail_draft(
                to=approved_draft["recipient"],
                subject=approved_draft["subject"],
                body=approved_draft["body"],
            )

        gmail_draft_id = (
            gmail_result.get("id")
            or gmail_result.get("draft_id")
        )

        if not gmail_draft_id:
            raise RuntimeError(
                "Gmail did not return a draft ID."
            )

        saved_draft = mark_email_draft_saved(
            draft_id,
            gmail_draft_id,
        )

        if not saved_draft:
            raise RuntimeError(
                "Gmail draft was created, but database status "
                "could not be updated."
            )

        return {
            "message": "Email draft successfully saved to Gmail.",
            "status": "saved",
            "gmail_draft_id": gmail_draft_id,
            "email": {
                "recipient": approved_draft["recipient"],
                "subject": approved_draft["subject"],
            },
            "sent": False,
        }

    except Exception as error:
        logger.error(
            "Gmail draft approval failed",
            extra={"error_type": type(error).__name__},
        )

        mark_email_draft_failed(draft_id)

        raise HTTPException(
            status_code=502,
            detail=(
                "Approval was recorded, but Gmail draft creation "
                "failed. This draft cannot be approved again "
                "automatically."
            ),
        ) from error


@router.post("/{draft_id}/reject")
def reject_email_draft(
    draft_id: str,
    request: EmailDraftRejectionRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    """Reject a pending email draft."""

    conversation_key = request.conversation_key.strip()

    if not conversation_key:
        raise HTTPException(
            status_code=422,
            detail="Conversation ID cannot be blank."
        )

    rejected_draft = reject_pending_email_draft(
        draft_id,
        conversation_key,
    )

    if not rejected_draft:
        raise HTTPException(
            status_code=404,
            detail="Pending draft not found or already processed."
        )

    return {
        "message": "Email draft rejected.",
        "status": "rejected",
        "draft_id": draft_id,
    }
