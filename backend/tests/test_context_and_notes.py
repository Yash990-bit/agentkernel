from __future__ import annotations

import uuid
from pathlib import Path

from app.core.context import ContextConfig, ContextManager
from app.db.models import Provenance, Run, RunStatus, RunStep, SavedNote, StepType
from app.tools.notes import MAX_NOTES_PER_RUN, register_notes_tools
from app.tools.registry import ToolRegistry
from app.tools.types import ToolContext


def _make_synthetic_run_and_steps(num_turns: int = 15) -> tuple[Run, list[RunStep]]:
    run_id = uuid.uuid4()
    run = Run(
        id=run_id,
        status=RunStatus.RUNNING,
        task="Analyze 30-step e-commerce metrics and summarize findings.",
        system_prompt_hash="abc",
        provider="mock",
        model="mock-v1",
        step_budget=30,
        token_budget=60000,
        time_budget_sec=180,
        steps_used=num_turns,
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        taint_state=True,
        taint_reasons=[{"tool": "web_fetch", "step": 4}],
        config_snapshot={},
    )
    steps: list[RunStep] = []
    step_num = 1
    for i in range(num_turns):
        tc_id = f"tc_{i}"
        steps.append(
            RunStep(
                id=uuid.uuid4(),
                run_id=run_id,
                step_number=step_num,
                step_type=StepType.LLM_CALL,
                content_text=None,
                raw_payload={
                    "tool_calls": [
                        {
                            "id": tc_id,
                            "name": "sql_query",
                            "arguments_raw": f'{{"q": "SELECT {i}"}}',
                            "arguments_dict": {"q": f"SELECT {i}"},
                        }
                    ]
                },
                provenance=Provenance.TRUSTED_SYSTEM,
            )
        )
        step_num += 1
        steps.append(
            RunStep(
                id=uuid.uuid4(),
                run_id=run_id,
                step_number=step_num,
                step_type=StepType.TOOL_RESULT,
                content_text=f"Row {i}: " + ("X" * 1500),
                tool_name="sql_query",
                tool_call_id=tc_id,
                provenance=Provenance.UNTRUSTED_EXTERNAL if i == 2 else Provenance.TRUSTED_SYSTEM,
            )
        )
        step_num += 1
    return run, steps


def test_context_compaction_preserves_invariants() -> None:
    run, steps = _make_synthetic_run_and_steps(num_turns=15)
    notes = [
        SavedNote(
            id=uuid.uuid4(),
            run_id=run.id,
            note_key="revenue_q1",
            content="$1.2M",
            provenance=Provenance.TRUSTED_SYSTEM,
        )
    ]
    cfg = ContextConfig(
        max_context_tokens=2000,
        reserve_for_output_tokens=300,
        compact_threshold_ratio=0.75,
        recent_turns_to_keep=4,
        max_single_tool_output_chars=200,
    )
    cm = ContextManager(config=cfg)
    msgs, report = cm.build_messages(
        "System policy: be accurate.", steps, run=run, notes=notes
    )

    assert report.compacted is True
    assert report.tokens_after <= cfg.max_context_tokens - cfg.reserve_for_output_tokens
    assert report.turns_compacted > 0
    assert len(report.blob_refs) > 0

    # Pinned items survive
    joined_sys = "\n".join(m.content or "" for m in msgs if m.role == "system")
    assert "System policy: be accurate." in joined_sys
    assert "revenue_q1" in joined_sys
    assert "[SECURITY_NOTICE]" in joined_sys
    assert any(m.role == "user" and "Analyze 30-step" in (m.content or "") for m in msgs)

    # Zero orphaned tool pairs: every assistant tool_call_id has a matching tool message
    expected_ids = {
        tc.id for m in msgs if m.role == "assistant" and m.tool_calls for tc in m.tool_calls
    }
    actual_ids = {m.tool_call_id for m in msgs if m.role == "tool" and m.tool_call_id}
    assert expected_ids == actual_ids


async def test_notes_crud_isolation_provenance_and_quota() -> None:
    reg = ToolRegistry()
    register_notes_tools(reg)

    ctx_a = ToolContext(run_id="run-a", workspace_dir=Path("/tmp"), taint_state=False)
    ctx_b = ToolContext(run_id="run-b", workspace_dir=Path("/tmp"), taint_state=True)

    # Save & read in run-a
    r1 = await reg.execute("notes_save", {"key": "k1", "content": "val1"}, ctx_a)
    assert r1.success and isinstance(r1.output, dict)
    assert r1.output["provenance"] == Provenance.TRUSTED_SYSTEM.value

    # Isolated from run-b
    r_b_list = await reg.execute("notes_list", {}, ctx_b)
    assert isinstance(r_b_list.output, dict)
    assert r_b_list.output["notes"] == []

    # Tainted run-b inherits untrusted_external provenance
    r2 = await reg.execute("notes_save", {"key": "k2", "content": "ext"}, ctx_b)
    assert r2.success and isinstance(r2.output, dict)
    assert r2.output["provenance"] == Provenance.UNTRUSTED_EXTERNAL.value

    # Delete
    r_del = await reg.execute("notes_delete", {"key": "k1"}, ctx_a)
    assert r_del.success

    # Quota enforcement (max 25 notes)
    for i in range(MAX_NOTES_PER_RUN):
        res = await reg.execute("notes_save", {"key": f"n{i}", "content": "x"}, ctx_a)
        assert res.success
    r_over = await reg.execute("notes_save", {"key": "overflow", "content": "x"}, ctx_a)
    assert not r_over.success
    assert r_over.error_code == "NOTE_QUOTA_EXCEEDED"
