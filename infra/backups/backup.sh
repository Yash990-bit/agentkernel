#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
TIMESTAMP="$(date -u +"%Y%m%dT%H%M%SZ")"

RUNTIME_DB_URL="${RUNTIME_DATABASE_URL:-postgresql://agent_runtime:changeme@localhost:5432/agentkernel_runtime}"
DEMO_DB_URL="${DEMO_SQL_ADMIN_URL:-postgresql://demo_admin:changeme@localhost:5433/agentkernel_demo}"

# Strip +asyncpg if present for pg_dump
RUNTIME_PG_URL="${RUNTIME_DB_URL/postgresql+asyncpg/postgresql}"
DEMO_PG_URL="${DEMO_DB_URL/postgresql+asyncpg/postgresql}"

echo "[backup] Dumping runtime DB..."
pg_dump --format=custom --no-owner --file="${BACKUP_DIR}/runtime_${TIMESTAMP}.dump" "${RUNTIME_PG_URL}"

echo "[backup] Dumping demo DB..."
pg_dump --format=custom --no-owner --file="${BACKUP_DIR}/demo_${TIMESTAMP}.dump" "${DEMO_PG_URL}"

echo "[backup] Pruning backups older than ${RETENTION_DAYS} days..."
find "${BACKUP_DIR}" -maxdepth 1 -name "*.dump" -type f -mtime +"${RETENTION_DAYS}" -delete

echo "[backup] Done."
