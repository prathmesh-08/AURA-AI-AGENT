from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.auth import AuthenticatedUser, get_authenticated_user

from app.services.task_service import list_activity


router = APIRouter(prefix="/activity", tags=["Activity"])


@router.get("")
def get_activity(
    conversation_key: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        activities = list_activity(conversation_key, limit)
        return {
            "activities": activities,
            "count": len(activities),
        }
    except Exception as error:
        print(f"ACTIVITY FETCH ERROR: {type(error).__name__}: {error}")
        raise HTTPException(
            502,
            "Could not fetch activity history.",
        ) from error