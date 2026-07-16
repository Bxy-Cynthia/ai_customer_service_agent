from typing import Any

from pydantic import BaseModel, Field


class KnowledgeQueryRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Question about policies")
    top_k: int = Field(default=4, ge=1, le=8, description="Retrieved document count")


class KnowledgeQueryResponse(BaseModel):
    success: bool
    answer: str
    sources: list[dict[str, Any]]


class KnowledgeRebuildResponse(BaseModel):
    success: bool
    document_count: int
    chunk_count: int
    vector_store_path: str


class KnowledgeSourcesResponse(BaseModel):
    success: bool
    sources: list[dict[str, Any]]


class KnowledgeStatusResponse(BaseModel):
    success: bool
    docs_dir: str
    vector_store_path: str
    vector_store_ready: bool
    document_count: int
    chunk_count: int
    sources: list[dict[str, Any]]
