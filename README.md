# AI Customer Service Agent

基于 LangChain 的电商 AI 智能客服助手项目。项目包含客服 Agent、RAG 售后知识库、MySQL 订单查询、Redis 对话记忆、工单管理、脱敏安全控制、日志记录和前端客服工作台。

## 功能

- 智能客服 Agent：自动判断是否直接回复、查询知识库、查询订单物流或创建工单。
- RAG 知识库：回答退货、退款、换货、物流异常、发票、会员权益、投诉升级等问题。
- MySQL 查询：查询订单、物流、客户信息，支持自然语言 SQL 问答。
- Redis 记忆：支持基于 `session_id` 的多轮会话。
- 工单管理：创建、查询、筛选和更新工单状态。
- 安全脱敏：手机号、邮箱、身份证、银行卡、地址自动脱敏。
- 日志记录：记录 Agent 问答、工具调用、耗时和会话信息。
- 前端工作台：浏览器中完成对话、订单查询、工单查看、知识库状态查看。

## 项目结构

```text
app/
  agents/             # Customer Agent 和 Agent 中间件
  api/                # FastAPI 路由
  core/               # 配置、模型、安全脱敏
  schemas/            # Pydantic 请求/响应模型
  services/           # 业务服务：RAG、SQL、Redis、工单、日志
  static/             # 前端客服工作台
  tools/              # LangChain Tools
data/
  docs/               # Markdown 知识库
  vector_store/       # Chroma 向量库
scripts/              # 测试脚本
```

## 环境变量

必需：

```powershell
$env:DASHSCOPE_API_KEY="DashScope API Key"
$env:MYSQL_PASSWORD="MySQL 密码"
```

可选：

```powershell
$env:MYSQL_HOST="127.0.0.1"
$env:MYSQL_PORT="3306"
$env:MYSQL_DATABASE="world"
$env:MYSQL_USER="root"
$env:REDIS_URL="redis://localhost:6379/0"
```

Windows 系统变量也支持。代码会优先读取当前进程环境变量，读不到时读取系统变量。

## 启动依赖

需要本地 MySQL。Redis 只在使用 `session_id` 会话记忆时需要。

Redis 可用 Docker 启动：

```powershell
docker run -d --name redis -p 6379:6379 redis
```

## MySQL 表

项目使用 `world` 数据库，包含：

```text
customers
orders
order_items
logistics
tickets
agent_logs
```

可以调用接口自动初始化订单相关表：

```text
POST http://127.0.0.1:8000/api/v1/sql/init
```

如果手动建表，请确保 `customers`、`orders`、`order_items`、`logistics` 已存在并有测试数据。

## 启动服务

在项目根目录运行：

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

访问前端工作台：

```text
http://127.0.0.1:8000/
```

API 文档：

```text
http://127.0.0.1:8000/docs
```

健康检查：

```text
http://127.0.0.1:8000/api/v1/health
```

## 常用 API

Agent 聊天：

```text
POST /api/v1/agent/chat
```

```json
{
  "message": "订单ORD2024071501现在到哪了？",
  "user_id": "user_001",
  "session_id": "session_001"
}
```

订单查询：

```text
POST /api/v1/sql/order
```

```json
{
  "order_id": "ORD2024071501"
}
```

知识库查询：

```text
POST /api/v1/knowledge/query
```

```json
{
  "question": "七天无理由退货的运费谁承担？",
  "top_k": 4
}
```

重建知识库向量索引：

```text
POST /api/v1/knowledge/rebuild
```

查看知识库状态：

```text
GET /api/v1/knowledge/status
GET /api/v1/knowledge/sources
```

工单：

```text
POST  /api/v1/tickets
GET   /api/v1/tickets
GET   /api/v1/tickets/{ticket_id}
PATCH /api/v1/tickets/{ticket_id}/status
```

Agent 日志：

```text
GET /api/v1/logs/agent?limit=10
```

## Agent 工具

当前 Agent 工具列表：

```text
analyze_customer_message_tool
search_after_sales_policy_tool
query_order_tool
query_logistics_tool
query_customer_tool
sql_qa_tool
create_ticket_tool
```

Agent 会根据用户问题自动决定是否调用工具。

## 知识库

Markdown 文档位于：

```text
data/docs/
```

当前包含：

```text
after_sales_policy.md
refund_policy.md
return_exchange_policy.md
logistics_policy.md
invoice_policy.md
member_policy.md
complaint_policy.md
```

新增或修改文档后，调用：

```text
POST /api/v1/knowledge/rebuild
```

## 测试

基础烟测，不调用大模型：

```powershell
python scripts\run_smoke_tests.py
```

单独测试：

```powershell
python scripts\test_security.py
python scripts\test_sql_tools.py
python scripts\test_ticket.py
```

RAG 和 Agent 测试会调用 DashScope：

```powershell
python scripts\test_rag.py
python scripts\test_agent_chat.py
```

## 演示问题

```text
七天无理由退货的运费谁承担？
退款多久能到账？
我要开发票，需要提供什么信息？
订单ORD2024071501现在到哪里了？
我的订单七天没到，马上处理，不然我要投诉
```

## 注意事项

- `DASHSCOPE_API_KEY` 必须可用，否则 Agent、RAG 和模型分析无法调用。
- 使用 `session_id` 时需要 Redis 服务运行。
- SQL 自然语言查询只允许只读 `SELECT/WITH`，危险 SQL 会被拦截。
- API 输出会自动脱敏，不会直接返回完整手机号、地址、身份证或银行卡。
