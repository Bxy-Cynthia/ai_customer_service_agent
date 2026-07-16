from functools import lru_cache
from typing import Any

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from app.agents.middleware import DesensitizeDataMiddleware
from app.core.models import ALI_TONGYI_MAX_MODEL, get_ali_model_client
from app.core.security import mask_text, sanitize_data
from app.tools import get_customer_agent_tools


CUSTOMER_AGENT_SYSTEM_PROMPT = """
你是一个电商 AI 智能客服 Agent。你可以直接回答，也可以根据需要调用工具。

工作规则：
1. 用户问退货、退款、换货、售后政策、物流赔付规则时，优先调用 search_after_sales_policy_tool。
2. 用户问订单、物流、客户信息、支付状态，且提供了订单号时，调用 query_order_tool、query_logistics_tool、query_customer_tool 或 sql_qa_tool。
3. 用户没有提供订单号但问题需要查订单时，先追问订单号，不要编造。
4. 用户情绪强烈、提到投诉、曝光、律师、监管、马上处理、严重损失时，先调用 analyze_customer_message_tool；如果紧急程度为 HIGH 或需要人工介入，调用 create_ticket_tool 创建工单。
5. 工具返回的信息优先级高于模型自身知识。不要编造订单状态、物流位置、退款结果或政策条款。
6. 如果知识库或数据库没有明确答案，说明无法确认，并建议转人工客服。
7. 回复要专业、简洁、礼貌。涉及投诉或负面情绪时先道歉，再说明已做的动作和下一步。
"""


@lru_cache(maxsize=1)
def get_customer_agent():
    llm = get_ali_model_client(model=ALI_TONGYI_MAX_MODEL, temperature=0.2)
    return create_agent(
        model=llm,
        tools=get_customer_agent_tools(),
        system_prompt=CUSTOMER_AGENT_SYSTEM_PROMPT,
        middleware=[DesensitizeDataMiddleware()],
        debug=False,
        name="customer_service_agent",
    )


def _format_history_messages(history: list[dict[str, str]] | None) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for item in history or []:
        role = item.get("role", "user")
        content = item.get("content", "")
        if not content:
            continue
        if role in {"assistant", "ai"}:
            messages.append(AIMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))
    return messages


def _extract_final_answer(result: dict[str, Any]) -> str:
    messages = result.get("messages", [])
    if not messages:
        return ""
    last_message = messages[-1]
    return getattr(last_message, "content", str(last_message))


def _safe_content_preview(content: Any, limit: int = 500) -> str:
    text = str(content)
    return text if len(text) <= limit else f"{text[:limit]}..."


def summarize_agent_trace(result: dict[str, Any]) -> dict[str, Any]:
    tools_used: list[str] = []
    tool_events: list[dict[str, Any]] = []
    rag_sources: list[dict[str, Any]] = []
    ticket_ids: list[str] = []

    tool_call_names: dict[str, str] = {}
    messages = result.get("messages", [])
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                name = call.get("name", "")
                call_id = call.get("id", "")
                args = call.get("args", {})
                if name and name not in tools_used:
                    tools_used.append(name)
                if call_id:
                    tool_call_names[call_id] = name
                tool_events.append(
                    {
                        "type": "tool_call",
                        "tool": name,
                        "args": sanitize_data(args),
                    }
                )
        elif isinstance(message, ToolMessage):
            tool_name = tool_call_names.get(message.tool_call_id, message.name or "")
            content_preview = _safe_content_preview(message.content)
            tool_events.append(
                {
                    "type": "tool_result",
                    "tool": tool_name,
                    "content": sanitize_data(content_preview),
                }
            )
            if tool_name == "search_after_sales_policy_tool":
                rag_sources.append(
                    {
                        "tool": tool_name,
                        "content": sanitize_data(content_preview),
                    }
                )
            if tool_name == "create_ticket_tool":
                for part in content_preview.replace('"', "'").split("'"):
                    if part.startswith("TICKET-") and part not in ticket_ids:
                        ticket_ids.append(part)

    return {
        "tools_used": tools_used,
        "tool_events": tool_events,
        "rag_sources": rag_sources,
        "ticket_ids": ticket_ids,
    }


def handle_customer_agent_message(
    message: str,
    user_id: str = "anonymous",
    session_id: str | None = None,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    if not message or not message.strip():
        raise ValueError("message cannot be empty")

    context = f"""
用户ID：{user_id}
会话ID：{session_id or "无"}
客户消息：{mask_text(message.strip())}
""".strip()
    messages = [*_format_history_messages(history), HumanMessage(content=context)]
    result = get_customer_agent().invoke({"messages": messages})
    answer = sanitize_data(_extract_final_answer(result))
    trace = summarize_agent_trace(result)
    return {
        "success": True,
        "answer": answer,
        **trace,
        "raw": sanitize_data(result),
    }
