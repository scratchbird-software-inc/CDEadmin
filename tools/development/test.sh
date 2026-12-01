#!/usr/bin/env bash
# Run the Python tests in the interpreter that the setup stages build.
#
#   bash tools/development/test.sh [pytest arguments]
#
# The environment is set here so a run does not depend on the caller's shell:
#   * the tracked SQLite 3.53.0 library goes first on LD_LIBRARY_PATH (the
#     interpreter also finds it through RUNPATH; the native helper suites need
#     exactly this copy mapped),
#   * the pinned Firebird 5.0.4 runtime supplies the embedded engine and client,
#   * tools/tests/conftest.py selects the SQLite helpers and headers that match
#     the interpreter's SQLite.
# Build the interpreter and .venv first: dev.sh interpreter, then dev.sh python
# with SCRATCHROBIN_PYTHON set to .native/python/bin/python3.14.
set -euo pipefail
root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
python="$root/.venv/bin/python"
if [[ ! -x "$python" ]]; then
    echo "No .venv: run 'dev.sh interpreter' and 'dev.sh python' first." >&2
    exit 2
fi
eval "$("$python" "$root/tools/development/firebird_runtime.py" --env)"
sqlite_lib="$root/tools/reference_engine_demos/runtime/sqlite-tracked/3.53.0/lib"
export LD_LIBRARY_PATH="$sqlite_lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# The SQLite configuration helper that ``dev.sh sqlite-config`` builds into .venv/lib.
for helper in "$root"/.venv/lib/_cdeadmin_dbconfig*.so; do
    [[ -f "$helper" ]] && export CDEADMIN_SQLITE_CONFIG_LIBRARY="${CDEADMIN_SQLITE_CONFIG_LIBRARY:-$helper}"
done
export PYTHONPATH="$root/web:$root/tools/tests${PYTHONPATH:+:$PYTHONPATH}"
cd "$root"
# Keep a test's temporary directory only when it fails: a full run writes
# many gigabytes, and /tmp is usually RAM-backed (16 GB here), so keeping every
# directory of the last three runs filled it and aborted a run at 98%.
exec "$python" -m pytest -p no:cacheprovider -W ignore \
    -o tmp_path_retention_policy=failed -o tmp_path_retention_count=1 "$@"
