##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Seed and reference data kept as files and applied (docs/DATA_DEVELOPER.md DD-GIT-09).

A table's rows live in ``seed/<schema or _>/<table>.jsonl`` in the repository: one JSON object a line, the rows sorted by key, so a change to one row is one line in the diff, and a person can
edit the file by hand and review it in a pull request. JSON lines are used, not CSV, because a CSV cannot tell an empty text from NULL. ``seed/.robin/seed.json`` names each table's key and
columns (with their types), which are what the files are read and applied by.

Applying compares the file's rows with the table's rows **by key**: rows only in the file are inserted, rows that differ are updated (only the columns that differ), and rows only in the
table are left alone (``upsert``) or deleted (``sync``, which is destructive and needs its own confirmation). Nothing is applied by a plan; applying is one transaction on the target.

The rows of one table are limited to 10,000 (seed data is small), and a column of binary or structured data is not kept.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping, Sequence

from .move_import import convert, family
from .source_control import SourceControlRefused, encode, git, resolve_state

SEED = 'seed'
MANIFEST = SEED + '/.robin/seed.json'
MAX_ROWS = 10_000
MODES = ('upsert', 'sync')
SHOWN = 20


class SeedRefused(SourceControlRefused):
    """The seed operation is refused; the message is written to be shown."""


def path_for(schema: str | None, table: str) -> str:
    return '%s/%s/%s.jsonl' % (SEED, encode(schema) if schema else '_', encode(table))


def _plain(value: Any) -> Any:
    from .cdc_capture import CaptureRefused, safe
    try:
        return safe(value)
    except CaptureRefused:
        raise SeedRefused('A column holds binary data, which seed files do not keep. Leave it out of the columns.') from None


def sort_key(values: Sequence[Any]):
    return [(1, 0, '') if v is None else (0, 0, Decimal(str(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) else (0, 1, str(v)) for v in values]


def validate_entry(entry: Any) -> dict[str, Any]:
    if not isinstance(entry, Mapping) or not isinstance(entry.get('table'), str) or not entry['table'].strip():
        raise SeedRefused('Name the table.')
    key = entry.get('key')
    if not isinstance(key, list) or not key or len(set(key)) != len(key) or len(key) > 8 or any(not isinstance(k, str) or not k for k in key):
        raise SeedRefused('Choose the key: one to eight columns that identify a row, each once.')
    cols = entry.get('columns')
    if cols is not None and (not isinstance(cols, list) or len(set(cols)) != len(cols)):
        raise SeedRefused('The columns are each named once, or left out for all.')
    return {'table': entry['table'].strip()[:200], 'schema': (str(entry['schema']).strip()[:200] or None) if entry.get('schema') else None, 'key': list(key), 'columns': list(cols) if cols else []}


def build_rows(columns: Sequence[str], rows: Sequence[Sequence[Any]], key: Sequence[str]) -> list[dict[str, Any]]:
    """Rows as ordered objects, text-safe, sorted by key. A row without a key value, or two rows with one key, refuses."""
    index = [list(columns).index(k) for k in key]
    out, seen = [], set()
    for number, row in enumerate(rows, 1):
        values = [_plain(v) for v in row]
        parts = [values[i] for i in index]
        if any(p is None for p in parts):
            raise SeedRefused('Row %d has no value in a key column. A key must identify every row; choose another key.' % number)
        text = json.dumps(parts)
        if text in seen:
            raise SeedRefused('Two rows have the same key. A key must identify one row; choose a key that does.')
        seen.add(text)
        out.append(dict(zip(columns, values)))
    out.sort(key=lambda r: sort_key([r[k] for k in key]))
    return out


def render(rows: Sequence[Mapping[str, Any]]) -> str:
    return ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)


def read_manifest(text: str | None) -> dict[str, Any]:
    if not text:
        return {'tables': []}
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('tables'), list):
            raise ValueError
        return data
    except ValueError:
        raise SeedRefused('The seed manifest (%s) is not valid. Fix it or write the seed files again.' % MANIFEST) from None


def write(repo: Path, entry: Mapping[str, Any], columns: Sequence[Mapping[str, str]], rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Write one table's file and its manifest entry."""
    root = Path(repo).resolve()
    path = path_for(entry['schema'], entry['table'])
    target = (root / path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(rows), encoding='utf-8')
    manifest = read_manifest((root / MANIFEST).read_text(encoding='utf-8') if (root / MANIFEST).is_file() else None)
    item = {'table': entry['table'], 'schema': entry['schema'], 'path': path, 'key': list(entry['key']), 'columns': [dict(c) for c in columns]}
    manifest['tables'] = [t for t in manifest['tables'] if t.get('path') != path] + [item]
    manifest['tables'].sort(key=lambda t: t['path'])
    (root / MANIFEST).parent.mkdir(parents=True, exist_ok=True)
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return {'path': path, 'rows': len(rows)}


def read_state(repo: Path, state) -> tuple[dict[str, Any], dict[str, str]]:
    """``(manifest, {path: text})`` of the seed files in the working copy, or in the branch, tag or commit named."""
    commit_id = resolve_state(repo, state)
    root = Path(repo).resolve()
    if commit_id is None:
        manifest = read_manifest((root / MANIFEST).read_text(encoding='utf-8') if (root / MANIFEST).is_file() else None)
        files = {}
        for t in manifest['tables']:
            p = root / _checked(t.get('path'))
            if p.is_file():
                files[t['path']] = p.read_text(encoding='utf-8', errors='replace')
        return manifest, files
    done = git(repo, 'cat-file', 'blob', '%s:%s' % (commit_id, MANIFEST), check=False)
    manifest = read_manifest(done.stdout if done.returncode == 0 else None)
    files = {}
    for t in manifest['tables']:
        got = git(repo, 'cat-file', 'blob', '%s:%s' % (commit_id, _checked(t.get('path'))), check=False)
        if got.returncode == 0:
            files[t['path']] = got.stdout
    return manifest, files


def _checked(path: Any) -> str:
    text = str(path or '').replace('\\', '/')
    if not text.startswith(SEED + '/') or '..' in text.split('/') or text.startswith('-') or '\x00' in text or not text.endswith('.jsonl'):
        raise SeedRefused('A seed file path in the manifest is not inside the seed folder.')
    return text


def parse_rows(entry: Mapping[str, Any], text: str | None) -> list[dict[str, Any]]:
    """The rows of a seed file, checked against the manifest: every line an object with exactly the columns, a key value on each, no key twice."""
    if text is None:
        raise SeedRefused('The seed file for %s is missing from this state.' % entry['table'])
    names = [c['name'] for c in entry['columns']]
    rows, seen = [], set()
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            raise SeedRefused('%s line %d is not valid JSON.' % (entry['path'], number)) from None
        if not isinstance(row, dict) or set(row) != set(names):
            raise SeedRefused('%s line %d does not have exactly the columns %s.' % (entry['path'], number, ', '.join(names)))
        parts = [row[k] for k in entry['key']]
        if any(p is None for p in parts):
            raise SeedRefused('%s line %d has no value in a key column.' % (entry['path'], number))
        marker = json.dumps(parts)
        if marker in seen:
            raise SeedRefused('%s line %d repeats a key.' % (entry['path'], number))
        seen.add(marker)
        rows.append(row)
    if len(rows) > MAX_ROWS:
        raise SeedRefused('%s holds more than %d rows, more than seed data takes.' % (entry['path'], MAX_ROWS))
    return rows


def _norm(value: Any, kind: str) -> Any:
    if value is None:
        return None
    if kind in ('integer', 'decimal'):
        try:
            return Decimal(str(value)).normalize()
        except InvalidOperation:
            return str(value)
    if kind == 'boolean':
        return bool(value) if not isinstance(value, str) else value.strip().lower() in ('1', 'true', 't', 'yes')
    if kind in ('date', 'timestamp', 'time'):
        return str(_plain(value))[:26].replace('T', ' ')
    return str(_plain(value))


def plan(entry: Mapping[str, Any], file_rows: Sequence[Mapping[str, Any]], target_columns: Sequence[Mapping[str, Any]], target_names: Sequence[str], target_rows: Sequence[Sequence[Any]], mode: str) -> dict[str, Any]:
    """What applying the file would do to the table: ``{'insert', 'update', 'delete', 'same', 'left_alone', 'rejected', 'missing_required'}`` (rows as typed values, ready to write)."""
    if mode not in MODES:
        raise SeedRefused('The mode is upsert or sync.')
    by = {c['name'].lower(): c for c in target_columns}
    cols = [c['name'] for c in entry['columns']]
    for c in cols:
        if c.lower() not in by:
            raise SeedRefused('The table has no column %s. Update the table or the seed file.' % c)
        if family(by[c.lower()]['type'])[0] == 'other':
            raise SeedRefused('The column %s holds binary or structured data that seed data does not write.' % c)
    kinds = {c: family(by[c.lower()]['type'])[0] for c in cols}
    real = {c: by[c.lower()]['name'] for c in cols}
    key = entry['key']
    missing = [c['name'] for c in target_columns if c['name'].lower() not in {x.lower() for x in cols} and not c.get('nullable', True)]
    index = {n.lower(): i for i, n in enumerate(target_names)}
    for c in cols:
        if c.lower() not in index:
            raise SeedRefused('The table has no column %s to read.' % c)
    live: dict[str, dict] = {}
    for row in target_rows:
        values = {c: row[index[c.lower()]] for c in cols}
        marker = json.dumps([_norm(values[k], kinds[k]) if kinds[k] not in ('integer', 'decimal') else str(_norm(values[k], kinds[k])) for k in key])
        live[marker] = values
    ins, upd, same, rejected, seen, rejected_n = [], [], 0, [], set(), 0
    for number, row in enumerate(file_rows, 1):
        typed, bad = {}, None
        for c in cols:
            got, why = convert(row[c], by[c.lower()]['type'], by[c.lower()].get('nullable', True) or c not in key)
            if why:
                bad = '%s: %s' % (c, why)
                break
            typed[c] = got
        if bad:
            rejected_n += 1
            if len(rejected) < SHOWN:
                rejected.append({'row': number, 'reason': bad})
            continue
        marker = json.dumps([_norm(typed[k], kinds[k]) if kinds[k] not in ('integer', 'decimal') else str(_norm(typed[k], kinds[k])) for k in key])
        seen.add(marker)
        have = live.get(marker)
        if have is None:
            ins.append(typed)
        else:
            changed = {c: typed[c] for c in cols if _norm(typed[c], kinds[c]) != _norm(have[c], kinds[c])}
            if changed:
                upd.append({'key': {k: typed[k] for k in key}, 'set': changed, 'was': {c: _plain(have[c]) for c in changed}})
            else:
                same += 1
    gone = [{k: _plain(v[k]) for k in key} for m, v in live.items() if m not in seen]
    return {'columns': cols, 'real': real, 'key': key, 'insert': ins, 'update': upd, 'delete': gone if mode == 'sync' else [], 'left_alone': 0 if mode == 'sync' else len(gone),
            'same': same, 'rejected': rejected, 'rejected_count': rejected_n, 'missing_required': missing, 'mode': mode}


def summary(p: Mapping[str, Any]) -> dict[str, Any]:
    return {'insert': len(p['insert']), 'update': len(p['update']), 'delete': len(p['delete']), 'same': p['same'], 'left_alone': p['left_alone'], 'rejected': p['rejected'], 'rejected_count': p['rejected_count'],
            'missing_required': p['missing_required'], 'sample_insert': [{k: _plain(v) for k, v in r.items()} for r in p['insert'][:SHOWN]],
            'sample_update': [{'key': {k: _plain(v) for k, v in u['key'].items()}, 'was': u['was'], 'now': {k: _plain(v) for k, v in u['set'].items()}} for u in p['update'][:SHOWN]],
            'sample_delete': p['delete'][:SHOWN]}
