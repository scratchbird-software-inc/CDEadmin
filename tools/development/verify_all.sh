#!/usr/bin/env bash
# One reproducible build-and-verify run for the whole project, with evidence.
#
#   bash tools/development/verify_all.sh [stage ...] [-- extra pytest arguments]
#
# Stages (default: preflight engines test report):
#   preflight  check the interpreter and tools; changes nothing
#   build      build the interpreter, .venv, DDN copy, web bundle and native clients (slow, run once)
#   engines    start the disposable database servers and write the environment file
#   test       run the Python suite (all of tools/tests), the gates and the JavaScript tests
#   report     read the result files, print the totals and the skips, exit non-zero on any failure
#   down       remove the disposable servers
#   all        build engines test report down
#
# PYTHON: exactly CPython 3.14.8, standard (GIL) build, from .venv, which is made on
# .native/python (built by 'dev.sh interpreter' from the 3.14.8 source, linked to the tracked
# SQLite 3.53.0).  Not the system python3 (3.12 here): it gives false failures.
# The free-threaded build (python3.14t) is the owner's target but is not yet usable: some dependencies
# cannot be installed on it or turn the GIL back on when imported (docs/ALPHA400_FINDINGS.md, FT-1, FT-2).
# This script therefore runs the standard build until that is resolved.
# Never add temp-workarea/pglast-pkg or similar directories to PYTHONPATH: .venv has its own pglast.
#
# Evidence goes to temp-workarea/verify/<UTC time>/ and temp-workarea/verify/latest points at it:
#   manifest.txt (revision, versions, image ids), pytest.xml, pytest.txt, skips.txt,
#   gates.txt, jest.txt, summary.txt.  "All tests pass" means summary.txt says PASS.
set -euo pipefail
umask 077
root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$root"
REQUIRED_PYTHON=3.14.8
python="$root/.venv/bin/python"
state="$root/.devstate/live"
out_base="$root/temp-workarea/verify"
# The base-backup tests need a work directory that the host and the server container share.
export UT05_WORK="${UT05_WORK:-$root/temp-workarea/ut05}"
# Unix sockets are limited to 107 bytes, so pytest's temporary directories must be short.
# It must also be outside the repository: the Firebird release tests refuse evidence inside it.
basetemp="$(dirname "$root")/temp-workarea/bt"
# Short and outside the repository: PostgreSQL Unix sockets are limited to 107 bytes and the Firebird release tests refuse evidence inside it.
export TMPDIR="$(dirname "$root")/temp-workarea/tmp"
PG_IMAGE=postgres:18.3

stages=(); pytest_args=()
while (($#)); do
    if [[ $1 == -- ]]; then shift; pytest_args=("$@"); break; fi
    stages+=("$1"); shift
done
((${#stages[@]})) || stages=(preflight engines test report)
[[ ${stages[0]} == all ]] && stages=(build engines test report down)

say() { printf '\n== %s\n' "$*"; }
die() { echo "verify_all: $*" >&2; exit 2; }

run_dir() {
    if [[ -L $out_base/latest && -d $out_base/latest ]]; then readlink -f "$out_base/latest"; else die "no run directory yet: run the test stage"; fi
}

preflight() {
    say preflight
    [[ -x $python ]] || die "no .venv. Run: bash tools/development/dev.sh interpreter && SCRATCHROBIN_PYTHON=$root/.native/python/bin/python3.14 bash tools/development/dev.sh python"
    local version gil
    version=$("$python" -c 'import platform;print(platform.python_version())')
    gil=$("$python" -c 'import sys;print(getattr(sys,"_is_gil_enabled",lambda:True)())')
    [[ $version == "$REQUIRED_PYTHON" ]] || die "python is $version, required $REQUIRED_PYTHON (.venv must be made from .native/python)"
    [[ $gil == True ]] || die "free-threaded python is not supported for this suite"
    echo "python $version at $python (GIL build)"
    # .venv must match the requirements files; a missing package (fonttools once) fails hundreds of tests.
    if command -v uv >/dev/null; then
        local pending
        pending=$(uv pip install --python "$python" --dry-run -r requirements.txt -r tools/reference_engine_demos/requirements.txt \
            -r web/regression/requirements.txt 2>&1 | grep -E '^ [+~-] ' || true)
        [[ -z $pending ]] || die ".venv is out of date with the requirements (would change: $(echo "$pending" | tr -s ' \n' ' ')). Run: uv pip install --python .venv/bin/python -r requirements.txt -r tools/reference_engine_demos/requirements.txt -r web/regression/requirements.txt"
    fi
    local missing=()
    for tool in docker node corepack go cc make git; do command -v "$tool" >/dev/null || missing+=("$tool"); done
    ((${#missing[@]})) && die "missing tools: ${missing[*]} (see docs/AI_AGENT_TEST_ENVIRONMENT_SETUP.md)"
    docker info >/dev/null 2>&1 || die "docker is not usable by this user"
    for image in "$PG_IMAGE" mariadb:12.2.2 mysql:9.7.0 firebirdsql/firebird:5.0.4; do
        docker image inspect "$image" >/dev/null 2>&1 || die "image $image is not pulled: docker pull $image"
    done
    # A developer's web/config_local.py (gitignored) overrides the isolated configuration the application tests write.
    if [[ -e web/config_local.py && ${SR_MOVE_CONFIG_LOCAL:-0} == 1 ]]; then
        mkdir -p temp-workarea/saved
        mv web/config_local.py temp-workarea/saved/config_local.py
        trap 'mv -n "$root/temp-workarea/saved/config_local.py" "$root/web/config_local.py" 2>/dev/null || true' EXIT
        echo "web/config_local.py moved to temp-workarea/saved/ for this run; restored on exit"
    fi
    [[ ! -e web/config_local.py ]] || die "web/config_local.py exists and breaks the tests that build the application in an isolated directory. Move it away for the run (mv web/config_local.py temp-workarea/saved/) and put it back afterwards, or set SR_MOVE_CONFIG_LOCAL=1 and the script does both"
    mkdir -p "$TMPDIR" "$UT05_WORK" "$out_base"
    echo "preflight ok"
}

build() {
    say build
    [[ -x $root/.native/python/bin/python3.14 ]] || bash tools/development/dev.sh interpreter
    export SCRATCHROBIN_PYTHON="$root/.native/python/bin/python3.14"
    [[ -x $python ]] && "$python" -c 1 2>/dev/null || bash tools/development/dev.sh python
    # Each stage refreshes or builds what the next one needs; the DDN copy is refreshed before the bundle.
    for stage in ddn frontend sqlite-config clients; do bash tools/development/dev.sh "$stage"; done
}

wait_pg() { for _ in $(seq 60); do docker exec "$1" pg_isready -q >/dev/null 2>&1 && return 0; sleep 1; done; die "$1 did not start"; }

extra_postgres() {
    # ut05-pg: physical backup tests. Replication allowed; its work directory is mounted at the same path.
    docker rm -f ut05-pg qa-pg >/dev/null 2>&1 || true
    docker run -d --name ut05-pg -e POSTGRES_PASSWORD=ut05pw -p 127.0.0.1:56020:5432 -v "$UT05_WORK:$UT05_WORK" \
        "$PG_IMAGE" -c wal_level=replica -c max_wal_senders=10 -c summarize_wal=on >/dev/null
    # qa-pg: the schema round-trip tests connect as user qa without a password.
    docker run -d --name qa-pg -e POSTGRES_USER=qa -e POSTGRES_HOST_AUTH_METHOD=trust \
        -p 127.0.0.1:54329:5432 "$PG_IMAGE" >/dev/null
    wait_pg ut05-pg; wait_pg qa-pg
    # The entrypoint restarts the server once after initialising; wait until it stays up.
    sleep 3; wait_pg ut05-pg
    docker exec ut05-pg bash -c "echo 'host replication all all scram-sha-256' >> /var/lib/postgresql/18/docker/pg_hba.conf"
    docker exec ut05-pg psql -U postgres -qAtc 'select pg_reload_conf()' >/dev/null
}

engines() {
    say engines
    bash tools/development/live_engines.sh up
    extra_postgres
    echo "engines up: sr-live-{pg,mariadb,mysql,firebird}, ut05-pg, qa-pg"
}

down() {
    say down
    docker rm -f ut05-pg qa-pg >/dev/null 2>&1 || true
    bash tools/development/live_engines.sh down
}

record_manifest() {
    local dir=$1
    {
        echo "time_utc: $(date -u +%FT%TZ)"
        echo "git_revision: $(git rev-parse HEAD)"
        echo "git_dirty_files: $(git status --porcelain | grep -vc 'static/vendor/ddn' || true)"
        echo "python: $("$python" -VV)"
        echo "sqlite: $("$python" -c 'import sqlite3;print(sqlite3.sqlite_version)')"
        echo "node: $(node --version)"
        echo "host: $(uname -srm)"
        for c in sr-live-pg sr-live-mariadb sr-live-mysql sr-live-firebird ut05-pg qa-pg; do
            echo "container $c: $(docker inspect -f '{{.Config.Image}} {{.Image}}' "$c" 2>/dev/null || echo absent)"
        done
        echo "pg_host_tools: $("$state/bin/pgbin/pg_dump" --version 2>/dev/null || echo absent)"
    } > "$dir/manifest.txt"
}

pin_ddn_reference() {
    # The DDN conformance data is the reference the renderer is tested against. Use the revision the vendored DDN copy records
    # (source.revision in its manifest), not whatever the DDN project committed last: read-only 'git archive' of the DDN checkout.
    local ddn=${SCRATCHROBIN_DDN_SOURCE:-}
    [[ -n $ddn ]] || for candidate in "$(dirname "$root")"/{ScratchBird-Notation,Diagram-Design-Notation} "$HOME"/Sandbox/{ScratchBird-Notation,Diagram-Design-Notation}; do
        [[ -d $candidate/.git ]] && ddn=$candidate && break
    done
    [[ -n $ddn ]] || die "the DDN checkout was not found (set SCRATCHROBIN_DDN_SOURCE)"
    local rev; rev=$("$python" -c "import json;print(json.load(open('web/pgadmin/static/vendor/ddn/current/resource-manifest.json'))['source']['revision'])")
    local target="$1/ddn-reference"
    mkdir -p "$target"
    # DDN loads role icons by role family (role-icons*.ts); archiving only role-icons.ts leaves the cards without their icons.
    git -C "$ddn" archive "$rev" standard 'project/sbn/packages/presentation/src/role-icons*.ts' | tar -x -C "$target"
    export CDEADMIN_DDN_CONFORMANCE="$target/standard/conformance"
    echo "ddn_reference_revision: $rev" >> "$1/ddn-reference.txt"
}

wait_for_quiet_host() {
    # The startup-time budget is a wall-clock measurement: on a busy host it fails for reasons that are not the code.
    # Wait (up to 15 minutes) until the one-minute load average is below half the cores, and record what it was.
    local cores limit load
    cores=$(nproc); limit=$((cores / 2))
    for _ in $(seq 90); do
        load=$(cut -d' ' -f1 /proc/loadavg)
        awk -v l="$load" -v m="$limit" 'BEGIN{exit !(l < m)}' && break
        sleep 10
    done
    echo "load average before the gates: $load (cores $cores, wanted below $limit)" | tee -a "$1/manifest.txt"
}

test_stage() {
    say test
    preflight
    [[ -f $state/env.sh ]] || die "engines are not up: run the engines stage first"
    for c in sr-live-pg sr-live-mariadb sr-live-mysql sr-live-firebird ut05-pg qa-pg; do
        [[ $(docker inspect -f '{{.State.Running}}' "$c" 2>/dev/null) == true ]] || die "container $c is not running"
    done
    local stamp dir; stamp=$(date -u +%Y%m%dT%H%M%SZ); dir="$out_base/$stamp"
    mkdir -p "$dir"; ln -sfn "$dir" "$out_base/latest"
    rm -rf "$basetemp"; mkdir -p "$basetemp"
    # shellcheck disable=SC1091
    source "$state/env.sh"
    export UT04_PG_PASSWORD; UT04_PG_PASSWORD=$(cat "$state/pw")
    export QA_PG_PORT=54329
    # The gates run Firebird tests too (ui-descriptors-check); test.sh sets this for pytest, make does not.
    eval "$("$python" "$root/tools/development/firebird_runtime.py" --env)"
    # The startup-time budget is measured on a fast disk (the gate says so itself); the checkout may be on a slow one.
    export CDEADMIN_QUALITY_STARTUP_DIR="${CDEADMIN_QUALITY_STARTUP_DIR:-/tmp}"
    # The inherited gate tests use the web package; tools/tests/conftest.py adds what else it needs.
    export PYTHONPATH="$root/web"
    pin_ddn_reference "$dir"
    record_manifest "$dir"
    local rc_py=0 rc_gate=0 rc_js=0
    say "python suite: tools/tests (several hours; output in $dir/pytest.txt)"
    bash tools/development/test.sh tools/tests --basetemp="$basetemp" -rs -q \
        --junitxml="$dir/pytest.xml" "${pytest_args[@]}" > "$dir/pytest.txt" 2>&1 || rc_py=$?
    tail -3 "$dir/pytest.txt"
    wait_for_quiet_host "$dir"
    say "gates (make check-gates)"
    make check-gates PYTHON="$python" > "$dir/gates.txt" 2>&1 || rc_gate=$?
    tail -3 "$dir/gates.txt"
    say "javascript tests (jest)"
    (cd web && corepack yarn run linter && corepack yarn run jest --maxWorkers=50%) > "$dir/jest.txt" 2>&1 || rc_js=$?
    tail -6 "$dir/jest.txt"
    printf 'pytest_exit=%s\ngates_exit=%s\njest_exit=%s\n' "$rc_py" "$rc_gate" "$rc_js" > "$dir/exits.txt"
}

report() {
    say report
    local dir; dir=$(run_dir)
    "$python" - "$dir" <<'PY'
import collections, pathlib, sys, xml.etree.ElementTree as ET
d = pathlib.Path(sys.argv[1])
exits = dict(line.split('=') for line in (d / 'exits.txt').read_text().split()) if (d / 'exits.txt').exists() else {}
tests = failures = errors = skipped = 0
bad, reasons = [], collections.Counter()
xml = d / 'pytest.xml'
if xml.exists():
    for case in ET.parse(xml).getroot().iter('testcase'):
        tests += 1
        for child in case:
            if child.tag == 'failure': failures += 1; bad.append(('FAIL', case.get('classname'), case.get('name')))
            elif child.tag == 'error': errors += 1; bad.append(('ERROR', case.get('classname'), case.get('name')))
            elif child.tag == 'skipped':
                skipped += 1; reasons[(child.get('message') or '').strip()[:140]] += 1
passed = tests - failures - errors - skipped
lines = [f'pytest: {tests} tests, {passed} passed, {skipped} skipped, {failures} failed, {errors} errors']
for kind in ('gates', 'jest'):
    lines.append(f'{kind}: exit {exits.get(kind + "_exit", "not run")}')
ok = xml.exists() and failures == 0 and errors == 0 and exits.get('pytest_exit') in ('0', '5') \
    and exits.get('gates_exit') == '0' and exits.get('jest_exit') == '0'
lines.append('RESULT: ' + ('PASS' if ok else 'FAIL'))
(d / 'summary.txt').write_text('\n'.join(lines) + '\n')
(d / 'skips.txt').write_text(''.join(f'{n:5d}  {r}\n' for r, n in reasons.most_common()))
print('\n'.join(lines))
for item in bad[:40]: print(' ', *item)
if reasons:
    print(f'\nskips by reason ({d}/skips.txt):')
    for r, n in reasons.most_common(12): print(f'{n:5d}  {r}')
print(f'\nevidence: {d}')
sys.exit(0 if ok else 1)
PY
}

for stage in "${stages[@]}"; do
    case $stage in
        preflight) preflight ;;
        build) build ;;
        engines) preflight; engines ;;
        test) test_stage ;;
        report) report ;;
        down) down ;;
        *) die "unknown stage: $stage" ;;
    esac
done
