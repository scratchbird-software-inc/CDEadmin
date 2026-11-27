#!/usr/bin/env bash
# Bring the demonstration estate up or down: engines, seed data, profiles and the Electron or web application.
# See `demo.sh --help`. Sources the engine client environment like dev.sh does.
set -euo pipefail
umask 077
dev_root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
if [[ -f "$dev_root/.venv/bin/activate" ]]; then
    source "$dev_root/.venv/bin/activate"
fi
source "$dev_root/tools/reference_engine_demos/environment.sh"
exec "${SCRATCHROBIN_PYTHON:-python3}" "$dev_root/tools/development/demo.py" "$@"
