import time

from fastapi import APIRouter, HTTPException

from app.agents.customer_agent import handle_customer_agent_message
from app.core.security import sanitize_data
from app.schemas.agent import AgentChatRequest, AgentChatResponse
from app.schemas.customer import CustomerMessageRequest, CustomerMessageResponse
from app.schemas.log import AgentLogListResponse
from app.schemas.rag import (
    KnowledgeQueryRequest,
    KnowledgeQueryResponse,
    KnowledgeRebuildResponse,
    KnowledgeSourcesResponse,
    KnowledgeStatusResponse,
)
from app.schemas.sql import (
    OrderLookupRequest,
    SqlQuestionRequest,
    SqlQuestionResponse,
    ToolResultResponse,
)
from app.schemas.ticket import (
    TicketCreateRequest,
    TicketListResponse,
    TicketResponse,
    TicketStatusUpdateRequest,
)
from app.services.customer_chain import handle_customer_message
from app.services.memory import (
    clear_customer_memory,
    get_chat_history,
    handle_customer_message_with_memory,
    history_to_agent_items,
)
from app.services.log_service import create_agent_log, list_agent_logs
from app.services.rag_service import (
    answer_policy_question,
    get_knowledge_status,
    list_knowledge_sources,
    rebuild_policy_vector_store,
)
from app.services.sql_service import (
    answer_sql_question,
    ensure_customer_db,
    query_customer_by_order,
    query_logistics,
    query_order_full_info,
)
from app.services.ticket_service import (
    create_ticket,
    get_ticket,
    list_tickets,
    update_ticket_status,
)


router = APIRouter()


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/customer/message", response_model=CustomerMessageResponse)
async def process_customer_message(
    request: CustomerMessageRequest,
) -> CustomerMessageResponse:
    start_time = time.perf_counter()

    try:
        if request.session_id:
            result = handle_customer_message_with_memory(
                message=request.message,
                session_id=request.session_id,
            )
        else:
            result = handle_customer_message(request.message)
            result["memory"] = {"enabled": False}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to process customer message: {exc}",
        ) from exc

    elapsed = time.perf_counter() - start_time
    return CustomerMessageResponse(
        success=True,
        user_id=request.user_id,
        session_id=request.session_id,
        processing_time=f"{elapsed:.2f}s",
        data=sanitize_data(result),
    )


@router.post("/agent/chat", response_model=AgentChatResponse)
async def chat_with_agent(request: AgentChatRequest) -> AgentChatResponse:
    start_time = time.perf_counter()
    history = None
    chat_history = None

    try:
        if request.session_id:
            chat_history = get_chat_history(request.session_id)
            history = history_to_agent_items(chat_history.messages)

        result = handle_customer_agent_message(
            message=request.message,
            user_id=request.user_id,
            session_id=request.session_id,
            history=history,
        )

        if chat_history is not None:
            chat_history.add_user_message(request.message)
            chat_history.add_ai_message(result.get("answer", ""))
            result["memory"] = {
                "enabled": True,
                "session_id": request.session_id,
                "history_messages": len(chat_history.messages),
            }
        else:
            result["memory"] = {"enabled": False}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to process agent chat: {exc}",
        ) from exc

    elapsed = time.perf_counter() - start_time
    log_info = create_agent_log(
        user_id=request.user_id,
        session_id=request.session_id,
        user_message=request.message,
        agent_answer=result.get("answer", ""),
        agent_result=result,
        processing_time_ms=int(elapsed * 1000),
        success=True,
    )
    result["log"] = log_info
    return AgentChatResponse(
        success=True,
        user_id=request.user_id,
        session_id=request.session_id,
        processing_time=f"{elapsed:.2f}s",
        answer=sanitize_data(result.get("answer", "")),
        data=sanitize_data(result),
    )


@router.get("/logs/agent", response_model=AgentLogListResponse)
async def list_agent_logs_api(
    user_id: str | None = None,
    session_id: str | None = None,
    limit: int = 20,
) -> AgentLogListResponse:
    try:
        data = list_agent_logs(user_id=user_id, session_id=session_id, limit=limit)
        return AgentLogListResponse(success=True, data=sanitize_data(data))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to list agent logs: {exc}",
        ) from exc


@router.delete("/customer/memory/{session_id}")
async def clear_memory(session_id: str) -> dict[str, object]:
    try:
        return clear_customer_memory(session_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to clear customer memory: {exc}",
        ) from exc


@router.post("/knowledge/query", response_model=KnowledgeQueryResponse)
async def query_knowledge(
    request: KnowledgeQueryRequest,
) -> KnowledgeQueryResponse:
    try:
        result = answer_policy_question(
            question=request.question,
            top_k=request.top_k,
        )
        return KnowledgeQueryResponse(**sanitize_data(result))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to query knowledge base: {exc}",
        ) from exc


@router.post("/knowledge/rebuild", response_model=KnowledgeRebuildResponse)
async def rebuild_knowledge() -> KnowledgeRebuildResponse:
    try:
        result = rebuild_policy_vector_store()
        return KnowledgeRebuildResponse(**result)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to rebuild knowledge base: {exc}",
        ) from exc


@router.get("/knowledge/sources", response_model=KnowledgeSourcesResponse)
async def knowledge_sources() -> KnowledgeSourcesResponse:
    try:
        return KnowledgeSourcesResponse(
            success=True,
            sources=sanitize_data(list_knowledge_sources()),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to list knowledge sources: {exc}",
        ) from exc


@router.get("/knowledge/status", response_model=KnowledgeStatusResponse)
async def knowledge_status() -> KnowledgeStatusResponse:
    try:
        return KnowledgeStatusResponse(**sanitize_data(get_knowledge_status()))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to get knowledge status: {exc}",
        ) from exc


@router.post("/sql/init", response_model=ToolResultResponse)
async def init_sql_database() -> ToolResultResponse:
    try:
        data = ensure_customer_db()
        return ToolResultResponse(success=True, data=sanitize_data(data))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to initialize SQL database: {exc}",
        ) from exc


@router.post("/sql/order", response_model=ToolResultResponse)
async def lookup_order(request: OrderLookupRequest) -> ToolResultResponse:
    data = query_order_full_info(request.order_id)
    return ToolResultResponse(success=True, data=sanitize_data(data))


@router.post("/sql/logistics", response_model=ToolResultResponse)
async def lookup_logistics(request: OrderLookupRequest) -> ToolResultResponse:
    data = query_logistics(request.order_id)
    return ToolResultResponse(success=True, data=sanitize_data(data))


@router.post("/sql/customer", response_model=ToolResultResponse)
async def lookup_customer(request: OrderLookupRequest) -> ToolResultResponse:
    data = query_customer_by_order(request.order_id)
    return ToolResultResponse(success=True, data=sanitize_data(data))


@router.post("/sql/query", response_model=SqlQuestionResponse)
async def query_sql(request: SqlQuestionRequest) -> SqlQuestionResponse:
    try:
        result = answer_sql_question(request.question)
        return SqlQuestionResponse(**sanitize_data(result))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to query SQL database: {exc}",
        ) from exc


@router.post("/tickets", response_model=TicketResponse)
async def create_ticket_api(request: TicketCreateRequest) -> TicketResponse:
    try:
        data = create_ticket(
            description=request.description,
            category=request.category,
            priority=request.priority,
            order_id=request.order_id,
            user_id=request.user_id,
            session_id=request.session_id,
        )
        return TicketResponse(success=True, data=sanitize_data(data))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to create ticket: {exc}",
        ) from exc


@router.get("/tickets", response_model=TicketListResponse)
async def list_tickets_api(
    user_id: str | None = None,
    status: str | None = None,
    limit: int = 20,
) -> TicketListResponse:
    try:
        data = list_tickets(user_id=user_id, status=status, limit=limit)
        return TicketListResponse(success=True, data=sanitize_data(data))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to list tickets: {exc}",
        ) from exc


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
async def get_ticket_api(ticket_id: str) -> TicketResponse:
    try:
        data = get_ticket(ticket_id)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to get ticket: {exc}",
        ) from exc

    if not data:
        raise HTTPException(status_code=404, detail="ticket not found")
    return TicketResponse(success=True, data=sanitize_data(data))


@router.patch("/tickets/{ticket_id}/status", response_model=TicketResponse)
async def update_ticket_status_api(
    ticket_id: str,
    request: TicketStatusUpdateRequest,
) -> TicketResponse:
    try:
        data = update_ticket_status(
            ticket_id=ticket_id,
            status=request.status,
            resolution=request.resolution,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"failed to update ticket: {exc}",
        ) from exc

    if not data:
        raise HTTPException(status_code=404, detail="ticket not found")
    return TicketResponse(success=True, data=sanitize_data(data))
