from langchain_core.tools import BaseTool

from app.tools.analysis_tools import customer_analysis_tools
from app.tools.policy_tools import customer_policy_tools
from app.tools.sql_tools import customer_sql_tools
from app.tools.ticket_tools import customer_ticket_tools


def get_customer_agent_tools() -> list[BaseTool]:
    return [
        *customer_analysis_tools,
        *customer_policy_tools,
        *customer_sql_tools,
        *customer_ticket_tools,
    ]
