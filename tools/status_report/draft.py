##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Audit drafts. ``skeleton`` lists what the specification accepts for a module, one file for each work area, with every verdict empty. Whoever reads the code fills the verdicts in.
``merge`` turns filled drafts into records, and refuses a draft that points at code, tests or buttons that are not there, or that leaves something unsaid. The rules for the reading are
in docs/STATUS_REPORT.md, section 9.

    python tools/status_report/draft.py skeleton MODULE FOLDER [AREA...]
    python tools/status_report/draft.py merge MODULE FOLDER [AREA...] [--write]
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

import status_report as sr

SHORT = {'project_manager': 'pm', 'reporting': 'rp', 'health_reporter': 'hr', 'design_planning': 'dp', 'analytics': 'an', 'user_dashboard': 'ud', 'data_engine_manager': 'dm', 'data_developer': 'dd'}
SPEC = 'docs/visual-specification/%s.md'
AREAS = 'tools/status_report/areas/%s.md'     # work areas the visual specification leaves out, written by hand in the same form
VERDICT = {'state': None, 'complexity': None, 'note': '', 'evidence': [], 'tests': []}
ENGINES = ('postgresql', 'mysql', 'mariadb', 'sqlite', 'duckdb', 'firebird')
SAID = ('client_only', 'accepted_from', 'button', 'engines')


def slug(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def _apart(text: str) -> list[str]:
    """Split at the commas that are not inside brackets."""
    out, depth, start = [], 0, 0
    for i, char in enumerate(text):
        depth += (char == '(') - (char == ')')
        if char == ',' and not depth:
            out.append(text[start:i])
            start = i + 1
    return [x.strip() for x in out + [text[start:]] if x.strip()]


def specified(module: str) -> list[dict]:
    """The work areas of a module as docs/visual-specification states them, then those in ``areas/``: purpose, controls (with requirement and whether only proposed) and dialogs."""
    name = module.replace('_', '-')
    text = '%s\n%s' % (sr._source(SPEC % name) or '', sr._source(AREAS % name) or '')
    areas, short = [], SHORT[module]
    for order, block in enumerate(re.split(r'^## <a id="', text, flags=re.M)[1:]):
        block = re.split(r'^## (?!<a)', block, flags=re.M)[0]
        title = re.match(r'[^"]*"></a>(.*)', block).group(1).strip()
        area, used = slug(title), {}

        def named(*words: str) -> str:
            made = '-'.join([short, area] + [slug(w) for w in words])
            used[made] = used.get(made, 0) + 1
            return made if used[made] == 1 else '%s-%d' % (made, used[made])
        controls, tab = [], ''
        for line in block.partition('### Tabbed icon bar')[2].split('\n### ')[0].split('\n'):
            if re.fullmatch(r'\*\*(.+)\*\*', line.strip()):
                tab = line.strip().strip('*')
            elif line.startswith('* '):
                group, _, rest = line[2:].partition(': ')
                share = re.search(r'\(shared section \*(.+?)\*\)', group)
                group = re.sub(r'\s*\(shared section .*?\)', '', group).strip()
                pieces = []
                for piece in _apart(rest):
                    pieces.append(piece) if not pieces or re.search(r'`$|\*\*$', pieces[-1]) or piece[:1].isupper() or piece[:1].isdigit() else pieces.__setitem__(-1, '%s, %s' % (pieces[-1], piece))
                for piece in pieces:
                    label = re.sub(r'\s*(`[^`]*`|\*\*\[NEW\]\*\*)', '', piece).strip()
                    requirement = re.search(r'`([^`]*)`', piece)
                    controls.append({'id': named(tab, group, label), 'tab': tab, 'group': group, 'label': label, **({'requirement': requirement.group(1)} if requirement else {}),
                                     **({'shared_section': share.group(1)} if share else {}), 'proposed': '[NEW]' in piece})
        dialogs = []
        for name, kind, fields, buttons in re.findall(r'^\* \*\*(.+?)\*\* \(([^;)]*).*?\)\. Fields: (.*?)\. Buttons: (.*?)\.(?: Reuses section: .*)?$', block.partition('### Dialogs opened from here')[2], re.M):
            parts = [('window', 'Opens as a dialog')] + [(slug(f), f) for f in (x.strip() for x in fields.split(';')) if f] + [
                ('button-' + slug(b), '%s button' % b) for b in _apart(buttons) if b not in ('Cancel', 'Close', 'Back')]
            dialogs.append({'id': '%s-%s-%s' % (short, area, slug(name)), 'title': name, 'kind': kind, 'parts': [{'id': '%s-%s-%s-%s' % (short, area, slug(name), key), 'label': label} for key, label in parts]})
        source = re.search(r'^List from: (.+)$', block, re.M)
        areas.append({**({'list_from': source.group(1)} if source else {}), 'id': area, 'module': module, 'order': order + 1, 'title': title, 'purpose': next((x for x in block.split('\n')[1:] if x.strip()), '').strip(), 'controls': controls, 'dialogs': dialogs})
    return areas


def skeleton(module: str, folder: Path, only: tuple[str, ...] = ()) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for area in specified(module):
        if only and area['id'] not in only:
            continue
        path = folder / ('%s.json' % area['id'])
        if path.exists():
            raise SystemExit('%s is there already; a filled draft is not overwritten.' % path)
        area['controls'] = [{**{k: v for k, v in c.items() if k != 'proposed'}, **({'state': 'proposed'} if c['proposed'] else VERDICT)} for c in area['controls']]
        area['dialogs'] = [{**d, 'parts': [{**p, **VERDICT} for p in d['parts']]} for d in area['dialogs']]
        area = {**area, 'bars': None, 'placement': '', 'reached': '', 'other_buttons': {}, 'mockup': None, 'depends_on': [], 'faults': []}
        path.write_text(json.dumps(area, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print(path.name, len(area['controls']), 'controls,', sum(c['state'] != 'proposed' for c in area['controls']), 'accepted,', len(area['dialogs']), 'dialogs')


def _record(item: dict, where: str, wrong: list[str]) -> dict:
    out = {k: item[k] for k in ('id', 'tab', 'group', 'label', 'requirement', 'state', 'complexity', 'note', *SAID) if item.get(k) or (k == 'button' and item.get(k) is False)}
    if item['state'] is None:
        wrong.append('%s: %s has no verdict' % (where, item['id']))
    if item['state'] == 'proposed':
        return {k: out[k] for k in ('id', 'tab', 'group', 'label', 'requirement', 'state') if k in out}
    if item.get('engines'):
        known, order = set(ENGINES), {'missing', 'partly', 'working'}
        judged = [v for v in item['engines'].values() if v != 'none']
        if set(item['engines']) != known or not judged or any(v not in order for v in judged) or item['state'] != (judged[0] if len(set(judged)) == 1 else 'partly'):
            wrong.append('%s: %s needs a result for each of the six engines, and the state is partly unless they all agree' % (where, item['id']))
    elif where.startswith('data_engine_manager/') and 'tab' in item:
        wrong.append('%s: %s says nothing about the engines' % (where, item['id']))
    evidence = []
    for side, file, text in item.get('evidence', []):
        found = sr.evidence_hash(file, text)
        if found is None:
            wrong.append('%s: %s points at "%s", which is not in %s' % (where, item['id'], text, file))
        if side not in ('screen', 'host'):
            wrong.append('%s: %s has evidence on side "%s"' % (where, item['id'], side))
        evidence.append({'side': side, 'file': file, 'text': text, 'hash': found})
    if evidence:
        out['evidence'] = evidence
    if item.get('tests'):
        out['tests'] = item['tests']
    for test in item.get('tests', []):
        file, _, title = test.partition('::')
        if not (sr.ROOT / file).is_file() or title not in sr._known_tests(file):
            wrong.append('%s: %s names the test "%s", which is not in %s' % (where, item['id'], title, file))
    return out


def merge(module: str, folder: Path, write: bool, only: tuple[str, ...] = ()) -> int:
    wrong, made = [], []
    for wanted in specified(module):
        if only and wanted['id'] not in only:
            continue
        path = folder / ('%s.json' % wanted['id'])
        if not path.is_file():
            wrong.append('%s/%s: no draft' % (module, wanted['id']))
            continue
        draft, where = json.loads(path.read_text(encoding='utf-8')), '%s/%s' % (module, wanted['id'])
        for kind, ours, theirs in [('control', wanted['controls'], draft['controls'])] + [('part', d['parts'], next((x['parts'] for x in draft['dialogs'] if x['id'] == d['id']), [])) for d in wanted['dialogs']]:
            wrong += ['%s: the %s "%s" is in the specification and not in the draft' % (where, kind, x['id']) for x in ours if x['id'] not in {t['id'] for t in theirs}]
        asked = {c['id'] for c in wanted['controls'] if c['proposed']}
        for control in draft['controls']:
            if control['id'] in asked and control['state'] != 'proposed' and not control.get('accepted_from'):
                wrong.append('%s: %s is only proposed; say in accepted_from where the owner accepted it' % (where, control['id']))
            if control['id'] not in asked and control['state'] == 'proposed':
                wrong.append('%s: %s is accepted in the specification and cannot be only proposed' % (where, control['id']))
        if draft['bars'] is None:
            wrong.append('%s: bars is not filled in (use [] and say why in placement)' % where)
        if not draft['reached']:
            wrong.append('%s: reached does not say how a person opens this work area' % where)
        record = {k: draft[k] for k in ('id', 'module', 'order', 'title', 'purpose', 'placement', 'no_bar', 'reached', 'other_buttons', 'mockup', 'depends_on', 'list_from') if draft.get(k)}
        record['bars'] = draft['bars'] or []
        record['audited'] = {'date': date.today().isoformat(), 'commit': sr.revision()['commit'], 'method': draft.get('method') or 'AI reading of the code and tests. Not tried in a browser'}
        record['controls'] = [_record(c, where, wrong) for c in draft['controls']]
        record['dialogs'] = [{'id': d['id'], 'title': d['title'], 'parts': [_record(p, where, wrong) for p in d['parts']]} for d in draft['dialogs']]
        record['reviews'] = []
        if draft.get('mockup') and not (sr.ROOT / draft['mockup']).is_file():
            wrong.append('%s: the mockup %s is not there' % (where, draft['mockup']))
        if not any(line.startswith(where + ':') for line in wrong):
            errors, notices = sr.record_problems(module, record)
            wrong += errors
            wrong += [n for n in notices if 'not in the record' in n]
        made.append(record)
    for line in wrong:
        print('NOT READY   ' + line)
    print('%s: %d work areas, %d problems' % (module, len(made), len(wrong)))
    if wrong or not write:
        return bool(wrong)
    target = sr.HERE / 'records' / module
    target.mkdir(exist_ok=True)
    for record in made:
        (target / ('%s.json' % record['id'])).write_text(json.dumps(record, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    command, name, place = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    if command == 'skeleton':
        skeleton(name, place, tuple(sys.argv[4:]))
    else:
        sys.exit(merge(name, place, '--write' in sys.argv, tuple(x for x in sys.argv[4:] if x != '--write')))
