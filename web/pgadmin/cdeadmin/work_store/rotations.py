##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""On-call rotations, overrides, swaps, tiers and escalation (PM-D22, owner direction 2026-12-28).

* **A rotation** has a name, an **ordered list of people**, a **tier** (1 is first line; up to 5), a **shift length** in hours (default 168, one week) and an **anchor**: the
  moment the first shift starts, which also fixes the handover time of day. The person on shift number *k* is the *k* modulo the number of people. Before the anchor, nobody
  is on. Times are UTC and a shift is a fixed number of hours: a rotation does **not** follow daylight saving time (a handover at 09:00 local time moves an hour twice a year).
* **An override** puts a named person on a rotation for a period, whatever the rotation says; the one made last wins where they overlap. A **swap** exchanges two people's
  shifts: it is two overrides, made together or not at all, so neither person is ever left off.
* **Tiers.** ``tiers_at`` says who is on at each tier now: the person of each rotation, the highest-numbered tier's own people only where it has a rotation. A manual shift
  (the rota of ``support.OnCall``) counts as tier 1 and wins over a rotation of tier 1 for its period.
* **An escalation policy** is steps ``{tier, after_minutes}``: how long after an incident started (unresolved and unacknowledged) each tier is reached. ``Escalations.due``
  answers which tiers are due now and who is on at each; ``escalate`` records each tier once (never twice for one incident) and writes it on the incident's timeline.
  Nothing is paged out: Studio has no pager (PM-SCH-02), so this says who should be told and shows it; it never sends.
Records belong to their owner and can be shared at the level of the *rota* kind (``access.py``); changing them needs ``pm.oncall.edit`` at the route.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreError, WorkStoreNotFound
from .support import _Scoped

_TIME = '%Y-%m-%dT%H:%M:%SZ'
MAX_PEOPLE, MAX_TIER, MAX_STEPS, MAX_ROTATIONS = 50, 5, 10, 50


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def _parse(value, name) -> datetime:
    try:
        return datetime.strptime(str(value), _TIME)
    except (TypeError, ValueError):
        raise WorkStoreError('%s is a time like 2026-12-28T09:00:00Z.' % name) from None


def _fmt(moment: datetime) -> str:
    return moment.strftime(_TIME)


def _name(value, label, limit=80) -> str:
    text = ' '.join(str(value or '').split())
    if not text:
        raise WorkStoreError('%s is needed.' % label)
    if len(text) > limit:
        raise WorkStoreError('%s is at most %d characters.' % (label, limit))
    return text


class Rotations(_Scoped):
    kind = 'rota'

    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None, access=None):
        self.store = store or WorkStore()
        self._clock = clock or _now
        self.access = access

    # -- rotations --------------------------------------------------------------------------------------------------
    @staticmethod
    def _present(row) -> dict[str, Any]:
        return {'id': row[0], 'owner_id': row[1], 'name': row[2], 'tier': row[3], 'people': json.loads(row[4]), 'shift_hours': row[5], 'anchor_at': row[6], 'enabled': bool(row[7]),
                'created_at': row[8], 'version': row[9]}

    _COLS = 'id, owner_id, name, tier, people_json, shift_hours, anchor_at, enabled, created_at, version'

    def _people(self, people) -> list[str]:
        names = [_name(p, 'A person') for p in (people or [])]
        if not names:
            raise WorkStoreError('A rotation needs at least one person.')
        if len(names) > MAX_PEOPLE:
            raise WorkStoreError('A rotation has at most %d people.' % MAX_PEOPLE)
        return names

    def add(self, user_id, name, people, *, tier=1, shift_hours=168, anchor_at=None, owner_id=None) -> dict[str, Any]:
        name = _name(name, 'The rotation name')
        people = self._people(people)
        try:
            tier, hours = int(tier), int(shift_hours)
        except (TypeError, ValueError):
            raise WorkStoreError('The tier and the shift length are numbers.') from None
        if not 1 <= tier <= MAX_TIER:
            raise WorkStoreError('A tier is 1 to %d.' % MAX_TIER)
        if not 1 <= hours <= 24 * 31:
            raise WorkStoreError('A shift is 1 hour to 31 days long.')
        anchor = _fmt(_parse(anchor_at or self._clock(), 'The anchor'))
        owner = self._owner_for_write(user_id, owner_id)
        row = (str(uuid7()), owner, name, tier, json.dumps(people), hours, anchor, 1, self._clock(), 1)

        def write(conn):
            if conn.execute('SELECT COUNT(*) FROM oncall_rotation WHERE owner_id = ?', (owner,)).fetchone()[0] >= MAX_ROTATIONS:
                raise WorkStoreError('At most %d rotations.' % MAX_ROTATIONS)
            if conn.execute('SELECT 1 FROM oncall_rotation WHERE owner_id = ? AND UPPER(name) = ?', (owner, name.upper())).fetchone():
                raise WorkStoreError('There is already a rotation called %s.' % name)
            conn.execute(f'INSERT INTO oncall_rotation ({self._COLS}) VALUES ({", ".join("?" * 10)})', row)
        self.store.run(write, write=True)
        return self._present(row)

    def _row(self, conn, user_id, rotation_id, need='view'):
        found = conn.execute(f'SELECT {self._COLS} FROM oncall_rotation WHERE id = ?', (str(rotation_id),)).fetchone()
        if found is None:
            raise WorkStoreNotFound('That rotation was not found.')
        if int(found[1]) != int(user_id):
            if self.access is None:
                raise WorkStoreNotFound('That rotation was not found.')
            self.access.require(user_id, 'rota', '*', found[1], need)
        return found

    def get(self, user_id, rotation_id) -> dict[str, Any]:
        return self._present(self.store.run(lambda c: self._row(c, user_id, rotation_id)))

    def update(self, user_id, rotation_id, *, version, people=None, enabled=None, shift_hours=None, tier=None, name=None) -> dict[str, Any]:
        def write(conn):
            row = self._row(conn, user_id, rotation_id, 'edit')
            if int(version) != row[9]:
                from .store import WorkStoreConflict
                raise WorkStoreConflict('The rotation changed since you read it.')
            sets: dict[str, Any] = {}
            if people is not None:
                sets['people_json'] = json.dumps(self._people(people))
            if enabled is not None:
                sets['enabled'] = 1 if enabled else 0
            if shift_hours is not None:
                hours = int(shift_hours)
                if not 1 <= hours <= 24 * 31:
                    raise WorkStoreError('A shift is 1 hour to 31 days long.')
                sets['shift_hours'] = hours
            if tier is not None:
                if not 1 <= int(tier) <= MAX_TIER:
                    raise WorkStoreError('A tier is 1 to %d.' % MAX_TIER)
                sets['tier'] = int(tier)
            if name is not None:
                sets['name'] = _name(name, 'The rotation name')
            if sets:
                sets['version'] = row[9] + 1
                conn.execute('UPDATE oncall_rotation SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in sets), (*sets.values(), row[0]))
            return str(rotation_id)
        self.store.run(write, write=True)
        return self.get(user_id, rotation_id)

    def remove(self, user_id, rotation_id) -> dict[str, Any]:
        def write(conn):
            self._row(conn, user_id, rotation_id, 'manage')
            conn.execute('DELETE FROM oncall_override WHERE rotation_id = ?', (str(rotation_id),))
            conn.execute('DELETE FROM oncall_rotation WHERE id = ?', (str(rotation_id),))
        self.store.run(write, write=True)
        return {'removed': str(rotation_id)}

    def list(self, user_id) -> list[dict[str, Any]]:
        owners = self._owners(user_id)
        rows = self.store.run(lambda c: c.execute(f'SELECT {self._COLS} FROM oncall_rotation WHERE owner_id IN ({self._marks(owners)}) ORDER BY tier, name', tuple(owners)).fetchall())
        return [self._present(r) for r in rows]

    # -- who is on --------------------------------------------------------------------------------------------------
    @staticmethod
    def _base(rotation, at: datetime):
        """The shift that covers ``at``: (start, end, person), or None before the anchor or with the rotation off."""
        if not rotation['enabled']:
            return None
        anchor, length = _parse(rotation['anchor_at'], 'The anchor'), timedelta(hours=rotation['shift_hours'])
        if at < anchor:
            return None
        k = (at - anchor) // length
        return anchor + k * length, anchor + (k + 1) * length, rotation['people'][k % len(rotation['people'])]

    def _overrides(self, rotation_id, start: str, end: str) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute(
            'SELECT id, person, starts_at, ends_at, kind, reason, created_by, created_at FROM oncall_override WHERE rotation_id = ? AND starts_at < ? AND ends_at > ? ORDER BY created_at, id',
            (str(rotation_id), end, start)).fetchall())
        return [dict(zip(('id', 'person', 'starts_at', 'ends_at', 'kind', 'reason', 'created_by', 'created_at'), r)) for r in rows]

    def who(self, user_id, rotation_id, at=None) -> dict[str, Any]:
        rotation = self.get(user_id, rotation_id)
        moment = _parse(at or self._clock(), 'The time')
        stamp = _fmt(moment)
        for o in reversed(self._overrides(rotation_id, stamp, _fmt(moment + timedelta(seconds=1)))):        # the latest made wins
            if o['starts_at'] <= stamp < o['ends_at']:
                return {'person': o['person'], 'source': o['kind'], 'until': o['ends_at'], 'override_id': o['id'], 'reason': o['reason']}
        base = self._base(rotation, moment)
        if base is None:
            return {'person': None, 'source': 'none', 'until': None}
        return {'person': base[2], 'source': 'rotation', 'until': _fmt(base[1])}

    def timeline(self, user_id, rotation_id, start, end) -> list[dict[str, Any]]:
        """Who is on from ``start`` to ``end``, split wherever the person changes (a shift boundary or an override edge). At most 1,000 segments."""
        rotation = self.get(user_id, rotation_id)
        a, b = _parse(start, 'The start'), _parse(end, 'The end')
        if b <= a:
            raise WorkStoreError('The end is after the start.')
        overrides = self._overrides(rotation_id, _fmt(a), _fmt(b))
        points = {a, b}
        anchor, length = _parse(rotation['anchor_at'], 'The anchor'), timedelta(hours=rotation['shift_hours'])
        if rotation['enabled'] and b > anchor:
            k = max(0, (a - anchor) // length)
            t = anchor + k * length
            while t < b and len(points) < 1000:
                if a < t:
                    points.add(t)
                t += length
        for o in overrides:
            for edge in (_parse(o['starts_at'], 'x'), _parse(o['ends_at'], 'x')):
                if a < edge < b:
                    points.add(edge)
        out: list[dict[str, Any]] = []
        ordered = sorted(points)
        for lo, hi in zip(ordered, ordered[1:]):
            got = self.who(user_id, rotation_id, _fmt(lo))
            if out and out[-1]['person'] == got['person'] and out[-1]['source'] == got['source'] and out[-1]['ends_at'] == _fmt(lo):
                out[-1]['ends_at'] = _fmt(hi)
            else:
                out.append({'starts_at': _fmt(lo), 'ends_at': _fmt(hi), 'person': got['person'], 'source': got['source']})
        return out

    # -- overrides and swaps ----------------------------------------------------------------------------------------
    def override(self, user_id, rotation_id, person, starts_at, ends_at, reason='') -> dict[str, Any]:
        person = _name(person, 'The person')
        a, b = _parse(starts_at, 'The start'), _parse(ends_at, 'The end')
        if b <= a:
            raise WorkStoreError('An override has a start and an end after it.')
        row = {'id': str(uuid7()), 'rotation_id': str(rotation_id), 'person': person, 'starts_at': _fmt(a), 'ends_at': _fmt(b), 'kind': 'override', 'reason': ' '.join(str(reason or '').split())[:300],
               'created_by': int(user_id), 'created_at': self._clock()}

        def write(conn):
            found = self._row(conn, user_id, rotation_id, 'edit')
            row['owner_id'] = found[1]
            conn.execute('INSERT INTO oncall_override (id, owner_id, rotation_id, person, starts_at, ends_at, kind, reason, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                         tuple(row[k] for k in ('id', 'owner_id', 'rotation_id', 'person', 'starts_at', 'ends_at', 'kind', 'reason', 'created_by', 'created_at')))
        self.store.run(write, write=True)
        return row

    def swap(self, user_id, rotation_id, at_a, at_b, reason='') -> list[dict[str, Any]]:
        """Exchange the shift covering ``at_a`` with the one covering ``at_b``: each person takes the other's. Both overrides are made together or neither is."""
        rotation = self.get(user_id, rotation_id)
        shifts = []
        for at in (at_a, at_b):
            moment = _parse(at, 'The time')
            base = self._base(rotation, moment)
            if base is None:
                raise WorkStoreError('Nobody is on the rotation at %s.' % _fmt(moment))
            shifts.append((base[0], base[1], self.who(user_id, rotation_id, _fmt(moment))['person']))
        (s1, e1, p1), (s2, e2, p2) = shifts
        if (s1, e1) == (s2, e2):
            raise WorkStoreError('Choose two different shifts.')
        if p1 == p2:
            raise WorkStoreError('Both shifts are %s\'s; there is nothing to swap.' % p1)
        text = ' '.join(str(reason or '').split())[:260]
        now = self._clock()
        made = [{'id': str(uuid7()), 'person': p2, 'starts_at': _fmt(s1), 'ends_at': _fmt(e1), 'reason': ('Swap with %s. %s' % (p1, text)).strip()},
                {'id': str(uuid7()), 'person': p1, 'starts_at': _fmt(s2), 'ends_at': _fmt(e2), 'reason': ('Swap with %s. %s' % (p2, text)).strip()}]

        def write(conn):
            found = self._row(conn, user_id, rotation_id, 'edit')
            for m in made:
                conn.execute('INSERT INTO oncall_override (id, owner_id, rotation_id, person, starts_at, ends_at, kind, reason, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                             (m['id'], found[1], str(rotation_id), m['person'], m['starts_at'], m['ends_at'], 'swap', m['reason'], int(user_id), now))
        self.store.run(write, write=True)
        return [{**m, 'kind': 'swap', 'rotation_id': str(rotation_id)} for m in made]

    def remove_override(self, user_id, override_id) -> dict[str, Any]:
        def write(conn):
            found = conn.execute('SELECT rotation_id, kind FROM oncall_override WHERE id = ?', (str(override_id),)).fetchone()
            if found is None:
                raise WorkStoreNotFound('That override was not found.')
            self._row(conn, user_id, found[0], 'edit')
            if found[1] == 'swap':
                raise WorkStoreError('A swap is two overrides; undo it by swapping the same shifts again.')
            conn.execute('DELETE FROM oncall_override WHERE id = ?', (str(override_id),))
        self.store.run(write, write=True)
        return {'removed': str(override_id)}

    def overrides(self, user_id, rotation_id, since=None) -> list[dict[str, Any]]:
        self.get(user_id, rotation_id)
        rows = self.store.run(lambda c: c.execute(
            'SELECT id, person, starts_at, ends_at, kind, reason, created_by, created_at FROM oncall_override WHERE rotation_id = ? AND ends_at >= ? ORDER BY starts_at, created_at',
            (str(rotation_id), since or self._clock())).fetchall())
        return [dict(zip(('id', 'person', 'starts_at', 'ends_at', 'kind', 'reason', 'created_by', 'created_at'), r)) for r in rows]

    # -- tiers ------------------------------------------------------------------------------------------------------
    def tiers_at(self, user_id, at=None, manual: dict | None = None) -> list[dict[str, Any]]:
        """Who is on at each tier now. ``manual`` is the person of a manual shift (tier 1), which wins over a tier 1 rotation."""
        moment = at or self._clock()
        by_tier: dict[int, dict[str, Any]] = {}
        for rotation in self.list(user_id):
            if not rotation['enabled']:
                continue
            got = self.who(user_id, rotation['id'], moment)
            if got['person'] is None or rotation['tier'] in by_tier:
                continue
            by_tier[rotation['tier']] = {'tier': rotation['tier'], 'person': got['person'], 'source': got['source'], 'rotation': rotation['name'], 'until': got['until']}
        if manual and manual.get('person'):
            by_tier[1] = {'tier': 1, 'person': manual['person'], 'source': 'manual', 'rotation': '', 'until': manual.get('until')}
        return [by_tier[t] for t in sorted(by_tier)]


class Escalations(_Scoped):
    kind = 'rota'

    def __init__(self, store: WorkStore | None = None, rotations: Rotations | None = None, clock: Callable[[], str] | None = None, access=None, note: Callable[..., Any] | None = None,
                 manual: Callable[[Any, str], dict] | None = None):
        """``note(user_id, incident_id, text)`` writes the escalation on the incident's timeline. ``manual(user_id, at)`` is the manual shift now (``OnCall.now``)."""
        self.store = store or WorkStore()
        self.rotations = rotations or Rotations(self.store, clock, access)
        self._clock = clock or _now
        self.access = access
        self._note = note
        self._manual = manual

    @staticmethod
    def _steps(steps) -> list[dict[str, int]]:
        out = []
        for step in steps or []:
            try:
                tier, after = int(step['tier']), int(step['after_minutes'])
            except (KeyError, TypeError, ValueError):
                raise WorkStoreError('A step has a tier and the minutes after which it is reached.') from None
            if not 1 <= tier <= MAX_TIER or not 0 <= after <= 60 * 24 * 7:
                raise WorkStoreError('A step is tier 1 to %d, reached 0 minutes to 7 days after the incident started.' % MAX_TIER)
            out.append({'tier': tier, 'after_minutes': after})
        if not out:
            raise WorkStoreError('A policy needs at least one step.')
        if len(out) > MAX_STEPS:
            raise WorkStoreError('A policy has at most %d steps.' % MAX_STEPS)
        if len({s['tier'] for s in out}) != len(out):
            raise WorkStoreError('Each tier appears once in a policy.')
        return sorted(out, key=lambda s: (s['after_minutes'], s['tier']))

    def add_policy(self, user_id, name, steps, *, default=False, owner_id=None) -> dict[str, Any]:
        name, steps = _name(name, 'The policy name'), self._steps(steps)
        owner = self._owner_for_write(user_id, owner_id)
        row = (str(uuid7()), owner, name, json.dumps(steps), 1 if default else 0, self._clock(), 1)

        def write(conn):
            if conn.execute('SELECT 1 FROM escalation_policy WHERE owner_id = ? AND UPPER(name) = ?', (owner, name.upper())).fetchone():
                raise WorkStoreError('There is already a policy called %s.' % name)
            first = not conn.execute('SELECT 1 FROM escalation_policy WHERE owner_id = ? ROWS 1', (owner,)).fetchone()
            if default or first:
                conn.execute('UPDATE escalation_policy SET is_default = 0 WHERE owner_id = ?', (owner,))
            conn.execute('INSERT INTO escalation_policy (id, owner_id, name, steps_json, is_default, created_at, version) VALUES (?, ?, ?, ?, ?, ?, ?)',
                         (*row[:4], 1 if (default or first) else 0, *row[5:]))
        self.store.run(write, write=True)
        return next(p for p in self.policies(user_id) if p['id'] == row[0])

    def policies(self, user_id) -> list[dict[str, Any]]:
        owners = self._owners(user_id)
        rows = self.store.run(lambda c: c.execute(
            f'SELECT id, owner_id, name, steps_json, is_default, created_at, version FROM escalation_policy WHERE owner_id IN ({self._marks(owners)}) ORDER BY name', tuple(owners)).fetchall())
        return [{'id': r[0], 'owner_id': r[1], 'name': r[2], 'steps': json.loads(r[3]), 'default': bool(r[4]), 'created_at': r[5], 'version': r[6]} for r in rows]

    def remove_policy(self, user_id, policy_id) -> dict[str, Any]:
        def write(conn):
            found = conn.execute('SELECT owner_id FROM escalation_policy WHERE id = ?', (str(policy_id),)).fetchone()
            if found is None:
                raise WorkStoreNotFound('That policy was not found.')
            self._owner_for_write(user_id, found[0])
            conn.execute('DELETE FROM escalation_policy WHERE id = ?', (str(policy_id),))
        self.store.run(write, write=True)
        return {'removed': str(policy_id)}

    def _policy(self, user_id, policy_id=None) -> dict[str, Any]:
        found = [p for p in self.policies(user_id) if (p['id'] == str(policy_id) if policy_id else p['default'])]
        if not found:
            raise WorkStoreNotFound('That escalation policy was not found.' if policy_id else 'There is no default escalation policy. Add one.')
        return found[0]

    def due(self, user_id, started_at, *, at=None, policy_id=None) -> list[dict[str, Any]]:
        """The tiers that should have been told by ``at`` for an incident that started at ``started_at``, each with who is on at that tier now (None: nobody is)."""
        policy = self._policy(user_id, policy_id)
        now = _parse(at or self._clock(), 'The time')
        began = _parse(started_at, 'The start')
        manual = self._manual(user_id, _fmt(now)) if self._manual else None
        on = {t['tier']: t for t in self.rotations.tiers_at(user_id, _fmt(now), manual)}
        out = []
        for step in policy['steps']:
            if now >= began + timedelta(minutes=step['after_minutes']):
                who = on.get(step['tier'])
                out.append({'tier': step['tier'], 'after_minutes': step['after_minutes'], 'reached_at': _fmt(began + timedelta(minutes=step['after_minutes'])), 'person': who['person'] if who else None,
                            'policy': policy['name'], 'policy_id': policy['id']})
        return out

    def escalate(self, user_id, incident_id, started_at, *, at=None, policy_id=None) -> list[dict[str, Any]]:
        """Record each due tier once for the incident and write it on the timeline. Returns only the tiers newly reached. Nothing is sent."""
        fresh = []
        for step in self.due(user_id, started_at, at=at, policy_id=policy_id):
            def write(conn, step=step):
                if conn.execute('SELECT 1 FROM escalation_event WHERE incident_id = ? AND tier = ?', (str(incident_id), step['tier'])).fetchone():
                    return False
                conn.execute('INSERT INTO escalation_event (incident_id, tier, policy_id, escalated_at, person) VALUES (?, ?, ?, ?, ?)',
                             (str(incident_id), step['tier'], step['policy_id'], at or self._clock(), step['person'] or ''))
                return True
            if self.store.run(write, write=True):
                fresh.append(step)
                if self._note is not None:
                    text = 'Escalated to tier %d: %s (%s, after %d min).' % (step['tier'], step['person'] or 'nobody is on at that tier', step['policy'], step['after_minutes'])
                    try:
                        self._note(user_id, incident_id, text)
                    except Exception:  # noqa: BLE001 - the record of the escalation stands even if the timeline could not be written
                        pass
        return fresh

    def history(self, incident_id) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute('SELECT tier, policy_id, escalated_at, person FROM escalation_event WHERE incident_id = ? ORDER BY tier', (str(incident_id),)).fetchall())
        return [{'tier': r[0], 'policy_id': r[1], 'escalated_at': r[2], 'person': r[3]} for r in rows]
