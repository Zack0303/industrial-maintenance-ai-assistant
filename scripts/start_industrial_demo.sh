#!/bin/sh
# Local synthetic demo; stopping it never deletes database volumes.
set -eu
cd "$(dirname "$0")/.."
if command -v docker >/dev/null 2>&1; then DOCKER=$(command -v docker)
elif [ -x /Applications/Docker.app/Contents/Resources/bin/docker ]; then DOCKER=/Applications/Docker.app/Contents/Resources/bin/docker
else echo 'Docker Desktop is required; install/start it first.' >&2; exit 1; fi
if [ ! -x .venv-full/bin/python ]; then echo 'Project virtual environment .venv-full is missing; follow README setup.' >&2; exit 1; fi
. scripts/industrial-env.sh
if ! "$DOCKER" info >/dev/null 2>&1; then
  "$DOCKER" desktop start
fi
"$DOCKER" compose -f infra/compose.yaml up -d --wait
"$DOCKER" compose -f infra/compose.yaml exec -T timescaledb psql -U industrial -d industrial -v ON_ERROR_STOP=1 < infra/migrations/002_review.sql
"$DOCKER" compose -f infra/compose.yaml exec -T timescaledb psql -U industrial -d industrial -v ON_ERROR_STOP=1 < infra/migrations/003_alarms.sql
.venv-full/bin/python -B -m industrial_mvp.seed_demo
.venv-full/bin/python -B -m industrial_mvp.alarm_worker &
WORKER_PID=$!
cleanup() { kill "$WORKER_PID" 2>/dev/null || true; wait "$WORKER_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
INDUSTRIAL_PORT=${INDUSTRIAL_PORT:-8505}
printf '\nSynthetic demo ready. Open http://127.0.0.1:%s in your browser.\n' "$INDUSTRIAL_PORT"
.venv-full/bin/streamlit run industrial_app.py --server.address 127.0.0.1 --server.port "$INDUSTRIAL_PORT" --server.headless true --browser.gatherUsageStats false
