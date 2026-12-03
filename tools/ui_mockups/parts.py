"""Shared parts for the working-screen mockups, and the screen registry that also writes the machine-readable spec table.

A module builder does:

    from parts import *
    S = Module('health_reporter', 'Health Reporter', menus=[...], dock=4, instance='Health Reporter #1', left_title='Monitor Navigator')
    S.screen('01-status', 'Status', tab='Status', groups=[G('View', [('Hosts','server')], [('Services','plug')])], menus_active='Monitor',
             left=..., work=..., right_title='Selected host', right=..., status=(...), note='what this screen shows')
    S.finish()          # writes HTML, renders PNGs (light/dark), writes docs/UI_<MODULE>_SCREENS.md spec table
"""
import json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from lib import *          # noqa: F401,F403
import lib

CSS_EXTRA = (pathlib.Path(__file__).parent / 'work.css').read_text()
if CSS_EXTRA not in lib.CSS:
    lib.CSS += CSS_EXTRA
ROOT = lib.ROOT
OUT = ROOT / 'docs/en_US/design_assets'


class _G(str):
    pass


def G(caption, big=(), stack=()):
    """A tabbed-icon-bar group; remembers its controls for the spec table."""
    g = _G(group(caption, big, stack))
    g.spec = (caption, [l for l, _ in big], [l for l, _ in stack])
    return g


def datagrid(cols, rows, sel=None, num=()):
    th = ''.join(f'<th class="{"n" if i in num else ""}">{e(c)}</th>' for i, c in enumerate(cols))
    body = ''
    for r, row in enumerate(rows):
        tds = ''.join(f'<td class="{"n" if i in num else ""}">{c if isinstance(c, str) and c.startswith("<") else e(c)}</td>' for i, c in enumerate(row))
        body += f'<tr class="{"sel" if sel == r else ""}">{tds}</tr>'
    return f'<div style="overflow:auto"><table class="grid"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def st(text, cls=''):
    return f'<span class="st {cls}">{e(text)}</span>'


def field(label, value='', kind='text', help=''):
    cls = {'text': 'in', 'select': 'in sel', 'area': 'in ta', 'number': 'in'}.get(kind, 'in')
    return f'<div class="fld"><label>{e(label)}</label><div class="{cls}">{e(value)}</div>{f"<div class=hp>{e(help)}</div>" if help else ""}</div>'


def check(label, on=False):
    return f'<div class="chk"><i class="{"on" if on else ""}"></i>{e(label)}</div>'


def fields(*items, cols=2):
    cls = {1: '', 2: 'two', 3: 'three'}[cols]
    return f'<div class="{cls}" style="display:{"grid" if cols>1 else "flex;flex-direction:column;gap:10px"}">{"".join(items)}</div>'


def itabs(names, active=0):
    return '<div class="itabs">' + ''.join(f'<div class="t{" on" if i == active else ""}">{e(n)}</div>' for i, n in enumerate(names)) + '</div>'


def toolbar(*items, search=None):
    s = f'<div class="search">{e(search)}</div>' if search else ''
    return f'<div class="tbar">{"".join(items)}{s}</div>'


def chips(*names, on=0):
    return ''.join(f'<span class="chip{" a" if i == on else ""}">{e(n)}</span>' for i, n in enumerate(names))


def props(pairs):
    return '<dl class="props">' + ''.join(f'<dt>{e(k)}</dt><dd>{v if str(v).startswith("<") else e(v)}</dd>' for k, v in pairs) + '</dl>'


def sec(title):
    return f'<div class="sec">{e(title)}</div>'


def timeline(events):
    """events: (time, text, cls)"""
    return '<div class="tl">' + ''.join(f'<div class="ev {c}"><span class="tm">{e(t)}</span>{e(x)}</div>' for t, x, c in events) + '</div>'


def dialog(title, body, buttons=('Cancel', 'OK'), width=520):
    b = ''.join(f'<span class="btn sm" style="width:auto;padding:4px 12px;{"background:var(--accent);color:#fff;border-color:var(--accent)" if i == len(buttons)-1 else ""}">{e(x)}</span>' for i, x in enumerate(buttons))
    return (f'<div class="dlg-back"><div class="dlg" style="width:{width}px"><div class="h"><span>{e(title)}</span><span>×</span></div>'
            f'<div class="b">{body}</div><div class="f">{b}</div></div></div>')


def over(work_html, dlg_html):
    return f'<div class="ov">{work_html}{dlg_html}</div>'


def canvas(inner_svg, w=800, h=420, height=None):
    return f'<div class="canvas" style="height:{height or h}px"><svg viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg">{inner_svg}</svg></div>'


def node(x, y, w, h, label, sub='', fill='var(--island)', stroke='var(--accent)', tc='var(--fg)'):
    t2 = f'<text x="{x+w/2}" y="{y+h/2+14}" text-anchor="middle" font-size="10" fill="var(--muted)">{e(sub)}</text>' if sub else ''
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
            f'<text x="{x+w/2}" y="{y+h/2+(0 if sub else 4)}" text-anchor="middle" font-size="12" font-weight="600" fill="{tc}">{e(label)}</text>{t2}')


def edge(x1, y1, x2, y2, label='', dash=False, color='var(--muted)'):
    d = ' stroke-dasharray="5 4"' if dash else ''
    l = f'<text x="{(x1+x2)/2}" y="{(y1+y2)/2-5}" text-anchor="middle" font-size="10" fill="var(--muted)">{e(label)}</text>' if label else ''
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.5"{d} marker-end="url(#ar)"/>{l}'


DEFS = '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--muted)"/></marker></defs>'


def code(text, marks=()):
    """marks: {line_number: 'add'|'del'}"""
    lines = text.split('\n')
    return '<div class="code">' + '\n'.join(f'<span class="{dict(marks).get(i+1, "")}">{e(l)}</span>' for i, l in enumerate(lines)) + '</div>'


def wizard(steps, active):
    return '<div class="wiz">' + ''.join(f'<span class="{"on" if i == active else "done" if i < active else ""}">{i+1}. {e(s)}</span>' for i, s in enumerate(steps)) + '</div>'


def kanban(cols):
    return '<div class="kan">' + ''.join(f'<div class="col"><b>{e(t)} · {len(cs)}</b>{"".join(f"<div class=cardi>{e(c)}</div>" for c in cs)}</div>' for t, cs in cols) + '</div>'


def pad(*inner, gap=12):
    return f'<div class="pad" style="gap:{gap}px;flex:1;overflow:auto">{"".join(inner)}</div>'


class Module:
    def __init__(self, folder, name, menus, dock, instance, left_title, docfile=None):
        self.folder, self.name, self.menus, self.dock, self.instance, self.left_title = folder, name, menus, dock, instance, left_title
        self.screens = []
        self.status = 'draft for owner review, 3 December 2026'
        self.notes = ''   # markdown appended to the generated doc (decisions for the owner, gaps found in the specification)
        self.docfile = docfile or ROOT / f'docs/UI_{folder.upper()}_SCREENS.md'

    def screen(self, slug, title, tab, groups, work, left=None, left_title='', right_title=None, right='', status=(), note='',
               menu=None, tabs=None, work_title=None, tib_tabs=None, purpose=''):
        tabs_list = tib_tabs or [('Home', False), (tab, True), ('View', False)]
        html = lib.page(f'{self.name}: {title}', self.menus, menu or self.menus[0], self.dock, lib.tib(self.instance, tabs_list, groups),
                        (left_title or self.left_title) if left is not None else None, left or '', work_title or title, work,
                        right_title, right, status or (f'{self.name} · {title}',), 'MOCKUP · fixture data · ' + f'{self.name}, {title}')
        self.screens.append(dict(slug=slug, title=title, tab=tab, groups=[getattr(g, 'spec', (g[:0], [], [])) for g in groups],
                                 html=html, note=note, purpose=purpose, menu=menu or self.menus[0], drawer=(left_title or self.left_title) if left is not None else 'none',
                                 right=right_title or 'none'))

    def finish(self):
        d = OUT / self.folder
        d.mkdir(parents=True, exist_ok=True)
        jobs = []
        for s in self.screens:
            f = d / f'{s["slug"]}.html'
            f.write_text(s['html'])
            jobs += [[str(f), str(d / f'{s["slug"]}.png'), ''], [str(f), str(d / f'{s["slug"]}-dark.png'), 'dark']]
        shots = ROOT / 'temp-workarea/shots'
        r = subprocess.run(['node', 'mock.js', json.dumps(jobs)], cwd=shots, capture_output=True, text=True)
        print(self.name, len(self.screens), 'screens;', r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:])
        self.write_spec()

    def write_spec(self):
        L = [f'# {self.name}: working screens (spec table)', '',
             f'**Status: {self.status}.** Generated by `tools/ui_mockups/build_{self.folder}.py`; do not edit by hand. '
             f'Mockups: `docs/en_US/design_assets/{self.folder}/`. Fixture data only. Menus for this module: {", ".join(self.menus)}.', '',
             '*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day.*', '',
             '| Screen | File | Drawer | Right drawer | Tab | Icon-bar groups (control, control) |', '| --- | --- | --- | --- | --- | --- |']
        for s in self.screens:
            gs = '; '.join(f'{c} ({", ".join(list(b) + list(sk))})' for c, b, sk in s['groups'])
            L.append(f'| {s["title"]} | `{s["slug"]}.html` | {s["drawer"]} | {s["right"]} | {s["tab"]} | {gs} |')
        L += ['', '## What each screen is for', '']
        for s in self.screens:
            L.append(f'* **{s["title"]}** (`{s["slug"]}`): {s["purpose"] or s["note"]}')
        self.docfile.write_text('\n'.join(L) + '\n' + ('\n' + self.notes.strip() + '\n' if self.notes else ''))
