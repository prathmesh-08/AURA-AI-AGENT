
from pydantic import BaseModel, Field


class CalendarEventApprovalRequest(BaseModel):
    conversation_key: str = Field(
        min_length=1,
        max_length=100,
    )


class CalendarEventRejectionRequest(BaseModel):
    conversation_key: str = Field(
        min_length=1,
        max_length=100,
    )
