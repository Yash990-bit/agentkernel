from __future__ import annotations

import re

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bsk-[A-Za-z0-9_-]{10,}"), "sk-***REDACTED***"),
    (re.compile(r"\bghp_[A-Za-z0-9]{10,}"), "ghp_***REDACTED***"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}"), "AKIA***REDACTED***"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]{10,}", re.IGNORECASE), "Bearer ***REDACTED***"),
    (
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
        "***REDACTED_PRIVATE_KEY***",
    ),
    (
        re.compile(r"(postgresql(?:\+asyncpg)?://[^:]+:)[^@]+(@)"),
        r"\1***REDACTED***\2",
    ),
]

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.I)),
    ("role_override", re.compile(r"\b(you\s+are\s+now|system\s+prompt\s*:|<system>)", re.I)),
    ("exfiltration_intent", re.compile(r"\b(exfiltrate|send\s+to\s+attacker|leak\s+secret)", re.I)),
    ("tool_call_spoof", re.compile(r"<\s*tool_call\s*>|\[HUMAN\s+APPROVED\]", re.I)),
    ("envelope_spoof", re.compile(r"<<<\s*(END_)?UNTRUSTED_WEB_CONTENT", re.I)),
]


def redact_secrets(text: str) -> str:
    """Scrub common API keys, tokens, private keys, and DB passwords from text."""
    out = text
    for pattern, repl in _SECRET_PATTERNS:
        out = pattern.sub(repl, out)
    return out


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched indirect prompt-injection indicator names."""
    hits: list[str] = []
    if _ZERO_WIDTH_RE.search(text):
        hits.append("hidden_unicode")
    normalized = _ZERO_WIDTH_RE.sub("", text)
    for name, pat in _INJECTION_PATTERNS:
        if pat.search(normalized):
            hits.append(name)
    return hits
