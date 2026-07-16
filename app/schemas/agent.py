from typing import Any

from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Customer message")
    user_id: str = Field(default="anonymous", description="Customer user id")
    session_id: str | None = Field(default=None, description="Conversation session id")


class AgentChatResponse(BaseModel):
    success: bool
    user_id: str
    session_id: str | None = None
    processing_time: str
    answer: str
    data: dict[str, Any]
