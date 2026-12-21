#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/opt/growth-coach/backups"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
PGPASSWORD="${POSTGRES_PASSWORD:-}" pg_dump -h "${POSTGRES_HOST:-localhost}" -U "${POSTGRES_USER:-coach}" "${POSTGRES_DB:-coach}" | gzip > "$BACKUP_DIR/coach_${STAMP}.sql.gz"
find "$BACKUP_DIR" -name "coach_*.sql.gz" -mtime +14 -delete
