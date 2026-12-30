# Database Architecture: X2 Agent Runtime

## 1. Dual-Database Security Isolation

X2 strictly separates **runtime metadata** from **agent-queried data** across two PostgreSQL 16 databases:

| Database | Purpose | Role & Privileges |
| :--- | :--- | :--- |
| **`agentkernel_runtime`** | Stores runs, steps, tool payload blobs, saved notes, approvals, and eval results. | `agent_runtime` (read/write, never exposed to agent tools). |
| **`agentkernel_demo`** | E-commerce/analytics dataset queried by the agent's SQL tool. | `agent_ro` (**strictly `CONNECT` + `SELECT` only**; `INSERT`/`UPDATE`/`DELETE`/`CREATE`/`TEMP` are revoked). `DEMO_SQL_ADMIN_URL` is used only for seeding. |

---

## 2. Runtime Metadata Schema (ER Diagram)

```mermaid
erDiagram
    runs ||--o{ run_steps : "has"
    runs ||--o{ tool_payload_blobs : "owns"
    runs ||--o{ saved_notes : "stores"
    runs ||--o{ approvals : "requires"
    run_steps ||--o{ tool_payload_blobs : "offloads"
    run_steps ||--o{ approvals : "triggers"
    eval_suite_runs ||--o{ eval_task_results : "contains"
    runs ||--o{ eval_task_results : "evaluated_by"
```

### Tables & Purposes
- **`runs`**: Top-level run lifecycle (`PENDING` -> `RUNNING` -> `COMPLETED`/`FAILED`/`BUDGET_EXCEEDED`), budgets (`step_budget`, `token_budget`, `time_budget_sec`), token counters, and `taint_state` / `taint_reasons`.
- **`run_steps`**: Ordered step-by-step trace (`step_number` unique per `run_id`), `step_type`, `provenance` (`trusted_system`, `trusted_user`, `untrusted_external`), token usage, and latency.
- **`tool_payload_blobs`**: Full un-truncated tool outputs when context/step payloads are truncated, ensuring trace viewer & audits never lose evidence.
- **`saved_notes`**: Persistent key-value scratchpad (`(run_id, note_key)` unique) for long-horizon 30-step runs.
- **`approvals`**: Human-in-the-loop approval queue for dangerous/tainted tool calls (`PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`).
- **`eval_suite_runs` & `eval_task_results`**: Tracks 20-task evaluation runs, pass rates, injection violations, and `exact_failed_step_number`.

---

## 3. Indexes & Query Mapping

| Index Name | Table & Columns | Type | Query Served |
| :--- | :--- | :--- | :--- |
| `ix_runs_status_created_at_desc` | `runs (status, created_at DESC)` | B-tree | Listing recent runs filtered by status in the UI/API. |
| `ix_runs_taint_reasons_gin` | `runs (taint_reasons)` | GIN | Auditing runs by specific taint/injection reasons. |
| `uq_run_steps_run_id_step_number` | `run_steps (run_id, step_number)` | Unique B-tree | Loading the full ordered trace for a run. |
| `uq_saved_notes_run_id_note_key` | `saved_notes (run_id, note_key)` | Unique B-tree | Fast `read_notes` / `save_note` upsert by key. |
| `ix_approvals_pending_expires` | `approvals (status, expires_at) WHERE status = 'PENDING'` | Partial B-tree | Polling the active pending approvals queue & expiry sweep. |
| `ix_eval_task_results_suite_passed` | `eval_task_results (suite_run_id, passed)` | B-tree | Filtering passed/failed tasks for an eval suite run. |

---

## 4. Migration Workflow (Alembic)

```bash
cd backend
# Apply all migrations
alembic upgrade head

# Rollback one revision
alembic downgrade -1

# Generate offline SQL preview
alembic upgrade head --sql
```

---

## 5. Backup & Restore

Scripts live in `infra/backups/`:
```bash
# Backup both runtime and demo DBs (prunes dumps > 7 days)
./infra/backups/backup.sh

# Restore runtime or demo DB from a dump
./infra/backups/restore.sh runtime infra/backups/runtime_20261230T120000Z.dump
```
