##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Deploy a reviewed plan to a database (docs/DATA_DEVELOPER.md DD-DEP-01 to 05; DD-D4, D8, D12 to D14, D17, D19).

A deploy is the first thing in Data Developer that *changes* a database, so it is slow on purpose:

* It starts from the plan Studio shows (``source_control.plan``): creates from the structure files and, only when asked, drops. A plan with a **review** step (a changed
  definition Studio cannot write) is refused: a person must settle it first.
* Three safeguards run first, as steps 1 to 3 (DD-D12): the **window check** (not yet connected to the Project Manager calendar, so it is recorded as not checked, with the person's reason),
  the **structure snapshot** of the objects the plan touches, kept in the receipt (a data snapshot is not offered), and the **drift check** (the database is read again;
  if it is not what the plan was made against, nothing runs).
* Every target needs its **name typed**, and every destructive step **acknowledged** one by one. The environment tag is not read yet, so no target can be known not to be production:
  all are treated as production.
* PostgreSQL, SQLite and DuckDB run every step in one transaction: a failure rolls all of it back. MySQL, MariaDB and Firebird commit each step (their DDL cannot be rolled
  back, or cannot be used in the transaction that makes it), so a failure stops with the earlier steps applied, and says so.
* A step whose outcome cannot be confirmed (the connection was lost, a commit did not answer) is **unknown** and is **never retried**.
* A receipt records the plan, the target, the safeguards, each step's outcome and the snapshot. It is kept in the repository's ``.git`` folder, local, never committed.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

TRANSACTIONAL = frozenset({'postgresql', 'sqlite', 'duckdb'})
LOST = re.compile(r'(?i)(lost connection|gone away|connection (was )?(closed|reset|refused|timed out)|server closed|broken pipe|timeout|not connected|socket)')


class DeployRefused(ValueError):
    """The deploy was not started; the message says why and is written to be shown."""


def _lost(error) -> bool:
    """Whether an error means the outcome of the statement cannot be known (the connection went), as opposed to the database saying no."""
    return type(error).__name__ in ('OperationalError', 'InterfaceError', 'InternalError', 'DatabaseError', 'ConnectionError', 'TimeoutError', 'BrokenPipeError') and bool(LOST.search(str(error)))


def check_plan(made: dict, include_drops: bool, acknowledged, typed: str, target: str) -> list:
    """The steps that will run, or ``DeployRefused``. ``acknowledged`` are the paths of the destructive steps the person ticked."""
    if made['review']:
        raise DeployRefused('The plan has %d step(s) that need a decision from you (a changed definition Studio cannot write). Settle them first; a deploy runs only what Studio can write.' % made['review'])
    steps = [s for s in made['steps'] if s['action'] in ('create', 'rename') or (s['action'] == 'drop' and include_drops)]
    if not steps:
        raise DeployRefused('There is nothing to run%s.' % ('' if include_drops else ' (drops are only run when you ask for them)'))
    if str(typed or '') != str(target or '') or not target:
        raise DeployRefused('Type the name of the target database exactly to confirm: %s.' % target)
    chosen = set(acknowledged or [])
    loose = [s['name'] for s in steps if s['destructive'] and s['path'] not in chosen]
    if loose:
        raise DeployRefused('Acknowledge each destructive step before running it: %s.' % ', '.join(loose[:5]))
    if any(s['action'] == 'drop' and not s['destructive'] for s in steps):
        raise DeployRefused('A drop Studio cannot write is in the plan; leave drops out or remove it.')
    return steps


def snapshot_of(steps: list, built: dict) -> dict:
    """The structure of the objects the steps touch, as the database has them now (a structure snapshot, DD-D19). A data snapshot is not offered."""
    live = {f['path']: f['content'] for f in built['files']}
    return {p: live[p] for p in (s.get('from_path') or s['path'] for s in steps) if p in live}


def execute(endpoint, steps: list, transactional: bool) -> dict:
    """Run the steps on an open connection. Returns ``{'outcome': ok|failed|unknown, 'steps': [{n, state, error}]}``.

    States: ``applied``, ``failed``, ``rolled_back``, ``not_run``, ``unknown``. Nothing here retries.
    """
    done = [{'n': n, 'state': 'not_run', 'error': ''} for n, _ in enumerate(steps, 1)]
    cursor = endpoint.cursor()
    try:
        for index, step in enumerate(steps):
            try:
                cursor.execute(step['statement'])
            except Exception as error:  # noqa: BLE001 - the database's answer is the result of this step
                if _lost(error):
                    done[index].update(state='unknown', error='The connection was lost; whether this step ran is not known.')
                    return {'outcome': 'unknown', 'steps': done}
                done[index].update(state='failed', error=str(error)[:500])
                if transactional:
                    try:
                        endpoint.end('rollback')
                    except Exception:  # noqa: BLE001
                        for item in done[:index]:
                            item.update(state='unknown', error='The rollback could not be confirmed.')
                        return {'outcome': 'unknown', 'steps': done}
                    for item in done[:index]:
                        item.update(state='rolled_back')
                return {'outcome': 'failed', 'steps': done}
            if transactional:
                done[index]['state'] = 'applied'
            else:
                try:
                    endpoint.end('commit')
                except Exception:  # noqa: BLE001
                    done[index].update(state='unknown', error='The commit could not be confirmed.')
                    return {'outcome': 'unknown', 'steps': done}
                done[index]['state'] = 'applied'
        if transactional:
            try:
                endpoint.end('commit')
            except Exception:  # noqa: BLE001 - a commit that did not answer may have happened
                for item in done:
                    item.update(state='unknown', error='The commit could not be confirmed.')
                return {'outcome': 'unknown', 'steps': done}
        return {'outcome': 'ok', 'steps': done}
    finally:
        try:
            endpoint.release(cursor)
        except Exception:  # noqa: BLE001
            pass


def receipt(engine: str, target: str, steps: list, ran: dict, safeguards: list, snapshot: dict, started: float, by: str) -> dict:
    return {'id': uuid.uuid4().hex[:12], 'engine': engine, 'target': target, 'by': by, 'started_at': started, 'finished_at': time.time(), 'outcome': ran['outcome'],
            'transactional': engine in TRANSACTIONAL, 'safeguards': safeguards,
            'steps': [{**{k: s[k] for k in ('action', 'kind', 'name', 'path', 'statement', 'destructive')}, **r} for s, r in zip(steps, ran['steps'])],
            'snapshot': snapshot,
            'note': {'ok': 'Every step was applied.',
                     'failed': 'A step failed. ' + ('Nothing was changed: the whole deploy was rolled back.' if engine in TRANSACTIONAL else 'The steps before it were applied and stay applied; the rest did not run.'),
                     'unknown': 'The outcome is unknown. Studio has not retried and will not. Look at the database before doing anything else.'}[ran['outcome']]}


def save_receipt(repo: Path, data: dict) -> str:
    folder = Path(repo) / '.git' / 'robin-deploys'
    folder.mkdir(exist_ok=True)
    name = '%s-%s.json' % (time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(data['started_at'])), data['id'])
    (folder / name).write_text(json.dumps(data, indent=2, sort_keys=True), encoding='utf-8')
    return name


def receipts(repo: Path, limit: int = 50) -> list:
    folder = Path(repo) / '.git' / 'robin-deploys'
    out = []
    for path in sorted(folder.glob('*.json'), reverse=True)[:limit] if folder.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        out.append({k: data.get(k) for k in ('id', 'engine', 'target', 'by', 'started_at', 'outcome', 'note')} | {'steps': len(data.get('steps') or [])})
    return out


def read_receipt(repo: Path, ident: str) -> dict:
    if not re.fullmatch(r'[0-9a-f]{12}', str(ident or '')):
        raise DeployRefused('That receipt is not valid.')
    for path in (Path(repo) / '.git' / 'robin-deploys').glob('*-%s.json' % ident):
        return json.loads(path.read_text(encoding='utf-8'))
    raise DeployRefused('There is no such receipt.')
