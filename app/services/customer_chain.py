import json
import re
from functools import lru_cache
from typing import Any

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough

from app.core.models import ALI_TONGYI_MAX_MODEL, get_ali_model_client


ORDER_ID_PATTERN = re.compile(r"ORD\d{10}")


@lru_cache(maxsize=1)
def get_customer_llm():
    return get_ali_model_client(model=ALI_TONGYI_MAX_MODEL, temperature=0.2)


def _extract_text(response: Any) -> str:
    return getattr(response, "content", str(response))


def _call_llm(prompt: str) -> str:
    response = get_customer_llm().invoke(prompt)
    return _extract_text(response)


def _parse_json(text: str, fallback: dict[str, Any]) -> dict[str, Any]:
    parser = JsonOutputParser()
    try:
        result = parser.parse(text)
        return result if isinstance(result, dict) else fallback
    except Exception:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return fallback

    try:
        result = json.loads(match.group(0))
    except json.JSONDecodeError:
        return fallback

    return result if isinstance(result, dict) else fallback


def extract_order_id(text: str) -> dict[str, str]:
    match = ORDER_ID_PATTERN.search(text)
    return {"order_id": match.group(0) if match else "NOT_FOUND"}


def analyze_sentiment(text: str) -> dict[str, Any]:
    fallback = {
        "sentiment": "NEUTRAL",
        "confidence": 0.6,
        "key_phrases": [],
    }
    prompt = f"""
你是电商客服质检专家。请分析下面客户反馈的情绪。

客户反馈：
{text}

要求：
1. sentiment 只能是 POSITIVE、NEUTRAL、NEGATIVE 之一。
2. confidence 是 0 到 1 之间的小数。
3. key_phrases 提取 1 到 3 个中文关键短语。
4. 只返回 JSON，不要返回解释。

JSON 格式：
{{
  "sentiment": "NEGATIVE",
  "confidence": 0.9,
  "key_phrases": ["物流太慢", "要求处理"]
}}
"""
    try:
        return _parse_json(_call_llm(prompt), fallback)
    except Exception:
        return fallback


def classify_issue(text: str) -> dict[str, list[str]]:
    fallback = {"categories": ["其他"]}
    prompt = f"""
你是电商客服问题分类专家。请判断下面客户反馈的问题类型。

客户反馈：
{text}

可选分类：
- 物流问题
- 产品质量
- 客户服务
- 支付问题
- 退货退款
- 其他

要求：
1. 选择最相关的 1 到 2 个分类。
2. categories 必须是数组。
3. 只返回 JSON，不要返回解释。

JSON 格式：
{{
  "categories": ["物流问题"]
}}
"""
    try:
        result = _parse_json(_call_llm(prompt), fallback)
        categories = result.get("categories")
        if not isinstance(categories, list) or not categories:
            return fallback
        return {"categories": [str(item) for item in categories[:2]]}
    except Exception:
        return fallback


def assess_urgency(text: str) -> dict[str, Any]:
    fallback = {
        "urgency": "MEDIUM",
        "sla_hours": 24,
        "reason": "未能完成自动评估，按中等优先级处理。",
    }
    prompt = f"""
你是客服主管。请评估下面客户反馈的紧急程度。

客户反馈：
{text}

评估标准：
- HIGH：包含马上、立刻、投诉、威胁曝光、严重损失等强烈处理诉求。
- MEDIUM：明显不满或影响使用，但没有立即升级风险。
- LOW：普通咨询、建议或轻微反馈。

要求：
1. urgency 只能是 HIGH、MEDIUM、LOW 之一。
2. sla_hours 按 HIGH=4、MEDIUM=24、LOW=72 给出。
3. reason 用一句中文说明。
4. 只返回 JSON，不要返回解释。

JSON 格式：
{{
  "urgency": "HIGH",
  "sla_hours": 4,
  "reason": "客户表达强烈不满并提到投诉。"
}}
"""
    try:
        result = _parse_json(_call_llm(prompt), fallback)
        urgency = str(result.get("urgency", fallback["urgency"])).upper()
        if urgency not in {"HIGH", "MEDIUM", "LOW"}:
            urgency = fallback["urgency"]

        default_sla = {"HIGH": 4, "MEDIUM": 24, "LOW": 72}[urgency]
        try:
            sla_hours = int(result.get("sla_hours", default_sla))
        except (TypeError, ValueError):
            sla_hours = default_sla

        return {
            "urgency": urgency,
            "sla_hours": sla_hours,
            "reason": str(result.get("reason", fallback["reason"])),
        }
    except Exception:
        return fallback


def generate_response(data: dict[str, Any]) -> dict[str, Any]:
    categories = data.get("categories") or ["其他"]
    key_phrases = data.get("key_phrases") or []
    fallback_response = (
        "您好，已收到您的反馈。我们会根据您提供的信息尽快核实并处理，"
        "如涉及订单问题，请继续补充订单号或相关截图。"
    )
    prompt = f"""
你是一名专业、克制、负责的电商客服。请根据分析结果生成一段给客户的中文回复。

客户原文：
{data.get("original_feedback", "")}

分析结果：
- 订单号：{data.get("order_id", "NOT_FOUND")}
- 情绪：{data.get("sentiment", "NEUTRAL")}
- 置信度：{data.get("confidence", 0.6)}
- 关键词：{"、".join(key_phrases)}
- 问题类型：{"、".join(categories)}
- 紧急程度：{data.get("urgency", "MEDIUM")}
- 响应时限：{data.get("sla_hours", 24)} 小时

要求：
1. 如果客户情绪负面，先表达歉意。
2. 明确说明已经记录问题类型和订单号；如果没有订单号，请礼貌要求补充。
3. 告知预计响应时限和下一步处理动作。
4. 100 到 150 个中文字符。
5. 只输出回复正文。
"""
    try:
        final_response = _call_llm(prompt).strip() or fallback_response
    except Exception:
        final_response = fallback_response

    if data.get("urgency") == "HIGH":
        final_response = f"[紧急] {final_response}"

    return {
        "final_response": final_response,
        "assigned_team": categories[0],
        "result": data,
    }


extract_chain = RunnableParallel(
    order_id=RunnableLambda(extract_order_id),
    original_feedback=lambda text: text,
)

analysis_chain = RunnableParallel(
    sentiment=RunnableLambda(analyze_sentiment),
    categories=RunnableLambda(classify_issue),
    urgency=RunnableLambda(assess_urgency),
)

customer_service_chain = (
    extract_chain
    | RunnablePassthrough.assign(
        analysis=lambda data: analysis_chain.invoke(data["original_feedback"])
    )
    | {
        "original_feedback": lambda data: data["original_feedback"],
        "order_id": lambda data: data["order_id"]["order_id"],
        "sentiment": lambda data: data["analysis"]["sentiment"].get(
            "sentiment", "NEUTRAL"
        ),
        "confidence": lambda data: data["analysis"]["sentiment"].get(
            "confidence", 0.6
        ),
        "key_phrases": lambda data: data["analysis"]["sentiment"].get(
            "key_phrases", []
        ),
        "categories": lambda data: data["analysis"]["categories"].get(
            "categories", ["其他"]
        ),
        "urgency": lambda data: data["analysis"]["urgency"].get("urgency", "MEDIUM"),
        "sla_hours": lambda data: data["analysis"]["urgency"].get("sla_hours", 24),
        "urgency_reason": lambda data: data["analysis"]["urgency"].get("reason", ""),
    }
    | RunnableLambda(generate_response)
)


def handle_customer_message(message: str) -> dict[str, Any]:
    if not message or not message.strip():
        raise ValueError("message cannot be empty")
    return customer_service_chain.invoke(message.strip())
