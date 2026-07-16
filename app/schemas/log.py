from typing import Any

from pydantic import BaseModel


class AgentLogListResponse(BaseModel):
    success: bool
    data: list[dict[str, Any]]
