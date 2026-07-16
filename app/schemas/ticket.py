from typing import Any

from pydantic import BaseModel, Field


class TicketCreateRequest(BaseModel):
    description: str = Field(..., min_length=1)
    category: str = "其他"
    priority: str = "MEDIUM"
    order_id: str | None = None
    user_id: str = "anonymous"
    session_id: str | None = None


class TicketStatusUpdateRequest(BaseModel):
    status: str = Field(..., description="OPEN, IN_PROGRESS, RESOLVED, CLOSED")
    resolution: str | None = None


class TicketResponse(BaseModel):
    success: bool
    data: dict[str, Any]


class TicketListResponse(BaseModel):
    success: bool
    data: list[dict[str, Any]]
