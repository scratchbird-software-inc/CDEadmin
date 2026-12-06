##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The producers of the activity journal that live in the workspace service (docs/PROJECT_MANAGER.md PM-D12, section 8.2a).

The journal is the user's own record of what they did, so each producer writes for the person who made the request (the server's
owner) and nothing else. **Every function here is best effort and never raises**: a journal that cannot be written must not break
the request it describes. What is recorded is the rule of the journal: that a statement ran, on which engine and database, and how it
ended, never what it said.

* ``query_request``: a statement or script was handed to the native workspace. The request is accepted or refused here; the
  statement finishes later, so an accepted request is recorded with the outcome ``unknown`` (it is never turned into ``ok``).
* ``query_finished``: the statement's end, seen when the workspace is polled for it. Recorded once per occurrence, with the outcome
  the provider's result states and the time from the request to the poll that saw the end (so a statement nobody polls again has
  no end, and the duration is an observation, not the server's own timing). An engine whose result does not carry an ``error``
  field is recorded ``unknown``, never ``ok``.
* ``operation_audit``: a reviewed change reached a database. Recorded once per operation and stage that ends it.
* ``job_refresh``: an Analytics cached datasource was refreshed.
"""

from __future__ import annotations

import re
import threading
import time
from typing import Any, Mapping

#: A statement's category word, from a fixed list. The text is never kept.
_CATEGORIES = ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'MERGE', 'CREATE', 'ALTER', 'DROP', 'TRUNCATE', 'GRANT', 'REVOKE', 'CALL',
               'EXECUTE', 'WITH', 'EXPLAIN', 'SHOW', 'SET', 'COMMIT', 'ROLLBACK')
_FIRST_WORD = re.compile(r'^\s*(?:/\*.*?\*/\s*|--[^\n]*\n\s*)*([A-Za-z]+)', re.DOTALL)
#: Operation stages that end an operation for the journal; ``unknown_outcome`` is the honest answer when the provider did not say.
_ENDING_STAGES = ('provider_disposition_recorded', 'post_state_validated', 'closed', 'unknown_outcome', 'local_process_exited')
_seen: dict[tuple[str, str], None] = {}
_seen_lock = threading.Lock()
_MAX_SEEN = 2048
_pending: dict[str, dict[str, Any]] = {}
_pending_lock = threading.Lock()


def statement_category(source: Any) -> str | None:
    """SELECT, INSERT and so on from the first word of a statement; ``None`` for anything else (a script, a comment, a dialect word)."""
    if not isinstance(source, str):
        return None
    found = _FIRST_WORD.match(source)
    word = found.group(1).upper() if found else ''
    return word if word in _CATEGORIES else None


def engine_of(server: Any) -> str | None:
    """``postgresql`` from the profile id ``postgresql-native`` (or ``firebird-embedded`` and so on)."""
    profile = getattr(getattr(server, 'endpoint_profile', None), 'profile_id', None)
    return str(profile).split('-')[0] if profile else None


def _user(server: Any) -> int | None:
    value = getattr(server, 'user_id', None)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _journal():
    from ..design_store.activity_journal import shared_journal
    return shared_journal()


def query_request(server: Any, target: Any, source: Any, outcome: str, *, duration_ms: int | None = None,
                  occurrence_id: Any = None) -> None:
    """``outcome`` is ``failed`` when the request was refused or raised and ``unknown`` when it was accepted. An accepted request
    is remembered by its occurrence so that ``query_finished`` can record how it ended."""
    try:
        user = _user(server)
        if user is None:
            return
        reference = occurrence_id if isinstance(occurrence_id, str) and occurrence_id else None
        kind = statement_category(source)
        endpoint = str(getattr(server, 'id', '') or '') or None
        _journal().query_run(user, engine_of(server), str(target) if target else None, duration_ms, outcome,
                             endpoint_id=endpoint, statement_kind=kind, reference=reference, phase='requested')
        if reference and outcome == 'unknown':
            with _pending_lock:
                _pending[reference] = {'user': user, 'engine': engine_of(server), 'target': str(target) if target else None,
                                       'endpoint': endpoint, 'kind': kind, 'started': time.monotonic()}
                while len(_pending) > _MAX_SEEN:
                    _pending.pop(next(iter(_pending)))
    except Exception:  # noqa: BLE001 - never breaks the request
        return


def result_outcome(occurrence: Any) -> str | None:
    """How a finished occurrence ended, or ``None`` while it has not. ``failed`` when a provider result carries a non-empty ``error``,
    ``ok`` when its result is complete and carries an ``error`` field that is empty, ``unknown`` when the engine's result has no such
    field (the journal never turns silence into success)."""
    if not isinstance(occurrence, Mapping):
        return None
    if occurrence.get('lifecycle_state') == 'submission_failed':
        return 'failed'
    result = occurrence.get('result')
    if not isinstance(result, Mapping) or result.get('complete') is not True:
        return None
    found_field = False
    for extension in (result.get('extensions') or {}).values():
        payload = extension.get('payload') if isinstance(extension, Mapping) else None
        if isinstance(payload, Mapping) and 'error' in payload:
            found_field = True
            if payload['error']:
                return 'failed'
    return 'ok' if found_field else 'unknown'


def query_finished(occurrence: Any) -> None:
    """Called with each polled occurrence; writes the end of a remembered statement once."""
    try:
        if not isinstance(occurrence, Mapping):
            return
        occurrence_id = occurrence.get('occurrence_id')
        outcome = result_outcome(occurrence)
        if outcome is None:
            return
        with _pending_lock:
            held = _pending.pop(occurrence_id, None)
        if held is None:
            return
        _journal().query_run(held['user'], held['engine'], held['target'], int((time.monotonic() - held['started']) * 1000), outcome,
                             endpoint_id=held['endpoint'], statement_kind=held['kind'], reference=occurrence_id, phase='finished')
    except Exception:  # noqa: BLE001
        return


def operation_audit(server: Any, record: Mapping[str, Any]) -> None:
    """A provider operation record (the public presentation the operation bus keeps). Recorded when its stage ends it."""
    try:
        user = _user(server)
        stage = record.get('stage')
        operation_id = record.get('operation_id')
        if user is None or stage not in _ENDING_STAGES or not isinstance(operation_id, str):
            return
        key = (operation_id, str(stage))
        with _seen_lock:
            if key in _seen:
                return
            _seen[key] = None
            while len(_seen) > _MAX_SEEN:
                _seen.pop(next(iter(_seen)))
        result = record.get('provider_result')
        accepted = result.get('accepted') if isinstance(result, Mapping) else None
        if record.get('unknown_outcome') or stage == 'unknown_outcome' or not isinstance(accepted, bool):
            outcome = 'unknown'
        else:
            outcome = 'ok' if accepted else 'failed'
        _journal().operation_applied(user, str(record.get('operation_kind') or operation_id), str(record.get('resource_kind') or 'resource'),
                                     outcome, engine=record.get('engine_id'), target=record.get('target_resource_id'),
                                     receipt_id=operation_id)
    except Exception:  # noqa: BLE001
        return


def job_refresh(server: Any, job_id: Any, result: Any, duration_ms: int | None) -> None:
    """A cached datasource refresh; ``result['outcome']`` is ``ok`` or ``failed``."""
    try:
        user = _user(server)
        outcome = result.get('outcome') if isinstance(result, Mapping) else None
        if user is None or outcome not in ('ok', 'failed'):
            return
        _journal().job_run(user, 'refresh', str(job_id or ''), outcome, duration_ms=duration_ms,
                           summary='A cached datasource was refreshed')
    except Exception:  # noqa: BLE001
        return
