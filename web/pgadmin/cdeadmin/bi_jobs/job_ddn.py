##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A job as an SBN file (docs/ANALYTICS_JOB_MODEL.md, section 10): its data and the file format for git and import/export.

The file holds the datasources (a ``data`` declaration of each one's columns, without rows) and one companion record carrying the whole
job definition: datasources, displays, dashboards, parameters and the job's current status.  It holds **no credentials, cache contents,
refresh logs or runtime state**, and nothing that belongs only to one installation: a datasource names its connection by a symbolic
key (label, engine, database), service-account references and row or column policies stay in the configuration store.  History is
git's, not the file's.

Reading a file adds its content to a job, like the other importers: names are made distinct, every datasource is read through a
connection of the target job, and the job always starts at WIP, whatever status the file shows.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Mapping

from pgadmin.cdeadmin.design_store.bi_ddn import _emit_bi_companion_record, _emit_data_block, _json_str, _q
from pgadmin.cdeadmin.design_store.ddn_elements import DEFAULT_DIALECT, _extract_x_record, _parse_blocks

from . import statuses as st
from .datasource import normalize_datasource
from .display import normalize_dashboard, normalize_display, rename_displays
from .errors import BIJobError
from .import_common import IDENT, MAX_TOTAL_BYTES, NAME, Report, clean_name

MODULE = 'scratchrobin.bi.job@1'
FORMAT = 1
_PRIVATE = ('connection_ref', 'account_ref')
_NAMESPACE = uuid.UUID('3f1a6a52-0b0e-4d6f-9a3c-5d6f1e7b2c10')


def _slug(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', str(text).lower()).strip('_') or 'connection'


def export_job(job: Mapping) -> tuple[bytes, dict]:
    """Return ``(SBN text as bytes, {report, counts, filename, media_type})`` for a job as the service returns it."""
    report = Report()
    keys: dict[str, str] = {}
    connections = []
    for c in job.get('connections', []):
        key = _slug(c.get('label') or c.get('database_name'))
        n = 2
        while key in keys.values():
            key, n = f'{key}_{n}', n + 1
        keys[c['connection_ref']] = key
        connections.append({'key': key, 'label': c.get('label') or '', 'engine': c.get('engine') or '', 'database_name': c.get('database_name') or ''})
        report.add('connection', c.get('label') or key,
                   'only the label, engine and database name are in the file; the server, account and credentials are not', 'info')
    datasources = []
    for ds in job.get('datasources', []):
        entry = {k: v for k, v in ds.items() if k not in _PRIVATE}
        if ds.get('connection_ref'):
            entry['connection'] = keys.get(ds['connection_ref'], '')
        if ds.get('account_ref') or ds.get('identity') == 'as_user':
            entry['identity'] = 'current_user'
            report.add('datasource', ds['name'], 'the service account is installation-specific and was not exported; it reads as the current user', 'info')
        if (ds.get('security') or {}).get('policies'):
            entry['security'] = {'policies': []}
            report.add('datasource', ds['name'], 'row and column policies are held outside the job file and were not exported', 'info')
        datasources.append(entry)
    if job.get('run_as', {}).get('mode') == 'as_user':
        report.add('job', job['name'], 'the run-as service account is not exported', 'info')
    approval = job.get('approval') if job['status'] == st.APPROVED else None
    report.add('job', job['name'], f'status {job["status"]} is recorded as {st.DDN_STATUS[job["status"]]}' + (
        f'; approved by {approval["by"]} at {approval["at"]}' if approval else
        ('; no approval record exists for it (it was approved before approvals were recorded)' if job['status'] == st.APPROVED else '')), 'info')

    envelope = {'bi_kind': 'job', 'format': FORMAT, 'job': {
        'job_id': job['job_id'], 'name': job['name'], 'description': job.get('description') or '', 'tags': job.get('tags') or [],
        'language': job.get('language') or '', 'status': job['status'], 'ddn_status': st.DDN_STATUS[job['status']], 'revision': job['revision'],
        **({'approval': {k: approval[k] for k in ('by', 'at', 'comment') if k in approval}} if approval else {}),
        'connections': connections, 'datasources': datasources, 'displays': job.get('displays', []), 'dashboards': job.get('dashboards', []),
        'parameters': job.get('parameters', [])}}

    lines = [f'version {DEFAULT_DIALECT}', f'// ScratchBird Studio module: {MODULE}', f'// Job: {job["name"].replace(chr(10), " ")}', '']
    for ds in job.get('datasources', []):
        cols = [{'id': c['name'], 'type': 'number' if re.match(r'(?i)(int|num|dec|float|double|real|bigint|small)', c.get('type') or '') else 'text'}
                for c in ds.get('columns', [])]
        lines.extend(_emit_data_block(ds['name'], cols, []))
    # Element ids come from the job's identity, so the same job always gives the same bytes: Git then sees a change only when there is one.
    root_id = str(uuid.uuid5(_NAMESPACE, f'{job["job_id"]}:root'))
    lines.extend([f'element {_q(root_id)} as "saved_view"', '    with', f'        id {_q(root_id)}', f'        title {_q(job["name"])}', ''])
    _emit_bi_companion_record(lines, str(uuid.uuid5(_NAMESPACE, f'{job["job_id"]}:record')), module_name=MODULE, block_kind='job_root', subject_id=root_id,
                              logical_name=job['name'], fields={'envelope_json': _json_str(envelope)})
    text = '\n'.join(lines) + '\n'
    counts = {'datasets': len(datasources), 'charts': len(envelope['job']['displays']), 'dashboards': len(envelope['job']['dashboards'])}
    return text.encode('utf-8'), {'report': report.items, 'counts': counts, 'filename': f'{_slug(job["name"])}.sbnd', 'media_type': 'text/plain'}


def read_bundle(data: bytes) -> dict:
    """Read a job file; raises ``BIJobError`` for anything that is not a job file of this format."""
    if len(data) > MAX_TOTAL_BYTES:
        raise BIJobError('the file is too large to import', path='bundle')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise BIJobError('the file is not text', path='bundle')
    envelope = None
    for block in _parse_blocks(text):
        rec = _extract_x_record(block)
        if rec and rec.get('module') == MODULE and rec.get('block') == 'job_root' and (rec.get('record') or {}).get('envelope_json'):
            try:
                envelope = json.loads(str(rec['record']['envelope_json']))
            except ValueError:
                raise BIJobError('the job definition in the file is not readable', path='bundle')
    if not isinstance(envelope, Mapping) or envelope.get('bi_kind') != 'job':
        raise BIJobError('this is not a ScratchBird Studio job file', path='bundle')
    if envelope.get('format') != FORMAT:
        raise BIJobError(f'job file format {envelope.get("format")} is not supported', path='bundle')
    job = envelope.get('job')
    if not isinstance(job, Mapping):
        raise BIJobError('the file holds no job', path='bundle')
    return {'job': dict(job)}


def _rename_sources(ds: dict, names: Mapping[str, str]) -> dict:
    """The datasource with the datasource names inside a join definition replaced."""
    d = ds.get('derived')
    if not d:
        return ds
    side = lambda s: dict(s, source=names.get(s['source'], s['source']))    # noqa: E731
    joined = dict(d, base=names.get(d['base'], d['base']),
                  joins=[dict(j, source=names.get(j['source'], j['source']), on=[{'left': side(c['left']), 'right': side(c['right'])} for c in j['on']])
                         for j in d['joins']],
                  select=[side(c) for c in d['select']])
    joined['inputs'] = [joined['base']] + [j['source'] for j in joined['joins']]
    return dict(ds, derived=joined)


def plan_import(bundle: Mapping, connection_ref: str, existing: Mapping | None = None, connections: list | None = None) -> dict:
    """Map a read job file to ``{datasources, displays, dashboards, report}``; nothing is applied.

    ``connections`` are the target job's connections: a datasource whose connection (label and engine) is also one of them keeps it; any
    other reads through ``connection_ref``.
    """
    existing = existing or {}
    job = bundle['job']
    report = Report()
    taken_ds = {n.lower() for n in existing.get('datasources', [])}
    taken_display = {n.lower() for n in existing.get('displays', [])}
    taken_board = {n.lower() for n in existing.get('dashboards', [])}
    if job.get('status') not in (None, st.WIP):
        by = job.get('approval') or {}
        report.add('job', str(job.get('name')), f'the file shows status {job.get("status")}' + (f', approved by {by.get("by")} at {by.get("at")}' if by else '') +
                   '; the content is added to this job, which keeps its own status and is not approved by the file', 'info')

    by_key = {c['key']: c for c in job.get('connections', [])}
    local = {(str(c.get('label') or '').lower(), str(c.get('engine') or '').lower()): c['connection_ref'] for c in connections or []}
    labels = {c['connection_ref']: c.get('label') or c['connection_ref'] for c in connections or []}
    mapped: dict[str, str] = {}
    for key, c in by_key.items():
        ref = local.get((str(c.get('label') or '').lower(), str(c.get('engine') or '').lower()))
        mapped[key] = ref or connection_ref
        if not ref:
            report.add('connection', c.get('label') or key, f'no connection of this job matches it; its datasources read through "{labels.get(connection_ref, connection_ref)}"', 'info')

    names: dict[str, str] = {}
    # joined datasources are added after the datasources they read, so their inputs are known
    ordered = sorted(job.get('datasources', []), key=lambda d: d.get('mode') == 'joined')
    datasources = []
    for ds in ordered:
        label = str(ds.get('name'))
        try:
            names[label] = clean_name(label, 'datasource', taken_ds, IDENT, False)
            raw = {k: v for k, v in ds.items() if k not in ('connection', 'write_actions')}
            raw['name'] = names[label]
            if ds.get('write_actions'):
                raw['write'] = {'actions': ds['write_actions']}
            if ds.get('mode') in ('live', 'cached'):
                raw['connection_ref'] = mapped.get(ds.get('connection'), connection_ref)
            if ds.get('mode') == 'joined':
                raw = _rename_sources(raw, names)
            datasources.append(normalize_datasource(raw))
        except BIJobError as exc:
            report.add('datasource', label, f'not imported: {exc}', 'skipped')
            names.pop(label, None)
    joined_missing = [d for d in datasources if d['mode'] == 'joined' and not set(d['derived']['inputs']) <= {x['name'] for x in datasources} | set(existing.get('datasources', []))]
    for d in joined_missing:
        report.add('datasource', d['name'], 'an input of this join was not imported; the join was not imported', 'skipped')
    datasources = [d for d in datasources if d not in joined_missing]
    kept = {d['name'] for d in datasources}

    displays, display_names = [], {}
    for disp in job.get('displays', []):
        label = str(disp.get('name'))
        sources = [names.get(s, s) for s in disp.get('datasources', [])]
        if not sources or any(s not in kept and s not in existing.get('datasources', []) for s in sources):
            report.add('display', label, 'its datasource was not imported; display not imported', 'skipped')
            continue
        try:
            display_names[label] = clean_name(label, 'display', taken_display, NAME, True)
            displays.append(normalize_display(dict({k: v for k, v in disp.items() if k != 'id'}, name=display_names[label], datasources=sources), sources))
        except BIJobError as exc:
            report.add('display', label, f'not imported: {exc}', 'skipped')
            display_names.pop(label, None)
    boards = []
    for board in job.get('dashboards', []):
        label = str(board.get('name'))
        shown = [display_names[n] for n in board.get('displays', []) if n in display_names]
        if len(shown) != len(board.get('displays', [])):
            report.add('dashboard', label, f'{len(board.get("displays", [])) - len(shown)} display(s) were not imported and are missing')
        if not shown:
            report.add('dashboard', label, 'no display of this dashboard could be imported; dashboard not imported', 'skipped')
            continue
        try:
            moved = rename_displays({k: v for k, v in board.items() if k != 'id'}, display_names)
            if moved.get('cards') is not None:               # a card of a display that was not imported goes; text and metric cards stay
                moved['cards'] = [c for c in moved['cards'] if c.get('kind', 'display') != 'display' or c['display'] in shown]
            moved['filters'] = [dict(f, targets=[t for t in f.get('targets', []) if t in shown]) for f in moved.get('filters', [])]
            boards.append(normalize_dashboard(dict(moved, name=clean_name(label, 'dashboard', taken_board, NAME, True), displays=shown), shown))
        except BIJobError as exc:
            report.add('dashboard', label, f'not imported: {exc}', 'skipped')
    if job.get('parameters'):
        report.add('job', str(job.get('name')), 'job parameters are not added by an import and were left out', 'info')
    return {'datasources': datasources, 'displays': displays, 'dashboards': boards, 'report': report.items}
