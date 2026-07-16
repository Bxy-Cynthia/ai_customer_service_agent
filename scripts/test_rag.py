from app.services.rag_service import (
    answer_policy_question,
    get_knowledge_status,
    rebuild_policy_vector_store,
)


def main() -> None:
    status = get_knowledge_status()
    print(status)
    assert status["document_count"] >= 1

    rebuild_result = rebuild_policy_vector_store()
    print(rebuild_result)
    assert rebuild_result["success"] is True

    answer = answer_policy_question("七天无理由退货的运费谁承担？")
    print(answer)
    assert answer["success"] is True
    assert answer["answer"]
    print("rag test passed")


if __name__ == "__main__":
    main()
