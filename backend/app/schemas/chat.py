
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class ClearChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
