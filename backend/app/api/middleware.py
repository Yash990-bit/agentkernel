from __future__ import annotations

import time
import uuid
from collections import defaultdict
from typing import Any

import structlog
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

logger = structlog.get_logger("api.access")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attaches X-Request-ID and emits structured JSON access logs."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        start = time.monotonic()
        response = await call_next(request)
        latency_ms = int((time.monotonic() - start) * 1000)
        response.headers["X-Request-ID"] = req_id
        logger.info(
            "http_request",
            request_id=req_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=latency_ms,
        )
        return response


class TokenBucketRateLimiter(BaseHTTPMiddleware):
    """Per-client token-bucket rate limiter on POST /api/v1/runs."""

    def __init__(self, app: Any, capacity: float = 20.0, refill_per_sec: float = 5.0) -> None:
        super().__init__(app)
        self._capacity = capacity
        self._refill = refill_per_sec
        self._buckets: dict[str, tuple[float, float]] = defaultdict(
            lambda: (capacity, time.monotonic())
        )

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.method == "POST" and request.url.path == "/api/v1/runs":
            client_ip = request.client.host if request.client else "unknown"
            tokens, last_ts = self._buckets[client_ip]
            now = time.monotonic()
            tokens = min(self._capacity, tokens + (now - last_ts) * self._refill)
            if tokens < 1.0:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded on POST /api/v1/runs"},
                )
            self._buckets[client_ip] = (tokens - 1.0, now)
        return await call_next(request)
