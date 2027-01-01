##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""System checks of the Project Manager's systems side (PM-SYS-01; owner direction 2026-12-28).

**Version currency.** For each database asset: its engine and version against the date that version stops being supported, and what that makes it today.

* **PostgreSQL** follows the project's versioning policy already carried for admission (``providers/postgresql/support_policy.py``, an owner decision of 2026-11-08): the final release of
  the major version is its support end.
* **Any other engine** has no support table in Studio, and none is guessed here (PM-SYS-01 marks the sources as *verify*). If the person entered ``Support ends`` on the asset, that date is
  used and the line says it was **entered**; otherwise the asset is **not tracked**, never "fine".
* An asset with no engine or no version reads **unknown**. A PostgreSQL major the table does not know (newer or older than it) reads **unknown** too, and says so.

States, worst first: ``unsupported`` (the end date has passed), ``ending_soon`` (within the warning window, 180 days by default), ``supported``, ``unknown``, ``not_tracked``.

A reminder is posted to the person's attention feed for ``unsupported`` and ``ending_soon`` (one open item per asset, cleared when it is no longer so), exactly as asset expiry is.
Nothing here connects to a database or changes an asset: the version is what the asset holds, as of its last update.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable

from pgadmin.cdeadmin.providers.postgresql import support_policy

DEFAULT_WARN_DAYS = 180
RANK = {'unsupported': 0, 'ending_soon': 1, 'supported': 2, 'unknown': 3, 'not_tracked': 4}


def _date(value) -> date | None:
    try:
        return datetime.strptime(str(value)[:10], '%Y-%m-%d').date() if value else None
    except ValueError:
        return None


def _is_postgres(engine: str) -> bool:
    name = str(engine or '').strip().casefold().replace(' ', '')
    return name in ('postgresql', 'postgres', 'pg')


def assess(values: dict[str, Any], today: date, warn_days: int = DEFAULT_WARN_DAYS) -> dict[str, Any]:
    """The currency of one database from its asset values: ``state``, ``support_ends``, ``source`` (``policy``, ``entered`` or ``none``), ``days`` to the end (negative when past) and a ``note``."""
    engine, version = str(values.get('engine') or '').strip(), str(values.get('engine_version') or '').strip()
    entered = _date(values.get('support_ends'))
    base = {'engine': engine, 'version': version, 'support_ends': None, 'source': 'none', 'days': None, 'note': ''}
    if _is_postgres(engine):
        if not version:
            return {**base, 'state': 'unknown', 'note': 'The asset has no version.'}
        parsed = support_policy.runtime_major_minor(version if '.' in version or not version.isdigit() else version + '.0')
        window = support_policy.SUPPORTED_MAJORS.get(parsed[0]) if parsed else None
        if window is None:
            return {**base, 'state': 'unknown', 'note': 'PostgreSQL %s is not in the support table (read %s).' % (version, support_policy.POLICY_READ_ON.isoformat())}
        end, source = window[1], 'policy'
    elif entered is not None:
        end, source = entered, 'entered'
    else:
        return {**base, 'state': 'not_tracked' if engine else 'unknown', 'note': 'No support end date is held for %s; enter one on the asset.' % engine if engine else 'The asset has no engine.'}
    days = (end - today).days
    state = 'unsupported' if days < 0 else 'ending_soon' if days <= warn_days else 'supported'
    return {**base, 'state': state, 'support_ends': end.isoformat(), 'source': source, 'days': days}


class SystemChecks:
    def __init__(self, registry, clock: Callable[[], date] | None = None, warn_days: int = DEFAULT_WARN_DAYS):
        self.registry = registry
        self._today = clock or date.today
        self.warn_days = warn_days

    def version_currency(self) -> dict[str, Any]:
        """Every database asset with its currency, worst first, and the counts."""
        rows = []
        database = next((t for t in self.registry.list_types() if t['name'] == 'Database'), None)
        if database is not None:
            offset = 0
            while True:
                page = self.registry.list_assets(database['id'], limit=200, offset=offset)
                for asset in page['assets']:
                    rows.append({'id': asset['id'], 'name': asset['name'], **assess(asset['values'], self._today(), self.warn_days), 'as_of': asset['updated_at']})
                offset += 200
                if offset >= page['total']:
                    break
        rows.sort(key=lambda r: (RANK[r['state']], r['days'] if r['days'] is not None else 10 ** 9, r['name'].casefold()))
        counts = {state: sum(1 for r in rows if r['state'] == state) for state in RANK}
        return {'items': rows, 'counts': counts, 'today': self._today().isoformat(), 'warn_days': self.warn_days}

    def post_reminders(self, feed, user_id) -> dict[str, int]:
        """One open attention item for each unsupported or soon-to-be-unsupported database; items of those that are no longer so are cleared."""
        items = [r for r in self.version_currency()['items'] if r['state'] in ('unsupported', 'ending_soon')]
        keys = set()
        for r in items:
            key = 'version:%s' % r['id']
            keys.add(key)
            what = '%s %s' % (r['engine'], r['version'])
            if r['state'] == 'unsupported':
                message = '%s (%s) lost support %d day%s ago' % (r['name'], what, -r['days'], '' if r['days'] == -1 else 's')
            else:
                message = '%s (%s) loses support %s' % (r['name'], what, 'today' if r['days'] == 0 else 'in %d day%s' % (r['days'], '' if r['days'] == 1 else 's'))
            feed.post(user_id, key=key, source='systems', severity='critical' if r['state'] == 'unsupported' else 'warning', message=message[:200], subject={'kind': 'asset', 'id': r['id']},
                      action={'open': 'asset', 'id': r['id']})
        cleared = 0
        for existing in feed.items(user_id, 200):
            if existing['key'].startswith('version:') and not existing.get('cleared_at') and existing['key'] not in keys:
                feed.clear(user_id, existing['key'], 'No longer ending')
                cleared += 1
        return {'posted': len(items), 'cleared': cleared}
