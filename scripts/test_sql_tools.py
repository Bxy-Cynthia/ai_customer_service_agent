from app.services.sql_service import (
    _validate_readonly_sql,
    query_order_full_info,
)


def main() -> None:
    order = query_order_full_info("ORD2024071501")
    print(order)
    assert order["order"]["order_id"] == "ORD2024071501"
    assert order["customer"]["phone"].startswith("138****")

    assert _validate_readonly_sql("select * from orders") == "select * from orders"
    try:
        _validate_readonly_sql("drop table orders")
    except ValueError:
        print("dangerous SQL rejected")
    else:
        raise AssertionError("dangerous SQL was not rejected")

    print("sql tools test passed")


if __name__ == "__main__":
    main()
