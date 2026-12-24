#!/bin/sh
set -e

: "${POSTGRES_HOST:=postgres}"
: "${POSTGRES_PORT:=5432}"

i=0
until python -c "import socket; s=socket.create_connection(('${POSTGRES_HOST}', int('${POSTGRES_PORT}')), 2); s.close()" 2>/dev/null; do
  i=$((i + 1))
  if [ "$i" -ge 30 ]; then
    echo "database unreachable at ${POSTGRES_HOST}:${POSTGRES_PORT}" >&2
    exit 1
  fi
  sleep 2
done

: "${POLL_INTERVAL_SECONDS:=60}"
while true; do
  python manage.py poll_presence || echo "poll_presence failed" >&2
  sleep "$POLL_INTERVAL_SECONDS"
done
