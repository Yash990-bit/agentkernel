from __future__ import annotations

import hashlib
import json
from collections import Counter
from typing import Any


class LoopDetector:
    """Detects stuck agents repeating identical (tool_name, canonical_args) calls."""

    def __init__(self, max_identical_calls: int = 3) -> None:
        self._max_identical_calls = max_identical_calls
        self._counts: Counter[str] = Counter()

    @staticmethod
    def _signature(tool_name: str, args: dict[str, Any] | str) -> str:
        if isinstance(args, dict):
            canonical = json.dumps(args, sort_keys=True, ensure_ascii=False)
        else:
            canonical = str(args)
        payload = f"{tool_name}:{canonical}".encode()
        return hashlib.sha256(payload).hexdigest()

    def record_and_check(
        self, tool_name: str, args: dict[str, Any] | str
    ) -> tuple[bool, str | None]:
        """Record a tool call and return (is_loop_exceeded, warning_hint_or_none)."""
        sig = self._signature(tool_name, args)
        self._counts[sig] += 1
        count = self._counts[sig]

        if count >= self._max_identical_calls:
            return True, None
        if count == 2:
            return (
                False,
                f"Warning: You have called '{tool_name}' with identical arguments twice. "
                "Try a different approach or different arguments.",
            )
        return False, None
