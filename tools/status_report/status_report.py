##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The status report: records in, stages and pages out (docs/STATUS_REPORT.md).

A record lists the accepted controls and dialogs of one work area. For each it says what a person or an AI auditor found in the code, where (a file and a piece of its text),
and which tests prove it. Everything else here is arithmetic on those records:

* a control has four elements: its button is in its place, can be clicked, does its job, and shows its own icon. Its percentage is the elements that are done;
* the record says whether a control does its job, and only while the code it points at is still there. The other three are read from the program's own bar code (``bars.mjs``);
* every level is the average of the line items one level down, weighted by size and complexity: a control or dialog part has the weight of its complexity (settings.json), and a group,
  dialog or work area weighs the sum of what is in it. A shared dialog is recorded once and is a line item in every work area that uses it;
* proposals are counted apart;
* automation can lower a stage and never raise one: Staged and Complete exist only as recorded reviews, and a review stops counting when the code it covered changes;
* a skipped or missing test is not a pass.

Commands (from the repository root):

    python tools/status_report/status_report.py check                              the records are valid and their evidence still exists
    python tools/status_report/status_report.py collect --jest J.json --junit P.xml   keep the outcome of every linked test
    python tools/status_report/status_report.py reaudit AREA                       accept the present code as the audited code, after reading it again
    python tools/status_report/status_report.py build --out DIR                    write the diagrams and pages
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STATES = ('working', 'partly', 'missing', 'proposed')
ELEMENTS = (('placed', 'In its place'), ('clickable', 'Can be clicked'), ('works', 'Does its job'), ('icon', 'Own icon'))
JS_TESTS = 'web/regression/javascript/'
PY_TESTS = 'tools/tests/'
# Terms that may not appear in a public record: one pattern per line in a file kept OUTSIDE the repository, because naming them here would publish them.
HELD_BACK_FILE = 'SR_HELD_BACK'
_PY_BLOCK_LINES = 90


class RecordError(ValueError):
    """A record that cannot be used; the message names the record and what is wrong with it."""


# ---- reading ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def settings() -> dict:
    return json.loads((HERE / 'settings.json').read_text(encoding='utf-8'))


def load_areas(module: str) -> list[dict]:
    folder = HERE / 'records' / module
    areas = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(folder.glob('*.json'))]
    return sorted(areas, key=lambda a: a['order'])


def is_tools(module: str) -> bool:
    """A module of tools that the work areas share. A tool has parts and no icon bar of its own, so each part is judged on its job alone, as the parts of a dialog are."""
    return next((m.get('kind') == 'tools' for m in settings()['modules'] if m['id'] == module), False)


def load_shared() -> dict[str, dict]:
    """The dialogs that more than one work area uses, each recorded once."""
    return {d['id']: d for d in (json.loads(p.read_text(encoding='utf-8')) for p in sorted((HERE / 'records' / 'shared').glob('*.json')))}


def recorded(module: str) -> list[dict]:
    """Every record of a module, with each shared dialog it uses as a record of its own."""
    if is_tools(module):
        return [{'id': tool['id'], 'controls': [], 'dialogs': [tool]} for tool in load_areas(module)]
    areas, shared = load_areas(module), load_shared()
    used = dict.fromkeys(u['dialog'] for a in areas for u in a.get('uses', []))
    return areas + [{'id': 'shared/%s' % d, 'controls': [], 'dialogs': [shared[d]]} for d in used if d in shared]


def items_of(record: dict) -> list[dict]:
    """Everything in a record that carries a state, evidence or tests."""
    return record['controls'] + [p for d in record.get('dialogs', []) for p in d['parts']] + record.get('uses', [])


def load_results(module: str) -> dict:
    path = HERE / 'results' / ('%s.json' % module)
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {'tests': {}}


@lru_cache(maxsize=256)
def _source(file: str) -> str | None:
    path = ROOT / file
    return path.read_text(encoding='utf-8') if path.is_file() else None


# ---- evidence --------------------------------------------------------------------------------------------------------------------------------------------------------------

def evidence_text(file: str, text: str) -> str | None:
    """The code a record points at: every line holding ``text``; for a Python route or function, the block it opens. ``None`` when it is gone."""
    source = _source(file)
    if source is None or text not in source:
        return None
    lines = source.split('\n')
    hits = [i for i, line in enumerate(lines) if text in line]
    if not file.endswith('.py') or not hits:
        return '\n'.join(lines[i].strip() for i in hits) if hits else text
    start = hits[0]
    is_route = '.route(' in lines[start]
    indent = len(lines[start]) - len(lines[start].lstrip())
    block, opened = [lines[start]], not is_route
    for line in lines[start + 1:start + _PY_BLOCK_LINES]:
        depth = len(line) - len(line.lstrip())
        if line.strip() and depth <= indent:
            if opened:
                break
            opened = line.lstrip().startswith(('def ', 'async def '))
        block.append(line)
    return '\n'.join(part.rstrip() for part in block).rstrip()


def evidence_hash(file: str, text: str) -> str | None:
    found = evidence_text(file, text)
    return None if found is None else hashlib.sha256(found.encode('utf-8')).hexdigest()[:16]


def evidence_state(item: dict) -> str:
    """``same`` as audited, ``changed`` since the audit, or ``lost`` (the text is no longer in the file)."""
    now = evidence_hash(item['file'], item['text'])
    return 'lost' if now is None else 'same' if now == item.get('hash') else 'changed'


# ---- what the program shows ----------------------------------------------------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def shown() -> dict:
    """Every button on every bar, as the program's own code builds it, and the icon catalogue (``bars.mjs``)."""
    done = subprocess.run(['node', str(HERE / 'bars.mjs')], capture_output=True, text=True, check=False, timeout=60)
    if done.returncode:
        raise RecordError('The bars could not be read from the program: %s' % done.stderr.strip()[-600:])
    return json.loads(done.stdout)


def button_of(control: dict, area: dict, program: dict) -> dict | None:
    """The button that stands for a control on its own work area's bar: named in the record (``button``: bar, group, label), or the same group and label, or a label that is
    there once and means one control. A button on another area's bar or on Home is not this area's button.
    ``button`` false says that the button of that name does something else."""
    if control.get('button') is False:
        return None
    if control.get('button'):
        bar, group, label = control['button']
        return next((b for b in program['bars'].get(bar, []) if (b['group'], b['label']) == (group, label)), None)
    buttons = [b for bar in area.get('bars', []) for b in program['bars'][bar]]
    exact = [b for b in buttons if (b['group'], b['label']) == (control['group'], control['label'])]
    if exact:
        return exact[0]
    alike = [b for b in buttons if b['label'] == control['label']]
    meant = [c for c in area['controls'] if c['label'] == control['label'] and c['state'] != 'proposed']
    return alike[0] if len(alike) == 1 and len(meant) == 1 else None


def unrecorded(area: dict, program: dict) -> list[str]:
    """Buttons the program shows on this work area's bars that no record speaks of: something was added, and the audit has not caught up. ``other_buttons`` names those that only lead somewhere."""
    known = {(b['group'], b['label']) for b in (button_of(c, area, program) for c in area['controls']) if b}
    there = dict.fromkeys((b['group'], b['label']) for bar in area.get('bars', []) for b in program['bars'].get(bar, []))
    return ['%s, %s' % key for key in there if key not in known and key[1] not in area.get('other_buttons', {})]


def own_icon(label: str, program: dict, module: str = 'data_developer') -> str | None:
    """The drawing made for a control: the one named after it, or the one its module's Home bar chose by hand for the same label."""
    slug = re.sub(r'[^a-z0-9]+', '_', label.lower()).strip('_')
    key = slug if slug in program['drawings'] else program['home'].get(module, {}).get(label)
    return key if key in program['drawings'] else None


def _icon_is_its_own(button: dict, drawing: str | None, program: dict) -> bool:
    """The button shows the drawing made for it. An icon from the older set (``action.commit``) has no name to compare, so it counts when no button with another label shows it."""
    if button['icon'] == drawing:
        return bool(drawing)
    return '.' in button['icon'] and len(_labels_by_icon(program)[button['icon']]) == 1


def _labels_by_icon(program: dict) -> dict[str, set]:
    if 'by_icon' not in program:
        found: dict[str, set] = {}
        for bar in program['bars'].values():
            for button in bar:
                found.setdefault(button['icon'], set()).add(button['label'].rstrip('…'))
        program['by_icon'] = found
    return program['by_icon']


def with_elements(control: dict, area: dict, program: dict) -> dict:
    """A judged control with its four elements and its score. A job that is only partly done is not done; the note says what is missing."""
    if area.get('no_bar'):
        return {**control, 'drawing': None}      # by design it has no icon bar, so only the job counts, as in a dialog
    button, drawing = button_of(control, area, program), own_icon(control['label'], program, area.get('module', 'data_developer'))
    clickable = bool(button and button['enabled'])
    done = {'placed': bool(button), 'clickable': clickable, 'works': control['state'] == 'working' and (not clickable or button['linked']),
            'icon': bool(button and _icon_is_its_own(button, drawing, program))}
    return {**control, 'elements': done, 'drawing': drawing, 'score': Fraction(sum(done.values()), len(ELEMENTS))}


# ---- stages ----------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_state(test_id: str, results: dict) -> str:
    return results.get('tests', {}).get(test_id, 'not run')


def judge(item: dict, results: dict) -> dict:
    """One control (or dialog part): the state that counts, whether tests prove it, and what a reader should know."""
    evidence = [dict(e, state=evidence_state(e)) for e in item.get('evidence', [])]
    lost = any(e['state'] == 'lost' for e in evidence)
    state = 'missing' if lost and item['state'] == 'working' else item['state']
    if state == 'working' and item.get('seen', {}).get('result') == 'failed':
        state = 'partly'      # it failed when somebody used it, whatever its tests say
    proof = {}
    for side in ('screen', 'host'):
        needed = any(e['side'] == side for e in evidence)
        states = [test_state(t, results) for t in item.get('tests', []) if t.startswith(JS_TESTS if side == 'screen' else PY_TESTS)]
        proof[side] = ('n/a' if not needed else 'no test' if not states else 'failed' if 'failed' in states
                       else 'skipped' if 'skipped' in states else 'not run' if 'not run' in states else 'passed')
    tested = state == 'working' and 'passed' in proof.values() and all(v in ('passed', 'n/a') for v in proof.values())
    return {**item, 'state': state, 'audited_state': item['state'], 'evidence': evidence, 'lost': lost,
            'changed': any(e['state'] == 'changed' for e in evidence), 'proof': proof, 'tested': tested, 'score': Fraction(state == 'working')}


def count(items: Iterable[dict]) -> dict:
    items = list(items)
    accepted = [i for i in items if i['state'] != 'proposed']
    working = [i for i in accepted if i['state'] == 'working']
    return {'accepted': len(accepted), 'working': len(working), 'tested': sum(i['tested'] for i in working), 'partly': sum(i['state'] == 'partly' for i in accepted),
            'missing': sum(i['state'] == 'missing' for i in accepted), 'seen': sum(i['state'] == 'working' and i.get('seen', {}).get('result') == 'worked' for i in accepted), 'proposed': len(items) - len(accepted), 'changed': sum(i['changed'] for i in accepted),
            'on_a_bar': sum('elements' in i for i in accepted), 'elements': {key: sum(i['elements'][key] for i in accepted if 'elements' in i) for key, _name in ELEMENTS}}


def weight_of(item: dict) -> int:
    return _weights()[item['complexity']]


@lru_cache(maxsize=1)
def _weights() -> dict[str, int]:
    return {c['id']: c['weight'] for c in settings()['complexity']}


def average(weighted: Iterable[tuple[Fraction, int]]) -> Fraction:
    """The weighted average of ``(score, weight)`` pairs."""
    weighted = list(weighted)
    whole = sum(weight for _score, weight in weighted)
    return sum((score * weight for score, weight in weighted), Fraction(0)) / whole if whole else Fraction(0)


def percent(score: Fraction) -> int:
    """Rounded down, so 100 % always means all of it. Averages are kept exact until here."""
    return int(100 * score)


def fingerprint(items: Iterable[dict]) -> str:
    """What a review covered: the audited states and the code as it is now. A different fingerprint later means the review no longer covers the code."""
    parts = sorted('%s|%s|%s' % (i['id'], i.get('audited_state', i['state']) + ''.join('+' if done else '-' for done in i.get('elements', {}).values()),
                                 ','.join(str(evidence_hash(e['file'], e['text'])) for e in i.get('evidence', []))) for i in items)
    return hashlib.sha256('\n'.join(parts).encode('utf-8')).hexdigest()[:16]


def _reviewed(stage: str, items: list[dict], record: dict) -> tuple[str, str]:
    """A recorded review lifts Tested to Staged or Complete, and only for the code it covered."""
    note = ''
    if stage == 'tested':
        now = fingerprint(items)
        for wanted in ('complete', 'staged'):
            reviews = [r for r in record.get('reviews', []) if r['stage'] == wanted]
            if reviews and reviews[-1]['fingerprint'] == now:
                return wanted, ''
            if reviews:
                note = 're-review needed: the code changed after the %s review of %s' % (wanted, reviews[-1]['date'])
    return stage, note


def _graded(weighted: list[tuple[Fraction, int]], started: bool, proven: bool) -> dict:
    score = average(weighted)
    stage = 'proposed' if not weighted else ('tested' if proven else 'partial') if score == 1 else 'partial' if score or started else 'planned'
    return {'stage': stage, 'score': score, 'percent': percent(score), 'weight': sum(weight for _score, weight in weighted)}


def grade_dialog(dialog: dict, results: dict) -> dict:
    parts = [judge(p, results) for p in dialog['parts']]
    totals = count(parts)
    graded = _graded([(p['score'], weight_of(p)) for p in parts if p['state'] != 'proposed'], bool(totals['partly']), totals['tested'] == totals['accepted'])
    stage, note = _reviewed(graded['stage'], parts, dialog)
    return {**dialog, 'parts': parts, 'totals': totals, **graded, 'stage': stage, 'review_note': note}


def grade_area(area: dict, results: dict, program: dict, shared: dict[str, dict]) -> dict:
    """A work area: its groups and dialogs are its line items, and its score is their weighted average. ``shared`` holds graded dialogs; one that cannot be reached from here counts nothing."""
    controls = [with_elements(judge(c, results), area, program) for c in area['controls']]
    grouped: dict[tuple, list] = {}
    for control in controls:
        if control['state'] != 'proposed':
            grouped.setdefault((control['tab'], control['group']), []).append(control)
    names = [group for _tab, group in grouped]
    lines = []
    for (tab, group), items in grouped.items():
        score = average((i['score'], weight_of(i)) for i in items)
        title = group if names.count(group) == 1 else '%s %s' % (tab, group)
        lines.append({'kind': 'group', 'id': re.sub(r'[^a-z0-9]+', '-', ('%s %s' % (tab, group)).lower()), 'tab': tab, 'group': group, 'title': title, 'items': items, 'size': len(items), 'weight': sum(weight_of(i) for i in items),
                      'score': score, 'percent': percent(score)})
    dialogs = [grade_dialog(d, results) for d in area.get('dialogs', [])]
    lines += [{'kind': 'dialog', 'id': d['id'], 'title': d['title'], 'size': d['totals']['accepted'], 'weight': d['weight'], 'score': d['score'], 'percent': d['percent']} for d in dialogs if d['totals']['accepted']]
    uses = []
    for use in (judge(u, results) for u in area.get('uses', [])):
        dialog = shared[use['dialog']]
        score = dialog['score'] * use['score']
        uses.append({**use, 'shared': dialog, 'score': score})
        lines.append({'kind': 'shared', 'id': dialog['id'], 'title': dialog['title'], 'size': dialog['totals']['accepted'], 'weight': dialog['weight'], 'score': score, 'percent': percent(score)})
    totals = count(controls)
    reached = ('tested', 'staged', 'complete')
    proven = totals['tested'] == totals['accepted'] and all(d['stage'] in reached for d in dialogs + [u['shared'] for u in uses])
    graded = _graded([(line['score'], line['weight']) for line in lines], bool(totals['partly']), proven)
    covered = controls + [p for d in dialogs + [u['shared'] for u in uses] for p in d['parts']]
    stage, note = _reviewed(graded['stage'], covered, area)
    if area.get('blocked') and stage in ('planned', 'partial'):
        stage = 'blocked'
    return {**area, 'unrecorded': unrecorded(area, program), 'controls': controls, 'dialogs': dialogs, 'uses': uses, 'lines': lines, 'totals': totals, **graded, 'stage': stage, 'review_note': note}


def grade_module(areas: list[dict]) -> dict:
    """A module: the weighted average of its work areas, at the lowest stage they have all reached."""
    areas = [a for a in areas if a['stage'] != 'proposed']
    order = ('tested', 'staged', 'complete')
    graded = _graded([(a['score'], a['weight']) for a in areas], any(a['stage'] == 'partial' for a in areas), all(a['stage'] in order for a in areas))
    if graded['stage'] == 'tested':
        graded['stage'] = min((a['stage'] for a in areas), key=order.index)
    return {**graded, 'totals': count(c for a in areas for c in a['controls']), 'review_note': ''}


def requirements(spec_file: str, pattern: str) -> list[tuple[str, str]]:
    """The requirement ids that open a table row in the module's specification, with the text beside them."""
    found: dict[str, str] = {}
    for line in (_source(spec_file) or '').split('\n'):
        row = re.match(r'\|\s*\**(%s)\**\s*\|\s*([^|]*)\|' % pattern, line)
        if row and row.group(1) not in found:
            found[row.group(1)] = re.sub(r'[*`]', '', row.group(2)).strip()
    return sorted(found.items())


def assess(module: str, areas: list[dict] | None = None, results: dict | None = None, program: dict | None = None) -> dict:
    """The whole module, judged: what every page and diagram is drawn from."""
    meta = next(m for m in settings()['modules'] if m['id'] == module)
    areas = load_areas(module) if areas is None else areas
    results = load_results(module) if results is None else results
    flows = flows_of(module)
    photographed = photographs_of(module)
    areas = [{**a, 'screens': [{**x, 'date': photographed.get(x['file'], x['date'])} for x in a['screens']]} if 'screens' in a else a for a in areas]
    areas = [{**a, 'controls': [with_flow(c, flows) for c in a['controls']]} if 'controls' in a else a for a in areas]
    if meta.get('kind') == 'tools':
        tools = [{**tool, 'controls': tool['parts']} for tool in (grade_dialog(a, results) for a in areas)]
        named = {p.get('requirement') for tool in tools for p in tool['parts']}
        return {'meta': meta, 'areas': tools, 'results': results, 'shared': [], **grade_module(tools), 'dialogs': [],
                'unlisted_requirements': [r for r in requirements(meta['spec'], meta['requirement_pattern']) if r[0] not in named]}
    program = shown() if program is None else program
    used = dict.fromkeys(u['dialog'] for a in areas for u in a.get('uses', []))
    shared = {key: grade_dialog(dialog, results) for key, dialog in load_shared().items() if key in used}
    out = [grade_area(area, results, program, shared) for area in areas]
    dialogs = [d for a in out for d in a['dialogs']] + list(shared.values())
    controls = [c for a in out for c in a['controls']]
    named = {c['requirement'] for c in controls if c.get('requirement')}
    specified = requirements(meta['spec'], meta['requirement_pattern'])
    return {'meta': meta, 'areas': out, 'results': results, 'program': program, 'shared': list(shared.values()), **grade_module(out),
            'dialogs': dialogs,
            'unlisted_requirements': [r for r in specified if r[0] not in named and not re.fullmatch(meta.get('decision_pattern', '-'), r[0])]}


# ---- checking --------------------------------------------------------------------------------------------------------------------------------------------------------------

def flows_of(module: str) -> dict:
    """What the last run of the browser script found: ``{control id: (worked?, flow, date, engine)}``. A control in several flows takes its worst."""
    path = HERE / 'results' / 'browser' / ('%s.json' % module)
    if not path.is_file():
        return {}
    data, out = json.loads(path.read_text(encoding='utf-8')), {}
    for name, flow in data['flows'].items():
        for control in flow['controls']:
            if control not in out or out[control][0]:
                out[control] = (flow['result'] == 'worked', name, data['date'], data['engine'])
    return out


def photographs_of(module: str) -> dict[str, str]:
    """``{file: date}`` of the pictures the browser script took last."""
    path = HERE / 'results' / 'browser' / ('%s.json' % module)
    data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    return {file: data['date'] for file in data.get('photographs', [])}


def with_flow(item: dict, flows: dict) -> dict:
    """The record with what the browser script saw last. A flow that stopped takes "seen working" away, no more: the script itself may be out of date. It never turns a recorded failure into a success."""
    if item['id'] not in flows:
        return item
    worked, _name, date, engine = flows[item['id']]
    seen = item.get('seen')
    if seen and seen['result'] == 'failed':
        return item if worked else {**item, 'seen': {**seen, 'date': date}}
    return {**item, 'seen': {**(seen or {}), 'result': 'worked', 'date': date, 'engine': engine}} if worked else {k: v for k, v in item.items() if k != 'seen'}


def flow_notices(module: str) -> tuple[list[str], list[str]]:
    flows, items = flows_of(module), {i['id']: i for r in recorded(module) for i in items_of(r)}
    errors = ['the browser flow "%s" names "%s", which has no record' % (v[1], c) for c, v in flows.items() if c not in items]
    notices = []
    for control, (worked, name, _date, _engine) in flows.items():
        failed = items.get(control, {}).get('seen', {}).get('result') == 'failed'
        if worked == failed and control in items:
            notices.append('%s: the browser flow "%s" %s; read it again' % (control, name, 'works now, but the record says it failed' if worked else 'stopped, but the record does not say it fails'))
    return errors, notices


def _known_tests(file: str) -> set[str]:
    source = _source(file) or ''
    if file.endswith('.py'):
        return set(re.findall(r'^\s*(?:async )?def (test_\w+)', source, re.M))
    return {re.sub(r'\\(.)', r'\1', m.group(2)) for m in re.finditer(r"^\s*(?:it|test)\((['\"`])((?:\\.|(?!\1).)*)\1\s*,", source, re.M)}


def problems(module: str) -> tuple[list[str], list[str]]:
    """``(errors, notices)``. An error makes the report untrue or unpublishable; a notice asks for the code to be read again."""
    errors, notices = [], []
    if held_back() is None:
        notices.append('held-back terms were not checked: %s is not set' % HELD_BACK_FILE)
    wrong, stopped = flow_notices(module)
    errors += wrong
    notices += stopped
    for area in recorded(module):
        found = record_problems(module, area)
        errors += found[0]
        notices += found[1]
    return errors, notices


def record_problems(module: str, area: dict) -> tuple[list[str], list[str]]:
    """The same for one record."""
    config, private = settings(), held_back()
    errors, notices, seen = [], [], set()
    where = '%s/%s' % (module, area['id'])
    if private and private.search(json.dumps(area, ensure_ascii=False)):
        errors.append('%s: names something that is held back from public records' % where)
    for bar in area.get('bars', []):
        if bar not in shown()['bars']:
            errors.append('%s: the program has no bar "%s"' % (where, bar))
    notices += ['%s: the program has a button that is not in the record: %s' % (where, button) for button in unrecorded(area, shown())]
    known = {a['title'] for a in load_areas(module)} | {m['title'] for m in config.get('modules', [])}
    errors += ['%s: it depends on "%s", which is not the name of a work area here or of a module' % (where, need['on']) for need in area.get('depends_on', []) if need['on'] not in known]
    groups = [('control', area['controls'])] + [('dialog "%s" part' % d['title'], d['parts']) for d in area.get('dialogs', [])]
    for use in area.get('uses', []):
        if use['dialog'] not in load_shared():
            errors.append('%s: there is no shared dialog "%s"' % (where, use['dialog']))
    groups.append(('use of a shared dialog', area.get('uses', [])))
    for kind, items in groups:
        for item in items:
            name = '%s: %s "%s"' % (where, kind, item['label'])
            key = (where, kind, item['id'])
            if key in seen:
                errors.append('%s: the id %s is used twice' % (name, item['id']))
            seen.add(key)
            if kind == 'control' and item.get('button') and button_of(item, area, shown()) is None:
                errors.append('%s: the button %s is not on that bar' % (name, item['button']))
            if item['state'] not in STATES:
                errors.append('%s: unknown state %s' % (name, item['state']))
            if item['state'] != 'proposed' and kind != 'use of a shared dialog' and item.get('complexity') not in _weights():
                errors.append('%s: has no complexity, so it cannot be weighed' % name)
            if item['state'] == 'working' and not item.get('evidence'):
                errors.append('%s: says working and points at no code' % name)
            if item['state'] == 'working' and item.get('complexity') != 'simple' and kind != 'use of a shared dialog' and not item.get('client_only') and not any(e['side'] == 'host' for e in item.get('evidence', [])):
                errors.append('%s: does more than one step, points at no host code, and client_only does not say why none is needed' % name)
            if item['state'] in ('partly', 'missing') and not item.get('note'):
                errors.append('%s: is not working and does not say what is missing' % name)
            used = item.get('seen')
            if used is not None and (used.get('result') not in ('worked', 'failed') or not re.fullmatch(r'\d{4}-\d\d-\d\d', used.get('date', '')) or not used.get('engine')):
                errors.append('%s: what was seen needs a result (worked or failed), a date and an engine' % name)
            for evidence in item.get('evidence', []):
                state = evidence_state(evidence)
                if state == 'lost':
                    errors.append('%s: "%s" is no longer in %s; read the code again' % (name, evidence['text'], evidence['file']))
                elif state == 'changed':
                    notices.append('%s: the code at "%s" in %s changed since the audit' % (name, evidence['text'], evidence['file']))
            for test in item.get('tests', []):
                file, _, title = test.partition('::')
                if title not in _known_tests(file):
                    errors.append('%s: no test "%s" in %s' % (name, title, file))
    if area.get('mockup') and not (ROOT / area['mockup']).is_file():
        errors.append('%s: the mockup %s is not there' % (where, area['mockup']))
    for screen in area.get('screens', []):
        if set(screen) != {'file', 'date', 'caption'} or not re.fullmatch(r'[a-z0-9-]+\.png', screen['file']):
            errors.append('%s: a screenshot needs a file name, a date and a caption' % where)
    for record in [area] + area.get('dialogs', []):
        for review in record.get('reviews', []):
            if review['stage'] not in ('staged', 'complete'):
                errors.append('%s: a review can only record staged or complete' % where)
            if review['stage'] == 'complete' and review.get('by') not in config['approvers']:
                errors.append('%s: "%s" is not a known approver role' % (where, review.get('by')))
    return errors, notices


def load_findings() -> list[dict]:
    return json.loads((HERE / 'findings.json').read_text(encoding='utf-8'))['findings']


def finding_problems() -> list[str]:
    """Every finding is in the written list under its number and the other way round, and points at controls that exist."""
    data = json.loads((HERE / 'findings.json').read_text(encoding='utf-8'))
    written = {int(n) for n in re.findall(r'^(\d+)\. ', _source('docs/ALPHA400_FINDINGS.md') or '', re.M) if int(n) >= data['first']}
    numbers = [f['number'] for f in data['findings']]
    known = {i['id'] for m in settings()['modules'] for r in recorded(m['id']) for i in items_of(r)}
    errors = ['finding %d is in only one of findings.json and docs/ALPHA400_FINDINGS.md' % n for n in sorted(written ^ set(numbers))]
    errors += ['finding %d is there twice' % n for n in sorted({n for n in numbers if numbers.count(n) > 1})]
    for finding in data['findings']:
        errors += ['finding %d points at "%s", which has no record' % (finding['number'], c) for c in finding['controls'] if c not in known]
        if finding['state'] not in ('open', 'fixed') or finding['severity'] not in ('high', 'medium', 'low'):
            errors.append('finding %d needs a state (open, fixed) and a severity (high, medium, low)' % finding['number'])
    return errors


def id_problems() -> list[str]:
    """History, findings and browser flows know a control by its id alone, so an id belongs to one thing in the whole report."""
    where: dict[str, list[str]] = {}
    shared = [{'id': 'shared/%s' % k, 'controls': [], 'dialogs': [d]} for k, d in load_shared().items()]
    for record in [a for m in settings()['modules'] for a in recorded(m['id']) if not a['id'].startswith('shared/')] + shared:
        for item in items_of(record):
            where.setdefault(item['id'], []).append(record['id'])
    return ['the id "%s" is used more than once: %s' % (i, ', '.join(w)) for i, w in where.items() if len(w) > 1]


def held_back() -> re.Pattern | None:
    """The private list named by ``SR_HELD_BACK``, or ``None`` when it is not set; ``check`` then says so instead of passing quietly."""
    path = os.environ.get(HELD_BACK_FILE)
    if not path:
        return None
    terms = [line.strip() for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]
    return re.compile('|'.join('(?:%s)' % term for term in terms), re.I) if terms else None


# ---- commands --------------------------------------------------------------------------------------------------------------------------------------------------------------

def _git(*args: str) -> str:
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()


def revision() -> dict:
    """The commit the report is made from, and whether the product's own code (the vendored notation and this report's own results apart) has uncommitted changes."""
    dirty = [line for line in _git('status', '--porcelain', '--untracked-files=no', '--', 'web', 'tools').split('\n') if line and 'static/vendor/ddn/' not in line and 'tools/status_report/results/' not in line]
    return {'commit': _git('rev-parse', '--short=9', 'HEAD'), 'date': _git('log', '-1', '--format=%cs'), 'uncommitted_code': bool(dirty)}


def collect(module: str, jest: list[Path], junit: list[Path]) -> dict:
    """Keep the outcome of every linked test. Later files win, so a rerun can replace an earlier outcome. A parametrised test takes its worst case."""
    linked = {t for a in recorded(module) for i in items_of(a) for t in i.get('tests', [])}
    worst = ('failed', 'skipped', 'passed')
    kept: dict[str, str] = {}
    for path in jest:
        here: dict[str, str] = {}
        for suite in json.loads(path.read_text(encoding='utf-8'))['testResults']:
            for case in suite['assertionResults']:
                test = JS_TESTS + suite['name'].partition('/regression/javascript/')[2] + '::' + case['title']
                here[test] = min(here.get(test, 'passed'), {'passed': 'passed', 'failed': 'failed'}.get(case['status'], 'skipped'), key=worst.index)
        kept.update(here)
    for path in junit:
        here = {}
        for case in ET.parse(path).getroot().iter('testcase'):
            # A test inside a class has the class after the file.
            file = next((x for x in case.get('classname').split('.') if x.startswith('test_')), '')
            test = '%s%s.py::%s' % (PY_TESTS, file, case.get('name').split('[')[0])
            tags = {child.tag for child in case}
            state = 'failed' if tags & {'failure', 'error'} else 'skipped' if 'skipped' in tags else 'passed'
            here[test] = min(here.get(test, 'passed'), state, key=worst.index)
        kept.update(here)
    return {'collected_at': datetime.now(timezone.utc).strftime('%Y-%m-%d'), 'revision': revision(), 'tests': {t: kept.get(t, 'not run') for t in sorted(linked)}}


def reaudit(module: str, record_id: str) -> int:
    """``record_id`` is a work area, or ``shared/<dialog>``."""
    shared = record_id.startswith('shared/')
    changed = 0
    for path in (HERE / 'records' / ('shared' if shared else module)).glob('*.json'):
        record = json.loads(path.read_text(encoding='utf-8'))
        if record['id'] != record_id.removeprefix('shared/'):
            continue
        for item in record['parts'] if 'parts' in record else items_of(record):
            for evidence in item.get('evidence', []):
                now = evidence_hash(evidence['file'], evidence['text'])
                if now is None:
                    raise RecordError('%s: "%s" is not in %s. Correct the record first.' % (item['label'], evidence['text'], evidence['file']))
                changed += now != evidence.get('hash')
                evidence['hash'] = now
        record['audited'] = {'date': datetime.now(timezone.utc).strftime('%Y-%m-%d'), 'commit': revision()['commit'], 'method': record['audited']['method']}
        path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        return changed
    raise RecordError('There is no record "%s" in %s.' % (record_id, module))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='The status report (docs/STATUS_REPORT.md).')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check')
    collecting = commands.add_parser('collect')
    collecting.add_argument('--jest', type=Path, nargs='*', default=[])
    collecting.add_argument('--junit', type=Path, nargs='*', default=[])
    again = commands.add_parser('reaudit')
    again.add_argument('area')
    building = commands.add_parser('build')
    building.add_argument('--out', type=Path, default=ROOT / 'website', help='the website that gets the report; another folder gets a copy of the website with it')
    building.add_argument('--screens', type=Path, help='the folder that holds the screenshots the records name')
    building.add_argument('--no-history', action='store_true', help='leave out what is read from Git (for a quick look)')
    keeping = commands.add_parser('update')
    keeping.add_argument('--out', type=Path, default=ROOT / 'website', help='the website that gets the report; another folder gets a copy of the website with it')
    keeping.add_argument('--screens', type=Path)
    keeping.add_argument('--work', type=Path, required=True, help='a folder outside the repository for test output')
    keeping.add_argument('--skip-tests', action='store_true', help='use the test outcomes collected last time')
    for sub in commands.choices.values():
        sub.add_argument('--module', help='one module; every module when it is left out')
    args = parser.parse_args(argv)
    every = [m['id'] for m in settings()['modules']]
    chosen = [args.module] if args.module else every
    if args.command == 'check':
        failed = 0
        import covered
        import gates
        for line in finding_problems() + id_problems() + covered.problems() + gates.problems():
            print('ERROR       ' + line)
            failed += 1
        for module in chosen:
            errors, notices = problems(module)
            for line in notices:
                print('NOTICE      ' + line)
            for line in errors:
                print('ERROR       ' + line)
            judged = assess(module)
            print('%s: %d %% done; %d of %d accepted %s do their job, %d of them proven by tests; %d notice(s), %d error(s)' % (
                judged['meta']['title'], judged['percent'], judged['totals']['working'], judged['totals']['accepted'], 'parts' if is_tools(module) else 'controls', judged['totals']['tested'], len(notices), len(errors)))
            failed += len(errors)
        return 1 if failed else 0
    if args.command == 'collect':
        for module in chosen:
            found = collect(module, args.jest, args.junit)
            path = HERE / 'results' / ('%s.json' % module)
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(found, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
            states = list(found['tests'].values())
            print('%s: %d linked tests: %s' % (module, len(states), ', '.join('%d %s' % (states.count(s), s) for s in ('passed', 'failed', 'skipped', 'not run'))))
        return 0
    if args.command == 'reaudit':
        print('%d piece(s) of evidence updated' % reaudit(args.module or 'data_developer', args.area))
        return 0
    sys.path.insert(0, str(HERE))
    if args.command == 'update':
        import update
        return update.run(chosen, args.out, args.screens, args.work, args.skip_tests)
    import pages
    print(pages.build(chosen, args.out, args.screens, history=not args.no_history))
    return 0


if __name__ == '__main__':
    sys.exit(main())
