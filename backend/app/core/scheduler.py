from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Coroutine
from typing import Any

logger = logging.getLogger(__name__)


class RunCoordinator:
    """Manages bounded concurrent agent run execution and graceful shutdown."""

    def __init__(self, max_concurrent_runs: int = 20) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrent_runs)
        self._tasks: dict[uuid.UUID, asyncio.Task[Any]] = {}
        self._abort_events: dict[uuid.UUID, asyncio.Event] = {}

    @property
    def active_count(self) -> int:
        return sum(1 for t in self._tasks.values() if not t.done())

    def get_abort_event(self, run_id: uuid.UUID) -> asyncio.Event:
        if run_id not in self._abort_events:
            self._abort_events[run_id] = asyncio.Event()
        return self._abort_events[run_id]

    def submit(
        self,
        run_id: uuid.UUID,
        coro: Coroutine[Any, Any, Any],
    ) -> asyncio.Task[Any]:
        async def _guarded() -> Any:
            async with self._semaphore:
                return await coro

        task = asyncio.create_task(_guarded(), name=f"run-{run_id}")
        self._tasks[run_id] = task

        def _on_done(t: asyncio.Task[Any]) -> None:
            self._tasks.pop(run_id, None)
            if not t.cancelled():
                exc = t.exception()
                if exc is not None:
                    logger.exception("Run %s failed with unhandled exception", run_id, exc_info=exc)

        task.add_done_callback(_on_done)
        return task

    def cancel(self, run_id: uuid.UUID) -> bool:
        ev = self._abort_events.get(run_id)
        if ev is not None:
            ev.set()
        task = self._tasks.get(run_id)
        return bool(task is not None and not task.done())

    async def shutdown(self, timeout_sec: float = 5.0) -> None:
        for ev in self._abort_events.values():
            ev.set()
        pending = [t for t in self._tasks.values() if not t.done()]
        if not pending:
            return
        _done, still_pending = await asyncio.wait(pending, timeout=timeout_sec)
        for t in still_pending:
            t.cancel()
