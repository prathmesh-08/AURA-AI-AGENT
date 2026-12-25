
from pydantic import BaseModel, Field


class EmailDraftApprovalRequest(BaseModel):
    conversation_key: str = Field(min_length=1, max_length=100)


class EmailDraftRejectionRequest(BaseModel):
    conversation_key: str = Field(min_length=1, max_length=100)
