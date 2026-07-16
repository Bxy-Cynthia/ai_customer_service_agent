from langchain_core.tools import tool

from app.services.ticket_service import create_ticket


@tool
def create_ticket_tool(
    description: str,
    category: str = "其他",
    priority: str = "MEDIUM",
    order_id: str | None = None,
    user_id: str = "anonymous",
    session_id: str | None = None,
) -> dict[str, str]:
    """Create a manual service ticket for complaints, high-risk refund issues, lost packages, or cases that need human support."""
    return create_ticket(
        description=description,
        category=category,
        priority=priority,
        order_id=order_id,
        user_id=user_id,
        session_id=session_id,
    )


customer_ticket_tools = [
    create_ticket_tool,
]
