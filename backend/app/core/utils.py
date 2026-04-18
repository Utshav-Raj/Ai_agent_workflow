from __future__ import annotations

import re
from typing import Any

EMAIL_REGEX = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
SENSITIVE_KEYS = {
    "password",
    "token",
    "refresh_token",
    "access_token",
    "otp_code",
    "authorization",
}


def mask_email(value: str) -> str:
    local, _, domain = value.partition("@")
    if not domain:
        return "***"
    masked_local = f"{local[:1]}***{local[-1:]}" if len(local) > 2 else f"{local[:1]}***"
    return f"{masked_local}@{domain}"


def redact_emails(text: str) -> str:
    return EMAIL_REGEX.sub(lambda match: mask_email(match.group(0)), text)


def preview_text(value: str, limit: int = 140) -> str:
    compact = " ".join(value.split())
    compact = redact_emails(compact)
    return compact[: limit - 1] + "…" if len(compact) > limit else compact


def sanitize_for_logs(payload: Any) -> Any:
    if isinstance(payload, dict):
        sanitized: dict[str, Any] = {}
        for key, value in payload.items():
            normalized_key = key.lower()
            if normalized_key in SENSITIVE_KEYS:
                sanitized[key] = "[REDACTED]"
            elif normalized_key.endswith("email") and isinstance(value, str):
                sanitized[key] = mask_email(value)
            else:
                sanitized[key] = sanitize_for_logs(value)
        return sanitized
    if isinstance(payload, list):
        return [sanitize_for_logs(item) for item in payload]
    if isinstance(payload, str):
        return redact_emails(payload[:1000])
    return payload
