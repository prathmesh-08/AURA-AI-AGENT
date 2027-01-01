from pydantic import BaseModel, Field


class DocumentQuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    top_k: int | None = Field(default=None, ge=1, le=20)
    similarity_threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )
