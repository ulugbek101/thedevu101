#!/bin/sh
# Точка входа контейнера web.
#   serve (по умолчанию): миграции, затем runserver при DEBUG=1 или collectstatic + gunicorn при DEBUG=0
#   любая другая команда: выполняется как есть, например `python manage.py createsuperuser`
set -e

is_debug() {
    case "$(printf '%s' "${DEBUG:-0}" | tr '[:upper:]' '[:lower:]')" in
        1|true|yes|on) return 0 ;;
        *) return 1 ;;
    esac
}

wait_for_postgres() {
    host="${PGHOST:-db}"
    port="${PGPORT:-5432}"
    echo "Waiting for PostgreSQL at $host:$port ..."
    python - "$host" "$port" <<'PY'
import socket, sys, time
host, port = sys.argv[1], int(sys.argv[2])
for _ in range(60):
    try:
        socket.create_connection((host, port), timeout=2).close()
        sys.exit(0)
    except OSError:
        time.sleep(1)
sys.exit(f"PostgreSQL at {host}:{port} is not reachable")
PY
}

if [ "${1:-serve}" != "serve" ]; then
    exec "$@"
fi

if is_debug; then
    echo "DEBUG=1: SQLite + Django development server"
    python manage.py migrate --noinput
    exec python manage.py runserver 0.0.0.0:8000
fi

echo "DEBUG=0: PostgreSQL + gunicorn"
wait_for_postgres
python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec gunicorn PROJECT.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-2}" \
    --timeout 60 \
    --access-logfile -
