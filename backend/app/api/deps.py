from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field
from typing import Any

from app.core.approvals import ApprovalService
from app.core.events import RunEventBus
from app.core.scheduler import RunCoordinator
from app.db.session import RuntimeSessionLocal
from app.providers.base import LLMProvider
from app.providers.factory import create_provider
from app.tools.builtin import register_builtin_tools
from app.tools.registry import ToolRegistry


@dataclass
class AppContainer:
    """Holds shared runtime singletons; overridable in tests."""

    session_factory: Callable[[], AbstractAsyncContextManager[Any]] = RuntimeSessionLocal
    coordinator: RunCoordinator = field(default_factory=RunCoordinator)
    event_bus: RunEventBus = field(default_factory=RunEventBus)
    registry: ToolRegistry = field(default_factory=ToolRegistry)
    approval_service: ApprovalService = field(default_factory=ApprovalService)
    provider_factory: Callable[[str | None, str | None], LLMProvider] = create_provider

    def __post_init__(self) -> None:
        if not self.registry.list_all():
            register_builtin_tools(self.registry)
        self.approval_service = ApprovalService(event_bus=self.event_bus)


_container: AppContainer | None = None


def get_container() -> AppContainer:
    global _container
    if _container is None:
        _container = AppContainer()
    return _container


def set_container(container: AppContainer) -> None:
    global _container
    _container = container
