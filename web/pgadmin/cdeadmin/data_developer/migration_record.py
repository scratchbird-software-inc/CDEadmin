##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The applied-migration record and running numbered migration scripts (docs/DATA_DEVELOPER.md DD-GIT-04, DD-GIT-05, decision 13.1; DD-D23).

A small table, ``robin_migrations``, in the **target database** says which numbered scripts have run, with each script's checksum and who ran it. Studio keeps a **mirror** of
that record in the repository's ``.git`` folder (local, never committed), so a difference between the two can be shown. The first run adds the table to the target, and the screen
says so before it does.

* **Status** compares three things: the scripts in the repository's ``migrations`` folder, the target's record and Studio's mirror. A script is *pending*, *applied*, *changed
  since it was applied* (its checksum no longer matches the one recorded), *recorded but missing* (the target says it ran; the folder has no such script) or *out of order*
  (a pending script with a number lower than one already applied). The record and the mirror are *in step* or the differences are listed.
* **Running** takes one script at a time, the lowest pending one or a chosen one, after the same four things as a deploy: typed name, each destructive step acknowledged and the
  permission. A script that still holds a **review** step (a comment where a person has to write the statement) is refused. The steps and the record row are one transaction where the
  engine allows (PostgreSQL, SQLite, DuckDB); elsewhere the record row is its own last step, and a script whose steps ran but whose record row did not is shown as that.
* **Nothing is retried, and nothing is run twice:** a script already recorded as applied is refused, changed or not. An unknown outcome is shown as unknown and the mirror records it as such.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from .move_export import literal

TABLE = 'robin_migrations'
COLUMNS = ('number', 'name', 'checksum', 'applied_at', 'applied_by', 'outcome')
_STEP = re.compile(r'^-- Step (\d+): (CREATE|REVIEW|DROP|RENAME) (\S+) (.*?)(  \[DESTRUCTIVE\])?\s*$')
_FILE = re.compile(r'^(\d{4,})_([a-z0-9-]+)\.sql$')


class MigrationRefused(ValueError):
    """The run was not started; the message says why and is written to be shown."""


def checksum(text: str) -> str:
    return hashlib.sha256(text.replace('\r\n', '\n').encode('utf-8')).hexdigest()


def parse_script(text: str) -> list[dict[str, Any]]:
    """The steps of a numbered script Studio wrote: ``[{n, action, kind, name, destructive, statement}]``. A step with no statement of its own is a review step."""
    steps: list[dict[str, Any]] = []
    for line in text.replace('\r\n', '\n').split('\n'):
        found = _STEP.match(line)
        if found:
            steps.append({'n': int(found.group(1)), 'action': found.group(2).lower(), 'kind': found.group(3), 'name': found.group(4).strip(), 'destructive': bool(found.group(5)), 'body': []})
        elif steps:
            steps[-1]['body'].append(line)
    for step in steps:
        body = [l for l in step.pop('body') if l.strip() and not l.lstrip().startswith('--')]
        step['statement'] = '\n'.join(body).strip()
        if not step['statement']:
            step['action'] = 'review'
    return steps


def scripts(repo: Path) -> list[dict[str, Any]]:
    folder = Path(repo) / 'migrations'
    out = []
    for path in sorted(folder.glob('*.sql')) if folder.is_dir() else []:
        found = _FILE.match(path.name)
        if found:
            text = path.read_text(encoding='utf-8')
            out.append({'number': int(found.group(1)), 'file': path.name, 'name': found.group(2), 'checksum': checksum(text), 'text': text})
    return out


def mirror_path(repo: Path, key: str) -> Path:
    return Path(repo) / '.git' / 'robin-migrations' / ((re.sub(r'[^A-Za-z0-9_.-]+', '-', key)[:80] or 'target') + '.json')


def read_mirror(repo: Path, key: str) -> list[dict[str, Any]]:
    try:
        return list(json.loads(mirror_path(repo, key).read_text(encoding='utf-8')))
    except (OSError, ValueError):
        return []


def write_mirror(repo: Path, key: str, rows: Sequence[Mapping[str, Any]]) -> None:
    path = mirror_path(repo, key)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps([dict(r) for r in rows], indent=1, sort_keys=True), encoding='utf-8')


def status(files: Sequence[Mapping[str, Any]], record: Sequence[Mapping[str, Any]] | None, mirror: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """``{'items': [...], 'record_exists': bool, 'drift': [...], 'next': number|None}``. ``record`` is None when the target has no record table."""
    done = {int(r['number']): r for r in record or [] if r.get('outcome') == 'applied'}
    mirrored = {int(r['number']): r for r in mirror if r.get('outcome') == 'applied'}
    unknown = {int(r['number']): r for r in mirror if r.get('outcome') == 'unknown'}
    items, highest = [], max(done, default=0)
    for f in files:
        r = done.get(f['number'])
        if r is None:
            state = 'out_of_order' if f['number'] < highest else 'pending'
        else:
            state = 'applied' if r['checksum'] == f['checksum'] else 'changed'
        if r is None and (unknown.get(f['number']) is not None):
            state = 'unknown'
        items.append({'number': f['number'], 'file': f['file'], 'name': f['name'], 'state': state, 'applied_at': (r or {}).get('applied_at'), 'applied_by': (r or {}).get('applied_by')})
    have = {f['number'] for f in files}
    for number, r in sorted(done.items()):
        if number not in have:
            items.append({'number': number, 'file': None, 'name': r.get('name'), 'state': 'missing', 'applied_at': r.get('applied_at'), 'applied_by': r.get('applied_by')})
    drift = []
    if record is not None:
        for number in sorted(set(done) | set(mirrored)):
            a, b = done.get(number), mirrored.get(number)
            if a and not b:
                drift.append({'number': number, 'what': 'The target records this script as applied; Studio has no matching record of it.'})
            elif b and not a:
                drift.append({'number': number, 'what': 'Studio recorded this script as applied; the target no longer lists it.'})
            elif a['checksum'] != b['checksum']:
                drift.append({'number': number, 'what': 'The target and Studio record different checksums for this script.'})
    pending = [i['number'] for i in items if i['state'] in ('pending', 'out_of_order')]
    if any(i['state'] == 'unknown' for i in items):
        pending = []                                                # nothing is offered until a person settles the unknown run
    return {'items': sorted(items, key=lambda i: i['number']), 'record_exists': record is not None, 'drift': drift, 'next': min(pending) if pending else None}


def create_record_sql(endpoint) -> str:
    cols = ['%s %s' % (endpoint.name('number'), 'integer not null'), '%s %s' % (endpoint.name('name'), 'varchar(200) not null'), '%s %s' % (endpoint.name('checksum'), 'varchar(64) not null'),
            '%s %s' % (endpoint.name('applied_at'), 'varchar(40) not null'), '%s %s' % (endpoint.name('applied_by'), 'varchar(100)'), '%s %s' % (endpoint.name('outcome'), 'varchar(20) not null')]
    return 'CREATE TABLE %s (%s)' % (endpoint.table(TABLE), ', '.join(cols))


def record_sql(endpoint, engine: str, row: Mapping[str, Any]) -> str:
    return 'INSERT INTO %s (%s) VALUES (%s)' % (endpoint.table(TABLE), ', '.join(endpoint.name(c) for c in COLUMNS), ', '.join(literal(row[c], engine) for c in COLUMNS))


def read_record(endpoint) -> list[dict[str, Any]]:
    cursor = endpoint.cursor()
    try:
        cursor.execute('SELECT %s FROM %s ORDER BY %s' % (', '.join(endpoint.name(c) for c in COLUMNS), endpoint.table(TABLE), endpoint.name('number')))
        return [dict(zip(COLUMNS, [v.decode('utf-8', 'replace') if isinstance(v, (bytes, bytearray)) else v for v in row])) for row in cursor.fetchall()]
    finally:
        endpoint.release(cursor)


def prepare(script: Mapping[str, Any], state: Mapping[str, Any], acknowledged: Sequence[int], typed: str, label: str, chosen: int | None) -> tuple[list[dict[str, Any]], bool]:
    """The steps to run for one script and whether the record table must be created first, or ``MigrationRefused``."""
    items = {i['number']: i for i in state['items']}
    number = chosen if chosen is not None else state['next']
    item = items.get(number)
    if item is None or item['file'] is None:
        raise MigrationRefused('There is no script to run with that number.')
    if item['state'] == 'unknown':
        raise MigrationRefused('The outcome of an earlier run of script %04d is unknown. Look at the database, then use "Make Studio\'s record match the target" before running anything.' % number)
    if item['state'] in ('applied', 'changed'):
        raise MigrationRefused('Script %04d is already recorded as applied%s. A recorded script is never run again.' % (number, '; it was changed after it was applied' if item['state'] == 'changed' else ''))
    if not label or str(typed or '') != label:
        raise MigrationRefused('Type the name of the target database exactly to confirm: %s.' % label)
    steps = parse_script(script['text'])
    if not steps:
        raise MigrationRefused('The script has no steps Studio can read. Only scripts Studio wrote can be run here.')
    held = [s for s in steps if s['action'] == 'review']
    if held:
        raise MigrationRefused('Step %d of the script still needs a decision from you (a comment where a statement is needed). Edit the script, commit it and try again.' % held[0]['n'])
    loose = [s['n'] for s in steps if s['destructive'] and s['n'] not in set(acknowledged or [])]
    if loose:
        raise MigrationRefused('Acknowledge each destructive step before running: %s.' % ', '.join('step %d' % n for n in loose))
    return steps, not state['record_exists']


def run_steps(endpoint, engine: str, script: Mapping[str, Any], steps: Sequence[Mapping[str, Any]], create_table: bool, by: str, execute) -> dict[str, Any]:
    """Run the record table's creation (if needed), the script's steps and the record row. Returns the runner's result with the steps and the row."""
    from datetime import datetime, timezone
    row = {'number': script['number'], 'name': script['name'], 'checksum': script['checksum'], 'applied_at': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),
           'applied_by': by[:100] or None, 'outcome': 'applied'}
    plain = [{'action': s['action'], 'kind': s['kind'], 'name': s['name'], 'path': 'step %d' % s['n'], 'statement': s['statement'], 'destructive': s['destructive']} for s in steps]
    extra = ([{'action': 'create', 'kind': 'table', 'name': TABLE, 'path': 'record table', 'statement': create_record_sql(endpoint), 'destructive': False}] if create_table else [])
    last = [{'action': 'create', 'kind': 'record', 'name': '%04d' % script['number'], 'path': 'record row', 'statement': record_sql(endpoint, engine, row), 'destructive': False}]
    ran = execute(endpoint, extra + plain + last)
    ran['row'] = row
    ran['recorded'] = bool(ran['steps']) and ran['steps'][-1]['state'] == 'applied'
    return ran
