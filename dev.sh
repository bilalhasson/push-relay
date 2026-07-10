#!/usr/bin/env bash
# Boots the entire local stack: Postgres (Docker) → migrations → admin seed →
# Django dev server + Procrastinate worker. Ctrl+C tears it all down.
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$DIR/.venv"

if [ ! -d "$VENV" ]; then
  echo "Error: venv not found at $VENV"
  echo "Run: python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'"
  exit 1
fi

cd "$DIR"
PYTHON="$VENV/bin/python"

# Procrastinate needs Postgres, so local dev runs on the Docker DB (overrides the
# .env SQLite fallback). Other vars (SECRET_KEY, VAPID, ADMIN_PASSWORD, …) come from .env.
export DATABASE_URL="postgres://postgres:postgres@localhost:5434/push_relay"

cleanup() {
  echo ""
  echo "Shutting down..."
  kill "$PID_SERVER" "$PID_WORKER" 2>/dev/null || true
  docker compose -f "$DIR/docker-compose.yml" down
  wait 2>/dev/null || true
  echo "Done."
}
trap cleanup EXIT

echo "Starting Postgres..."
docker compose -f "$DIR/docker-compose.yml" up -d

echo "Waiting for Postgres..."
until docker compose -f "$DIR/docker-compose.yml" exec -T postgres pg_isready -U postgres >/dev/null 2>&1; do
  sleep 1
done

echo "Applying migrations..."
"$PYTHON" manage.py migrate

echo "Seeding admin (needs ADMIN_PASSWORD in .env)..."
"$PYTHON" manage.py seed_admin

echo "Starting Django dev server..."
"$PYTHON" manage.py runserver &
PID_SERVER=$!

echo "Starting Procrastinate worker..."
"$PYTHON" manage.py procrastinate worker &
PID_WORKER=$!

echo ""
echo "All services running — http://localhost:8000 · Ctrl+C to stop."
wait
