#!/usr/bin/env bash
# Start the blog on a hosting platform (Altare App Hosting, or any PaaS that
# runs a shell command and injects a port through the environment).
#
# Why this exists instead of a one-liner in the panel:
#   1. Altare's docs name the port variable `$PORT` on the App Hosting page and
#      `$SERVER_PORT` on the Connecting page. If the one we read is empty,
#      `--port ""` makes uvicorn exit with code 2 and the console only reports
#      "The app stopped" — no hint at all. Read both, fall back to 8000.
#   2. `alembic upgrade head && uvicorn ...` turns one migration hiccup into a
#      dead app. Here the migration is retried, and the server starts either way
#      so /api/v1/health can report what the database actually looks like.
#   3. Some images ship only `python3`, and pip may drop console scripts
#      somewhere off PATH. Everything below goes through `$PYTHON -m <module>`.
#   4. Platform build logs are frequently empty, so every step says what it does.
#   5. The build venv is not always on PATH at start time. Altare pip-installed
#      into a root-level .venv, so we probe known venv locations and pick the
#      first interpreter that can import our dependencies. Using the system
#      python instead dies at `import fastapi` with no useful console message.

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT_VALUE="${PORT:-${SERVER_PORT:-8000}}"

export PYTHONUNBUFFERED=1

echo "[start] root=$ROOT"
echo "[start] port=$PORT_VALUE (PORT=${PORT-} SERVER_PORT=${SERVER_PORT-})"
echo "[start] cwd=$(pwd)"

# The pip packages from the build stage land in whatever venv the platform
# created. It is often NOT on PATH at start time. Prefer an explicit PYTHON,
# then probe the common venv layouts, then fall back to whatever is on PATH.
# The probe is "can this interpreter import fastapi AND uvicorn" — that is
# exactly what the app needs at boot, so we never pick a bare system python.
pick_python() {
  if [ -n "${PYTHON:-}" ]; then
    printf '%s\n' "$PYTHON"
    return 0
  fi
  for candidate in \
    "$ROOT/backend/.venv/bin/python" \
    "$ROOT/.venv/bin/python" \
    "$ROOT/venv/bin/python" \
    "$(command -v python 2>/dev/null || true)" \
    "$(command -v python3 2>/dev/null || true)"
  do
    [ -n "$candidate" ] || continue
    if "$candidate" -c 'import fastapi, uvicorn' >/dev/null 2>&1; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

if ! PYTHON="$(pick_python)"; then
  echo "[start] FATAL: no python interpreter with fastapi+uvicorn found"
  echo "[start] tried: PYTHON env, backend/.venv, .venv, venv, PATH python/python3"
  exit 1
fi
echo "[start] python=$PYTHON"

# Show where the database points without printing the password.
"$PYTHON" - <<'PY' || true
import os
from urllib.parse import urlsplit

raw = os.environ.get("DATABASE_URL") or os.environ.get("MYSQL_URL") or ""
if raw:
    parts = urlsplit(raw)
    port = parts.port
    print(f"[start] database host={parts.hostname} port={port} name={parts.path.lstrip('/') or '(none)'}")
else:
    host = os.environ.get("MYSQL_HOST", "")
    print(f"[start] database host={host or '(local default)'} (built from MYSQL_* variables)")
PY

if [ -f "$ROOT/frontend/dist/index.html" ]; then
  echo "[start] frontend build found: frontend/dist/index.html"
else
  echo "[start] WARN: frontend/dist/index.html is missing — the API will answer but the site has no pages"
fi

cd "$ROOT/backend" || { echo "[start] FATAL: backend directory missing"; exit 1; }

# Some images put the `alembic` console script outside PATH, and a few packaged
# versions have no `__main__` for `python -m alembic`. Try both, in that order.
run_migrations() {
  if "$PYTHON" -m alembic --version >/dev/null 2>&1; then
    "$PYTHON" -m alembic upgrade head
  elif command -v alembic >/dev/null 2>&1; then
    alembic upgrade head
  else
    echo "[start] WARN: alembic is not installed"
    return 1
  fi
}

# A freshly created database can take a moment to accept connections, and a
# container restart can beat the DNS record into place. Three attempts, then
# keep going so the health endpoint can explain the failure.
attempt=1
while [ "$attempt" -le 3 ]; do
  echo "[start] migrations (attempt $attempt/3)"
  if run_migrations; then
    echo "[start] migrations ok"
    break
  fi
  if [ "$attempt" -eq 3 ]; then
    echo "[start] WARN: migrations failed after 3 attempts; starting anyway so /api/v1/health can show the database state"
  else
    sleep 3
  fi
  attempt=$((attempt + 1))
done

echo "[start] seed"
if ! "$PYTHON" -m scripts.seed; then
  echo "[start] WARN: seed failed (harmless once the admin account exists)"
fi

echo "[start] serving on 0.0.0.0:$PORT_VALUE"
exec "$PYTHON" -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "$PORT_VALUE" \
  --proxy-headers \
  --forwarded-allow-ips '*'
