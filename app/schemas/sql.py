from typing import Any

from pydantic import BaseModel, Field


class OrderLookupRequest(BaseModel):
    order_id: str = Field(..., min_length=1, description="Order id")


class SqlQuestionRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Natural language SQL question")


class ToolResultResponse(BaseModel):
    success: bool
    data: dict[str, Any] | list[dict[str, Any]] | str


class SqlQuestionResponse(BaseModel):
    success: bool
    question: str
    query: str
    result: str
    answer: str
