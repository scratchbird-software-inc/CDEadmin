"""Host-qualified Firebird 5.0.4 lock table diagnostics (UT-03).

Reads the native shared-memory lock table on an authorized application host
with ``lock_table`` (no vendor ``fb_lock_print`` executable), without
publishing raw lock keys or ASLR pointers into default MON$ metrics.
"""
from collections.abc import Mapping
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import threading

from ...sdk.relational import RelationalClientError
from . import lock_table
from .local_services import admit_service_route, file_identity

MAX_MANIFEST_BYTES = 1024 * 1024
ALLOWED_OPTION_KEYS = frozenset({
    'owners', 'locks', 'requests', 'history', 'waiting_only', 'pending_only',
    'consistent_mutex', 'series', 'interactive_seconds', 'interactive_interval',
    'interactive_counters', 'include_raw_lock_keys',
    'sensitive_lock_data_confirmed', 'confirmation', 'timeout_seconds',
})


def descriptor():
    return {
        'schema': 'scratchrobin.firebird.lock-print-api@1',
        'utility': 'firebird_lock_table',
        'replaces': 'fb_lock_print',
        'engine_version': '5.0.4',
        'supported_platforms': ['linux'],
        'published_as_default_metric': False,
        'requires_permissions': ['administer', 'maintenance_admin'],
        'options': {
            'owners': {'type': 'boolean', 'default': True},
            'locks': {'type': 'boolean', 'default': True},
            'requests': {'type': 'boolean', 'default': False, 'requires': 'owners'},
            'history': {'type': 'boolean', 'default': False},
            'waiting_only': {'type': 'boolean', 'default': True, 'requires': 'owners'},
            'pending_only': {'type': 'boolean', 'default': False, 'requires_any': ['owners', 'locks']},
            'consistent_mutex': {'type': 'boolean', 'default': True},
            'series': {'type': 'integer', 'minimum': 0, 'maximum': 32767, 'nullable': True, 'requires': 'locks'},
            'interactive_seconds': {'type': 'integer', 'minimum': 1, 'maximum': 30, 'nullable': True},
            'interactive_interval': {'type': 'integer', 'minimum': 1, 'maximum': 10, 'nullable': True},
            'interactive_counters': {'type': 'string', 'allowed_chars': 'aotw', 'default': 'aotw'},
            'include_raw_lock_keys': {'type': 'boolean', 'default': False},
            'sensitive_lock_data_confirmed': {'type': 'boolean', 'default': False},
            'confirmation': {'type': 'string', 'default': ''},
            'timeout_seconds': {'type': 'integer', 'minimum': 1, 'maximum': 60, 'default': 15},
        },
        'notes': (
            'Reads the Firebird 5.0.4 lock table of an operator-authorized '
            'application-host database, read-only, without taking its mutex. Raw lock keys and AST pointers '
            'are redacted unless explicitly confirmed for this one-shot review.'
        ),
    }


def _bool_field(draft, name, default):
    val = draft.get(name, default)
    if type(val) is not bool:
        raise ValueError(f'{name} must be a boolean')
    return val


def normalize_options(draft, database_name=''):
    if not isinstance(draft, Mapping):
        raise ValueError('Lock-print options must be an object')
    unknown = sorted(set(draft) - ALLOWED_OPTION_KEYS)
    if unknown:
        raise ValueError('Unknown lock-print options: ' + ', '.join(unknown))

    timeout = draft.get('timeout_seconds', 15)
    if type(timeout) is not int or not 1 <= timeout <= 60:
        raise ValueError('timeout_seconds must be an integer between 1 and 60')

    interactive_seconds = draft.get('interactive_seconds')
    interactive_interval = draft.get('interactive_interval')
    counters = draft.get('interactive_counters', 'aotw')
    if not isinstance(counters, str) or not counters or any(c not in 'aotw' for c in counters) or len(set(counters)) != len(counters):
        raise ValueError('interactive_counters must combine distinct characters from a, o, t, w')

    include_raw = _bool_field(draft, 'include_raw_lock_keys', False)
    sensitive_ok = _bool_field(draft, 'sensitive_lock_data_confirmed', False)
    confirmation = draft.get('confirmation', '')
    if not isinstance(confirmation, str) or any(ch in confirmation for ch in ('\0', '\r', '\n')):
        raise ValueError('confirmation must be single-line text')
    if include_raw:
        if not sensitive_ok or (database_name and confirmation != database_name):
            raise ValueError('Confirm sensitive lock-key exposure with the exact database filename')

    if interactive_seconds is not None:
        if type(interactive_seconds) is not int or not 1 <= interactive_seconds <= 30:
            raise ValueError('interactive_seconds must be an integer between 1 and 30')
        if interactive_interval is None:
            interactive_interval = 1
        if type(interactive_interval) is not int or not 1 <= interactive_interval <= 10 or interactive_interval > interactive_seconds:
            raise ValueError('interactive_interval must be an integer between 1 and min(10, interactive_seconds)')
        if timeout <= interactive_seconds:
            raise ValueError('timeout_seconds must exceed interactive_seconds')
        for forbidden in ('owners', 'locks', 'requests', 'history', 'waiting_only', 'pending_only', 'consistent_mutex', 'series'):
            if forbidden in draft and draft[forbidden] not in (False, None):
                raise ValueError(f'{forbidden} cannot be combined with interactive counter sampling')
        return {
            'mode': 'interactive',
            'owners': False,
            'locks': False,
            'requests': False,
            'history': False,
            'waiting_only': False,
            'pending_only': False,
            'consistent_mutex': False,
            'series': None,
            'interactive_seconds': interactive_seconds,
            'interactive_interval': interactive_interval,
            'interactive_counters': counters,
            'include_raw_lock_keys': include_raw,
            'sensitive_lock_data_confirmed': sensitive_ok,
            'confirmation': confirmation,
            'timeout_seconds': timeout,
        }

    if interactive_interval is not None:
        raise ValueError('interactive_interval requires interactive_seconds')

    owners = _bool_field(draft, 'owners', True)
    locks = _bool_field(draft, 'locks', True)
    requests = _bool_field(draft, 'requests', False)
    history = _bool_field(draft, 'history', False)
    waiting_only = _bool_field(draft, 'waiting_only', owners)
    pending_only = _bool_field(draft, 'pending_only', False)
    consistent_mutex = _bool_field(draft, 'consistent_mutex', True)
    series = draft.get('series')

    if requests and not owners:
        raise ValueError('requests (-r) requires owners (-o)')
    if waiting_only and not owners:
        raise ValueError('waiting_only (-w) requires owners (-o)')
    if pending_only and not (owners or locks):
        raise ValueError('pending_only (-n) requires owners (-o) or locks (-l)')
    if series is not None:
        if type(series) is not int or not 0 <= series <= 32767:
            raise ValueError('series (-s) must be an integer between 0 and 32767')
        if not locks:
            raise ValueError('series (-s) requires locks (-l)')

    return {
        'mode': 'snapshot',
        'owners': owners,
        'locks': locks,
        'requests': requests,
        'history': history,
        'waiting_only': waiting_only,
        'pending_only': pending_only,
        'consistent_mutex': consistent_mutex,
        'series': series,
        'interactive_seconds': None,
        'interactive_interval': None,
        'interactive_counters': counters,
        'include_raw_lock_keys': include_raw,
        'sensitive_lock_data_confirmed': sensitive_ok,
        'confirmation': confirmation,
        'timeout_seconds': timeout,
    }


def _load_network_grant(endpoint_id, database_path):
    manifest_path = os.environ.get('CDEADMIN_FIREBIRD_HOST_TOOLS_MANIFEST') or ''
    if not manifest_path:
        raise ValueError(
            'fb_lock_print inspects shared-memory lock tables on the Firebird host; '
            'remote TCP registrations without CDEADMIN_FIREBIRD_HOST_TOOLS_MANIFEST are unavailable'
        )
    mpath = Path(manifest_path)
    if not mpath.is_absolute() or mpath.resolve(strict=True) != mpath:
        raise ValueError('Firebird host-tools manifest must be a canonical absolute file')
    raw = mpath.read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError('Firebird host-tools manifest exceeds its size budget')
    doc = json.loads(raw)
    if (not isinstance(doc, dict) or doc.get('format') != 'scratchrobin.firebird.host-tools@1'
            or not isinstance(doc.get('grants'), list)):
        raise ValueError('Invalid Firebird host-tools manifest format')
    matches = [g for g in doc['grants'] if isinstance(g, dict) and g.get('endpoint_id') == endpoint_id]
    if len(matches) != 1:
        raise ValueError('No matching application-host Firebird grant for this endpoint')
    grant = matches[0]
    from .host_runtime_grant import ALLOWED_GRANT_KEYS
    if set(grant) - ALLOWED_GRANT_KEYS:
        raise ValueError('Firebird host grant contains unexpected fields')
    allowed_dbs = grant.get('databases')
    if not isinstance(allowed_dbs, list) or database_path not in allowed_dbs:
        raise ValueError('Database is not granted in the Firebird application-host manifest')
    db_file = Path(database_path)
    if not db_file.is_absolute() or db_file.resolve(strict=True) != db_file or not db_file.is_file():
        raise ValueError('Granted local Firebird database file is unavailable')
    rt_root = Path(grant['firebird_runtime_root']).resolve(strict=True)
    lock_dir = Path(grant['firebird_lock_directory']).resolve(strict=True)
    if not rt_root.is_dir() or not lock_dir.is_dir():
        raise ValueError('Granted Firebird runtime or lock directory is unavailable')
    st = db_file.stat()
    return {
        'database': str(db_file),
        'database_identity': {'device': str(st.st_dev), 'inode': str(st.st_ino)},
        'firebird_runtime_root': str(rt_root),
        'firebird_lock_directory': str(lock_dir),
        'manifest_sha256': hashlib.sha256(raw).hexdigest(),
    }


def resolve_host_scope(endpoint_id, route):
    if sys.platform != 'linux':
        raise ValueError('Firebird lock table diagnostics are currently qualified on Linux only')
    boot_id = Path('/proc/sys/kernel/random/boot_id').read_text(encoding='utf-8').strip()
    if not boot_id:
        raise ValueError('Application host boot identity is unavailable')

    if route.get('attachment_mode') == 'embedded':
        try:
            admitted = admit_service_route(route)
            ident = file_identity(admitted)
        except RelationalClientError as error:
            raise ValueError(str(error)) from error
        fb_env = os.environ.get('FIREBIRD') or ''
        lock_env = os.environ.get('FIREBIRD_LOCK') or ''
        if not (lock_env and Path(lock_env).is_dir()):
            raise ValueError('Set FIREBIRD_LOCK to the Firebird lock directory of this application host')
        return {
            'attachment_mode': 'embedded',
            'platform': 'linux',
            'boot_id': boot_id,
            'hostname': socket.gethostname(),
            'engine_version': '5.0.4',
            'firebird_runtime_root': str(Path(fb_env).resolve(strict=True)) if fb_env and Path(fb_env).exists() else '',
            'firebird_lock_directory': str(Path(lock_env).resolve(strict=True)),
            'database': ident['path'],
            'database_identity': {'device': ident['device'], 'inode': ident['inode']},
            'grant_manifest_sha256': None,
        }

    granted = _load_network_grant(endpoint_id, route.get('database'))
    return {
        'attachment_mode': 'same_host_granted_network',
        'platform': 'linux',
        'boot_id': boot_id,
        'hostname': socket.gethostname(),
        'engine_version': '5.0.4',
        'firebird_runtime_root': granted['firebird_runtime_root'],
        'firebird_lock_directory': granted['firebird_lock_directory'],
        'database': granted['database'],
        'database_identity': granted['database_identity'],
        'grant_manifest_sha256': granted['manifest_sha256'],
    }


def read_plan(scope, options):
    """What the review shows the person who will confirm: one line per step."""
    plan = ['Read the lock table file ' + lock_table.lock_file_name(scope['database'])
            + ' in ' + scope['firebird_lock_directory'],
            'Read only: the table is mapped read-only and its mutex is never taken']
    if options['mode'] == 'interactive':
        plan.append('Sample the counters %s every %d s for %d s in a separate thread'
                    % (options['interactive_counters'], options['interactive_interval'],
                       options['interactive_seconds']))
    else:
        parts = [name for name in ('owners', 'locks', 'requests', 'pending_only') if options[name]]
        plan.append('Decode: ' + (', '.join(parts) or 'header only')
                    + ('' if options['series'] is None else ', series %d' % options['series']))
    return plan


def _run_in_thread(function, timeout):
    """Run ``function`` in its own real thread; ``(value, error, finished)``."""
    box = {}

    def target():
        try:
            box['value'] = function()
        except Exception as exc:  # reported, never raised into the caller
            box['error'] = exc
    thread = threading.Thread(target=target, name='firebird-lock-table', daemon=True)
    thread.start()
    thread.join(timeout)
    return box.get('value'), box.get('error'), not thread.is_alive()


def execute_lock_print(scope, options, *, sampler_registry=None):
    current_boot = Path('/proc/sys/kernel/random/boot_id').read_text(encoding='utf-8').strip()
    if current_boot != scope['boot_id']:
        return {
            'state': 'rejected',
            'native_dispatched': False,
            'reason': 'Application host boot identity changed since review',
        }
    db_path = Path(scope['database'])
    if not db_path.is_file() or db_path.resolve(strict=True) != db_path:
        return {
            'state': 'rejected',
            'native_dispatched': False,
            'reason': 'Reviewed database file is no longer available at its canonical path',
        }
    st = db_path.stat()
    if {'device': str(st.st_dev), 'inode': str(st.st_ino)} != scope['database_identity']:
        return {
            'state': 'rejected',
            'native_dispatched': False,
            'reason': 'Database file inode changed since review; refresh and review again',
        }
    lock_directory = scope['firebird_lock_directory']
    if not lock_directory or not Path(lock_directory).is_dir():
        return {
            'state': 'rejected',
            'native_dispatched': False,
            'reason': 'The Firebird lock directory is not available on this application host',
        }

    started_at = datetime.now(timezone.utc).isoformat()
    include_raw = bool(options.get('include_raw_lock_keys'))
    timeout = options['timeout_seconds']
    if options['mode'] == 'interactive':
        sampler = lock_table.LockSampler(
            lock_directory, str(db_path), options['interactive_interval'],
            max(options['interactive_seconds'] // options['interactive_interval'], 1),
            options['interactive_counters'])
        if sampler_registry is not None:
            sampler_registry(sampler)
        sampler.start()
        finished = sampler.join(timeout)
        if not finished:
            sampler.cancel()
            sampler.join(2)
        parsed = sampler.result()
        error = None
    else:
        decode_options = {k: options[k] for k in ('owners', 'locks', 'requests', 'pending_only', 'series')}
        parsed, error, finished = _run_in_thread(
            lambda: lock_table.decode_table(lock_directory, str(db_path), decode_options, include_raw), timeout)
    completed_at = datetime.now(timezone.utc).isoformat()
    if not finished:
        return {
            'state': 'timed_out',
            'native_dispatched': True,
            'timed_out': True,
            'started_at': started_at,
            'completed_at': completed_at,
            'published_as_default_metric': False,
            'output_truncated': False,
        }
    if error is not None or parsed is None:
        return {
            'state': 'native_error',
            'native_dispatched': True,
            'timed_out': False,
            'reason': type(error).__name__ if error else 'no result',
            'started_at': started_at,
            'completed_at': completed_at,
            'published_as_default_metric': False,
            'output_truncated': False,
        }
    return {
        'state': 'completed',
        'native_dispatched': True,
        'timed_out': False,
        'started_at': started_at,
        'completed_at': completed_at,
        'source_authority': {
            'utility': 'firebird_lock_table',
            'engine_version': scope['engine_version'],
            'hostname': scope['hostname'],
            'attachment_mode': scope['attachment_mode'],
            'database': scope['database'],
            'database_identity': scope['database_identity'],
        },
        'published_as_default_metric': False,
        'output_truncated': False,
        'parsed': parsed,
    }
