from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings


def create_runtime_engine() -> AsyncEngine:
    """Create the async SQLAlchemy engine for the runtime metadata DB."""
    settings = get_settings()
    return create_async_engine(
        settings.RUNTIME_DATABASE_URL,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT_SEC,
        pool_recycle=settings.DB_POOL_RECYCLE_SEC,
        pool_pre_ping=True,
        echo=False,
    )


def create_demo_ro_engine() -> AsyncEngine:
    """Create the async SQLAlchemy engine for the read-only demo DB."""
    settings = get_settings()
    return create_async_engine(
        settings.DEMO_SQL_RO_URL,
        pool_size=10,
        max_overflow=10,
        pool_timeout=settings.DB_POOL_TIMEOUT_SEC,
        pool_recycle=settings.DB_POOL_RECYCLE_SEC,
        pool_pre_ping=True,
        echo=False,
    )


runtime_engine: AsyncEngine = create_runtime_engine()
RuntimeSessionLocal = async_sessionmaker(
    bind=runtime_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

demo_ro_engine: AsyncEngine = create_demo_ro_engine()
DemoROSessionLocal = async_sessionmaker(
    bind=demo_ro_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_runtime_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a runtime DB session."""
    async with RuntimeSessionLocal() as session:
        yield session


async def get_demo_ro_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield a strictly read-only session for the demo analytics DB."""
    async with DemoROSessionLocal() as session:
        yield session
