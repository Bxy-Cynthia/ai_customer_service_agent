from typing import Any

from langchain_core.tools import tool

from app.services.customer_chain import analyze_sentiment, assess_urgency, classify_issue


@tool
def analyze_customer_message_tool(message: str) -> dict[str, Any]:
    """Analyze customer sentiment, issue category, and urgency for escalation decisions."""
    return {
        "sentiment": analyze_sentiment(message),
        "category": classify_issue(message),
        "urgency": assess_urgency(message),
    }


customer_analysis_tools = [
    analyze_customer_message_tool,
]
