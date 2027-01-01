##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""When the work was done, read from Git.

Two series, never mixed:

* **reconstructed**: for each control, the first commit from which all the code its record points at, and all the tests linked to it, have been there without a break.
  It says *code present since*, not *working since*: a later commit can break a screen while every piece of code is still there.
* **recorded**: the figures of each run of the report from the day it began (``results/snapshots.json``), with the number of controls and the rules they were made under, so that a
  correction or a larger scope is not mistaken for lost work.

Only dates, short commit names and totals leave this file. No author, address or commit message does."""

from __future__ import annotations

import random
import re
import statistics
import subprocess
from datetime import datetime
from functools import lru_cache
from typing import Iterable

from status_report import ROOT, settings


def _git(*args: str, given: str | None = None) -> bytes:
    return subprocess.run(['git', '-C', str(ROOT), *args], input=None if given is None else given.encode(), capture_output=True, check=True).stdout


@lru_cache(maxsize=1)
def order() -> dict[str, int]:
    """Commits since the project's own history began, oldest first. Merges only bring in what other commits did, but a date must still come from one line of history, so the first parent is followed."""
    begin = settings()['history']['begins']
    names = _git('rev-list', '--reverse', '--first-parent', '%s^..HEAD' % begin).decode().split()
    return {name: n for n, name in enumerate(names)}


@lru_cache(maxsize=1)
def dates() -> dict[str, int]:
    return {name: int(when) for name, when in (line.split() for line in _git('log', '--first-parent', '--format=%H %ct', '%s^..HEAD' % settings()['history']['begins']).decode().splitlines())}


@lru_cache(maxsize=1)
def changed() -> dict[str, list[str]]:
    """``{file: [commit, ...]}`` for every file of the main line, from one reading of it."""
    out: dict[str, list[str]] = {}
    for part in _git('log', '--first-parent', '-m', '-z', '--name-only', '--no-renames', '--format=%x01%H', '%s^..HEAD' % settings()['history']['begins']).decode('utf-8', 'replace').split('\x01')[1:]:
        commit, *files = (piece.strip('\n') for piece in part.split('\0'))
        for file in files:
            if file:
                out.setdefault(file, []).append(commit)
    return out


def versions(files: Iterable[str]) -> dict[str, list[tuple[str, str]]]:
    """``{file: [(commit, text), ...]}`` oldest first, for every change of each file on the main line; a deleted file has the text ''."""
    wanted: list[tuple[str, str]] = []
    known = order()
    for file in dict.fromkeys(files):
        wanted += [(file, c) for c in sorted(dict.fromkeys(changed().get(file, ())), key=known.__getitem__)]
    out: dict[str, list[tuple[str, str]]] = {}
    raw = _git('cat-file', '--batch', given=''.join('%s:%s\n' % (c, f) for f, c in wanted))
    at = 0
    for file, commit in wanted:
        end = raw.index(b'\n', at)
        head = raw[at:end].decode('utf-8', 'replace')
        at = end + 1
        text = ''
        if not head.endswith(' missing'):
            size = int(head.rsplit(' ', 1)[1])
            text = raw[at:at + size].decode('utf-8', 'replace')
            at += size + 1
        out.setdefault(file, []).append((commit, text))
    return out


def _needs(item: dict) -> list[tuple[str, str]]:
    """The pieces of text that must all be there: the evidence, and the title of each linked test."""
    needs = [(e['file'], e['text']) for e in item.get('evidence', [])]
    for test in item.get('tests', []):
        file, _, title = test.partition('::')
        needs.append((file, 'def %s(' % title if file.endswith('.py') else title))
    return needs


def _holds(text: str, wanted: str) -> bool:
    return wanted in text or wanted in re.sub(r'\\(.)', r'\1', text)


def since(items: Iterable[dict]) -> dict[str, str | None]:
    """``{item id: commit}``: from which commit everything the item needs has been there without a break; ``None`` when it is only in the working copy or has no evidence."""
    items = list(items)
    history = versions(f for i in items for f, _t in _needs(i))
    known, first = order(), {}
    for need in {n for i in items for n in _needs(i)}:
        start = None
        for commit, text in history.get(need[0], []):
            start = (start or commit) if _holds(text, need[1]) else None
        first[need] = start
    out = {}
    for item in items:
        starts = [first[n] for n in _needs(item)]
        out[item['id']] = None if not starts or None in starts else max(starts, key=known.__getitem__)
    return out


def day(commit: str) -> str:
    return datetime.fromtimestamp(dates()[commit]).strftime('%Y-%m-%d')


def active_hours(idle_minutes: int, begin: str | None = None) -> dict[str, float]:
    """``{day: hours}`` of work seen in the commits: the time between neighbours, where a longer pause than ``idle_minutes`` counts as that long and no longer.
    A proxy. It misses work never committed, and several sessions at once count as one."""
    out: dict[str, float] = {}
    times = sorted(int(t) for t in _git('log', '--no-merges', '--format=%ct', '%s^..HEAD' % (begin or settings()['history']['begins'])).decode().split())
    for before, now in zip([times[0] - idle_minutes * 60] + times, times):
        when = datetime.fromtimestamp(now).strftime('%Y-%m-%d')
        out[when] = out.get(when, 0.0) + min(now - before, idle_minutes * 60) / 3600
    return out


# ---- what is recorded from now on -----------------------------------------------------------------------------------------------------------------------------------------------

def snapshot(modules: list[dict], made: dict) -> dict:
    """The figures of this run, with what they were counted from."""
    return {'date': datetime.now().strftime('%Y-%m-%d'), 'commit': made['commit'], 'uncommitted_code': bool(made['uncommitted_code']), 'rules': settings()['rules_version'], 'areas': sum(len(m['areas']) for m in modules),
            'modules': {m['meta']['id']: {'percent': m['percent'], **{k: m['totals'][k] for k in ('accepted', 'working', 'partly', 'missing', 'tested', 'seen')}} for m in modules}}


def keep(entries: list[dict], new: dict) -> list[dict]:
    """One entry for each day, commit and number of work areas; the last run of the day counts. A day on which the report began to cover more keeps both figures."""
    same = lambda e: (e['date'], e['commit'], e.get('areas'))
    return sorted([e for e in entries if same(e) != same(new)] + [new], key=lambda e: e['date'])


# ---- how long the rest may take ---------------------------------------------------------------------------------------------------------------------------------------------------

def effort(module: dict, points: dict[str, int], idle_minutes: int) -> list[tuple[str, float, int]]:
    """``[(commit, hours, points)]`` for the commits that changed the module: the time since the commit before (any commit), capped, and the weight of the controls that were complete from there."""
    begin = settings()['history']['begins']
    own = set(_git('log', '--no-merges', '--format=%H', '%s^..HEAD' % begin, '--', *module['meta']['paths']).decode().split()) | set(points)
    log = sorted((int(t), c) for c, t in (line.split() for line in _git('log', '--no-merges', '--format=%H %ct', '%s^..HEAD' % begin).decode().splitlines()))
    rows, before = [], None
    for now, commit in log:
        hours = min(now - before, idle_minutes * 60) / 3600 if before else idle_minutes / 60
        before = now
        if commit in own:
            rows.append((commit, hours, points.get(commit, 0)))
    return rows


def _quantile(values: list[float], q: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


def _hours_for(rows: list[tuple[str, float, int]], points: int, draws: int = 2000) -> tuple[float, float, float] | None:
    """Low, middle and high hours for so many points, by drawing the past commits again at random (the seed is fixed, so the same history gives the same answer)."""
    if not rows or not sum(r[2] for r in rows):
        return None
    chance, found = random.Random(1), []
    for _ in range(draws):
        drawn = [rows[chance.randrange(len(rows))] for _ in rows]
        done = sum(r[2] for r in drawn)
        if done:
            found.append(points * sum(r[1] for r in drawn) / done)
    return _quantile(found, .1), _quantile(found, .5), _quantile(found, .9)


def forecast(module: dict, starts: dict[str, str | None]) -> dict:
    """What the module's own past says about its missing jobs, and how far that can be trusted.

    ``trusted`` needs all of: 30 commits, a back-test whose range held what really happened, and complexity weights that follow the time taken. Until then the figures are shown as a test of the method."""
    from status_report import items_of, weight_of
    items = [i for a in module['areas'] for i in items_of(a) if 'complexity' in i] + [p for d in module['shared'] for p in d['parts']]
    done = [i for i in items if i['state'] == 'working' and starts.get(i['id'])]
    points: dict[str, int] = {}
    for item in done:
        points[starts[item['id']]] = points.get(starts[item['id']], 0) + weight_of(item)
    left = sum(weight_of(i) for i in items if i['state'] in ('partly', 'missing'))
    rows = effort(module, points, settings()['history']['idle_minutes'])
    half = len(rows) // 2
    guess, actual = _hours_for(rows[:half], sum(r[2] for r in rows[half:])), sum(r[1] for r in rows[half:])
    scored = [r for r in rows if r[2]]
    follows = statistics.correlation([r[1] for r in scored], [r[2] for r in scored], method='ranked') if len(scored) > 2 and len({r[2] for r in scored}) > 1 and len({r[1] for r in scored}) > 1 else None
    held = bool(guess) and guess[0] <= actual <= guess[2]
    span = _hours_for(rows, left)
    return {'points_done': sum(r[2] for r in rows), 'points_left': left, 'commits': len(rows), 'hours_seen': round(sum(r[1] for r in rows), 1),
            'hours_left': [round(v, 1) for v in span] if span else None,
            'back_test': {'guessed': [round(v, 1) for v in guess] if guess else None, 'happened': round(actual, 1), 'held': held},
            'weight_follows_time': None if follows is None else round(follows, 2),
            'trusted': bool(len(rows) >= 30 and held and follows is not None and follows >= .3)}


def read(modules: list[dict]) -> dict:
    """Everything the report takes from Git: ``{module id: {starts, days, areas, forecast}}``."""
    from status_report import items_of, weight_of
    out = {}
    for module in modules:
        groups = [(a, (items_of(a) if module['meta'].get('kind') != 'tools' else a['parts'])) for a in module['areas']]
        extra = [p for d in module['shared'] for p in d['parts']]
        starts = since([i for _a, items in groups for i in items if i['state'] == 'working'] + [i for i in extra if i['state'] == 'working'])
        days: dict[str, dict[str, int]] = {}
        spans = {}
        for area, items in groups:
            here = sorted(day(starts[i['id']]) for i in items if starts.get(i['id']))
            if here:
                spans[area['id']] = (here[0], here[-1])
            for item in items:
                if starts.get(item['id']) and 'complexity' in item:
                    cell = days.setdefault(day(starts[item['id']]), {'controls': 0, 'points': 0})
                    cell['controls'] += 1
                    cell['points'] += weight_of(item)
        out[module['meta']['id']] = {'since': {k: (v and {'commit': v[:9], 'date': day(v)}) for k, v in starts.items()}, 'days': dict(sorted(days.items())), 'spans': spans,
                                     'forecast': forecast(module, starts) if module['meta'].get('paths') else None}
    return out
