from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import get_container
from app.api.middleware import RequestContextMiddleware, TokenBucketRateLimiter
from app.api.v1 import approvals, evals, health, runs, tools
from app.db.session import demo_ro_engine, runtime_engine
from app.observability.logging import configure_logging
from app.observability.sentry import init_sentry
from app.observability.tracing import init_tracing


@asynccontextmanager
async def lifespan(app_instance: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging()
    init_tracing(app_instance)
    init_sentry()
    container = get_container()
    yield
    await container.coordinator.shutdown()
    await runtime_engine.dispose()
    await demo_ro_engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="X2: AgentKernel Runtime API",
        version="0.1.0",
        description="Hand-built AI Agent Runtime on raw model APIs with deterministic security.",
        lifespan=lifespan,
    )

    cors_raw = os.environ.get("CORS_ALLOW_ORIGINS", "http://localhost:5173")
    allow_origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials="*" not in allow_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TokenBucketRateLimiter)
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(Exception)
    async def _unhandled_exc(_req: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"type": "about:blank", "title": "Internal Server Error", "detail": str(exc)},
        )

    app.include_router(health.router)
    app.include_router(runs.router)
    app.include_router(approvals.router)
    app.include_router(tools.router)
    app.include_router(evals.router)
    return app


app = create_app()
