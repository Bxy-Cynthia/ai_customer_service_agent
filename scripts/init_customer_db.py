import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "data" / "sql" / "customer_service.db"


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    level TEXT NOT NULL,
    address TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL,
    total_amount REAL NOT NULL,
    payment_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

CREATE TABLE IF NOT EXISTS logistics (
    tracking_no TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    carrier TEXT NOT NULL,
    status TEXT NOT NULL,
    current_location TEXT NOT NULL,
    latest_update TEXT NOT NULL,
    estimated_delivery TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
"""


SEED_SQL = """
INSERT OR IGNORE INTO customers VALUES
('CUST10001', '张三', '138****0001', 'VIP', '上海市浦东新区'),
('CUST10002', '李四', '139****0002', '普通会员', '北京市朝阳区'),
('CUST10003', '王五', '137****0003', '企业客户', '深圳市南山区');

INSERT OR IGNORE INTO orders VALUES
('ORD2024071501', 'CUST10001', '已发货', 399.00, '已支付', '2024-07-15 10:20:00'),
('ORD2024071502', 'CUST10002', '退款处理中', 1299.00, '已支付', '2024-07-16 15:40:00'),
('ORD2024071503', 'CUST10003', '已完成', 5888.00, '已支付', '2024-07-17 09:10:00');

INSERT OR IGNORE INTO order_items(order_id, product_name, quantity, unit_price) VALUES
('ORD2024071501', '无线蓝牙耳机', 1, 399.00),
('ORD2024071502', '智能扫地机器人', 1, 1299.00),
('ORD2024071503', '办公笔记本电脑', 1, 5888.00);

INSERT OR IGNORE INTO logistics VALUES
('SF100000001', 'ORD2024071501', '顺丰速运', '运输中', '杭州市转运中心', '2024-07-18 18:30:00', '2024-07-20'),
('YT100000002', 'ORD2024071502', '圆通速递', '退回仓库途中', '北京市朝阳网点', '2024-07-19 11:25:00', '2024-07-22'),
('JD100000003', 'ORD2024071503', '京东物流', '已签收', '深圳市南山区', '2024-07-18 14:05:00', '2024-07-18');
"""


def init_db() -> Path:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.executescript(SEED_SQL)
        conn.commit()
    return DB_PATH


if __name__ == "__main__":
    print(init_db())
