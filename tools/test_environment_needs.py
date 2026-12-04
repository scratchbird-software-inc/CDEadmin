#!/usr/bin/env python3
"""Track operations that cannot be qualified in the standard test environment.

An operation descriptor whose status is ``blocked`` carries a record: why it cannot be
proven here and which environments it needs. This tool reads every engine's
``operations.json``, groups the blocked operations by the environment they need and
writes ``docs/TEST_ENVIRONMENT_NEEDS.md``, so the environments can be built and the
operations then moved to ``complete``.

    python3 tools/test_environment_needs.py            write the document
    python3 tools/test_environment_needs.py --check    fail if the document is stale
                                                       or a blocked record is invalid
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESCRIPTORS = ROOT / 'web/pgadmin/cdeadmin/ui_descriptors'
DOCUMENT = ROOT / 'docs/TEST_ENVIRONMENT_NEEDS.md'

#: The environments an operation can be blocked on: what it is, and how it would be built.
ENVIRONMENTS = {
    'sqlite-debug-build': (
        'SQLite built with SQLITE_DEBUG',
        'A SQLite library compiled with the SQLITE_DEBUG option, so the debugging pragmas '
        '(sql_trace, vdbe_listing, vdbe_trace, vdbe_addoptrace, vdbe_debug, vdbe_eqp, parser_trace) '
        'exist, loaded by the SQLite provider in place of the release build. A release build '
        'refuses them, which is the behaviour the release tests already prove.'),
    'sqlite-config-helper': (
        'SQLite native configuration helper built on this host',
        'The helper library (`_cdeadmin_dbconfig*`) that stages host-startup policy for the SQLite '
        'directory pragmas. `tools/development/native_assets.py` builds it (`build_sqlite_config`) into the '
        'owned runtime; it has not been built here, so `tools/tests/test_sqlite_startup_policy.py` skips. '
        'Building it and running that suite is the remaining proof.'),
    'postgresql-server-install-tools': (
        'A PostgreSQL server install, with its command-line tools, as the operator\'s tool directory',
        'Operations that start, stop, bootstrap or convert servers run PostgreSQL\'s own `initdb`, `pg_upgrade`, '
        '`pg_rewind` and `pg_createsubscriber` through the optional host-binary path (the product bundles no vendor '
        'command-line tool and these cannot be ported without a built server). `tools/tests/test_postgresql_batch2_utilities.py` '
        'qualifies them live against the PostgreSQL 17 and 18 installs under /usr/lib/postgresql on the development '
        'host; a portable test environment that provides both majors is still to be built.'),
    'sqlite-windows-host': (
        'A Windows host',
        '`PRAGMA data_store_directory` exists only in a SQLite built for Windows; other platforms have no such '
        'pragma. Needs the Windows platform team\'s qualification run.'),
    'sqlite-proxy-locking-platform': (
        'A platform with SQLite proxy locking',
        '`PRAGMA lock_proxy_file` needs a SQLite built with the proxy locking style (macOS builds). '
        'Elsewhere the pragma is absent and the refusal is the tested outcome. Needs the macOS platform '
        'team\'s qualification run.'),
}


def blocked_operations():
    rows = []
    for path in sorted(DESCRIPTORS.glob('*/operations.json')):
        engine = path.parent.name
        for operation in json.loads(path.read_text()).get('operations', []):
            if operation.get('status') == 'blocked':
                rows.append((engine, operation))
    return rows


def problems():
    found = []
    for engine, operation in blocked_operations():
        record = operation.get('blocked') or {}
        name = f"{engine}/{operation['operation_id']}"
        if not str(record.get('reason', '')).strip():
            found.append(f'{name}: blocked without a reason')
        if not record.get('requires'):
            found.append(f'{name}: blocked without a required environment')
        for environment in record.get('requires', []):
            if environment not in ENVIRONMENTS:
                found.append(f'{name}: unknown environment {environment!r}')
    return found


def render():
    rows = blocked_operations()
    lines = [
        '# Operations blocked on a test environment', '',
        '**Status: generated from the operation descriptors; do not edit by hand.** '
        'Run `python3 tools/test_environment_needs.py` after changing a descriptor.', '',
        '*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). '
        'This is a new generated document.*', '',
        'An operation is `blocked` when it cannot be proven in the standard test environment. '
        'It is not dropped and it is not complete: the record below says what is missing, '
        'so that environment can be built and the operation then moved to `complete` with a '
        'real round trip (data & engine manager DM-EDIT-05).', '',
        f'**{len(rows)} blocked operation(s).**', '']
    for environment, (title, how) in ENVIRONMENTS.items():
        needing = [(e, o) for e, o in rows if environment in o['blocked']['requires']]
        lines += [f'## {title} (`{environment}`)', '', how, '',
                  '| Engine | Operation | Why it is blocked |', '| --- | --- | --- |']
        lines += [f"| {e} | `{o['operation_id']}` | {o['blocked']['reason']} |" for e, o in needing] or ['| | none | |']
        lines.append('')
    return '\n'.join(lines)


def main(argv):
    found = problems()
    if found:
        print('\n'.join(found))
        return 1
    text = render()
    if '--check' in argv:
        if not DOCUMENT.exists() or DOCUMENT.read_text() != text:
            print('docs/TEST_ENVIRONMENT_NEEDS.md is stale: run python3 tools/test_environment_needs.py')
            return 1
        return 0
    DOCUMENT.write_text(text)
    print(f'wrote {DOCUMENT.relative_to(ROOT)} ({len(blocked_operations())} blocked)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
