from datetime import datetime
from uuid import uuid4

from sqlalchemy import text

from app.core.security import sanitize_data
from app.services.sql_service import get_engine


CREATE_TICKET_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id VARCHAR(64) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    session_id VARCHAR(128),
    order_id VARCHAR(32),
    category VARCHAR(64) NOT NULL,
    priority VARCHAR(16) NOT NULL,
    status VARCHAR(32) NOT NULL,
    description TEXT NOT NULL,
    resolution TEXT,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
"""

TICKET_STATUSES = {"OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"}
TICKET_PRIORITIES = {"HIGH", "MEDIUM", "LOW"}


def ensure_ticket_table() -> None:
    with get_engine().begin() as conn:
        conn.execute(text(CREATE_TICKET_TABLE_SQL))
        existing_columns = {
            row["Field"]
            for row in conn.execute(text("SHOW COLUMNS FROM tickets")).mappings().all()
        }
        if "resolution" not in existing_columns:
            conn.execute(text("ALTER TABLE tickets ADD COLUMN resolution TEXT"))
        if "updated_at" not in existing_columns:
            conn.execute(
                text(
                    "ALTER TABLE tickets "
                    "ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"
                )
            )


def _normalize_status(status: str) -> str:
    normalized = status.upper()
    if normalized not in TICKET_STATUSES:
        raise ValueError(f"status must be one of {sorted(TICKET_STATUSES)}")
    return normalized


def _normalize_priority(priority: str) -> str:
    normalized = priority.upper()
    if normalized not in TICKET_PRIORITIES:
        return "MEDIUM"
    return normalized


def create_ticket(
    description: str,
    category: str = "其他",
    priority: str = "MEDIUM",
    order_id: str | None = None,
    user_id: str = "anonymous",
    session_id: str | None = None,
) -> dict[str, str]:
    if not description or not description.strip():
        raise ValueError("description cannot be empty")

    ensure_ticket_table()
    ticket_id = f"TICKET-{uuid4().hex[:12].upper()}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    normalized_priority = _normalize_priority(priority)

    with get_engine().begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO tickets(
                    ticket_id, user_id, session_id, order_id, category,
                    priority, status, description, resolution, created_at, updated_at
                )
                VALUES(
                    :ticket_id, :user_id, :session_id, :order_id, :category,
                    :priority, :status, :description, :resolution, :created_at, :updated_at
                )
                """
            ),
            {
                "ticket_id": ticket_id,
                "user_id": user_id,
                "session_id": session_id,
                "order_id": order_id,
                "category": category,
                "priority": normalized_priority,
                "status": "OPEN",
                "description": description.strip(),
                "resolution": None,
                "created_at": now,
                "updated_at": now,
            },
        )

    return {
        "ticket_id": ticket_id,
        "status": "OPEN",
        "priority": normalized_priority,
        "created_at": now,
    }


def get_ticket(ticket_id: str) -> dict[str, object]:
    ensure_ticket_table()
    with get_engine().connect() as conn:
        row = conn.execute(
            text("SELECT * FROM tickets WHERE ticket_id = :ticket_id"),
            {"ticket_id": ticket_id},
        ).mappings().fetchone()
    return sanitize_data(dict(row)) if row else {}


def list_tickets(
    user_id: str | None = None,
    status: str | None = None,
    limit: int = 20,
) -> list[dict[str, object]]:
    ensure_ticket_table()
    conditions = []
    params: dict[str, object] = {"limit": max(1, min(limit, 100))}

    if user_id:
        conditions.append("user_id = :user_id")
        params["user_id"] = user_id
    if status:
        conditions.append("status = :status")
        params["status"] = _normalize_status(status)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT *
        FROM tickets
        {where_clause}
        ORDER BY created_at DESC
        LIMIT :limit
    """

    with get_engine().connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()
    return sanitize_data([dict(row) for row in rows])


def update_ticket_status(
    ticket_id: str,
    status: str,
    resolution: str | None = None,
) -> dict[str, object]:
    ensure_ticket_table()
    normalized_status = _normalize_status(status)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_engine().begin() as conn:
        result = conn.execute(
            text(
                """
                UPDATE tickets
                SET status = :status,
                    resolution = COALESCE(:resolution, resolution),
                    updated_at = :updated_at
                WHERE ticket_id = :ticket_id
                """
            ),
            {
                "ticket_id": ticket_id,
                "status": normalized_status,
                "resolution": resolution,
                "updated_at": now,
            },
        )
        if result.rowcount == 0:
            return {}

    return get_ticket(ticket_id)
