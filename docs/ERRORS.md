# Engineering Error Log

### [2026-12-30] SQLAlchemy `de_stringify_union_elements` TypeError on Python 3.14
- **Symptom:** Running global `alembic upgrade head --sql` failed during `env.py` import.
- **Exact Error Message:**
  ```text
  TypeError: descriptor '__getitem__' requires a 'typing.Union' object but received a 'tuple'
  ```
- **Initial Hypothesis:** Syntax error in `0001_initial_schema.py`.
- **Root Cause:** Global `alembic` ran on Python 3.14.2 with SQLAlchemy 2.0.31, which has a `typing.Union` incompatibility on `Mapped[X | None]`.
- **Fix:** Created `backend/.venv` with Python 3.12.16 (`uv venv --python 3.12 .venv`), where `alembic upgrade head --sql` succeeded cleanly.
- **Lesson:** Always pin and run tools inside the target Python 3.12 virtualenv.

### [2026-12-30] macOS `resource.setrlimit(RLIMIT_AS)` SubprocessError
- **Symptom:** `SubprocessFallbackRunner` failed on macOS with `subprocess.SubprocessError: Exception occurred in preexec_fn`.
- **Exact Error Message:**
  ```text
  subprocess.SubprocessError: Exception occurred in preexec_fn.
  ```
- **Initial Hypothesis:** Invalid Python `-I` flag.
- **Root Cause:** macOS Apple Silicon rejects raising/setting `RLIMIT_AS` in `preexec_fn`.
- **Fix:** Wrapped `resource.setrlimit` calls in `contextlib.suppress(ValueError, OSError)`.
- **Lesson:** Guard OS-specific `rlimit` calls when supporting macOS dev alongside Linux production containers.

### [2026-12-30] SSE Stream Hang on Already-Completed Runs
- **Symptom:** `test_api_input_hardening_cancel_and_sse_headers` hung when streaming a run that had already finished.
- **Exact Error Message:**
  ```text
  Task hung waiting on queue.get() in stream_run()
  ```
- **Initial Hypothesis:** `httpx.ASGITransport` buffering issue.
- **Root Cause:** `stream_run` replayed existing steps but did not exit when the run was already in a terminal `RunStatus`.
- **Fix:** Checked `run.status` after replay in `runs.py`; if terminal, emitted a `status` frame and returned.
- **Lesson:** SSE endpoints must handle late subscribers connecting after run completion.
