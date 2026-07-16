import json
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import text

from app.core.security import sanitize_data
from app.services.sql_service import get_engine


CREATE_AGENT_LOG_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS agent_logs (
    log_id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    session_id VARCHAR(128),
    user_message TEXT NOT NULL,
    agent_answer TEXT NOT NULL,
    tools_used TEXT,
    processing_time_ms INT NOT NULL,
    success TINYINT(1) NOT NULL,
    error_message TEXT,
    created_at DATETIME NOT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
"""


def ensure_agent_log_table() -> None:
    with get_engine().begin() as conn:
        conn.execute(text(CREATE_AGENT_LOG_TABLE_SQL))


def extract_tools_used(agent_result: dict[str, Any]) -> list[str]:
    direct_tools = agent_result.get("tools_used")
    if isinstance(direct_tools, list):
        return [str(tool) for tool in direct_tools]

    tools: list[str] = []
    raw = agent_result.get("raw", {})
    for message in raw.get("messages", []):
        for call in message.get("tool_calls", []) if isinstance(message, dict) else []:
            name = call.get("name")
            if name and name not in tools:
                tools.append(name)
    return tools


def create_agent_log(
    user_id: str,
    session_id: str | None,
    user_message: str,
    agent_answer: str,
    agent_result: dict[str, Any],
    processing_time_ms: int,
    success: bool = True,
    error_message: str | None = None,
) -> dict[str, Any]:
    ensure_agent_log_table()
    log_id = f"LOG-{uuid4().hex[:12].upper()}"
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tools_used = extract_tools_used(agent_result)

    sanitized_message = sanitize_data(user_message)
    sanitized_answer = sanitize_data(agent_answer)
    with get_engine().begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO agent_logs(
                    log_id, user_id, session_id, user_message, agent_answer,
                    tools_used, processing_time_ms, success, error_message, created_at
                )
                VALUES(
                    :log_id, :user_id, :session_id, :user_message, :agent_answer,
                    :tools_used, :processing_time_ms, :success, :error_message, :created_at
                )
                """
            ),
            {
                "log_id": log_id,
                "user_id": user_id,
                "session_id": session_id,
                "user_message": sanitized_message,
                "agent_answer": sanitized_answer,
                "tools_used": json.dumps(tools_used, ensure_ascii=False),
                "processing_time_ms": processing_time_ms,
                "success": 1 if success else 0,
                "error_message": sanitize_data(error_message) if error_message else None,
                "created_at": created_at,
            },
        )

    return {
        "log_id": log_id,
        "tools_used": tools_used,
        "created_at": created_at,
    }


def list_agent_logs(
    user_id: str | None = None,
    session_id: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    ensure_agent_log_table()
    conditions = []
    params: dict[str, Any] = {"limit": max(1, min(limit, 100))}

    if user_id:
        conditions.append("user_id = :user_id")
        params["user_id"] = user_id
    if session_id:
        conditions.append("session_id = :session_id")
        params["session_id"] = session_id

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT *
        FROM agent_logs
        {where_clause}
        ORDER BY created_at DESC
        LIMIT :limit
    """

    with get_engine().connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()

    logs = []
    for row in rows:
        item = dict(row)
        try:
            item["tools_used"] = json.loads(item.get("tools_used") or "[]")
        except json.JSONDecodeError:
            item["tools_used"] = []
        logs.append(item)
    return sanitize_data(logs)
