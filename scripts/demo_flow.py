import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.agents.customer_agent import handle_customer_agent_message
from app.services.log_service import list_agent_logs
from app.services.rag_service import get_knowledge_status
from app.services.sql_service import query_order_full_info
from app.services.ticket_service import list_tickets


USER_ID = "demo_user"
SESSION_ID = "demo_session"


DEMO_MESSAGES = [
    "你好，你能帮我做什么？",
    "七天无理由退货的运费谁承担？",
    "退款多久能到账？",
    "订单ORD2024071501现在到哪里了？",
    "我的订单ORD2024071501七天没到，马上处理，不然我要投诉",
    "我要开发票，需要提供什么信息？",
]


def print_section(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def show_knowledge_status() -> None:
    print_section("1. 知识库状态")
    status = get_knowledge_status()
    print(f"文档数量: {status['document_count']}")
    print(f"切片数量: {status['chunk_count']}")
    print(f"向量库就绪: {status['vector_store_ready']}")
    for source in status["sources"]:
        print(f"- {source['name']}")


def show_order_snapshot() -> None:
    print_section("2. 订单数据快照")
    order = query_order_full_info("ORD2024071501")
    print(order)


def run_agent_demo() -> None:
    print_section("3. Agent 对话演示")
    for index, message in enumerate(DEMO_MESSAGES, start=1):
        print(f"\n[{index}] 用户: {message}")
        result = handle_customer_agent_message(
            message=message,
            user_id=USER_ID,
            session_id=SESSION_ID,
        )
        print(f"Agent: {result['answer']}")


def show_ticket_and_logs() -> None:
    print_section("4. 工单和日志")
    tickets = list_tickets(user_id=USER_ID, limit=5)
    print("最近工单:")
    for ticket in tickets:
        print(ticket)

    logs = list_agent_logs(user_id=USER_ID, limit=10)
    print("\n最近日志:")
    for log in logs:
        print(
            {
                "log_id": log["log_id"],
                "message": log["user_message"],
                "tools_used": log["tools_used"],
                "processing_time_ms": log["processing_time_ms"],
            }
        )


def main() -> None:
    show_knowledge_status()
    show_order_snapshot()
    run_agent_demo()
    show_ticket_and_logs()


if __name__ == "__main__":
    main()
