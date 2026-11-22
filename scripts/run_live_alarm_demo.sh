#!/bin/sh
# Requires the synthetic MQTT broker and database from start_industrial_demo.sh.
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv-full/bin/python ]; then echo 'Project virtual environment .venv-full is missing.' >&2; exit 1; fi
. scripts/industrial-env.sh
exec .venv-full/bin/python -B -m simulator.live_alarm_demo "$@"
