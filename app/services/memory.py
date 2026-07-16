from typing import Any

from langchain_community.chat_message_histories import RedisChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.core.config import settings
from app.core.security import mask_text
from app.services.customer_chain import handle_customer_message


MAX_HISTORY_MESSAGES = 10


def get_chat_history(session_id: str) -> RedisChatMessageHistory:
    if not session_id or not session_id.strip():
        raise ValueError("session_id cannot be empty")

    return RedisChatMessageHistory(
        session_id=session_id.strip(),
        url=settings.redis_url,
        key_prefix="customer_service:",
    )


def _format_message(message: BaseMessage) -> str:
    if isinstance(message, HumanMessage):
        role = "客户"
    elif isinstance(message, AIMessage):
        role = "客服"
    else:
        role = message.type
    return f"{role}: {mask_text(str(message.content))}"


def format_recent_history(messages: list[BaseMessage]) -> str:
    recent_messages = messages[-MAX_HISTORY_MESSAGES:]
    return "\n".join(_format_message(message) for message in recent_messages)


def history_to_agent_items(messages: list[BaseMessage]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for message in messages[-MAX_HISTORY_MESSAGES:]:
        if isinstance(message, AIMessage):
            role = "assistant"
        else:
            role = "user"
        items.append({"role": role, "content": str(message.content)})
    return items


def build_message_with_history(message: str, history_text: str) -> str:
    if not history_text:
        return message

    return f"""
以下是当前客户的历史对话，请结合上下文理解客户本轮诉求。

历史对话：
{history_text}

客户本轮消息：
{message}
""".strip()


def handle_customer_message_with_memory(
    message: str,
    session_id: str,
) -> dict[str, Any]:
    history = get_chat_history(session_id)
    history_text = format_recent_history(history.messages)
    message_with_history = build_message_with_history(message, history_text)

    result = handle_customer_message(message_with_history)
    final_response = result.get("final_response", "")

    history.add_user_message(mask_text(message))
    history.add_ai_message(final_response)

    result["memory"] = {
        "enabled": True,
        "session_id": session_id,
        "history_messages": len(history.messages),
    }
    return result


def clear_customer_memory(session_id: str) -> dict[str, Any]:
    history = get_chat_history(session_id)
    history.clear()
    return {
        "success": True,
        "session_id": session_id,
        "message": "conversation memory cleared",
    }
