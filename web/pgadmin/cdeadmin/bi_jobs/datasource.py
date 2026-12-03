##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Datasource and cache settings (docs/ANALYTICS_JOB_MODEL.md sections 5 to 7, approved 2026-12-01).

A datasource is a table, view or selectable procedure on one connection, with columns, filter, sort and the running
identity, and a mode: ``live`` (queried on the remote engine on use), ``cached`` (copied into the local BI database) or
``local`` (cache-only: a table that exists only locally and may be edited).  This module validates and normalises the
definition.  It never holds a credential: a datasource carries a connection *reference* and an identity *choice*, and any
credential-looking key is rejected.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Mapping

from .errors import BIJobError

MODES = ('live', 'cached', 'local', 'joined')
JOIN_TYPES = ('inner', 'left', 'right', 'full')
CARDINALITIES = ('undeclared', 'many_to_one', 'one_to_one', 'one_to_many', 'many_to_many')
MAX_JOINS = 4
OBJECT_KINDS = ('table', 'view', 'procedure', 'query')
QUERY_RUNS = ('remote', 'local')
MAX_QUERY_MODEL_BYTES = 262144
MAX_QUERY_SQL = 100000
IDENTITIES = ('current_user', 'as_user')
TRIGGER_KINDS = ('interval', 'schedule', 'event', 'kafka', 'manual')
REFRESH_METHODS = ('replace', 'keyed')
ON_LIMIT = ('stop', 'drop_oldest')
SCHEMA_DRIFT = ('stop', 'adapt')
SHARING = ('private', 'shareable')
WRITE_KINDS = ('insert', 'update', 'delete')

#: Keys that would carry a credential or a connection detail.  They never belong in a job.
FORBIDDEN_KEYS = frozenset({
    'password', 'passwd', 'secret', 'token', 'api_key', 'apikey', 'credential', 'credentials', 'private_key',
    'user', 'username', 'login', 'host', 'hostname', 'port', 'dsn', 'connection_string', 'uri', 'url'})

_IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
_CRON_FIELD = re.compile(r'^(\*|\d+(-\d+)?)(/\d+)?(,(\*|\d+(-\d+)?)(/\d+)?)*$')

#: Smallest interval a refresh may use (seconds), so a typo cannot hammer a remote engine.
MIN_INTERVAL_SECONDS = 5


def reject_credentials(value: Any, path: str = '') -> None:
    """Raise if a credential or connection detail appears anywhere in ``value``."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if str(key).lower() in FORBIDDEN_KEYS:
                raise BIJobError('a job never holds credentials or connection details; use a connection reference',
                                 path=f'{path}.{key}'.lstrip('.'))
            reject_credentials(item, f'{path}.{key}'.lstrip('.'))
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            reject_credentials(item, f'{path}[{index}]')


def _ident(value, path, what='name'):
    text = str(value or '').strip()
    if not _IDENT.match(text):
        raise BIJobError(f'{what} must be a letter or underscore followed by letters, digits or underscores', path=path)
    return text


def _positive(value, path, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise BIJobError(f'{what} must be a positive number', path=path)
    return int(value)


def _enum(value, allowed, path, default=None):
    if value is None and default is not None:
        return default
    if value not in allowed:
        raise BIJobError(f'must be one of {", ".join(allowed)}', path=path)
    return value


def normalize_trigger(raw: Mapping, path: str) -> dict:
    if not isinstance(raw, Mapping):
        raise BIJobError('a refresh trigger must be an object', path=path)
    kind = _enum(raw.get('kind'), TRIGGER_KINDS, f'{path}.kind')
    out: dict[str, Any] = {'kind': kind}
    if kind == 'interval':
        seconds = _positive(raw.get('seconds'), f'{path}.seconds', 'interval')
        if seconds < MIN_INTERVAL_SECONDS:
            raise BIJobError(f'interval must be at least {MIN_INTERVAL_SECONDS} seconds', path=f'{path}.seconds')
        out['seconds'] = seconds
    elif kind == 'schedule':
        fields = str(raw.get('cron') or '').split()
        if len(fields) != 5 or not all(_CRON_FIELD.match(f) for f in fields):
            raise BIJobError('schedule needs five cron fields (minute hour day month weekday)', path=f'{path}.cron')
        out['cron'] = ' '.join(fields)
        out['time_zone'] = str(raw.get('time_zone') or 'UTC')
    elif kind == 'event':
        out['event'] = _ident(raw.get('event'), f'{path}.event', 'event name')
        if raw.get('connection_ref'):
            out['connection_ref'] = str(raw['connection_ref'])
    elif kind == 'kafka':
        topic = str(raw.get('topic') or '').strip()
        if not topic:
            raise BIJobError('a Kafka trigger needs a topic', path=f'{path}.topic')
        out['topic'] = topic
        out['available'] = False                       # forms exist in the alpha; receiving messages is a beta feature
    return out


def normalize_cache(raw: Mapping | None, *, writable: bool = False, path: str = 'cache') -> dict:
    """Cache options of a cached datasource, with defaults.  See ANALYTICS_JOB_MODEL section 5."""
    raw = dict(raw or {})
    refresh = dict(raw.get('refresh') or {})
    method = _enum(refresh.get('method'), REFRESH_METHODS, f'{path}.refresh.method', 'replace')
    triggers = [normalize_trigger(t, f'{path}.refresh.triggers[{i}]') for i, t in enumerate(refresh.get('triggers') or [])]
    if not triggers:
        triggers = [{'kind': 'manual'}]
    key = [_ident(k, f'{path}.refresh.key', 'key column') for k in (refresh.get('key') or [])]
    incremental = refresh.get('incremental_column')
    if method == 'keyed':
        if not key:
            raise BIJobError('keyed refresh needs the key column or columns', path=f'{path}.refresh.key')
        incremental = _ident(incremental, f'{path}.refresh.incremental_column', 'incremental column') if incremental else None
    elif key or incremental:
        raise BIJobError('a key and an incremental column belong to keyed refresh', path=f'{path}.refresh')
    if writable and method != 'keyed':
        raise BIJobError('writing to a cache that has a remote source needs keyed refresh '
                         '(local edits are kept as an overlay; a full replace would discard them)', path=f'{path}.refresh.method')
    size = dict(raw.get('max_size') or {})
    history = dict(raw.get('history') or {})
    failure = dict(raw.get('failure') or {})
    protect = dict(raw.get('protect') or {})
    out = {
        'share': _enum(raw.get('share'), SHARING, f'{path}.share', 'private'),
        'refresh': {'method': method, 'key': key, 'incremental_column': incremental, 'triggers': triggers},
        'retention_days': _positive(raw['retention_days'], f'{path}.retention_days', 'retention') if raw.get('retention_days') else None,
        'max_size': {
            'rows': _positive(size['rows'], f'{path}.max_size.rows', 'maximum rows') if size.get('rows') else None,
            'bytes': _positive(size['bytes'], f'{path}.max_size.bytes', 'maximum bytes') if size.get('bytes') else None,
            'on_limit': _enum(size.get('on_limit'), ON_LIMIT, f'{path}.max_size.on_limit', 'stop'),
        },
        'history': {
            'snapshots': int(history.get('snapshots') or 0),
            'max_age_days': _positive(history['max_age_days'], f'{path}.history.max_age_days', 'history age') if history.get('max_age_days') else None,
        },
        'failure': {
            'retries': int(failure.get('retries', 3)),
            'backoff_seconds': int(failure.get('backoff_seconds', 300)),
            'alert_after': int(failure.get('alert_after', 3)),
        },
        'stale_after_seconds': _positive(raw['stale_after_seconds'], f'{path}.stale_after_seconds', 'stale threshold') if raw.get('stale_after_seconds') else None,
        'schema_drift': _enum(raw.get('schema_drift'), SCHEMA_DRIFT, f'{path}.schema_drift', 'stop'),
        'protect': {
            'redact': [_ident(c, f'{path}.protect.redact', 'column') for c in (protect.get('redact') or [])],
            'encrypt': bool(protect.get('encrypt', False)),
        },
        'type_choices': {str(k): _enum(v, ('text', 'skip'), f'{path}.type_choices.{k}') for k, v in (raw.get('type_choices') or {}).items()},
        'pause_when_disconnected': bool(raw.get('pause_when_disconnected', True)),
        'first_pull_limit': _positive(raw['first_pull_limit'], f'{path}.first_pull_limit', 'first pull limit') if raw.get('first_pull_limit') else None,
    }
    if out['history']['snapshots'] < 0 or out['failure']['retries'] < 0 or out['failure']['backoff_seconds'] < 0 or out['failure']['alert_after'] < 0:
        raise BIJobError('counts and durations cannot be negative', path=path)
    return out


def normalize_columns(raw, path='columns') -> list[dict]:
    out, seen = [], set()
    for i, col in enumerate(raw or []):
        if not isinstance(col, Mapping):
            raise BIJobError('a column must be an object', path=f'{path}[{i}]')
        name = _ident(col.get('name'), f'{path}[{i}].name', 'column name')
        if name.upper() in seen:
            raise BIJobError(f'duplicate column {name}', path=f'{path}[{i}].name')
        seen.add(name.upper())
        out.append({'name': name, 'type': str(col.get('type') or '').strip(), 'hidden': bool(col.get('hidden', False)),
                    'redacted': bool(col.get('redacted', False)), 'nullable': bool(col.get('nullable', True)),
                    'primary_key': bool(col.get('primary_key', False))})
    return out


def _side(raw, path) -> dict:
    if not isinstance(raw, Mapping):
        raise BIJobError('a join condition needs both sides', path=path)
    return {'source': _ident(raw.get('source'), f'{path}.source', 'datasource'), 'column': _ident(raw.get('column'), f'{path}.column', 'column')}


def _normalize_joined(raw: Mapping, out: dict, path: str) -> dict:
    """A joined datasource: derived from other datasources of the job and computed in the local BI database (never stored remotely).

    ``derived`` is ``{kind: 'join', base, joins: [{source, type, cardinality, on: [{left, right}]}], select: [{source, column, as}]}``.
    The inputs and column types are checked against the job's other datasources by the service.
    """
    if raw.get('connection_ref') or raw.get('object') or raw.get('cache') or raw.get('writable'):
        raise BIJobError('a joined datasource has no connection, object, cache or write actions of its own', path=path)
    if (raw.get('security') or {}).get('policies'):
        raise BIJobError('a joined datasource cannot carry row or column security', path=f'{path}.security')
    d = raw.get('derived')
    if not isinstance(d, Mapping) or d.get('kind', 'join') != 'join':
        raise BIJobError('a joined datasource needs a join definition', path=f'{path}.derived')
    base = _ident(d.get('base'), f'{path}.derived.base', 'left datasource')
    joins_raw = d.get('joins') or []
    if not 1 <= len(joins_raw) <= MAX_JOINS:
        raise BIJobError(f'a join joins 1 to {MAX_JOINS} datasources to the first one', path=f'{path}.derived.joins')
    joins, seen = [], {base}
    for i, j in enumerate(joins_raw):
        jp = f'{path}.derived.joins[{i}]'
        if not isinstance(j, Mapping):
            raise BIJobError('a join must be an object', path=jp)
        source = _ident(j.get('source'), f'{jp}.source', 'datasource')
        if source in seen:
            raise BIJobError(f'datasource {source} is already part of the join', path=f'{jp}.source')
        on = [{'left': _side(c.get('left'), f'{jp}.on[{k}].left'), 'right': _side(c.get('right'), f'{jp}.on[{k}].right')}
              for k, c in enumerate(j.get('on') or [])]
        if not on:
            raise BIJobError('a join needs at least one matching pair of columns', path=f'{jp}.on')
        for k, c in enumerate(on):
            if c['right']['source'] != source or c['left']['source'] not in seen:
                raise BIJobError('the right side must be the joined datasource and the left side an earlier one', path=f'{jp}.on[{k}]')
        seen.add(source)
        joins.append({'source': source, 'type': _enum(j.get('type'), JOIN_TYPES, f'{jp}.type', 'inner'), 'on': on,
                      'cardinality': _enum(j.get('cardinality'), CARDINALITIES, f'{jp}.cardinality', 'undeclared')})
    select, aliases = [], set()
    for i, c in enumerate(d.get('select') or []):
        sp = f'{path}.derived.select[{i}]'
        side = _side(c, sp)
        if side['source'] not in seen:
            raise BIJobError('an output column must come from a datasource of the join', path=sp)
        alias = _ident(c.get('as') or side['column'], f'{sp}.as', 'column name')
        if alias.upper() in aliases:
            raise BIJobError(f'duplicate output column {alias}', path=f'{sp}.as')
        aliases.add(alias.upper())
        select.append({**side, 'as': alias})
    if not select:
        raise BIJobError('choose at least one output column', path=f'{path}.derived.select')
    known = {c.get('name'): c.get('type') for c in raw.get('columns') or [] if isinstance(c, Mapping)}
    out.update({'connection_ref': None, 'object': None, 'cache': None, 'writable': False, 'write_actions': [], 'filter': None, 'sort': [],
                'limit': None, 'parameters': [], 'identity': 'current_user', 'account_ref': None, 'security': {'policies': []},
                'derived': {'kind': 'join', 'base': base, 'inputs': [base] + [j['source'] for j in joins], 'joins': joins, 'select': select},
                'columns': [{'name': c['as'], 'type': str(known.get(c['as'], '')), 'hidden': False, 'redacted': False,
                             'nullable': True, 'primary_key': False} for c in select]})
    return out


def _normalize_query_object(raw: Mapping, name: str, mode: str, path: str) -> dict | None:
    """A query datasource (docs/ANALYTICS_MODULE.md SQ-18): ``object`` is ``{kind: 'query', model | sql}``.

    ``model`` is a ``sqlmodel@2`` query, ``sql`` is read-only SQL text; exactly one.  ``run`` is ``remote`` (on the datasource's
    connection) or ``local`` (in the local BI database over the cached copies named in ``inputs``, SQ-17); a local query has no
    connection and is computed when read.  Returns None for an ordinary table, view or procedure datasource.
    """
    obj = raw.get('object')
    if not isinstance(obj, Mapping) or obj.get('kind') != 'query':
        if raw.get('run') or raw.get('inputs'):
            raise BIJobError('run and inputs belong to a query datasource', path=path)
        return None
    model, sql = obj.get('model'), obj.get('sql')
    if (model is None) == (sql is None):
        raise BIJobError('a query datasource holds either a structured query or SQL text', path=f'{path}.object')
    run = _enum(raw.get('run'), QUERY_RUNS, f'{path}.run', 'remote')
    if model is not None:
        import json
        if not isinstance(model, Mapping) or not isinstance(model.get('query'), Mapping):
            raise BIJobError('the structured query needs a query', path=f'{path}.object.model')
        if len(json.dumps(model, default=str)) > MAX_QUERY_MODEL_BYTES:
            raise BIJobError('the structured query is too large', path=f'{path}.object.model')
        kept = {'kind': 'query', 'name': name, 'model': copy.deepcopy(dict(model))}
    else:
        if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_QUERY_SQL:
            raise BIJobError(f'SQL text is required and limited to {MAX_QUERY_SQL} characters', path=f'{path}.object.sql')
        from ..bi.models import BIError
        from ..bi.sqltext import assert_read_only_select
        try:
            assert_read_only_select(sql)
        except BIError as exc:
            raise BIJobError(str(exc), path=f'{path}.object.sql') from None
        kept = {'kind': 'query', 'name': name, 'sql': sql}
    inputs: list[str] = []
    if run == 'local':
        if mode != 'live':
            raise BIJobError('a query that runs locally is computed when read; keep its mode live', path=f'{path}.mode')
        if raw.get('connection_ref'):
            raise BIJobError('a query that runs locally has no connection', path=f'{path}.connection_ref')
        if sql is not None:
            raise BIJobError('a query that runs locally is structured: its table names are checked against the job', path=f'{path}.object')
        inputs = [_ident(item, f'{path}.inputs', 'datasource') for item in (raw.get('inputs') or [])]
        if not inputs:
            raise BIJobError('name the cached datasources the query reads', path=f'{path}.inputs')
        if name in inputs:
            raise BIJobError('a query cannot read itself', path=f'{path}.inputs')
    elif raw.get('inputs'):
        raise BIJobError('inputs belong to a query that runs locally', path=f'{path}.inputs')
    return {'object': kept, 'run': run, 'inputs': inputs}


def normalize_write_actions(raw, columns: list[dict], path='write.actions') -> list[dict]:
    names = {c['name'] for c in columns}
    pk = [c['name'] for c in columns if c['primary_key']]
    out = []
    for i, action in enumerate(raw or []):
        kind = _enum((action or {}).get('kind'), WRITE_KINDS, f'{path}[{i}].kind')
        fields = [_ident(f, f'{path}[{i}].fields', 'field') for f in (action.get('fields') or [])]
        unknown = [f for f in fields if f not in names]
        if unknown:
            raise BIJobError(f'unknown column {unknown[0]}', path=f'{path}[{i}].fields')
        if kind in ('update', 'delete') and not pk:
            raise BIJobError(f'a {kind} action needs a primary key column on the datasource', path=f'{path}[{i}]')
        out.append({'kind': kind, 'label': str(action.get('label') or kind.title()), 'fields': fields or [c['name'] for c in columns],
                    'key': pk})
    return out


def normalize_datasource(raw: Mapping, *, path: str = 'datasource') -> dict:
    """Validate a datasource and return its normalised form.  Raises ``BIJobError`` with the offending path."""
    if not isinstance(raw, Mapping):
        raise BIJobError('a datasource must be an object', path=path)
    reject_credentials(raw, path)
    mode = _enum(raw.get('mode'), MODES, f'{path}.mode')
    name = _ident(raw.get('name'), f'{path}.name')
    out: dict[str, Any] = {'name': name, 'mode': mode, 'description': str(raw.get('description') or '')}
    if mode == 'joined':
        return _normalize_joined(raw, out, path)
    query = _normalize_query_object(raw, name, mode, path)
    columns = normalize_columns(raw.get('columns'), f'{path}.columns')
    if mode == 'local':
        if raw.get('connection_ref') or raw.get('object'):
            raise BIJobError('a local (cache-only) datasource has no remote connection or object', path=path)
        if not columns:
            raise BIJobError('a local datasource needs a column list', path=f'{path}.columns')
        if raw.get('cache', {}) and raw['cache'].get('refresh', {}).get('triggers'):
            raise BIJobError('a local datasource is never refreshed', path=f'{path}.cache')
        out.update({'columns': columns, 'connection_ref': None, 'object': None})
    elif query is not None and query['run'] == 'local':
        out.update({'connection_ref': None, 'object': query['object'], 'run': 'local', 'inputs': query['inputs'],
                    'columns': columns})
    else:
        ref = str(raw.get('connection_ref') or '').strip()
        if not ref:
            raise BIJobError('choose a connection', path=f'{path}.connection_ref')
        obj = dict(raw.get('object') or {})
        out['connection_ref'] = ref
        if query is not None:
            out['object'] = query['object']
            out['run'] = 'remote'
        else:
            out['object'] = {'kind': _enum(obj.get('kind'), OBJECT_KINDS, f'{path}.object.kind'),
                             'name': str(obj.get('name') or '').strip()}
            if not out['object']['name']:
                raise BIJobError('choose a table, view or procedure', path=f'{path}.object.name')
        out['columns'] = columns
    # filter, sort, limit and parameters are the shared structured form; values are bound, never spliced
    out['filter'] = copy.deepcopy(raw.get('filter')) if raw.get('filter') is not None else None
    out['sort'] = [{'column': _ident(s.get('column'), f'{path}.sort[{i}].column', 'sort column'),
                    'direction': _enum(s.get('direction'), ('asc', 'desc'), f'{path}.sort[{i}].direction', 'asc')}
                   for i, s in enumerate(raw.get('sort') or [])]
    out['limit'] = _positive(raw['limit'], f'{path}.limit', 'row limit') if raw.get('limit') else None
    out['parameters'] = [{'name': _ident(p.get('name'), f'{path}.parameters[{i}].name', 'parameter'),
                          'type': str(p.get('type') or 'string'), 'binding': dict(p.get('binding') or {'kind': 'fixed'}),
                          'default': p.get('default')} for i, p in enumerate(raw.get('parameters') or [])]
    identity = _enum(raw.get('identity'), IDENTITIES, f'{path}.identity', 'current_user')
    out['identity'] = identity
    out['account_ref'] = str(raw.get('account_ref') or '').strip() or None
    if identity == 'as_user' and not out['account_ref']:
        raise BIJobError('"as user" needs a registered service account', path=f'{path}.account_ref')
    if identity == 'current_user' and out['account_ref']:
        raise BIJobError('a service account belongs to "as user"', path=f'{path}.account_ref')
    out['security'] = {'policies': [str(p) for p in ((raw.get('security') or {}).get('policies') or [])]}
    writable = bool(raw.get('writable', False))
    if writable and mode == 'live':
        raise BIJobError('a live datasource cannot be written to; writes go to the local BI database only', path=f'{path}.writable')
    out['writable'] = writable
    if mode == 'cached':
        out['cache'] = normalize_cache(raw.get('cache'), writable=writable, path=f'{path}.cache')
    else:
        out['cache'] = None
    out['write_actions'] = normalize_write_actions((raw.get('write') or {}).get('actions'), columns, f'{path}.write.actions') if writable else []
    if writable and not out['write_actions']:
        out['write_actions'] = normalize_write_actions([{'kind': k} for k in ('insert', 'update', 'delete') if k == 'insert' or any(c['primary_key'] for c in columns)], columns)
    return out
