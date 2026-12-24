#!/bin/sh
set -e

: "${BACKUP_INTERVAL_HOURS:=24}"
: "${BACKUP_KEEP_DAYS:=7}"
: "${POSTGRES_HOST:=postgres}"
: "${POSTGRES_PORT:=5432}"
: "${BACKUP_DIR:=/backups}"

mkdir -p "$BACKUP_DIR"
while true; do
  ts=$(date -u +%Y%m%dT%H%M%SZ)
  out="$BACKUP_DIR/backone-$ts.dump"
  if PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" \
      -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$out.tmp"; then
    mv "$out.tmp" "$out"
    echo "backup written: $out"
  else
    echo "backup failed" >&2
    rm -f "$out.tmp"
  fi
  find "$BACKUP_DIR" -name 'backone-*.dump' -type f -mtime "+$BACKUP_KEEP_DAYS" -delete 2>/dev/null || true
  sleep $((BACKUP_INTERVAL_HOURS * 3600))
done
