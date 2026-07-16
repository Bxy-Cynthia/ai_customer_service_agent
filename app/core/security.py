import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any


PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
ID_CARD_RE = re.compile(r"(?<!\d)\d{6}(?:19|20)\d{2}\d{2}\d{2}\d{3}[\dXx](?!\d)")
BANK_CARD_RE = re.compile(r"(?<!\d)\d{13,19}(?!\d)")

SENSITIVE_KEYS = {
    "phone",
    "mobile",
    "email",
    "address",
    "id_card",
    "identity_card",
    "bank_card",
    "card_no",
}


def mask_phone(value: str) -> str:
    return PHONE_RE.sub(lambda m: f"{m.group(0)[:3]}****{m.group(0)[-4:]}", value)


def mask_email(value: str) -> str:
    def repl(match: re.Match[str]) -> str:
        email = match.group(0)
        name, domain = email.split("@", 1)
        masked_name = name[:2] + "***" if len(name) > 2 else name[:1] + "***"
        return f"{masked_name}@{domain}"

    return EMAIL_RE.sub(repl, value)


def mask_id_card(value: str) -> str:
    return ID_CARD_RE.sub(lambda m: f"{m.group(0)[:6]}********{m.group(0)[-4:]}", value)


def mask_bank_card(value: str) -> str:
    return BANK_CARD_RE.sub(lambda m: f"{m.group(0)[:4]} **** **** {m.group(0)[-4:]}", value)


def mask_address(value: str) -> str:
    if len(value) <= 6:
        return "***"
    return f"{value[:3]}***{value[-2:]}"


def mask_text(value: str) -> str:
    masked = mask_email(value)
    masked = mask_phone(masked)
    masked = mask_id_card(masked)
    masked = mask_bank_card(masked)
    return masked


def sanitize_value(key: str, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return sanitize_data(value)
    if isinstance(value, list):
        return [sanitize_value(key, item) for item in value]
    if not isinstance(value, str):
        return value

    normalized_key = key.lower()
    if normalized_key in {"address"}:
        return mask_address(value)
    if normalized_key in SENSITIVE_KEYS:
        return mask_text(value)
    return mask_text(value)


def sanitize_data(data: Any) -> Any:
    if isinstance(data, dict):
        return {key: sanitize_value(str(key), value) for key, value in data.items()}
    if isinstance(data, list):
        return [sanitize_data(item) for item in data]
    return sanitize_value("", data)
