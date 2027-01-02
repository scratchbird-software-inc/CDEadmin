##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""What a website can include: charts as SVG files that need nothing else, the figures as JSON, and small pieces of HTML.

File names are stable, so a site can link to them and only the contents change. ``manifest.json`` names every file with its hash, and says which commit and rules it was made from.
Nothing here holds a person's name or address, a commit message, or the text of a finding that is about security."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
from functools import lru_cache
from html import escape as e
from pathlib import Path

import covered
import sbn
import status_report as sr

FORMAT = 'sbstudio-status@1'


@lru_cache(maxsize=4)
def _letters(font: Path, letters: str) -> str:
    """A font with these letters only, as base64."""
    from fontTools import subset
    options = subset.Options(flavor='woff2', layout_features=['kern', 'liga', 'calt', 'ccmp', 'mark'])
    loaded = subset.load_font(str(font), options)
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=[ord(c) for c in letters])
    cutter.subset(loaded)
    held = io.BytesIO()
    subset.save_font(loaded, held, options)
    return base64.b64encode(held.getvalue()).decode()


def _used(*svgs: str) -> str:
    return ''.join(sorted(set(re.sub(r'<[^>]*>', '', ''.join(svgs))) | {' '}))


def with_font(svg: str, font: Path, letters: str = '') -> str:
    """The SVG with the letters it uses inside it: a picture shown through ``<img>`` cannot use a font of the page around it."""
    face = '<style>@font-face{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,%s) format("woff2")}</style>' % _letters(font, letters or _used(svg))
    return re.sub(r'(<svg\b[^>]*>)', lambda m: m.group(1) + face, svg, count=1)


def figures(modules: list[dict], past: dict, snapshots: list[dict], made: dict) -> dict:
    """The whole report as data, for a site to draw in its own way or for a program to project from."""
    def control(item: dict, starts: dict) -> dict:
        return {'id': item['id'], 'name': item['label'], 'requirement': item.get('requirement'), 'complexity': item['complexity'], 'weight': sr.weight_of(item), 'state': item['state'],
                'elements': item.get('elements'), 'proven_by_tests': item['tested'], 'seen': item.get('seen'), 'note': item.get('note'), 'code_complete_since': starts.get(item['id'])}

    def parts_of(line: dict, area: dict) -> dict:
        """How many accepted parts a group or dialog has, and how many do their job or some of it. The module pages of the website are marked from this."""
        if line['kind'] == 'group':
            totals = sr.count(line['items'])
        elif line['kind'] == 'dialog':
            totals = next(d for d in area['dialogs'] if d['id'] == line['id'])['totals']
        else:
            use = next(u for u in area['uses'] if u['shared']['id'] == line['id'])
            totals = use['shared']['totals'] if use['state'] == 'working' else {**use['shared']['totals'], 'working': 0}
        return {key: totals[key] for key in ('accepted', 'working', 'partly')}
    out = []
    for m in modules:
        here = past[m['meta']['id']]
        out.append({'id': m['meta']['id'], 'title': m['meta']['title'], 'summary': m['meta']['summary'], 'stage': m['stage'], 'percent': m['percent'], 'totals': m['totals'],
                    'areas': [{'id': a['id'], 'title': a['title'], 'stage': a['stage'], 'percent': a['percent'], 'weight': a['weight'], 'needs': [d['on'] for d in a.get('depends_on', [])],
                               'lines': [{'title': line['title'], 'kind': line['kind'], **parts_of(line, a)} for line in a.get('lines', [])],
                               'controls': [control(c, here['since']) for c in a['controls'] if c['state'] != 'proposed']} for a in m['areas']],
                    'history': {'basis': 'Reconstructed from Git: the day all the code and tests of a control were first there. It does not say the control worked on that day.', 'days': here['days'], 'spans': here['spans']},
                    'forecast': here['forecast'] and {**here['forecast'], 'unit': 'hours of active work seen in commits', 'covers': 'only the jobs of controls that are partly done or missing; not icon bars, repairs, live-server tests, translation or a person\'s acceptance'}})
    findings = [{k: f[k] for k in ('number', 'title', 'kind', 'severity', 'state', 'found', 'where', 'controls')} for f in sr.load_findings()]
    config = sr.settings()
    return {'format': FORMAT, 'project': config['project']['name'], 'made_from': made, 'rules': config['rules_version'], 'license': 'PostgreSQL',
            'note': 'The figures describe the working copy, which has code changes that are not committed yet.' if made['uncommitted_code'] else 'The figures describe the commit.',
            'complexity': {c['id']: c['weight'] for c in config['complexity']}, 'modules': out, 'modules_not_audited': config['modules_not_audited'], 'not_audited': covered.rules()['not_audited'], 'scope_changes': config['scope_changes'], 'security_faults_open': config['security_faults'], 'findings': findings, 'recorded': snapshots}


def _table(modules: list[dict]) -> str:
    words = {s['id']: s['word'] for s in sr.settings()['stages']}
    rows = ''.join('<tr><th scope="row">%s</th><td>%s</td><td>%d%%</td><td>%d of %d</td></tr>' % (e(m['meta']['title']), e(words[m['stage']]), m['percent'], m['totals']['working'], m['totals']['accepted']) for m in modules)
    rows += ''.join('<tr><th scope="row">%s</th><td colspan="3">Not audited yet</td></tr>' % e(name) for name in sr.settings()['modules_not_audited'])
    return '<table class="sbstudio-status"><thead><tr><th scope="col">Module</th><th scope="col">Stage</th><th scope="col">Done</th><th scope="col">Controls that do their job</th></tr></thead><tbody>%s</tbody></table>\n' % rows


def write(modules: list[dict], past: dict, snapshots: list[dict], made: dict, charts: dict[str, str], titles: dict[str, str], font: Path, out: Path) -> dict:
    """Write the folder and return its manifest."""
    letters = _used(*charts.values())          # one cut of the font for all of them: cutting it is the slow part
    files: dict[str, bytes] = {'charts/%s.svg' % name: with_font(svg, font, letters).encode() for name, svg in charts.items()}
    files['status.json'] = (json.dumps(figures(modules, past, snapshots, made), indent=1, ensure_ascii=False, default=str) + '\n').encode()
    files['fragments/modules.html'] = _table(modules).encode()
    for name in charts:
        files['fragments/%s.html' % name] = ('<figure class="sbstudio-status"><img src="charts/%s.svg" alt="%s" loading="lazy" style="max-width:100%%;height:auto"></figure>\n' % (name, e(titles[name]))).encode()
    files['example.html'] = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Example: the status resources in a plain page</title><body>%s%s</body></html>\n' % (
        files['fragments/modules.html'].decode(), ''.join(files['fragments/%s.html' % n].decode() for n in charts))).encode()
    files['LICENSE.txt'] = b'The charts, figures and text are under the PostgreSQL Licence.\nThe letters inside the SVG files are from Inter, under the SIL Open Font License 1.1 (https://openfontlicense.org).\n'
    for name, data in files.items():
        path = Path(out) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = {'format': FORMAT, 'made_from': made, 'rules': sr.settings()['rules_version'], 'license': 'PostgreSQL', 'files': {n: hashlib.sha256(d).hexdigest() for n, d in sorted(files.items())}}
    (Path(out) / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf-8')
    return manifest


def titles_of(book: sbn.Book) -> dict[str, str]:
    return {vid: title for vid, title in re.findall(r'^view "([^"]+)" as "[^"]+"\n    with\n        id "[^"]+"\n        title "((?:[^"]|"")*)"', book.text(), re.M)}
