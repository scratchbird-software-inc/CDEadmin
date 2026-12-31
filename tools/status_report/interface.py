##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The interface pages: every navigator, icon bar, dialog, shared section and icon, each as it was designed and as the program has it. Drawn from the same records as the percentages, from the
program's own bar code (``bars.mjs``) and icon registry (``icons.cjs``), and from the design files in docs/en_US/design_assets. Nothing here changes a figure."""

from __future__ import annotations

import json
import re
from html import escape as e
from pathlib import Path

import draft
import pages
import status_report as sr

DIALOGS = 'web/pgadmin/static/js'
FILES = (('interface.html', 'Overview'), ('navigators.html', 'Navigators'), ('icon-bars.html', 'Icon bars'), ('dialogs.html', 'Dialogs'), ('sections.html', 'Sections'), ('icons.html', 'Actions and icons'))
LEGEND = ('<p class="legend"><span class="tb m-done"><i></i></span> All four elements are there <span class="tb m-some"><i></i></span> Some of them <span class="tb m-none"><i></i></span> Not in the program yet '
          '<span class="tb noart">?</span> No icon has been drawn</p>')


# ---- drawing a bar -----------------------------------------------------------------------------------------------------------------------------------------------------------

def drawing(key: str, program: dict) -> str:
    """The drawing behind an icon key as the program resolves it: the icon catalogue first, then the older registry. Empty when there is none."""
    short = key.removeprefix('tib.')
    return program['drawings'].get(short) or program.get('older', {}).get(short, '')


def _button(label: str, svg: str, mark: str, hint: str, large: bool) -> str:
    said = '%s. %s' % (label, hint)
    return '<span class="tb%s%s%s" role="img" aria-label="%s" title="%s">%s%s</span>' % (
        ' big' if large else '', ' m-%s' % mark if mark else '', '' if svg else ' noart', e(said), e(said), (svg or '?') + ('<i></i>' if mark else ''), '<b>%s</b>' % e(label) if large else '')


def _section(label: str, buttons: list[str]) -> str:
    """One section of a bar: its large buttons, then the small ones in two rows, and its name below."""
    big = [b for b in buttons if b.startswith('<span class="tb big')]
    small = [b for b in buttons if not b.startswith('<span class="tb big')]
    return '<div class="ts"><div class="tsb">%s%s</div><div class="tsf">%s</div></div>' % (''.join(big), '<div class="tsg">%s</div>' % ''.join(small) if small else '', e(label))


def _bar(tabs: list[str], on: str, sections: list[str]) -> str:
    strip = ''.join('<span%s>%s</span>' % (' class="on"' if t == on else '', e(t)) for t in tabs)
    return '<div class="tibar scroll" tabindex="0" role="group" aria-label="Icon bar, tab %s"><div class="tabs">%s</div><div class="tsr">%s</div></div>' % (e(on), strip, ''.join(sections))


def _grouped(items: list, key) -> dict:
    out: dict = {}
    for item in items:
        out.setdefault(key(item), []).append(item)
    return out


def _designed(control: dict, program: dict, large: bool) -> str:
    done = control['elements']
    lacks = [name.lower() for key, name in sr.ELEMENTS if not done[key]]
    mark = 'done' if not lacks else 'some' if len(lacks) < len(sr.ELEMENTS) else 'none'
    return _button(control['label'], program['drawings'].get(control['drawing'] or '', ''), mark, 'All there' if not lacks else 'Still missing: ' + ', '.join(lacks), large)


def designed_bars(area: dict, program: dict) -> str:
    """The bar the design asks for, tab by tab, with the state of each button. The first button of a section is drawn large, which is the program's own rule."""
    accepted = _grouped([c for c in area['controls'] if c['state'] != 'proposed'], lambda c: c['tab'])
    out = []
    for tab, controls in accepted.items():
        sections = [_section(group, [_designed(c, program, not n) for n, c in enumerate(here)]) for group, here in _grouped(controls, lambda c: c['group']).items()]
        out.append(_bar(list(accepted), tab, sections))
    return ''.join(out)


def bar_today(bar: str, program: dict, tabs: list[str] | None = None) -> str:
    """A bar as the program builds it now."""
    large = {tuple(x) for x in program['large'].get(bar, [])}
    sections = []
    for group, buttons in _grouped(program['bars'][bar], lambda b: b['group']).items():
        named = any((group, b['label']) in large for b in buttons)
        sections.append(_section(group, [_button(b['label'], drawing(b['icon'], program), '' if b['enabled'] and b['linked'] else 'off', 'Can be clicked' if b['enabled'] and b['linked'] else 'Shown, and cannot be used yet',
                                                 (group, b['label']) in large or (not named and not n)) for n, b in enumerate(buttons)]))
    name = program['tabs'][bar]
    return _bar(tabs or [name], name, sections)


def area_bars(area: dict, program: dict) -> str:
    """For a work area's own page: the bar as designed, and the bar it has now."""
    if area.get('no_bar'):
        return '<h2>The icon bar</h2><p>%s</p>' % e(area['no_bar'])
    if not any(c['state'] != 'proposed' for c in area['controls']):
        return '<h2>The icon bar</h2><p>No buttons have been accepted for this work area.</p>'
    said = '<h2>The icon bar</h2><h3>As designed, with what is there now</h3>' + LEGEND + designed_bars(area, program) + '<h3>In the program now</h3>'
    if not area.get('bars'):
        return said + '<p>This work area has no icon bar of its own yet.</p>'
    return said + '<p>Drawn from the program\'s own code. A faded button is shown and cannot be used yet.</p>' + ''.join(bar_today(b, program, [program['tabs'][x] for x in area['bars']]) for b in area['bars'])


# ---- the pages -----------------------------------------------------------------------------------------------------------------------------------------------------------------

def _module_file(module: dict) -> str:
    return '%s.html' % module['meta']['id'].replace('_', '-')


def _area_link(module: dict, area: dict, both: bool = True) -> str:
    return '<a href="%s">%s%s</a>' % (pages._area_file(module, area), e(module['meta']['title']) + ', ' if both else '', e(area['title']))


def _balanced(text: str, start: int) -> str:
    depth = 0
    for tag in re.finditer(r'<(/?)div\b[^>]*>', text[start:]):
        depth += -1 if tag.group(1) else 1
        if not depth:
            return text[start:start + tag.end()]
    return ''


def navigator_design(file: str) -> str:
    """The navigator cut out of a design page, as a page of its own. Its scripts are left out."""
    text = (sr.ROOT / file).read_text(encoding='utf-8')
    found = re.search(r'<div class="isl left"', text)
    if not found:
        raise SystemExit('%s no longer holds a navigator.' % file)
    cut = re.sub(r'\son\w+="[^"]*"', '', _balanced(text, found.start()))
    styles = ''.join(re.findall(r'<style[^>]*>.*?</style>', text, re.S))
    return ('<!doctype html><html%%s><head><meta charset="utf-8">%s<style>html,body{margin:0;height:auto;overflow:auto}.isl.left{position:static!important;width:100%%%%!important;max-width:none!important;height:auto!important;border:0;box-shadow:none}'
            '</style></head><body>%s</body></html>' % (styles.replace('%', '%%'), cut.replace('%', '%%')))


def navigators() -> tuple[list[dict], dict]:
    """The navigators, and what the browser step photographed last."""
    kept = sr.HERE / 'results' / 'browser' / 'navigators.json'
    return json.loads((sr.HERE / 'navigators.json').read_text(encoding='utf-8'))['navigators'], json.loads(kept.read_text(encoding='utf-8')) if kept.is_file() else {'photographs': []}


def photograph(navigator: dict) -> str:
    return 'navigator-%s.png' % navigator['module'].replace('_', '-')


def _navigators_page(modules: list[dict]) -> str:
    found, seen = navigators()
    body = ['<h1>Navigators</h1><p class="lead">Each module has a navigator on its left side. The design is beside the program as it is now.</p>']
    known = {m['meta']['id']: m for m in modules}
    for nav in found:
        if nav['module'] not in known:
            continue
        page = navigator_design(nav['design'])
        frames = ''.join('<iframe class="%s-only" sandbox="" loading="lazy" title="Design of the %s" srcdoc="%s"></iframe>' % (tone, e(nav['title']), e(page % (' data-tone="dark"' if tone == 'dark' else ''))) for tone in ('light', 'dark'))
        file = photograph(nav)
        real = ('<figure><img src="images/%s" alt="Screenshot of the %s" loading="lazy"><figcaption>The program on %s. %s</figcaption></figure>' % (file, e(nav['title']), pages._date(seen['date']), e(nav.get('now', '')))
                if file in seen['photographs'] else '<figure><div class="none">No current screenshot</div><figcaption>%s</figcaption></figure>' % e(nav.get('now', '')))
        body.append('<h2>%s</h2><p><a href="%s">%s</a>. %s</p><div class="navs"><figure>%s<figcaption>The design. The names in it are examples.</figcaption></figure>%s</div>' % (
            e(nav['title']), _module_file(known[nav['module']]), e(known[nav['module']]['meta']['title']), e(nav['about']), frames, real))
    return ''.join(body)


def _bars_page(modules: list[dict], program: dict) -> str:
    body = ['<h1>Icon bars</h1><p class="lead">Every tabbed icon bar in the program now, drawn from the program\'s own code.</p>'
            '<p>Rest the pointer on a button for its name. A faded button is shown and cannot be used yet. The bar each work area should have is on that work area\'s own page.</p>']
    owner = {}
    for m in modules:
        for a in m['areas']:
            for bar in a.get('bars') or []:
                owner.setdefault(bar, []).append((m, a))
    for m in modules:
        if m['meta'].get('kind') == 'tools':
            continue
        mine = [b for b in program['bars'] if any(x is m for x, _a in owner.get(b, [])) or b.partition(':')[0] == m['meta']['id']]
        body.append('<h2>%s</h2>' % e(m['meta']['title']))
        if not mine:
            body.append('<p>This module has no icon bar yet.</p>')
        for used, bars in _grouped(mine, lambda b: ', '.join(_area_link(x, a, x is not m) for x, a in owner.get(b, []))).items():
            body.append('<h3>%s</h3>' % (used or 'Shared by the whole module') + ''.join(bar_today(b, program, [program['tabs'][x] for x in bars]) for b in bars))
        without = [a for a in m['areas'] if not a.get('bars') and not a.get('no_bar') and any(c['state'] != 'proposed' for c in a['controls'])]
        if without:
            body.append('<p>No icon bar of their own yet: %s.</p>' % ', '.join(_area_link(m, a, False) for a in without))
    return ''.join(body)


# ---- dialogs -------------------------------------------------------------------------------------------------------------------------------------------------------------------

def dialog_drawing(dialog: dict) -> str:
    """A sketch of a dialog from its recorded parts, each with its state. It is a sketch of what has to be in it, not of its layout."""
    parts = [p for p in dialog['parts'] if p['state'] != 'proposed' and p['label'] != 'Opens as a dialog']

    def mark(part: dict) -> str:
        symbol, word, tone = pages.STATE[part['state']]
        return '<span class="t-%s" title="%s">%s</span>' % (tone, word, pages._symbol(*symbol))
    fields = ''.join('<li>%s <span>%s</span></li>' % (mark(p), e(p['label'])) for p in parts if not p['label'].endswith(' button'))
    buttons = ''.join('<span class="db">%s %s</span>' % (mark(p), e(p['label'].removesuffix(' button'))) for p in parts if p['label'].endswith(' button'))
    return '<div class="dlg"><div class="dt">%s</div><ul>%s</ul>%s</div>' % (e(dialog['title']), fields, '<div class="df">%s</div>' % buttons if buttons else '')


def _kinds(modules: list[dict]) -> dict[str, str]:
    return {d['id']: d['kind'] for m in modules if m['meta']['id'] in draft.SHORT for a in draft.specified(m['meta']['id']) for d in a['dialogs']}


def source_dialogs(modules: list[dict]) -> list[dict]:
    """Every dialog or panel file in the program's screen code, with the work areas whose records point at it."""
    cited: dict[str, dict] = {}
    for m in modules:
        for a in m['areas']:
            for item in a['controls'] + [p for d in a.get('dialogs', []) for p in d['parts']]:
                for proof in item.get('evidence', []):
                    cited.setdefault(proof['file'], {})[a['id']] = (m, a)
    root = sr.ROOT / DIALOGS
    files = sorted(root.glob('Dialogs/*.jsx')) + sorted((root / 'cdeadmin_ui').rglob('*Dialog*.jsx'))
    skip = {'index', 'Dialog', 'DialogLayout'}
    return [{'file': str(p.relative_to(sr.ROOT)), 'name': re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', re.sub(r'(Dialogs?|Content|View)$', '', p.stem)), 'older': p.parent.name == 'Dialogs',
             'areas': list(cited.get(str(p.relative_to(sr.ROOT)), {}).values())} for p in files if p.stem not in skip]


def _dialogs_page(modules: list[dict]) -> str:
    kinds, count, body = _kinds(modules), 0, []
    for m in modules:
        rows = []
        for owner, dialog in [(a, d) for a in m['areas'] for d in a.get('dialogs', [])] + [(None, d) for d in m['shared']]:
            count += 1
            where = _area_link(m, owner, False) if owner else '<a href="%s">Shared</a>, used by %s' % (pages._dialog_file(m, dialog), pages._users(m, dialog))
            window = next((p for p in dialog['parts'] if p['label'] == 'Opens as a dialog'), None)
            form = '' if window is None or window['state'] == 'working' else '<small class="req">Not a dialog of its own yet</small>'
            rows.append('<tr id="%s"><td>%s</td><td><b>%s</b><small class="req">%s</small><p class="small">%s</p></td><td>%s%s<small class="req">%d of %d parts do their job</small></td></tr>' % (
                e(dialog['id']), dialog_drawing(dialog), e(dialog['title']), e(kinds.get(dialog['id'], '')), where, pages._stage(dialog), form, dialog['totals']['working'], dialog['totals']['accepted']))
        if rows:
            body.append('<h2>%s</h2>%s' % (e(m['meta']['title']), pages._table(['Sketch', 'Dialog', 'Status'], rows, 'dialogs')))
    found = source_dialogs(modules)
    bare = [d for d in found if not d['areas']]
    rows = ['<tr><td>%s</td><td><code>%s</code></td><td>%s</td></tr>' % (e(d['name']), e(d['file'].removeprefix(DIALOGS + '/')), ', '.join(_area_link(m, a) for m, a in d['areas']) or 'No record points at it') for d in found]
    return ('<h1>Dialogs</h1><p class="lead">%d dialogs that the design asks for, and the dialog files that the program has now.</p>'
            '<p>Each sketch lists what has to be in the dialog and whether it is there. It does not show the layout. A filled mark works, a half mark is partly there, and an empty one is missing. A dialog whose parts are done in a panel or on the page is marked '
            '&ldquo;Not a dialog of its own yet&rdquo;.</p>' % count + ''.join(body)
            + '<h2>Dialog files in the program</h2><p>%d files. The records point at %d of them. The other %d have not been checked one by one: some are shared pieces, and some belong to screens that are due for removal.</p><details><summary>All %d files</summary>%s</details>' % (
                len(found), len(found) - len(bare), len(bare), len(found), pages._table(['Name', 'File', 'Checked as part of'], rows)))


# ---- sections ------------------------------------------------------------------------------------------------------------------------------------------------------------------

def shared_sections() -> list[dict]:
    """The shared sections as docs/visual-specification/sections.md describes them."""
    text, names = sr._source('docs/visual-specification/sections.md') or '', json.loads((sr.HERE / 'sections.json').read_text(encoding='utf-8'))
    out = []
    for block in re.split(r'^## ', text, flags=re.M)[1:]:
        title = block.split('\n')[0].strip()
        about = block.split('\n\n')[1].strip()
        out.append({'title': title, 'names': names.get(title, [title]), 'about': about, **{key: (re.search(r'^\*\*%s\.\*\* (.+)$' % word, block, re.M) or [None, ''])[1] for key, word in (('rule', 'Behaviour'), ('variants', 'Variants'))}})
    return out


def _uses(modules: list[dict], names: list[str]) -> list[tuple[dict, dict, str, list[dict]]]:
    """Every group of accepted buttons with one of these names."""
    return [(m, a, line['tab'], line['items']) for m in modules for a in m['areas'] if not a.get('no_bar') for line in a.get('lines', []) if line['kind'] == 'group' and line['group'] in names]


def _key(label: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', label.lower().rstrip('…')).strip()


def _sections_page(modules: list[dict], program: dict) -> str:
    body = ['<h1>Sections</h1><p class="lead">A section is a group of buttons on a tab. The same section should look and behave the same wherever it is used.</p>', '<h2>Shared sections</h2>',
            '<p>Each is drawn with every button that any work area puts in it, so that they can be compared.</p>', LEGEND]
    shared = shared_sections()
    for section in shared:
        uses = _uses(modules, section['names'])
        union = _grouped([c for _m, _a, _t, items in uses for c in items], lambda c: _key(c['label']))
        buttons = []
        for n, same in enumerate(union.values()):
            full, none = [all(c['elements'].values()) for c in same], [not any(c['elements'].values()) for c in same]
            mark, art = 'done' if all(full) else 'none' if all(none) else 'some', next((c['drawing'] for c in same if c['drawing']), '')
            buttons.append(_button(same[0]['label'], program['drawings'].get(art, ''), mark, 'In %d work area%s' % (len(same), '' if len(same) == 1 else 's'), not n))
        rows = ['<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (_area_link(m, a), e(t), ', '.join(e(c['label']) for c in items)) for m, a, t, items in uses]
        body.append('<h3 id="%s">%s</h3><p>%s %s</p>%s' % (draft.slug(section['title']), e(section['title']), e(section['about']), e(section['rule']), '<p class="small">Differs by: %s</p>' % e(section['variants']) if section['variants'] else ''))
        body.append('<div class="tibar scroll" tabindex="0" role="group" aria-label="%s"><div class="tsr">%s</div></div><details><summary>Used in %d places</summary>%s</details>' % (e(section['title']), _section(section['title'], buttons), len(uses), pages._table(['Work area', 'Tab', 'Buttons'], rows)) if uses else '<p>No accepted work area uses it.</p>')
    claimed = {n for s in shared for n in s['names']}
    again = {}
    for m in modules:
        for a in m['areas']:
            for line in [] if a.get('no_bar') else a.get('lines', []):
                if line['kind'] == 'group' and line['group'] not in claimed:
                    again.setdefault(line['group'], []).append((m, a, line['items']))
    again = {g: u for g, u in again.items() if len(u) > 2}
    body.append('<h2>Names used in several places</h2><p>These sections have one name in three or more places and are not on the list of shared sections. For each, either the buttons should match, or the names should differ.</p>')
    body.append(pages._table(['Section', 'Work areas', 'Buttons'], ['<tr><th scope="row">%s</th><td>%s</td><td>%s</td></tr>' % (
        e(g), ', '.join(_area_link(m, a) for m, a, _i in u), e(', '.join(dict.fromkeys(c['label'] for _m, _a, items in u for c in items)))) for g, u in sorted(again.items(), key=lambda x: -len(x[1]))]))
    body.append('<h2>The program\'s own standard sections</h2><p>The program has a list of %d standard sections with %d actions, used by the older work surfaces. It was made before the shared sections above, and the two lists have not been joined.</p>' % (len(program['sections']), len(program['actions'])))
    acts = _grouped(program['actions'], lambda a: a['section'])
    for section in program['sections']:
        buttons = [_button(a['label'], drawing(a['icon'], program), '', a['hint'], a['large']) for a in acts.get(section['id'], [])]
        body.append('<h3>%s</h3><p>%s</p><div class="tibar scroll" tabindex="0" role="group" aria-label="%s"><div class="tsr">%s</div></div>' % (e(section['title']), e(section['summary']), e(section['title']), _section(section['title'], buttons)))
    return ''.join(body)


# ---- actions and icons -------------------------------------------------------------------------------------------------------------------------------------------------------------

def actions(modules: list[dict], program: dict) -> list[dict]:
    """Every accepted action once, whatever number of work areas have it, with what its icon still needs. ``shows`` is the icon its button has today."""
    found: dict[str, dict] = {}
    for m in modules:
        if m['meta'].get('kind') == 'tools':
            continue
        for a in m['areas']:
            for c in [] if a.get('no_bar') else a['controls']:
                here = found.setdefault(_key(c['label']), {'label': c['label'], 'drawing': None, 'icon': [], 'shows': set(), 'areas': [], 'accepted': False})
                here['drawing'] = here['drawing'] or c['drawing'] or sr.own_icon(c['label'], program, a.get('module', ''))
                if c['state'] == 'proposed':
                    continue
                here['accepted'] = True
                here['areas'].append((m, a))
                button = sr.button_of(c, a, program)
                here['icon'].append(c['elements']['icon'])
                if button:
                    here['shows'].add(button['icon'])
    for item in found.values():
        item['status'] = 'shown' if item['icon'] and all(item['icon']) else 'waiting' if item['drawing'] else 'shown' if any(item['icon']) else 'needed'
    return sorted(found.values(), key=lambda x: x['label'].lower())


def suggestions() -> dict[str, str]:
    """The icon the design list proposes as a stand-in for an action that has none: ``{action: icon key}``."""
    return {_key(label): key for label, key in re.findall(r'^\| (.+?) → (tib\.\w+) \|', sr._source('docs/visual-specification/icons.md') or '', re.M)}


def _icons_page(modules: list[dict], program: dict) -> str:
    every = actions(modules, program)
    accepted, ideas = [a for a in every if a['accepted']], [a for a in every if not a['accepted']]
    parts = {s: [a for a in accepted if a['status'] == s] for s in ('needed', 'waiting', 'shown')}

    def where(item: dict) -> str:
        names = dict.fromkeys(_area_link(m, a) for m, a in item['areas'])
        return ', '.join(names)

    def borrowed(item: dict) -> str:
        return ''.join('<span class="ic">%s</span>' % (drawing(k, program) or '<span class="noicon"></span>') for k in sorted(item['shows']) if drawing(k, program))
    stand_in = suggestions()
    needed = ['<tr><th scope="row">%s</th><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(a['label']), '<span class="t-muted">No button on an icon bar yet</span>' if not a['shows'] else borrowed(a) or 'A blank mark',
                                                                                      '<span class="ic">%s</span>' % drawing(stand_in[_key(a['label'])], program) if _key(a['label']) in stand_in else '', where(a)) for a in parts['needed']]
    same = {}
    for key, svg in program['drawings'].items():
        same.setdefault(svg, []).append(key)
    alike = [(svg, keys) for svg, keys in same.items() if len(keys) > 1]

    def grid(items: list[dict]) -> str:
        return '<ul class="icons">%s</ul>' % ''.join('<li title="%s"><span class="ic">%s</span>%s</li>' % (
            e(', '.join(dict.fromkeys('%s, %s' % (m['meta']['title'], a['title']) for m, a in i['areas'])) or 'Proposed'),
            program['drawings'].get(i['drawing'] or '') or next((drawing(k, program) for k in i['shows'] if drawing(k, program)), '<span class="noicon"></span>'), e(i['label'])) for i in items)
    return ('<h1>Actions and icons</h1><p class="lead">%d different actions are accepted into the design. %d still need an icon drawn.</p>' % (len(accepted), len(parts['needed']))
            + pages._facts([('Need a drawing', str(len(parts['needed']))), ('Drawn, not shown everywhere yet', str(len(parts['waiting']))), ('Shown', str(len(parts['shown'])))])
            + '<p>An action that several work areas have, such as Export, is here once. Many of the drawings were put together by a program from simple parts, and are first drafts for a designer to improve.</p>'
            + '<h2>Icons to draw</h2><p>These actions have no drawing of their own. Where the program has the button, the icon that it borrows today is shown. The stand-in is what the design list suggests until there is a drawing.</p>' + pages._table(['Action', 'Shows today', 'Stand-in', 'Used in'], needed, 'icons-needed')
            + '<h2>Drawn, not shown everywhere yet</h2><p>The icon exists, and at least one button that should show it does not, or the button is not in the program yet.</p>' + grid(parts['waiting'])
            + '<h2>Shown</h2>' + grid(parts['shown'])
            + '<h2>Drawings that look the same</h2><p>%d drawings are used under more than one name, so those actions cannot be told apart by their icon.</p><ul class="icons">%s</ul>' % (
                len(alike), ''.join('<li><span class="ic">%s</span>%s</li>' % (svg, e(', '.join(k.replace('_', ' ') for k in keys))) for svg, keys in alike))
            + '<h2>For proposals</h2><p>%d proposed actions. None is accepted, so none is counted above. %d of them have a drawing.</p><details><summary>Show them</summary>%s</details>' % (len(ideas), sum(bool(i['drawing']) for i in ideas), grid(ideas)))


def _overview(modules: list[dict], program: dict) -> str:
    every, found = [a for a in actions(modules, program) if a['accepted']], navigators()[0]
    count = sum(len(a.get('dialogs', [])) for m in modules for a in m['areas']) + sum(len(m['shared']) for m in modules)
    rows = [('navigators.html', 'Navigators', '%d navigators: the design beside the program' % len(found)), ('icon-bars.html', 'Icon bars', '%d icon bar tabs that the program has now' % len(program['bars'])),
            ('dialogs.html', 'Dialogs', '%d dialogs, each with a sketch and its status' % count), ('sections.html', 'Sections', 'The %d shared sections, and the %d standard ones in the program' % (len(shared_sections()), len(program['sections']))),
            ('icons.html', 'Actions and icons', '%d actions, and the %d icons that still have to be drawn' % (len(every), sum(a['status'] == 'needed' for a in every)))]
    return '<h1>The interface</h1><p class="lead">What the screens are made of, as designed and as built.</p>' + pages._table(['Page', 'What is on it'], ['<tr><th scope="row"><a href="%s">%s</a></th><td>%s</td></tr>' % (f, e(t), e(s)) for f, t, s in rows])


def build(modules: list[dict], footer: str) -> dict[str, str]:
    """``{file: page}``."""
    program = next(m['program'] for m in modules if 'program' in m)
    bodies = {'interface.html': _overview(modules, program), 'navigators.html': _navigators_page(modules), 'icon-bars.html': _bars_page(modules, program), 'dialogs.html': _dialogs_page(modules), 'sections.html': _sections_page(modules, program), 'icons.html': _icons_page(modules, program)}
    return {file: pages._page('%s, interface' % title if file != 'interface.html' else 'The interface', bodies[file], tabs=FILES, here=file, footer=footer) for file, title in FILES}
