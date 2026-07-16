# 演示流程

本文件用于项目展示、答辩或录屏时快速说明演示顺序。

## 1. 启动服务

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开前端：

```text
http://127.0.0.1:8000/
```

## 2. 前端演示问题

建议按顺序输入：

```text
你好，你能帮我做什么？
七天无理由退货的运费谁承担？
退款多久能到账？
订单ORD2024071501现在到哪里了？
我的订单ORD2024071501七天没到，马上处理，不然我要投诉
我要开发票，需要提供什么信息？
```

预期展示点：

- 普通问候：Agent 直接回答。
- 退货政策：Agent 调用 RAG 知识库。
- 退款时效：Agent 调用 RAG 知识库。
- 订单物流：Agent 调用 MySQL 查询工具。
- 投诉升级：Agent 分析情绪并创建工单。
- 发票规则：Agent 调用发票知识库。

## 3. 命令行演示

完整演示脚本：

```powershell
python scripts\demo_flow.py
```

该脚本会依次展示：

- 知识库状态
- 订单数据快照
- Agent 多轮问题
- 工单和日志

## 4. 常用检查接口

```text
GET  /api/v1/knowledge/status
GET  /api/v1/tickets
GET  /api/v1/logs/agent?limit=10
POST /api/v1/sql/order
POST /api/v1/agent/chat
```
