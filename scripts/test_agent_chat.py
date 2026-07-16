from app.agents.customer_agent import handle_customer_agent_message


def main() -> None:
    result = handle_customer_agent_message(
        "七天无理由退货的运费谁承担？",
        user_id="test_user",
        session_id="test_agent_session",
    )
    print(result["answer"])
    assert result["success"] is True
    assert result["answer"]
    print("agent chat test passed")


if __name__ == "__main__":
    main()
