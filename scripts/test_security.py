from app.core.security import sanitize_data


def main() -> None:
    sample = {
        "phone": "13812345678",
        "email": "test.user@example.com",
        "address": "上海市浦东新区世纪大道100号",
        "id_card": "110105199001011234",
        "bank_card": "6222021234567890123",
    }
    result = sanitize_data(sample)
    print(result)
    assert result["phone"] == "138****5678"
    assert result["email"] == "te***@example.com"
    assert "********" in result["id_card"]
    assert "****" in result["bank_card"]
    print("security test passed")


if __name__ == "__main__":
    main()
