from __future__ import annotations

import json
from typing import Any

import jsonschema
from jsonschema import Draft202012Validator

MAX_ARGS_BYTES = 65536  # 64 KB
MAX_NESTING_DEPTH = 16


class SchemaRegistrationError(ValueError):
    """Raised when a tool's input_schema is invalid or violates policy."""


def validate_tool_schema(
    schema: dict[str, Any], *, allow_additional_properties: bool = False
) -> None:
    """Validate a tool's JSON Schema (Draft 2020-12) at registration time."""
    try:
        Draft202012Validator.check_schema(schema)
    except jsonschema.SchemaError as exc:
        raise SchemaRegistrationError(f"Invalid JSON Schema: {exc.message}") from exc

    if (
        not allow_additional_properties
        and schema.get("type") == "object"
        and schema.get("additionalProperties") is not False
    ):
        raise SchemaRegistrationError(
            "Object tool schemas must set 'additionalProperties': false "
            "(or explicitly opt in with allow_additional_properties=True)"
        )


def _check_depth(obj: Any, current: int = 0) -> None:
    if current > MAX_NESTING_DEPTH:
        raise ValueError(f"Arguments exceed maximum nesting depth of {MAX_NESTING_DEPTH}")
    if isinstance(obj, dict):
        for v in obj.values():
            _check_depth(v, current + 1)
    elif isinstance(obj, list):
        for item in obj:
            _check_depth(item, current + 1)


def validate_runtime_args(
    args: dict[str, Any], schema: dict[str, Any]
) -> list[str]:
    """Validate runtime arguments against a tool's JSON Schema.

    Returns a list of compact, field-level error strings (empty if valid).
    """
    serialized = json.dumps(args, ensure_ascii=False)
    if len(serialized.encode("utf-8")) > MAX_ARGS_BYTES:
        return [f"Arguments payload exceeds maximum size of {MAX_ARGS_BYTES} bytes"]

    try:
        _check_depth(args)
    except ValueError as exc:
        return [str(exc)]

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(args), key=lambda e: list(e.path))
    if not errors:
        return []

    messages: list[str] = []
    for err in errors[:10]:
        path = ".".join(str(p) for p in err.path) if err.path else "<root>"
        messages.append(f"{path}: {err.message}")
    return messages
