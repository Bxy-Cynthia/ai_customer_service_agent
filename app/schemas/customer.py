from typing import Any

from pydantic import BaseModel, Field


class CustomerMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Customer message content")
    user_id: str = Field(default="anonymous", description="Customer user id")
    session_id: str | None = Field(default=None, description="Conversation session id")


class CustomerMessageResponse(BaseModel):
    success: bool
    user_id: str
    session_id: str | None = None
    processing_time: str
    data: dict[str, Any]


class ErrorResponse(BaseModel):
    success: bool = False
    detail: str
