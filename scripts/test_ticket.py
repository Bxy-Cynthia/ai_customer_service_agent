from app.services.ticket_service import (
    create_ticket,
    get_ticket,
    list_tickets,
    update_ticket_status,
)


def main() -> None:
    ticket = create_ticket(
        description="测试工单：客户要求人工处理物流异常",
        category="物流问题",
        priority="HIGH",
        order_id="ORD2024071501",
        user_id="test_user",
        session_id="test_session",
    )
    print(ticket)
    assert ticket["ticket_id"].startswith("TICKET-")

    detail = get_ticket(ticket["ticket_id"])
    print(detail)
    assert detail["status"] == "OPEN"

    updated = update_ticket_status(
        ticket["ticket_id"],
        "IN_PROGRESS",
        "已分配给人工客服",
    )
    print(updated)
    assert updated["status"] == "IN_PROGRESS"

    tickets = list_tickets(user_id="test_user", limit=5)
    assert tickets
    print("ticket test passed")


if __name__ == "__main__":
    main()
