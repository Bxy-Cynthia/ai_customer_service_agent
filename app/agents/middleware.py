from typing import Any

from langchain.agents.middleware import AgentMiddleware, AgentState
from langgraph.runtime import Runtime

from app.core.security import mask_text


class DesensitizeDataMiddleware(AgentMiddleware):
    def before_model(
        self,
        state: AgentState,
        runtime: Runtime,
    ) -> dict[str, Any] | None:
        messages = state.get("messages", [])
        for message in messages:
            content = getattr(message, "content", None)
            if isinstance(content, str):
                message.content = mask_text(content)
        return None
