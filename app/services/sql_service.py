import re
from functools import lru_cache
from operator import itemgetter
from typing import Any

from langchain_classic.chains.sql_database.query import create_sql_query_chain
from langchain_community.tools import QuerySQLDatabaseTool
from langchain_community.utilities import SQLDatabase
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.core.config import settings
from app.core.security import sanitize_data
from app.core.models import ALI_TONGYI_MAX_MODEL, get_ali_model_client


MYSQL_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id VARCHAR(32) PRIMARY KEY,
    name VARCHAR(64) NOT NULL,
    phone VARCHAR(32) NOT NULL,
    level VARCHAR(32) NOT NULL,
    address VARCHAR(255) NOT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS orders (
    order_id VARCHAR(32) PRIMARY KEY,
    customer_id VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    payment_status VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL,
    INDEX idx_orders_customer_id (customer_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS order_items (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(32) NOT NULL,
    product_name VARCHAR(128) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    INDEX idx_order_items_order_id (order_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS logistics (
    tracking_no VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(32) NOT NULL,
    carrier VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    current_location VARCHAR(128) NOT NULL,
    latest_update DATETIME NOT NULL,
    estimated_delivery DATE NOT NULL,
    INDEX idx_logistics_order_id (order_id),
    CONSTRAINT fk_logistics_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
"""

MYSQL_SEED_SQL = """
INSERT IGNORE INTO customers(customer_id, name, phone, level, address) VALUES
('CUST10001', '张三', '13812340001', 'VIP', '上海市浦东新区世纪大道100号'),
('CUST10002', '李四', '13912340002', '普通会员', '北京市朝阳区建国路88号'),
('CUST10003', '王五', '13712340003', '企业客户', '深圳市南山区科技园1号');

INSERT IGNORE INTO orders(order_id, customer_id, status, total_amount, payment_status, created_at) VALUES
('ORD2024071501', 'CUST10001', '已发货', 399.00, '已支付', '2024-07-15 10:20:00'),
('ORD2024071502', 'CUST10002', '退款处理中', 1299.00, '已支付', '2024-07-16 15:40:00'),
('ORD2024071503', 'CUST10003', '已完成', 5888.00, '已支付', '2024-07-17 09:10:00');

INSERT IGNORE INTO order_items(order_id, product_name, quantity, unit_price) VALUES
('ORD2024071501', '无线蓝牙耳机', 1, 399.00),
('ORD2024071502', '智能扫地机器人', 1, 1299.00),
('ORD2024071503', '办公笔记本电脑', 1, 5888.00);

INSERT IGNORE INTO logistics(tracking_no, order_id, carrier, status, current_location, latest_update, estimated_delivery) VALUES
('SF100000001', 'ORD2024071501', '顺丰速运', '运输中', '杭州市转运中心', '2024-07-18 18:30:00', '2024-07-20'),
('YT100000002', 'ORD2024071502', '圆通速递', '退回仓库途中', '北京市朝阳网点', '2024-07-19 11:25:00', '2024-07-22'),
('JD100000003', 'ORD2024071503', '京东物流', '已签收', '深圳市南山区', '2024-07-18 14:05:00', '2024-07-18');
"""


class SQLCleaner(StrOutputParser):
    def parse(self, text_value: str) -> str:
        match = re.search(r"```sql(.*?)```", text_value, re.DOTALL | re.IGNORECASE)
        sql = match.group(1).strip() if match else text_value.strip()
        sql = re.sub(r"^SQLQuery:", "", sql, flags=re.IGNORECASE).strip()
        return sql.rstrip(";")


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(settings.mysql_uri, pool_pre_ping=True)


def _execute_statements(sql_text: str) -> None:
    with get_engine().begin() as conn:
        for statement in sql_text.split(";"):
            statement = statement.strip()
            if statement:
                conn.execute(text(statement))


def ensure_customer_db() -> dict[str, Any]:
    _execute_statements(MYSQL_SCHEMA_SQL)
    _execute_statements(MYSQL_SEED_SQL)
    get_sql_database.cache_clear()
    return {
        "database": settings.mysql_database,
        "host": settings.mysql_host,
        "port": settings.mysql_port,
        "user": settings.mysql_user,
    }


def _fetch_one(sql: str, order_id: str) -> dict[str, Any]:
    with get_engine().connect() as conn:
        row = conn.execute(text(sql), {"order_id": order_id}).mappings().fetchone()
    return sanitize_data(dict(row)) if row else {}


def _fetch_all(sql: str, order_id: str) -> list[dict[str, Any]]:
    with get_engine().connect() as conn:
        rows = conn.execute(text(sql), {"order_id": order_id}).mappings().all()
    return sanitize_data([dict(row) for row in rows])


def query_order(order_id: str) -> dict[str, Any]:
    return _fetch_one(
        """
        SELECT
            o.order_id,
            o.status,
            o.total_amount,
            o.payment_status,
            o.created_at,
            c.customer_id,
            c.name AS customer_name,
            c.level AS customer_level
        FROM orders o
        JOIN customers c ON c.customer_id = o.customer_id
        WHERE o.order_id = :order_id
        """,
        order_id,
    )


def query_order_items(order_id: str) -> list[dict[str, Any]]:
    return _fetch_all(
        """
        SELECT product_name, quantity, unit_price
        FROM order_items
        WHERE order_id = :order_id
        ORDER BY item_id
        """,
        order_id,
    )


def query_logistics(order_id: str) -> dict[str, Any]:
    return _fetch_one(
        """
        SELECT tracking_no, order_id, carrier, status, current_location,
               latest_update, estimated_delivery
        FROM logistics
        WHERE order_id = :order_id
        """,
        order_id,
    )


def query_customer_by_order(order_id: str) -> dict[str, Any]:
    return _fetch_one(
        """
        SELECT c.customer_id, c.name, c.phone, c.level, c.address
        FROM customers c
        JOIN orders o ON o.customer_id = c.customer_id
        WHERE o.order_id = :order_id
        """,
        order_id,
    )


def query_order_full_info(order_id: str) -> dict[str, Any]:
    return sanitize_data(
        {
            "order": query_order(order_id),
            "items": query_order_items(order_id),
            "logistics": query_logistics(order_id),
            "customer": query_customer_by_order(order_id),
        }
    )


@lru_cache(maxsize=1)
def get_sql_database() -> SQLDatabase:
    return SQLDatabase.from_uri(settings.mysql_uri)


def _validate_readonly_sql(sql: str) -> str:
    cleaned = sql.strip()
    if not re.match(r"^(select|with)\b", cleaned, re.IGNORECASE):
        raise ValueError("only read-only SELECT SQL is allowed")
    blocked = r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma)\b"
    if re.search(blocked, cleaned, re.IGNORECASE):
        raise ValueError("dangerous SQL keyword is not allowed")
    return cleaned


def answer_sql_question(question: str) -> dict[str, Any]:
    if not question or not question.strip():
        raise ValueError("question cannot be empty")

    db = get_sql_database()
    llm = get_ali_model_client(model=ALI_TONGYI_MAX_MODEL, temperature=0)
    sql_make_chain = create_sql_query_chain(llm, db) | SQLCleaner() | _validate_readonly_sql
    execute_sql_tool = QuerySQLDatabaseTool(db=db)
    answer_prompt = PromptTemplate.from_template(
        """你是电商客服数据助手。请根据用户问题、SQL 语句和 SQL 查询结果，用中文简洁回答。

用户问题: {question}
SQL 语句: {query}
SQL 查询结果: {result}

回答:"""
    )

    chain = (
        RunnablePassthrough.assign(query=sql_make_chain)
        .assign(result=itemgetter("query") | execute_sql_tool)
        | {
            "question": itemgetter("question"),
            "query": itemgetter("query"),
            "result": itemgetter("result") | sanitize_data,
            "answer": answer_prompt | llm | StrOutputParser() | sanitize_data,
        }
    )
    result = chain.invoke({"question": question.strip()})
    return sanitize_data(
        {
            "success": True,
            "question": question.strip(),
            "query": result["query"],
            "result": result["result"],
            "answer": result["answer"],
        }
    )
