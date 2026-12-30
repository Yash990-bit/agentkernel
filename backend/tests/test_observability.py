from __future__ import annotations

from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.observability.logging import _redact_event_secrets
from app.observability.metrics import POLICY_DECISIONS_TOTAL, RUNS_TOTAL
from app.observability.tracing import get_tracer, init_tracing


def test_otel_in_memory_span_creation() -> None:
    exporter = InMemorySpanExporter()
    provider = init_tracing(exporter=exporter)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = get_tracer("test.x2")
    with tracer.start_as_current_span("agent.run"):
        pass
    spans = exporter.get_finished_spans()
    assert any(s.name == "agent.run" for s in spans)


def test_structlog_secret_redaction_and_metrics() -> None:
    event = {"msg": "failed with sk-secretkey1234567890"}
    redacted = _redact_event_secrets(None, "info", event)
    assert "sk-secretkey1234567890" not in redacted["msg"]

    RUNS_TOTAL.labels(status="COMPLETED", provider="mock").inc()
    POLICY_DECISIONS_TOTAL.labels(decision="DENY", rule_id="DENY_TAINTED_HIGH_RISK").inc()
