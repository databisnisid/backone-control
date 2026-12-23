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

python manage.py migrate --noinput
: "${GUNICORN_WORKERS:=3}"
: "${GUNICORN_THREADS:=2}"
: "${GUNICORN_TIMEOUT:=60}"

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "$GUNICORN_WORKERS" \
  --threads "$GUNICORN_THREADS" \
  --timeout "$GUNICORN_TIMEOUT" \
  --max-requests 2000 --max-requests-jitter 200 \
  --access-logfile - --error-logfile -
