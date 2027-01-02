##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The status report's pages: plain HTML files that open from disk, drawn from ``status_report.assess`` and the diagrams that Studio's own renderer makes. No scripts from elsewhere and
nothing loaded from the network. The first page's account of why the project exists is read from docs/STATUS_REPORT.md, so there is one text to correct."""

from __future__ import annotations

import importlib.util
import json
import multiprocessing
import re
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from html import escape as e
from pathlib import Path

import gates
import sbn
import status_report as sr

FONTS = sr.ROOT / 'web/pgadmin/static/fonts/notation'
HOME = sr.ROOT / 'website'             # the report is the folder "status" of the website
MARK = 'report.css'                     # the file that says a folder is a report
STATE = {'working': ((4,), 'Works', 'success'), 'partly': ((2,), 'Partly there', 'warning'), 'missing': ((0,), 'Not there yet', 'muted')}
PROOF = {'no test': 'no test', 'failed': 'a test fails', 'skipped': 'needs a live server, not run', 'not run': 'not run'}


def _symbol(fill: int, shape: str = 'circle') -> str:
    """A stage mark drawn, not typed: fonts disagree about the size of part-filled circles. ``fill`` is in quarters. The word beside it always says the same thing."""
    if shape == 'square':
        inner = '<rect x="2" y="2" width="12" height="12" fill="currentColor"/>'
    elif shape == 'diamond':
        inner = '<path d="M8 1.5 14.5 8 8 14.5 1.5 8Z" fill="none" stroke="currentColor" stroke-width="1.6"/>'
    else:
        pie = {0: '', 1: '<path d="M8 8V2A6 6 0 0 1 14 8Z" fill="currentColor"/>', 2: '<path d="M8 2A6 6 0 0 1 8 14Z" fill="currentColor"/>',
               3: '<path d="M8 8H2A6 6 0 1 0 8 2Z" fill="currentColor"/>', 4: '<circle cx="8" cy="8" r="6" fill="currentColor"/>'}[fill]
        inner = '<circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6"/>' + pie
    return '<svg class="sym" viewBox="0 0 16 16" aria-hidden="true">%s</svg>' % inner


def _date(day: str) -> str:
    year, month, number = day.split('-')
    return '%d %s %s' % (int(number), ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')[int(month) - 1], year)


def _stages() -> dict:
    return {s['id']: s for s in sr.settings()['stages']}


def _stage(item: dict) -> str:
    stage = _stages()[item['stage']]
    if item['stage'] == 'partial' and item['percent'] == 100:
        return '<span class="stage t-%s">%s All there, not all proven</span>' % (stage['tone'], _symbol(*stage['symbol']))
    percent = ' %d%%' % item['percent'] if item['stage'] in ('partial', 'blocked') else ''
    review = '<small class="req">%s</small>' % e(item['review_note']) if item.get('review_note') else ''
    return '<span class="stage t-%s">%s %s%s</span>%s' % (stage['tone'], _symbol(*stage['symbol']), stage['word'], percent, review)


def _meter(percent: int) -> str:
    return '%d%%<span class="meter" aria-hidden="true"><i style="width:%d%%"></i></span>' % (percent, percent)


def _mark(done: bool, partly: bool = False) -> str:
    fill, word, tone = (4, 'Yes', 'success') if done else (2, 'Partly', 'warning') if partly else (0, 'No', 'muted')
    return '<span class="t-%s">%s</span> %s' % (tone, _symbol(fill), word)


def _dialog_file(module: dict, dialog: dict) -> str:
    return '%s-dialog-%s.html' % (module['meta']['id'].replace('_', '-'), dialog['id'])


def _site():
    """The website's own builder: the report's pages are drawn in its frame."""
    spec = importlib.util.spec_from_file_location('website_build', sr.ROOT / 'tools/website/build.py')
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


SITE = _site()


def _page(title: str, body: str, *, module: dict | None = None, tabs: tuple = (), here: str = '', footer: str = '') -> str:
    def link(href, text):
        return '<a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if href == here else '', e(text))

    def line(kind, name, links):
        return '<nav class="%s" aria-label="%s">%s</nav>' % (kind, name, ''.join(link(*i) for i in links))
    parts = [('index.html', 'Summary'), ('history.html', 'History and faults'), ('interface.html', 'Interface'), ('coverage.html', 'Coverage'), ('release-gate.html', 'Release gate')] + [('%s.html' % m['id'].replace('_', '-'), m['title']) for m in sr.settings()['modules']]
    within = line('parts', 'The interface', tabs) if tabs else line('parts', 'In this module', [(_area_file(module, a), a['title']) for a in module['areas']]) if module else ''
    return SITE.report_page(title, line('contents', 'The status report', parts) + within + body, footer)


def _area_file(module: dict, area: dict) -> str:
    return '%s-%s.html' % (module['meta']['id'].replace('_', '-'), area['id'])


def _picture(name: str, svgs: dict[str, str], caption: str, label: str, source: str) -> str:
    """A diagram, inline so the page's own Inter is used, with its identifiers made unique to the page."""
    svg = svgs[name]
    for old in set(re.findall(r'\bid="([^"]+)"', svg)):
        new = '%s-%s' % (name, old)
        svg = svg.replace('id="%s"' % old, 'id="%s"' % new).replace('url(#%s)' % old, 'url(#%s)' % new).replace('href="#%s"' % old, 'href="#%s"' % new)
        svg = re.sub(r'(aria-(?:labelledby|describedby)="[^"]*?)\b%s\b' % re.escape(old), lambda m: m.group(1) + new, svg)
    svg = re.sub(r'^.*?(?=<svg)', '', svg, flags=re.S)
    width = float(re.search(r'viewBox="[^"]*?([\d.]+)[\s,]+[\d.]+"', svg).group(1))
    return ('<figure><div class="sheet scroll" tabindex="0" role="group" aria-label="%s" style="max-width:%dpx">%s</div><figcaption>%s <a href="diagrams/%s.sbnd">Diagram source</a>, view <code>%s</code>.</figcaption></figure>'
            % (e(label), width, svg, e(caption), source, e(name)))


def _facts(rows: list[tuple[str, str]]) -> str:
    return '<dl class="facts">%s</dl>' % ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (e(k), v) for k, v in rows)


def _table(head: list[str], rows: list[str], kind: str = '') -> str:
    return '<div class="scroll" tabindex="0" role="group" aria-label="Table"><table%s><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
        ' class="%s"' % kind if kind else '', ''.join('<th scope="col">%s</th>' % e(h) for h in head), ''.join(rows))


def _proof(item: dict) -> str:
    seen = item.get('seen')
    used = '' if not seen else 'Failed when used on %s (%s).' % (_date(seen['date']), seen['engine']) if seen['result'] == 'failed' else 'Used in a browser on %s (%s).%s' % (_date(seen['date']), seen['engine'], ' ' + seen['limit'] if seen.get('limit') else '')
    if item['state'] != 'working':
        return used
    if item['tested']:
        return ('Proven by tests. ' + used).strip()
    gaps = [('Screen: ' if side == 'screen' else 'Behind the screen: ') + PROOF[state] for side, state in item['proof'].items() if state in PROOF]
    return ('Not proven by tests. ' + '. '.join(gaps) + '. ' + used).strip()


def _evidence(item: dict) -> str:
    if not item.get('evidence'):
        return ''
    places = ''.join('<li><code>%s</code> at <code>%s</code>%s</li>' % (e(x['file']), e(x['text']), '' if x['state'] == 'same' else ' (changed since the audit)') for x in item['evidence'])
    tests = ''.join('<li><code>%s</code></li>' % e(t.rsplit('/', 1)[-1].replace('::', ': ')) for t in item.get('tests', []))
    return '<details><summary>Where this was checked</summary><ul>%s</ul>%s</details>' % (places, 'Tests:<ul>%s</ul>' % tests if tests else 'No test covers it.')


def _controls(area: dict, drawings: dict) -> str:
    rows = []
    for line in area['lines']:
        if line['kind'] != 'group':
            continue
        rows.append('<tr class="group"><td colspan="8">%s tab, %s: %d%%, weight %d</td></tr>' % (e(line['tab']), e(line['group']), line['percent'], line['weight']))
        for control in line['items']:
            done, notes = control.get('elements'), [control.get('note', '')]
            marks = ''.join('<td class="n">%s</td>' % (_mark(done[key], key == 'works' and control['state'] == 'partly') if done else _mark(control['state'] == 'working', control['state'] == 'partly') if key == 'works' else '-') for key, _name in sr.ELEMENTS)
            about = ' · '.join(x for x in (control.get('requirement'), control['complexity']) if x)
            if done and control['drawing'] and not done['icon']:
                notes.append('Its icon is drawn. The program does not show it yet.')
            rows.append('<tr><td><span class="ctl">%s<span>%s%s</span></span></td><td class="n">%s</td>%s<td>%s</td><td>%s%s</td></tr>' % (
                drawings.get(control['drawing'], '<span class="noicon" title="No icon of its own yet"></span>'), e(control['label']), '<small>%s</small>' % e(about),
                _meter(sr.percent(control['score'])), marks,
                e(_proof(control)), e(' '.join(n for n in notes if n)), _evidence(control)))
    return _table(['Control', 'Done'] + [name for _key, name in sr.ELEMENTS] + ['Proof', 'What to know'], rows, 'controls wide')


def _parts(dialog: dict) -> str:
    rows, group = [], ''
    for part in dialog['parts']:
        if part['state'] == 'proposed':
            continue
        if part.get('group', '') != group:
            group = part['group']
            rows.append('<tr class="group"><td colspan="4">%s</td></tr>' % e(group))
        symbol, word, tone = STATE[part['state']]
        rows.append('<tr><td>%s<small class="req">%s</small></td><td><span class="stage t-%s">%s %s</span></td><td>%s</td><td>%s%s</td></tr>' % (e(part['label']), e(part['complexity']), tone, _symbol(*symbol), word, e(_proof(part)), e(part.get('note', '')), _evidence(part)))
    return _table(['Part', 'State', 'Proof', 'What to know'], rows, 'controls')


def _elements(totals: dict) -> list[tuple[str, str]]:
    if not totals['on_a_bar']:
        return [('Does its job', '%d of %d' % (totals['working'], totals['accepted']))]
    return [(name, '%d of %d' % (totals['elements'][key], totals['on_a_bar'])) for key, name in sr.ELEMENTS]


def _screens(area: dict) -> str:
    """The mockup beside the photographs of the program as it was on the day named under each."""
    figures = []
    if area.get('mockup'):
        stem = Path(area['mockup']).stem
        design = ''.join('<img class="%s-only" src="images/%s%s.png" alt="Design mockup of %s" width="1280" height="1024" loading="lazy">' % (theme, stem, end, e(area['title'])) for theme, end in (('light', ''), ('dark', '-dark')))
        figures.append('<figure>%s<figcaption>The design. This is a mockup, not the program.</figcaption></figure>' % design)
    for screen in area.get('screens', []):
        figures.append('<figure><img src="images/%s" alt="Screenshot: %s" width="1440" height="960" loading="lazy"><figcaption>The program on %s. %s</figcaption></figure>' % (e(screen['file']), e(screen['caption']), _date(screen['date']), e(screen['caption'])))
    if not area.get('screens'):
        figures.append('<figure><div class="none">No current screenshot</div><figcaption>This screen has not been photographed.</figcaption></figure>')
    return '<div class="pair">%s</div>' % ''.join(figures)


def _area_page(module: dict, area: dict, svgs: dict, footer: str) -> str:
    totals, source = area['totals'], module['meta']['id'].replace('_', '-')
    proposals = [c['label'] for c in area['controls'] if c['state'] == 'proposed']
    body = ['<h1>%s</h1><p class="lead">%s</p><p>%s</p>%s' % (e(area['title']), e(area['purpose']), _stage(area), _in_gate(module, area))]
    body.append(_facts(_elements(totals) + [('Proven by tests', str(totals['tested'])), ('Seen working', str(totals['seen'])), ('Proposed, not counted', str(totals['proposed']))]))
    charts = [name for name in svgs if name == 'area-' + area['id'] or name.startswith(('area-%s-groups-' % area['id'], 'area-%s-dialogs' % area['id']))]
    for n, name in enumerate(charts, 1):
        caption = 'Each bar is one line item: a group of buttons or a dialog. The work area is the weighted average of %s. The number after each name is its weight.' % ('these bars' if len(charts) == 1 else 'all the bars in these %d charts' % len(charts)) if n == len(charts) else ''
        body.append(_picture(name, svgs, caption, '%s: how much of each line item is done, chart %d of %d' % (area['title'], n, len(charts)), source))
    body.append('<p class="note">%s%s</p>' % (e(area['placement']), ' This work area is not in the visual specification. What it should do was taken from %s' % e(area['list_from']) if area.get('list_from') else ''))
    for line in area['lines']:
        name = 'group-%s-%s' % (area['id'], line['id'])
        if name in svgs:
            body.append('<h3>%s, control by control</h3>' % e(line['title']) + _picture(name, svgs, 'The %s bar above is the weighted average of these %d controls. The number after each name is its weight.' % (line['title'], line['size']), '%s: how much of each control is done' % line['title'], source))
    import interface
    body.append(interface.area_bars(area, module['program']))
    body.append('<h2>Design and current screen</h2>')
    body.append(_screens(area))
    body.append('<h2>Controls</h2><p>Every control accepted into the design. Each has four elements, and each element is a quarter of it: its button is in its place on the icon bar of this work area, the button can be clicked, '
                'the control does its job, and the button shows its own icon. A job that can only be done from another button counts as done, and the other three are still missing.</p>')
    if area.get('no_bar'):
        body.append('<p>%s Here only the job itself counts.</p>' % e(area['no_bar']))
    body.append(_controls(area, module['program']['drawings']))
    if area['unrecorded']:
        body.append('<h3>Not checked yet</h3><p>The program has these buttons and this report has not caught up with them. They are not in the percentage.</p><ul>%s</ul>' % ''.join('<li>%s</li>' % e(b) for b in area['unrecorded']))
    if area['dialogs'] or area['uses']:
        body.append('<h2>Dialogs</h2>')
        for use in area['uses']:
            body.append('<h3><a href="%s">%s</a>: %s</h3><p>A shared dialog, with a page of its own. %s</p>' % (_dialog_file(module, use['shared']), e(use['shared']['title']), _stage(use['shared']), e(use.get('note', ''))))
        body += ['<h3>%s: %s</h3>%s' % (e(d['title']), _stage(d), _parts(d)) for d in area['dialogs']]
    here = [f for f in sr.load_findings() if set(f['controls']) & {c['id'] for c in area['controls']}]
    if here:
        body.append('<h2>Faults found</h2><p>Found by the audit and recorded, not repaired by it. Most of those numbered 154 and later were found by reading the code and have not been tried; where one was tried, its text in docs/ALPHA400_FINDINGS.md says so.</p>' + _findings(here))
    body.append('<h2>What it depends on</h2>')
    links = {a['title']: _area_file(module, a) for a in module['areas']}
    body.append(_table(['Needs', 'For'], ['<tr><td>%s</td><td>%s</td></tr>' % ('<a href="%s">%s</a>' % (links[d['on']], e(d['on'])) if d['on'] in links else e(d['on']) + ' module', e(d['why']))
                                          for d in area.get('depends_on', [])]) if area.get('depends_on', []) else '<p>Nothing else has to come first.</p>')
    if proposals:
        body.append('<h2>Proposed</h2><p>Ideas from comparing similar tools. None has been accepted, and none counts in the percentage.</p><ul class="cols">%s</ul>' % ''.join('<li>%s</li>' % e(p) for p in proposals))
    body.append(_checked(area))
    return _page('%s, %s' % (area['title'], module['meta']['title']), ''.join(body), module=module, here=_area_file(module, area), footer=footer)


def _checked(record: dict) -> str:
    audited = record['audited']
    return '<h2>How this page was checked</h2><p>%s, on %s, at commit <code>%s</code>.</p>' % (e(audited['method']), _date(audited['date']), e(audited['commit']))


def _users(module: dict, dialog: dict) -> str:
    return ', '.join('<a href="%s">%s</a>' % (_area_file(module, a), e(a['title'])) for a in module['areas'] if any(u['dialog'] == dialog['id'] for u in a['uses']))


def _dialog_page(module: dict, dialog: dict, svgs: dict, footer: str) -> str:
    body = ('<h1>%s</h1><p class="lead">%s</p><p>%s</p><p>A shared dialog. Used by %s, where it is one line item with the weight of its parts.</p>' % (e(dialog['title']), e(dialog['purpose']), _stage(dialog), _users(module, dialog))
            + _picture('dialog-' + dialog['id'], svgs, 'The dialog is the weighted average of these parts. The number after each name is its weight.', '%s: which parts are done' % dialog['title'], module['meta']['id'].replace('_', '-'))
            + '<h2>Parts</h2>' + _parts(dialog) + _checked(dialog))
    return _page('%s, %s' % (dialog['title'], module['meta']['title']), body, module=module, here=_dialog_file(module, dialog), footer=footer)


def _job_groups() -> list[dict]:
    return json.loads((sr.HERE / 'engine_parts.json').read_text(encoding='utf-8'))['groups']


def _engine_table(module: dict, group: dict) -> str:
    """One group of jobs, engine against engine."""
    rows = []
    for tool in sorted(module['areas'], key=lambda t: (-sr.average((p['score'], sr.weight_of(p)) for p in t['parts'] if p['group'] == group['title']), t['title'])):
        held, cells = {p['key']: p for p in tool['parts']}, []
        for job in group['parts']:
            part = held.get(job['key'])
            if part is None:
                cells.append('<td class="t-muted">Does not apply</td>')
            else:
                symbol, word, tone = STATE[part['state']]
                cells.append('<td title="%s"><span class="stage t-%s">%s %s</span></td>' % (e(part.get('note', '')), tone, _symbol(*symbol), word))
        done = sr.percent(sr.average((p['score'], sr.weight_of(p)) for p in tool['parts'] if p['group'] == group['title']))
        rows.append('<tr><th scope="row"><a href="%s">%s</a></th><td class="n">%s</td>%s</tr>' % (_area_file(module, tool), e(tool['title']), _meter(done), ''.join(cells)))
    return '<h2>%s</h2>' % e(group['title']) + _table(['Engine', 'Done'] + [j['label'] for j in group['parts']], rows, 'wide engines')


def _engines_page(module: dict, svgs: dict, footer: str) -> str:
    title, source, tests = module['meta']['title'], module['meta']['id'].replace('_', '-'), list(module['results'].get('tests', {}).values())
    body = ['<h1>%s</h1><p class="lead">%s</p><p>%s</p>' % (e(title), e(module['meta']['summary']), _stage(module)), _facts(_tool_facts(module['totals'])),
            '<p class="note">Read from the code. No server of these engines was started for this report. The page of each engine names the last live run on record.</p>',
            '<p>PostgreSQL, MySQL, MariaDB, SQLite, DuckDB and Firebird come first in this project and are judged in much more detail in the module pages. Every other engine is judged on the same short list of jobs. '
            'The goal is the same for all of them: one engine at a time, until it meets what the first six have to meet. '
            'The beta begins only when every module is built and all 25 databases are fully supported: the 24 open-source ones and the ScratchBird Engine.</p>']
    body += [_engine_table(module, group) for group in _job_groups()]
    body.append('<h2>Engine by engine</h2>' + _picture('overview', svgs, 'Each bar is one engine: all its jobs together, weighted. Administration weighs most, so a good basic connection alone gives a low figure.', '%s: how much of each engine is done' % title, source))
    body.append('<h2>The tests behind these numbers</h2><p>%d separate tests are linked to jobs: %s. Tests that need a live server were not run, and are not counted as passed.</p>' % (len(tests), ', '.join('%d %s' % (tests.count(s), s) for s in ('passed', 'failed', 'skipped', 'not run') if tests.count(s)) or 'none collected yet'))
    return _page('%s, status' % title, ''.join(body), module=module, here='%s.html' % source, footer=footer)


def _tool_page(module: dict, tool: dict, svgs: dict, footer: str) -> str:
    source, charts = module['meta']['id'].replace('_', '-'), [n for n in svgs if n.startswith('tool-%s-' % tool['id'])]
    body = ['<h1>%s</h1><p class="lead">%s</p><p>%s</p>%s' % (e(tool['title']), e(tool['purpose']), _stage(tool), _in_gate(module, tool)), _facts(_tool_facts(tool['totals']))]
    for n, name in enumerate(charts, 1):
        caption = 'The whole is the weighted average of all its parts. The number after each name is its weight.' if n == len(charts) else ''
        body.append(_picture(name, svgs, caption, '%s: how much is done, chart %d of %d' % (tool['title'], n, len(charts)), source))
    if module['meta'].get('engines'):
        apart = tool.get('not_applicable', {})
        names = {j['key']: j['label'] for g in _job_groups() for j in g['parts']}
        body.append('<h2>Last live run on record</h2><p>%s</p><h2>The jobs</h2><p>A job counts only when a person can do all of it from the screen. A job that can only be done by typing the statement by hand has no screen of its own yet.</p>' % e(tool['live']) + _parts(tool))
        if apart:
            body.append('<h2>Does not apply</h2><ul>%s</ul>' % ''.join('<li><b>%s.</b> %s</li>' % (e(names[k]), e(why)) for k, why in apart.items()))
    else:
        body.append('<h2>Parts</h2><p>A part counts only when Studio\'s own code does the job. A job still done by the notation project\'s tools, or only partly done, does not count, and the last column says what is missing.</p>' + _parts(tool))
    links = {t['title']: _area_file(module, t) for t in module['areas']}
    if tool.get('depends_on', []):
        body.append('<h2>What it depends on</h2>' + _table(['Needs', 'For'], ['<tr><td><a href="%s">%s</a></td><td>%s</td></tr>' % (links[d['on']], e(d['on']), e(d['why'])) for d in tool.get('depends_on', [])]))
    faults = [f for f in sr.load_findings() if set(f['controls']) & {p['id'] for p in tool['parts']}]
    if faults:
        body.append('<h2>Faults found</h2><p>Found by reading the code, and recorded, not repaired.</p>' + _findings(faults))
    proposals = [p['label'] for p in tool['parts'] if p['state'] == 'proposed']
    if proposals:
        body.append('<h2>Proposed</h2><p>Not accepted yet, and not in the percentage.</p><ul>%s</ul>' % ''.join('<li>%s</li>' % e(p) for p in proposals))
    return _page('%s, %s' % (tool['title'], module['meta']['title']), ''.join(body) + _checked(tool), module=module, here=_area_file(module, tool), footer=footer)


def _tool_facts(totals: dict) -> list[tuple[str, str]]:
    return [('Parts that do their job', '%d of %d' % (totals['working'], totals['accepted'])), ('Partly there', str(totals['partly'])), ('Not there yet', str(totals['missing'])), ('Proven by tests', str(totals['tested']))]


def _tools_page(module: dict, svgs: dict, footer: str) -> str:
    title, source, tests = module['meta']['title'], module['meta']['id'].replace('_', '-'), list(module['results'].get('tests', {}).values())
    rows = ['<tr><th scope="row"><a href="%s">%s</a></th><td class="n">%s</td><td class="n">%d%%</td><td class="n">%d of %d</td><td class="n">%d</td><td>%s</td></tr>' % (
        _area_file(module, t), e(t['title']), _meter(t['percent']), round(100 * t['weight'] / module['weight']), t['totals']['working'], t['totals']['accepted'], t['totals']['tested'], e(t['purpose'])) for t in module['areas']]
    waits = ['<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(t['title']), e(d['on']), e(d['why'])) for t in module['areas'] for d in t.get('depends_on', [])]
    body = ('<h1>%s</h1><p class="lead">%s</p><p>%s</p>' % (e(title), e(module['meta']['summary']), _stage(module)) + _facts(_tool_facts(module['totals']))
            + '<div class="prose"><p>ScratchBird Notation is a separate project: a file and data exchange format. Its own tools are small, standalone proofs of concept, made to check the diagrams that other projects generate. '
              'Studio has to draw, edit, check and convert much larger diagrams, so it is getting tools of its own. The notation project\'s tools stay useful for checking what Studio draws. This report\'s diagrams are drawn by Studio and checked with the notation project\'s verifier.</p></div>'
            + _picture('overview', svgs, 'Each bar is one tool. The number after each name is its weight.', '%s: how much of each tool is done' % title, source)
            + '<h2>The tools</h2>' + _table(['Tool', 'Done', 'Share', 'Parts that do their job', 'Proven', 'What it is for'], rows)
            + '<h2>What waits on what</h2>' + _table(['Tool', 'Needs', 'For'], waits)
            + '<h2>The tests behind these numbers</h2><p>%d separate tests are linked to parts: %s.</p>' % (len(tests), ', '.join('%d %s' % (tests.count(s), s) for s in ('passed', 'failed', 'skipped', 'not run') if tests.count(s))))
    return _page('%s, status' % title, body, module=module, here='%s.html' % source, footer=footer)


def _engines(module: dict) -> str:
    """How many controls do their job on each engine, where the records say so."""
    names = {'postgresql': 'PostgreSQL', 'mysql': 'MySQL', 'mariadb': 'MariaDB', 'sqlite': 'SQLite', 'duckdb': 'DuckDB', 'firebird': 'Firebird'}
    judged = [c['engines'] for a in module['areas'] for c in a['controls'] if c.get('engines') and c['state'] != 'proposed']
    if not judged:
        return ''
    rows = []
    for key, name in names.items():
        here = [x[key] for x in judged if x[key] != 'none']
        rows.append('<tr><th scope="row">%s</th>%s</tr>' % (name, ''.join('<td class="n">%d</td>' % n for n in (here.count('working'), here.count('partly'), here.count('missing'), len(judged) - len(here)))))
    return ('<h2 id="engines">Engine by engine</h2><p>A control counts as doing its job only when it does so on every engine that can have it. Taken one at a time, each engine is further along.</p>'
            + _table(['Engine', 'Do their job', 'Partly', 'Not there', 'Does not apply'], rows))


def _module_page(module: dict, svgs: dict, footer: str) -> str:
    totals, title, tests, source = module['totals'], module['meta']['title'], list(module['results'].get('tests', {}).values()), module['meta']['id'].replace('_', '-')
    body = ['<h1>%s</h1><p class="lead">%s</p><p>%s</p>' % (e(title), e(module['meta']['summary']), _stage(module))]
    body.append(_facts(_elements(totals) + [('Proven by tests', str(totals['tested'])), ('Proposed, not counted', str(totals['proposed']))]))
    if not totals['seen']:
        body.append('<p class="note">Judged from the code and its tests. This module has not been used in a browser for this report, so faults that only show there are not counted yet.</p>')
    body.append(_picture('overview', svgs, 'Each bar is one work area. The module is the weighted average of these bars. The number after each name is its weight.', '%s: how much of each work area is done' % title, source))
    body.append('<h2>Work areas</h2>')
    rows = ['<tr><th scope="row"><a href="%s">%s</a></th><td class="n">%s</td><td>%s</td><td class="n">%d%%</td><td class="n">%d of %d</td><td class="n">%d</td><td>%s</td></tr>' % (
        _area_file(module, a), e(a['title']), _meter(a['percent']), _stage({**a, 'percent': 0}).replace(' 0%', ''), round(100 * a['weight'] / module['weight']), a['totals']['working'], a['totals']['accepted'], a['totals']['tested'], e(a['purpose'])) for a in module['areas']]
    body.append(_table(['Work area', 'Done', 'Stage', 'Share of the module', 'Controls that do their job', 'Proven', 'What it is for'], rows))
    body.append(_engines(module))
    body.append('<p class="small">A control that belongs to two work areas is judged in each one. Push, for example, can be further along in one than in the other.</p>')
    if module['shared']:
        body.append('<h2>Shared dialogs</h2><p>A dialog that several work areas use has a page and a chart of its own. In each of those work areas it is one line item.</p>')
        body.append(_table(['Dialog', 'Done', 'Used by'], ['<tr><th scope="row"><a href="%s">%s</a></th><td class="n">%s</td><td>%s</td></tr>' % (_dialog_file(module, d), e(d['title']), _meter(d['percent']), _users(module, d)) for d in module['shared']]))
    body.append('<h2>What waits on what</h2>' + _picture('dependencies', svgs, 'Read along a row to see what that work area needs before it can be finished.', '%s: what each work area needs first' % title, source))
    waits = ['<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(a['title']), e(d['on'] + (' module' if d['kind'] == 'module' else '')), e(d['why'])) for a in module['areas'] for d in a.get('depends_on', [])]
    body.append(_table(['Work area', 'Needs', 'For'], waits))
    if module['unlisted_requirements']:
        body.append('<h2>Goals with no control yet</h2><p>The specification asks for these, and no accepted control covers them. They are not in the percentages above.</p>')
        body.append(_table(['Goal', 'What it says'], ['<tr><td>%s</td><td>%s</td></tr>' % (e(k), e(v)) for k, v in module['unlisted_requirements']]))
    body.append('<h2>Work areas and their dialogs</h2>' + _picture('tree', svgs, 'Each work area and its dialogs. A percentage means Partial.', '%s: work areas and dialogs' % title, source))
    body.append('<h2>The tests behind these numbers</h2><p>%d separate tests are linked to controls: %s. They were last collected on %s. Every test that passed ran without a live database server. Tests that need a live PostgreSQL, MySQL, MariaDB or Firebird server were not run, and are not counted as passed.</p>' % (
        len(tests), ', '.join('%d %s' % (tests.count(s), w) for s, w in (('passed', 'passed'), ('failed', 'failed'), ('skipped', 'skipped'), ('not run', 'not run')) if tests.count(s)),
        _date(module['results']['collected_at']) if module['results'].get('collected_at') else 'no date'))
    return _page('%s, status' % title, ''.join(body), module=module, here='%s.html' % source, footer=footer)


def _why() -> str:
    """The owner's account, from the document that keeps it."""
    text = (sr.ROOT / 'docs/STATUS_REPORT.md').read_text(encoding='utf-8')
    found = re.search(r'^## 2\. Why the project exists\n(.*?)^## ', text, re.M | re.S)
    if not found:
        raise SystemExit('docs/STATUS_REPORT.md no longer has the section "Why the project exists".')
    return ''.join('<p>%s</p>' % e(' '.join(p.split())) for p in found.group(1).split('\n\n') if p.strip() and not p.lstrip().startswith('*'))


def _findings(found: list[dict]) -> str:
    return _table(['No.', 'Fault', 'Severity', 'State'], ['<tr><td class="n">%d</td><td>%s.</td><td>%s</td><td>%s</td></tr>' % (
        f['number'], e(f['title']), e(f['severity'].capitalize()), 'Open' if f['state'] == 'open' else 'Repaired' if f.get('fixed_in') else 'Repaired, not committed yet') for f in found])


def _forecast(module: dict, past: dict) -> str:
    f = past[module['meta']['id']]['forecast']
    if not f or not f['hours_left']:
        return ''
    test = f['back_test']
    why = [] if f['trusted'] else (['the weight given to a control does not follow the time it took'] if (f['weight_follows_time'] or 0) < .3 else []) + ([] if test['held'] else ['the test on past work missed']) + (['there are too few commits'] if f['commits'] < 30 else [])
    hours = lambda h: '?' if h is None else '%d' % round(h) if h >= 20 else '%.1f' % h  # noqa: E731
    guessed = test['guessed'] or (None, None, None)
    return ('<h3>%s</h3>%s<p>The missing jobs weigh %d; the finished ones weigh %d. At the pace seen in %d commits, writing the code for what is missing would take between %s and %s hours of active work.</p>'
            '<p>To test the method, the first half of the commits was used to guess the second half: it guessed %s to %s hours, and %s were seen.</p>') % (
        e(module['meta']['title']), '<p class="note">Do not plan with this figure yet: %s.</p>' % ', and '.join(why) if why else '',
        f['points_left'], f['points_done'], f['commits'], hours(f['hours_left'][0]), hours(f['hours_left'][2]), hours(guessed[0]), hours(guessed[2]), hours(test['happened']))


def _history_page(modules: list[dict], past: dict, snapshots: list[dict], svgs: dict, titles: dict, footer: str) -> str:
    def shown(name, caption):
        return _picture(name, svgs, caption, titles[name], 'summary') if name in svgs else ''
    body = ['<h1>History and what is left</h1><p class="lead">When the work was done, and what that says about the rest.</p>',
            '<h2>What is done</h2>']
    for m in modules:
        body.append(shown('%s-states' % m['meta']['id'].replace('_', '-'), 'Seen working means that somebody or the AI assistant used it in the running program. Works by its code and tests means that it has only been read and tested.'))
    body.append('<h2>When it was done</h2><p>Worked out from Git: the day on which all the code and tests of a control were first there. It does not say that the control worked on that day. Nothing from before this project began its own work is counted.</p>')
    body.append(shown('history-weeks', 'An empty week means that nothing in these modules was completed, not that no work was done.') + shown('history-gantt', 'From the first control completed to the last, for each module.'))
    body += [shown('%s-gantt' % m['meta']['id'].replace('_', '-'), 'From the first control completed to the last, for each work area.') for m in modules]
    body.append('<h2>What is left</h2><p>Time is measured between commits, and a pause of more than %d minutes counts as %d. It misses work that was never committed. It covers only the missing jobs: not icon bars, repairs, tests on live servers, translation, or a person accepting the result. It is not a date.</p>' % ((sr.settings()['history']['idle_minutes'],) * 2))
    body += [_forecast(m, past) for m in modules]
    body.append('<h2>Recorded figures</h2><p>Kept each time the report is made. A figure can go down because a check found something, and the number of controls can grow.</p>' + ''.join('<p><b>%s.</b> %s</p>' % (_date(c['date']), e(c['text'])) for c in sr.settings()['scope_changes']) + _table(['Date', 'Module', 'Done', 'Do their job', 'Rules'], [
        '<tr><td>%s</td><td>%s</td><td class="n">%d%%</td><td class="n">%d of %d</td><td class="n">%d</td></tr>' % (_date(s['date']), e(m['meta']['title']), s['modules'][m['meta']['id']]['percent'], s['modules'][m['meta']['id']]['working'], s['modules'][m['meta']['id']]['accepted'], s['rules'])
        for s in snapshots for m in modules if m['meta']['id'] in s['modules']]) if snapshots else '')
    body.append('<h2>Faults found by the audit</h2><p>Those up to 153 were seen in the running program. Most of the later ones were found by reading the code and have not been tried.</p>' + _findings(sr.load_findings()))
    return _page('History and what is left', ''.join(body), here='history.html', footer=footer)


def _not_audited() -> str:
    import covered
    return '<h2>Not checked yet</h2><p>No figure here includes these. <a href="coverage.html">What the report covers</a> has the full list.</p><ul>%s</ul>' % ''.join('<li><b>%s.</b> %s</li>' % (e(x['title']), e(x['why'])) for x in covered.rules()['not_audited'])


def _coverage_page(modules: list[dict], footer: str) -> str:
    import covered
    table, held, totals, (uncited, screens) = covered.rules(), covered.sorted_files()[0], covered.totals(), covered.uncited()
    titles = {'%s/%s' % (m['meta']['id'], a['id']): (m, a) for m in modules for a in m['areas']}
    def places(areas):
        return ', '.join('<a href="%s">%s</a>' % (_area_file(*titles[a]), e(titles[a][1]['title'])) for a in areas if a in titles)
    kinds = [('judged', 'Belongs to a work area that this report judges.')] + list(table['kinds'].items())
    body = ['<h1>What the report covers</h1><p class="lead">The percentages say how far the judged work is. This page says whether everything in the program was looked at.</p>',
            '<p>Every page the program can open and every file of its code is sorted here. The report cannot be made while a new page, or code in a new place, is missing from it. A new screen in a folder that is already sorted does not stop it, so the files that no control names are counted below.</p>',
            _table(['Code', 'Files', 'What it means'], ['<tr><th scope="row">%s</th><td class="n">%d</td><td>%s</td></tr>' % (e(k.capitalize()), totals[k], e(text)) for k, text in kinds]),
            '<p>That a file belongs to a work area does not mean that it was read. Of the %d files that belong to one, %d are named by a control as the code that was read for it, and %d are not. Those can be parts of a screen that was read, or something that was missed.</p>' % (totals['judged'], totals['judged'] - sum(uncited.values()), sum(uncited.values())), _not_audited().replace(' <a href="coverage.html">What the report covers</a> has the full list.', ''),
            '<h2>What the program can open</h2>',
            '<p>A module has more work areas than the one named here, which is the one it starts with.</p>' + _table(['Page', 'Where it is judged'], ['<tr><th scope="row"><code>%s</code></th><td>%s</td></tr>' % (e(name), places(to) if isinstance(to, list) else e(to.capitalize())) for name, to in table['applications'].items()]),
            '<h2>The code</h2>',
            _table(['Part', 'Files', 'Not named by a control', 'Where it is judged'], ['<tr><th scope="row">%s</th><td class="n">%d</td><td class="n">%s</td><td>%s</td></tr>' % (e(rule['what']), len(held.get(n, [])), uncited.get(n, ''), places(rule['areas']) if 'areas' in rule else e(rule['kind'].capitalize())) for n, rule in enumerate(table['files'])]),
            '<h2>Screens that no control names</h2><p>%d screen files belong to a judged work area and are named by none of its controls. They are the first place to look for something that was missed.</p><details><summary>Show the list</summary><ul>%s</ul></details>' % (len(screens), ''.join('<li><code>%s</code></li>' % e(f.removeprefix('web/pgadmin/')) for f in screens))]
    return _page('What the report covers', ''.join(body), here='coverage.html', footer=footer)


GATE = {'met': ('Met', 'success', (4,)), 'part': ('Partly', 'warning', (1,)), 'not': ('Not met', 'danger', (4, 'square')), 'unchecked': ('Not checked', 'muted', (0,))}


def _in_gate(module: dict, area: dict) -> str:
    gate = gates.gate_of(module['meta']['id'], area['id'])
    return '<p>%s</p>' % ('For <a href="alpha-gate-%d.html">alpha gate %d, %s</a>.' % (gate['number'], gate['number'], e(gate['title'])) if gate else 'For a later alpha gate.')


def _alpha_gate_page(gate: dict, footer: str) -> str:
    """One alpha gate as a list of tasks: what is left in each of its areas."""
    def link(row):
        return '<a href="%s">%s</a>' % (_area_file(row['module'], row['area']), e(row['area']['title']))
    words = {'partly': ('Partly', 'warning', (2,)), 'missing': ('Not built', 'muted', (0,))}
    heavy = {c['id']: n for n, c in enumerate(sr.settings()['complexity'])}
    body = ['<h1>Alpha gate %d: %s</h1><p class="lead">%s</p>' % (gate['number'], e(gate['title']), e(gate['tasks'])),
            _facts([('Done', '%d%%' % gate['percent']), ('Do their job', '%d of %d' % (gate['working'], gate['accepted'])), ('Left to finish', str(gate['left'])), ('Known faults', str(len(gate['faults'])))]),
            '<p>The percentage is worked out as on every other page, so a control that works but has no button in its place is not fully done.</p><h2>The areas</h2>',
            _table(['Area', 'Module', 'Done', 'Do their job', 'Left to finish', 'Work, but their button is not right'], ['<tr><th scope="row">%s</th><td>%s</td><td class="n">%s</td><td class="n">%d of %d</td><td class="n">%d</td><td class="n">%d</td></tr>' % (
                link(r), e(r['module']['meta']['title']), _meter(r['area']['percent']), len(r['items']) - len(r['left']), len(r['items']), len(r['left']), len(r['button'])) for r in gate['rows']]),
            '<h2>What is left to finish</h2><p>The largest first. An area that is not listed has nothing left here.</p>']
    for row in gate['rows']:
        if row['left']:
            left = sorted(row['left'], key=lambda i: -heavy[i['complexity']])
            body.append('<h3>%s</h3>' % link(row) + _table(['What', 'State', 'What is missing', 'Size'], ['<tr><th scope="row">%s</th><td><span class="stage t-%s">%s %s</span></td><td>%s</td><td>%s</td></tr>' % (
                e('%s: %s' % (i['dialog'], i['label']) if i.get('dialog') else i['label']), words[i['state']][1], _symbol(*words[i['state']][2]), words[i['state']][0], e(i.get('note', '')), e(i['complexity'].capitalize())) for i in left]))
    if gate['faults']:
        body.append('<h2>Known faults in these areas</h2>' + _findings(gate['faults']))
    return _page('Alpha gate %d, %s' % (gate['number'], gate['title']), ''.join(body), here='release-gate.html', footer=footer)


def _gate_page(modules: list[dict], footer: str) -> str:
    """What must be true before a release, and how far each condition is. The counts come from the records."""
    gate = json.loads((sr.HERE / 'release_gate.json').read_text(encoding='utf-8'))
    faults, found = sr.settings()['security_faults'], json.loads((sr.HERE / 'findings.json').read_text(encoding='utf-8'))['findings']
    counted = {'modules': len(modules), 'complete': sum(m['stage'] == 'complete' for m in modules), 'high': sum(f['state'] == 'open' and f['severity'] == 'high' for f in found),
               'security': faults['open'], 'security_date': _date(faults['as_of'])}
    for g in gate['gates']:
        absent = [f for f in g['evidence'] if not (sr.ROOT / f).exists()]
        if absent:
            raise SystemExit('Release gate %d names a file that does not exist: %s' % (g['number'], ', '.join(absent)))
    recorded = {c['requirement']: c for m in modules for a in m['areas'] for c in a['controls'] if c.get('requirement')}

    def parts(g: dict) -> dict:
        found = [recorded[name] for name in g.get('parts', []) if name in recorded]
        if len(found) != len(g.get('parts', [])) and len(modules) == len(sr.settings()['modules']):
            raise SystemExit('Release gate %d names a part that is not in the records.' % g['number'])
        done = sum(c['state'] == 'working' for c in found)
        if g['state'] == 'met' and done < len(found):
            raise SystemExit('Release gate %d is marked as met, but %d of its parts do not work yet.' % (g['number'], len(found) - done))
        return {'parts': len(found), 'parts_done': done, 'part_names': ', '.join(c['label'][0].lower() + c['label'][1:] for c in found)}
    rows = ['<tr id="condition-%d"><td class="n">%d</td><th scope="row">%s</th><td>%s</td><td><span class="stage t-%s">%s %s</span></td><td>%s</td><td>%s</td></tr>' % (
        g['number'], g['number'], e(g['title']), e(g['requires']), GATE[g['state']][1], _symbol(*GATE[g['state']][2]), e(GATE[g['state']][0]), e(g['now'].format(**counted, **parts(g))), e(g['who'])) for g in gate['gates']]
    states = [g['state'] for g in gate['gates']]
    return _page('Release gate', (
        '<h1>The release gate</h1><p class="lead">What must be true before Alpha 0.4 is released, and how far each condition is.</p>'
        + _facts([('Met', str(states.count('met'))), ('Partly', str(states.count('part'))), ('Not met', str(states.count('not')))] + ([('Not checked', str(states.count('unchecked')))] if 'unchecked' in states else []))
        + ('' if gate['approved'] else '<p class="note">The list is a draft. The owner has set what each release means and approved the alpha gates. Alpha 0.4 has to pass the first one. The limits of the tests are still being decided.</p>')
        + '<h2>What each release means</h2>' + _table(['Release', 'Meaning', 'It ends when'], ['<tr><th scope="row">%s</th><td>%s</td><td>%s</td></tr>' % (e(r['name']), e(r['means']), e(r['ends'])) for r in gate['releases']])
        + '<h2>The alpha gates</h2><p>Each gate is a set of tasks that a person can do from start to end, and has its own list of what is left. An area that is in none of them is for a later alpha gate.</p>'
        + _table(['Gate', 'What a person can do', 'Done', 'Do their job', 'Left to finish'], ['<tr><th scope="row"><a href="alpha-gate-%d.html">%d. %s</a></th><td>%s</td><td class="n">%s</td><td class="n">%d of %d</td><td class="n">%d</td></tr>' % (
            g['number'], g['number'], e(g['title']), e(g['tasks']), _meter(g['percent']), g['working'], g['accepted'], g['left']) for g in (gates.assess(g, modules) for g in gates.gates())])
        + '<h2>The conditions for Alpha 0.4</h2>'
        + _table(['No.', 'Condition', 'What it requires', 'State', 'Now', 'Who acts'], rows)
        + '<p>The state of each condition was last read on %s. The counts are made again with each report.</p>' % _date(gate['read_on'])), here='release-gate.html', footer=footer)


def _index_page(modules: list[dict], footer: str) -> str:
    config = sr.settings()
    project = config['project']
    rows = ['<tr><th scope="row"><a href="%s.html">%s</a></th><td>%s</td><td>%s</td></tr>' % (m['meta']['id'].replace('_', '-'), e(m['meta']['title']), _stage(m),
            '%d of %d accepted %s do their job, %d proven by tests' % (m['totals']['working'], m['totals']['accepted'], 'parts' if m['meta'].get('kind') == 'tools' else 'controls', m['totals']['tested'])) for m in modules]
    rows += ['<tr><th scope="row">%s</th><td class="t-muted">Not audited yet</td><td>Work exists. No figure is given until it has been checked the same way.</td></tr>' % e(name) for name in config['modules_not_audited']]
    stages = ['<tr><td><span class="stage t-%s">%s %s</span></td><td>%s</td></tr>' % (s['tone'], _symbol(*s['symbol']), e(s['word']), e(s['meaning'])) for s in config['stages']]
    names = ['<tr><td>%s</td><td>%s</td></tr>' % (e(a), e(b)) for a, b in config['names']]
    return _page('%s, status report' % project['name'], (
        '<p class="place">Status report</p><h1>Where %s stands</h1><p class="lead">What works, what is half done, and what has not been started, taken from the code and its tests.</p>' % e(project['name'])
        + _table(['Module', 'Stage', 'What was found'], rows)
        + '<p>What must be true before the first release is on <a href="release-gate.html">the release gate</a>, with a list of what is left for each alpha gate.</p>'
        + _not_audited()
        + '<h2>Why this project exists</h2><div class="prose">%s</div>' % _why()
        + '<h2>What the stages mean</h2>' + _table(['Stage', 'Meaning'], stages)
        + '<h2>How a percentage is worked out</h2><p>It is counted, never estimated. A control has four elements: its button is in its place, the button can be clicked, the control does its job, and the button shows its own icon. '
          'With two of the four, the control is 50% done.</p><p>Above that, every level is the average of what is in it, weighted by size and complexity. A control has one of the four weights below. A group of buttons, a dialog, a work area or a module weighs as much as everything in it, '
          'so a hundred simple controls count for more than five, and two major ones for more than either.</p>'
          '<p>The parts of a dialog or of a shared tool have no button on an icon bar, so each is judged only on whether it does its job.</p>'
        + _table(['Complexity', 'Weight', 'Meaning'], ['<tr><td>%s</td><td class="n">%d</td><td>%s</td></tr>' % (e(c['id'].capitalize()), c['weight'], e(c['meaning'])) for c in config['complexity']])
        + '<p>The complexity of each control was judged by AI when it read the code, and can be corrected. The rules are strict on purpose: a control that works but is in the wrong place scores low. Look also at how many controls do their job.</p>'
        + '<h2>How the report is made</h2><div class="prose"><ul>'
          '<li>AI writes much of the code in this project, and AI made this audit. That is why Staged and Complete are separate: only a person can mark something Complete.</li>'
          '<li>Each control points at the code that does the work and at the tests that prove it. If that code disappears, the job no longer counts as done. If it changes, the report asks for it to be read again.</li>'
          '<li>A test that was skipped does not count as passed.</li>'
          '<li>Two things are held back. Security faults that are not fixed yet are not described, only counted: %d on %s, found by reading the code and not tried. Some plans for later versions are not described until they are settled.</li>' % (config['security_faults']['open'], _date(config['security_faults']['as_of']))
        + '</ul></div>'
        + '<h2>Names</h2><p>%s</p>' % e(project['naming_note']) + _table(['Name', 'What it is'], names)), here='index.html', footer=footer)


def build(module_ids: list[str], out: Path, screens: Path | None = None, history: bool = True) -> str:
    """The report for these modules, as the folder ``status`` of the website in ``out``. It is written beside the old one and put in its place when it is
    complete: a run that fails leaves the old report as it was. Any other folder gets a copy of the whole website, so that the report can be read there."""
    site = Path(out).resolve()
    out = site / 'status'
    if site != HOME.resolve() and (sr.ROOT in site.parents or site == sr.ROOT):
        raise SystemExit('In the repository the report can only be written to the website folder.')
    if site == HOME.resolve() and (not history or module_ids != [m['id'] for m in sr.settings()['modules']]):
        raise SystemExit('The website gets the whole report only. Name another folder for a part of it.')
    if site != HOME.resolve() and site.exists() and any(site.iterdir()) and not (out / MARK).is_file():
        raise SystemExit('%s holds something other than a report. Choose another folder.' % site)
    if out.exists() and any(out.iterdir()) and not (out / MARK).is_file():
        raise SystemExit('%s holds something other than a report. Choose another folder.' % out)
    new = out.with_name(out.name + '.new')
    shutil.rmtree(new, ignore_errors=True)
    if site != HOME.resolve():
        shutil.copytree(HOME, site, dirs_exist_ok=True, ignore=shutil.ignore_patterns('status'))
    said = _write(module_ids, new, screens, history)
    shutil.rmtree(out, ignore_errors=True)
    new.rename(out)
    return '%s, in %s' % (said, out)


def _write(module_ids: list[str], out: Path, screens: Path | None, history: bool) -> str:
    errors = [line for m in module_ids for line in sr.problems(m)[0]]
    if errors:
        raise SystemExit('The records have %d error(s). Run the check first.' % len(errors))
    modules = [sr.assess(m) for m in module_ids]
    wanted = [s['file'] for m in modules for a in m['areas'] for s in a.get('screens', [])]
    absent = [f for f in wanted if screens is None or not (Path(screens) / f).is_file()]
    if absent:
        raise SystemExit('These screenshots were not found; name their folder with --screens: %s' % ', '.join(absent))
    drawn = [_drawings(m, out) for m in modules]
    (out / 'images').mkdir(exist_ok=True)
    for area in (a for m in modules for a in m['areas']):
        for end in ('', '-dark') if area.get('mockup') else ():
            picture = sr.ROOT / area['mockup'].replace('.png', '%s.png' % end)
            light = sr.ROOT / area['mockup']      # a design without a dark drawing shows its light one
            shutil.copyfile(picture if picture.is_file() else light, out / 'images' / picture.name)
        for screen in area.get('screens', []):
            shutil.copyfile(Path(screens) / screen['file'], out / 'images' / screen['file'])
    shutil.copyfile(sr.HERE / MARK, out / MARK)
    made = sr.revision()
    footer = ('<p>Made from commit <code>%s</code> of %s%s. Diagrams: ScratchBird Notation, drawn by Studio itself.</p><p>The report is under the PostgreSQL Licence.</p>' % (
                  e(made['commit']), _date(made['date']), ', with code changes that are not committed yet' if made['uncommitted_code'] else ''))
    pages = {'index.html': _index_page(modules, footer), 'coverage.html': _coverage_page(modules, footer), 'release-gate.html': _gate_page(modules, footer),
             **{'alpha-gate-%d.html' % g['number']: _alpha_gate_page(gates.assess(g, modules), footer) for g in gates.gates()}}
    for module, svgs in zip(modules, drawn):
        here = '%s.html' % module['meta']['id'].replace('_', '-')
        if module['meta'].get('kind') == 'tools':
            pages[here] = (_engines_page if module['meta'].get('engines') else _tools_page)(module, svgs, footer)
            pages.update({_area_file(module, t): _tool_page(module, t, svgs, footer) for t in module['areas']})
            continue
        pages[here] = _module_page(module, svgs, footer)
        pages.update({_area_file(module, a): _area_page(module, a, svgs, footer) for a in module['areas']})
        pages.update({_dialog_file(module, d): _dialog_page(module, d, svgs, footer) for d in module['shared']})
    import interface
    if any('program' in m for m in modules):
        pages.update(interface.build(modules, footer))
        for file in interface.navigators()[1]['photographs']:
            if screens is not None and (Path(screens) / file).is_file():
                shutil.copyfile(Path(screens) / file, out / 'images' / file)
    if history:
        _history(modules, out, footer, made, pages)
    else:
        pages = {name: text.replace('<a href="history.html">History</a>', '') for name, text in pages.items()}
    _small_pictures(out / 'images', pages)
    for name, text in pages.items():
        (out / name).write_text(text, encoding='utf-8')
    return '%d pages, and %d notation file(s) with %d views' % (len(pages), len(modules), sum(map(len, drawn)))


def _small_pictures(folder: Path, pages: dict) -> None:
    """Every picture as WebP, without loss: the website is kept in Git, and the PNG files are four times the size."""
    from concurrent.futures import ThreadPoolExecutor

    from PIL import Image

    def one(png: Path) -> None:
        with Image.open(png) as picture:
            picture.convert('RGB').save(png.with_suffix('.webp'), lossless=True, quality=60, method=4)
        png.unlink()
    with ThreadPoolExecutor() as pool:
        list(pool.map(one, folder.glob('*.png')))
    for name, text in pages.items():
        pages[name] = re.sub(r'(src="images/[^"]+)\.png"', r'\1.webp"', text)


def _history(modules: list[dict], out: Path, footer: str, made: dict, pages: dict) -> None:
    """The history page, and the folder of resources for websites."""
    import history
    import resources
    past = history.read(modules)
    kept = sr.HERE / 'results' / 'snapshots.json'
    snapshots = json.loads(kept.read_text(encoding='utf-8')) if kept.is_file() else []
    book = sbn.summary(modules, past)
    svgs, titles = _capture(book, 'summary', out), resources.titles_of(book)
    pages['history.html'] = _history_page(modules, past, snapshots, svgs, titles, footer)
    resources.write(modules, past, snapshots, made, svgs, titles, FONTS / 'inter/Inter-Variable.woff2', out / 'resources')


def _drawings(module: dict, out: Path) -> dict[str, str]:
    """A module's notation file with every view of it: ``{view: svg}``."""
    return _capture(sbn.book(module, {k: v['word'] for k, v in _stages().items()}), module['meta']['id'].replace('_', '-'), out)


@lru_cache(maxsize=1)
def _workers() -> ProcessPoolExecutor:
    return ProcessPoolExecutor(6, mp_context=multiprocessing.get_context('forkserver'))


def _drawn(text: str, view: str) -> tuple[str, list[str]]:
    """One view as SVG, drawn by Studio's own renderer, and what it found wrong."""
    sys.path[:0] = [str(sr.ROOT / 'web')] * (str(sr.ROOT / 'web') not in sys.path)
    from pgadmin.cdeadmin.ddn_render import painter, scene
    made = scene.build_scene(text, view)
    return painter.draw_scene(made), ['%s: %s' % (view, d.get('message') or d.get('code')) for d in made['diagnostics'] if d.get('severity') in ('error', 'warning')]


def _capture(book: sbn.Book, name: str, out: Path) -> dict[str, str]:
    """Write a notation file and draw every view of it."""
    text = book.text()
    (out / 'diagrams').mkdir(parents=True, exist_ok=True)
    (out / 'diagrams' / ('%s.sbnd' % name)).write_text(text, encoding='utf-8')
    made = dict(zip(book.names, _workers().map(_drawn, [text] * len(book.names), book.names)))
    wrong = [line for _svg, lines in made.values() for line in lines]
    if wrong:
        raise SystemExit('Studio could not draw every diagram: %s' % '; '.join(wrong)[:800])
    return {view: svg for view, (svg, _lines) in made.items()}
