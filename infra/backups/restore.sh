#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <runtime|demo> <path/to/backup.dump>"
  exit 1
fi

TARGET="$1"
DUMP_FILE="$2"

if [[ ! -f "${DUMP_FILE}" ]]; then
  echo "Error: dump file not found: ${DUMP_FILE}"
  exit 1
fi

if [[ "${TARGET}" == "runtime" ]]; then
  DB_URL="${RUNTIME_DATABASE_URL:-postgresql://agent_runtime:changeme@localhost:5432/agentkernel_runtime}"
elif [[ "${TARGET}" == "demo" ]]; then
  DB_URL="${DEMO_SQL_ADMIN_URL:-postgresql://demo_admin:changeme@localhost:5433/agentkernel_demo}"
else
  echo "Error: target must be 'runtime' or 'demo'"
  exit 1
fi

PG_URL="${DB_URL/postgresql+asyncpg/postgresql}"

echo "[restore] Restoring ${TARGET} from ${DUMP_FILE}..."
pg_restore --clean --if-exists --no-owner --dbname="${PG_URL}" "${DUMP_FILE}"
echo "[restore] Done."
