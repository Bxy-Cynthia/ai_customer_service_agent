from typing import Any

from langchain_core.tools import tool

from app.services.rag_service import answer_policy_question


@tool
def search_after_sales_policy_tool(question: str) -> dict[str, Any]:
    """Search the after-sales policy knowledge base for return, refund, exchange, and logistics policy questions."""
    return answer_policy_question(question=question, top_k=4)


customer_policy_tools = [
    search_after_sales_policy_tool,
]
