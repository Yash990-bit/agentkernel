# X2 AgentKernel REST & SSE API Reference

All `/api/v1/*` endpoints require `Authorization: Bearer <API_KEY>` (or `X-API-Key: <API_KEY>`), configured via `RUNTIME_API_KEYS`.

## Endpoints

### Runs
- `POST /api/v1/runs` -> `202 Accepted`
  ```bash
  curl -X POST http://localhost:8000/api/v1/runs \
    -H "Authorization: Bearer dev-local-token" \
    -H "Content-Type: application/json" \
    -d '{"task": "Count customers by country", "provider": "mock", "model": "mock-agent-v1"}'
  ```
- `GET /api/v1/runs?status=COMPLETED&limit=20&offset=0`
- `GET /api/v1/runs/{run_id}`
- `POST /api/v1/runs/{run_id}/cancel`
- `GET /api/v1/runs/{run_id}/trace`
- `GET /api/v1/runs/{run_id}/blobs/{blob_id}`
- `GET /api/v1/runs/{run_id}/stream` (SSE with `id: <step_number>`, `data: {...}`, and `: heartbeat` every 15s)

### Approvals
- `GET /api/v1/approvals/pending`
- `POST /api/v1/approvals/{approval_id}/decision` (requires `X-Reviewer-Role: reviewer|admin`)
  ```bash
  curl -X POST http://localhost:8000/api/v1/approvals/<id>/decision \
    -H "Authorization: Bearer dev-local-token" \
    -H "X-Reviewer-Role: reviewer" \
    -H "Content-Type: application/json" \
    -d '{"decision": "APPROVED", "reviewer": "alice"}'
  ```

### Tools, Evals & Health
- `GET /api/v1/tools`
- `GET /api/v1/evals`, `GET /api/v1/evals/{suite_run_id}`, `POST /api/v1/evals/run`
- `GET /health/live`, `GET /health/ready`, `GET /metrics` (Prometheus)
