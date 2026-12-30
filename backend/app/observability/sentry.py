from __future__ import annotations

import os
from typing import Any

from app.security.sanitizer import redact_secrets


def _before_send(event: dict[str, Any], _hint: dict[str, Any]) -> dict[str, Any]:
    if "message" in event and isinstance(event["message"], str):
        event["message"] = redact_secrets(event["message"])
    return event


def init_sentry() -> bool:
    """Conditionally initialize Sentry when SENTRY_DSN is set."""
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return False
    try:
        import sentry_sdk  # type: ignore[import-not-found]

        sentry_sdk.init(
            dsn=dsn,
            send_default_pii=False,
            before_send=_before_send,
        )
        return True
    except ImportError:
        return False
