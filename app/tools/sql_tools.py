from typing import Any

from langchain_core.tools import tool

from app.services.sql_service import (
    answer_sql_question,
    query_customer_by_order,
    query_logistics,
    query_order_full_info,
)


@tool
def query_order_tool(order_id: str) -> dict[str, Any]:
    """Query order, item, logistics, and customer summary by order id."""
    return query_order_full_info(order_id)


@tool
def query_logistics_tool(order_id: str) -> dict[str, Any]:
    """Query logistics status by order id."""
    return query_logistics(order_id)


@tool
def query_customer_tool(order_id: str) -> dict[str, Any]:
    """Query customer information by order id."""
    return query_customer_by_order(order_id)


@tool
def sql_qa_tool(question: str) -> dict[str, Any]:
    """Answer customer service data questions through read-only SQL."""
    return answer_sql_question(question)


customer_sql_tools = [
    query_order_tool,
    query_logistics_tool,
    query_customer_tool,
    sql_qa_tool,
]
