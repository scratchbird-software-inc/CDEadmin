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
  no end, and the duration is an observation, not the server's own timing). A result that states no outcome is recorded
  ``unknown``, never ``ok``.
* ``report_delivered``: a report export was handed to a delivery channel (``report.send``): ``ok`` when delivered, ``failed`` when it
  was not, ``unknown`` when the channel took it and the outcome could not be confirmed. Recipients and file name are not kept.
* ``attachment_changed``: an attachment was added, replaced, removed, marked sensitive or had a link check recorded.
* ``reported_run``: an ETL or CDC run the page reports (those engines run in the page); a person can only report their own.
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


#: The journal keeps what each person asked for (1 to 365 days); this removes what is older, at most once a day per process.
PURGE_INTERVAL_SECONDS = 24 * 3600
_purge_state = {'last': None}


def purge_if_due(journal, *, now=None) -> int:
    """Run the journal's purge when a day has passed since this process last did. Returns how many entries it removed."""
    moment = time.monotonic() if now is None else now
    with _pending_lock:
        last = _purge_state['last']
        if last is not None and moment - last < PURGE_INTERVAL_SECONDS:
            return 0
        _purge_state['last'] = moment
    try:
        return int(journal.purge())
    except Exception:  # noqa: BLE001 - never breaks the write that triggered it
        return 0


def _journal():
    from ..design_store.activity_journal import shared_journal
    found = shared_journal()
    purge_if_due(found)
    return found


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


_EXECUTION_STATES = {'succeeded': 'ok', 'failed': 'failed', 'cancelled': 'cancelled'}


def result_outcome(occurrence: Any) -> str | None:
    """How a finished occurrence ended, or ``None`` while it has not. A provider result states it in one of two ways, both read here:
    a ``cancelled`` flag or an ``execution_state`` word (Firebird: succeeded, failed, cancelled), or an ``error`` field that is
    non-empty on failure and present but empty on success (PostgreSQL, MySQL, MariaDB, SQLite, DuckDB). A result that states neither is
    ``unknown``: the journal never turns silence into success."""
    if not isinstance(occurrence, Mapping):
        return None
    if occurrence.get('lifecycle_state') == 'submission_failed':
        return 'failed'
    result = occurrence.get('result')
    if not isinstance(result, Mapping) or result.get('complete') is not True:
        return None
    payloads = [extension.get('payload') for extension in (result.get('extensions') or {}).values() if isinstance(extension, Mapping)]
    payloads = [payload for payload in payloads if isinstance(payload, Mapping)]
    if any(payload.get('cancelled') is True for payload in payloads):
        return 'cancelled'
    for payload in payloads:
        stated = _EXECUTION_STATES.get(payload.get('execution_state'))
        if stated:
            return stated
    found_field = False
    for payload in payloads:
        if 'error' in payload:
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


_DELIVERY_OUTCOMES = {'delivered': 'ok', 'failed': 'failed', 'outcome_unknown': 'unknown'}


def report_delivered(user_id: Any, occurrence: Any) -> None:
    """``occurrence`` is the delivery service's presented record of a new attempt."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or not isinstance(occurrence, Mapping):
            return
        outcome = _DELIVERY_OUTCOMES.get(occurrence.get('state'))
        if outcome is None or occurrence.get('replayed_request'):
            return
        _journal().report_sent(user_id, occurrence.get('channel'), occurrence.get('format'), outcome,
                               reference=occurrence.get('occurrence_id'))
    except Exception:  # noqa: BLE001
        return


def attachment_changed(user_id: Any, action: str, attachment_id: Any, *, owner_kind: Any = None, attachment_kind: Any = None) -> None:
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool):
            return
        _journal().attachment_event(user_id, action, str(attachment_id), owner_kind=owner_kind, attachment_kind=attachment_kind)
    except Exception:  # noqa: BLE001
        return


#: What the page may report: its own engines' runs. The outcome words are the journal's.
REPORTED_RUN_KINDS = ('etl', 'cdc')
REPORTED_RUN_OUTCOMES = ('ok', 'failed', 'cancelled', 'info')


def reported_run(user_id: Any, job_kind: Any, run_id: Any, outcome: Any, *, duration_ms: Any = None) -> bool:
    """Record a run that the page reports. Returns whether it was written."""
    try:
        if (not isinstance(user_id, int) or isinstance(user_id, bool) or job_kind not in REPORTED_RUN_KINDS
                or outcome not in REPORTED_RUN_OUTCOMES or not isinstance(run_id, str) or not run_id or len(run_id) > 200):
            return False
        if duration_ms is not None and (not isinstance(duration_ms, int) or isinstance(duration_ms, bool) or duration_ms < 0):
            duration_ms = None
        _journal().job_run(user_id, job_kind, run_id, outcome, duration_ms=duration_ms,
                           summary='A %s run %s' % (job_kind.upper(), {'ok': 'finished', 'failed': 'failed', 'cancelled': 'was cancelled',
                                                                     'info': 'changed state'}[outcome]))
        return True
    except Exception:  # noqa: BLE001
        return False


def deploy_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A deploy ended (``job.deploy``). An unknown outcome is kept as unknown: it needs action and is never retried. Which database and which statements are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed', 'unknown'):
            return
        _journal().job_run(user_id, 'deploy', 'deploy', outcome, duration_ms=duration_ms,
                           summary='A deploy %s' % {'ok': 'finished', 'failed': 'failed', 'unknown': 'ended with an unknown outcome'}[outcome])
    except Exception:  # noqa: BLE001
        return


def import_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A file import ended (``job.import``). Unknown stays unknown. Which table, file and rows are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed', 'unknown'):
            return
        _journal().job_run(user_id, 'import', 'import', outcome, duration_ms=duration_ms,
                           summary='An import %s' % {'ok': 'finished', 'failed': 'failed', 'unknown': 'ended with an unknown outcome'}[outcome])
    except Exception:  # noqa: BLE001
        return


def export_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A table export ended (``job.export``). Which tables, which database and the rows are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed'):
            return
        _journal().job_run(user_id, 'export', 'export', outcome, duration_ms=duration_ms, summary='An export %s' % ('finished' if outcome == 'ok' else 'failed'))
    except Exception:  # noqa: BLE001
        return


def transfer_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A transfer between databases ended (``job.transfer``). Unknown stays unknown. Which databases and tables are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed', 'unknown'):
            return
        _journal().job_run(user_id, 'transfer', 'transfer', outcome, duration_ms=duration_ms,
                           summary='A transfer %s' % {'ok': 'finished', 'failed': 'failed', 'unknown': 'ended with an unknown outcome'}[outcome])
    except Exception:  # noqa: BLE001
        return


def pipeline_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A pipeline run ended (``job.pipeline``). Unknown stays unknown. Which pipeline, databases and rows are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed', 'unknown'):
            return
        _journal().job_run(user_id, 'pipeline', 'pipeline', outcome, duration_ms=duration_ms,
                           summary='A pipeline run %s' % {'ok': 'finished', 'failed': 'failed', 'unknown': 'ended with an unknown outcome'}[outcome])
    except Exception:  # noqa: BLE001
        return


def capture_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A change-capture pass or delivery ended (``job.capture``). Unknown stays unknown. Which flow, tables and rows are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed', 'unknown'):
            return
        _journal().job_run(user_id, 'capture', 'capture', outcome, duration_ms=duration_ms,
                           summary='A capture pass %s' % {'ok': 'finished', 'failed': 'failed', 'unknown': 'ended with an unknown outcome'}[outcome])
    except Exception:  # noqa: BLE001
        return


def masked_copy_finished(user_id: Any, outcome: Any, *, duration_ms: Any = None) -> None:
    """A masked copy ended (``job.masked_copy``). Which tables, which database and the rules are not kept."""
    try:
        if not isinstance(user_id, int) or isinstance(user_id, bool) or outcome not in ('ok', 'failed', 'cancelled'):
            return
        _journal().job_run(user_id, 'masked_copy', 'masked-copy', outcome, duration_ms=duration_ms,
                           summary='A masked copy %s' % {'ok': 'finished', 'failed': 'failed', 'cancelled': 'was cancelled'}[outcome])
    except Exception:  # noqa: BLE001
        return
