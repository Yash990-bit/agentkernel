from __future__ import annotations

import hmac
import os

from fastapi import Header, HTTPException, status


def _get_allowed_keys() -> set[str]:
    raw = os.environ.get("RUNTIME_API_KEYS", "")
    if raw.strip():
        return {k.strip() for k in raw.split(",") if k.strip()}
    if os.environ.get("APP_ENV", "development") in ("development", "test"):
        return {os.environ.get("API_AUTH_TOKEN", "dev-local-token")}
    return set()


def _auth_disabled() -> bool:
    return os.environ.get("DISABLE_AUTH_DEV_ONLY", "false").lower() == "true"


async def require_api_key(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> str:
    """Validate Bearer token or X-API-Key against RUNTIME_API_KEYS."""
    if _auth_disabled():
        return "dev-bypass"

    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif x_api_key:
        token = x_api_key.strip()

    allowed = _get_allowed_keys()
    if not token or not any(hmac.compare_digest(token, k) for k in allowed):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return token


async def require_reviewer(
    x_reviewer_role: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> str:
    """Validate reviewer authorization via server-side RUNTIME_REVIEWER_KEYS or dev header."""
    reviewer_keys_raw = os.environ.get("RUNTIME_REVIEWER_KEYS", "").strip()
    if reviewer_keys_raw:
        allowed_rev = {k.strip() for k in reviewer_keys_raw.split(",") if k.strip()}
        token = (
            authorization[7:].strip()
            if authorization and authorization.lower().startswith("bearer ")
            else (x_api_key.strip() if x_api_key else "")
        )
        if not token or not any(hmac.compare_digest(token, k) for k in allowed_rev):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="API key is not authorized for reviewer actions",
            )
        return "reviewer"

    if not x_reviewer_role or x_reviewer_role.lower() not in ("reviewer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reviewer role required (X-Reviewer-Role: reviewer|admin)",
        )
    return x_reviewer_role
