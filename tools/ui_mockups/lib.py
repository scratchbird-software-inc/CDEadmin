"""Builds the UI mockups from a small description.

The chrome (top menu, dock, tabbed icon bar, islands, tree) is the same as the Analytics mockups in
docs/en_US/design_assets/analytics, copied into chrome.css and chrome.js.  A page is: top menus, dock, the module's
tabbed icon bar, a left drawer, the work area, an optional right drawer, and a status line.  All data in a
mockup is fixture data and is labelled so.
"""
import html
import pathlib
import re

HERE = pathlib.Path(__file__).parent
CSS = (HERE / 'chrome.css').read_text() + (HERE / 'home.css').read_text()
JS = (HERE / 'chrome.js').read_text()
ROOT = HERE.parent.parent
BI = (ROOT / 'docs/en_US/design_assets/analytics/01-library.html').read_text()
_DOCK = re.search(r'<div class="dock">.*?</div></div><div class="area3">', BI, re.S).group(0)
DOCK_ITEMS = re.findall(r'<div class="d[^"]*">.*?</div>', _DOCK[:-len('</div><div class="area3">')].replace('<div class="dock">', '', 1), re.S)

ICONS = {
    'new': '<path d="M6 3h8l4 4v14H6z"/><path d="M12 11v6M9 14h6"/>',
    'db': '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    'grid': '<rect x="3" y="4" width="18" height="16"/><path d="M3 9h18M9 4v16"/>',
    'play': '<path d="M7 4l13 8-13 8z"/>',
    'compare': '<path d="M8 4v16M16 4v16M4 8h8M12 16h8"/>',
    'import': '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
    'export': '<path d="M12 15V3M7 8l5-5 5 5M4 20h16"/>',
    'bell': '<path d="M6 17V11a6 6 0 0112 0v6l2 2H4zM10 21h4"/>',
    'warn': '<path d="M12 3l10 18H2zM12 10v5M12 18v.5"/>',
    'check': '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    'server': '<rect x="3" y="4" width="18" height="6"/><rect x="3" y="14" width="18" height="6"/><path d="M7 7h.5M7 17h.5"/>',
    'chart': '<path d="M4 20V4M4 20h16M8 16v-5M13 16V8M18 16v-9"/>',
    'doc': '<path d="M6 3h8l4 4v14H6z"/><path d="M9 12h6M9 16h6"/>',
    'refresh': '<path d="M20 6v5h-5M4 18v-5h5"/><path d="M19 11a7 7 0 00-13-3M5 13a7 7 0 0013 3"/>',
    'gear': '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3"/>',
    'star': '<path d="M12 3l2.7 5.8 6.3.8-4.6 4.3 1.2 6.3L12 17l-5.6 3.2 1.2-6.3L3 9.6l6.3-.8z"/>',
    'plug': '<path d="M9 3v5M15 3v5M6 8h12v4a6 6 0 01-12 0zM12 18v3"/>',
    'folder': '<path d="M3 6h7l2 2h9v11H3z"/>',
    'shield': '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    'book': '<path d="M5 4h11a3 3 0 013 3v13H8a3 3 0 01-3-3z"/><path d="M5 17a3 3 0 013-3h11"/>',
    'box': '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12L4 7.5M12 12v9"/>',
    'calendar': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    'lock': '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 018 0v4"/>',
    'map': '<circle cx="6" cy="7" r="2.5"/><circle cx="18" cy="7" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8 8l3 8M16 8l-3 8M8.5 7h7"/>',
    'git': '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="9" r="2"/><path d="M6 7v10M18 11c0 4-6 3-12 6"/>',
    'mail': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    'sign': '<path d="M4 20h16M6 16l9-9 3 3-9 9H6z"/>',
    'pulse': '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
    'tree': '<rect x="3" y="3" width="6" height="5"/><rect x="15" y="9" width="6" height="5"/><rect x="15" y="17" width="6" height="4"/><path d="M6 8v11h9M6 11.5h9"/>',
    'cube': '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12L4 7.5M12 12v9"/>',
    'bulb': '<path d="M9 18h6M10 21h4M12 3a6 6 0 00-4 10c1 1 1 2 1 3h6c0-1 0-2 1-3a6 6 0 00-4-10z"/>',
}


def svg(name, style=''):
    return f'<svg viewBox="0 0 24 24"{(" style=" + chr(34) + style + chr(34)) if style else ""}>{ICONS.get(name, ICONS["doc"])}</svg>'


def e(text):
    return html.escape(str(text), quote=True)


def btn(label, icon='doc', small=False, tip=None):
    cls = 'btn sm' if small else 'btn'
    return f'<div class="{cls}" title="{e(tip or label)}">{svg(icon)}<span>{e(label)}</span></div>'


def group(caption, big=(), stack=()):
    """big: [(label, icon)], stack: [(label, icon)] shown as small buttons beside them."""
    parts = ''.join(btn(l, i) for l, i in big)
    st = ''.join(btn(l, i, small=True) for l, i in stack)
    inner = parts + (f'<div class="stack">{st}</div>' if st else '')
    return f'<div class="g"><div class="row">{inner}</div><div class="cap">{e(caption)}</div></div>'


def tib(instance, tabs, groups):
    strip = (f'<div class="strip"><div class="q">{svg("new")}{svg("doc")}{svg("refresh")}{svg("refresh")}</div>'
             f'<div class="inst">{e(instance)}<span class="x">{svg("gear", "width:12px;height:12px")}</span></div>'
             f'<div class="sp"></div><div class="cl">{svg("grid")}{svg("gear")}</div></div>')
    tabs_html = ''.join(f'<div class="t{" on" if on else ""}">{e(n)}</div>' for n, on in tabs)
    return f'<div class="isl tib">{strip}<div class="tabs">{tabs_html}</div><div class="groups">{"".join(groups)}</div></div>'


def tree(nodes):
    """nodes: (depth, state, label, kind, count) with state in 'open','closed','leaf','sel'."""
    out, last_at = [], {}
    for idx, (d, st, label, kind, count) in enumerate(nodes):
        nxt = nodes[idx + 1][0] if idx + 1 < len(nodes) else -1
        # draw guides
        guides = ''
        for lvl in range(d):
            sibling_follows = any(n[0] == lvl + 1 for n in nodes[idx + 1:] if n[0] <= lvl + 1)
            # find whether a later node at depth lvl+1 exists before any node at depth <= lvl
            follows = False
            for n in nodes[idx + 1:]:
                if n[0] <= lvl:
                    break
                if n[0] == lvl + 1:
                    follows = True
                    break
            cls = ('t' if follows else 'e') if lvl == d - 1 else ('v' if follows else '')
            guides += f'<span class="sg {cls}"></span>'
        is_open = st == 'open'
        has_kids = st in ('open', 'closed')
        toggle = (f'<span class="slot{" stem" if is_open else ""}"><button class="tg" aria-label="{"Collapse" if is_open else "Expand"}">{"−" if is_open else "+"}</button></span>'
                  if has_kids else '<span class="slot"></span>')
        sel = ' sel' if st == 'sel' else ''
        ct = f'<span class="ct">{e(count)}</span>' if count else ''
        out.append(f'<div class="n{sel}" data-d="{d}" data-o="{1 if is_open else 0}" data-t="{1 if has_kids else 0}">'
                   f'{guides}{toggle}<span class="ico k-{kind}">{svg({"db":"db","table":"grid","star":"star","user":"user","chart":"chart"}.get(kind, "folder"))}</span><span>{e(label)}</span>{ct}</div>')
    return '<div class="tree">' + ''.join(out) + '</div>'


def page(title, menus, active_menu, dock_active, tib_html, left_title, left_html, work_title, work_html,
         right_title=None, right_html='', status=(), cap='', dh_extra=''):
    top_menus = ''.join(f'<div class="m{" on" if m == active_menu else ""}">{e(m)}</div>' for m in menus)
    dock = ''.join(re.sub(r'class="d[^"]*"', 'class="d' + (' on' if i == dock_active else '') + '"', it, count=1)
                   for i, it in enumerate(DOCK_ITEMS))
    right = (f'<div class="isl right"><div class="dh"><span>{e(right_title)}</span></div>{right_html}</div>'
             if right_title else '')
    pills = ''.join(f'<span class="pill">{e(p)}</span>' for p in status)
    icons = iter(['new', 'refresh', 'grid', 'gear'])
    left_html = re.sub(r'<span class="nt( on)?"></span>', lambda m: f'<span class="nt{m.group(1) or ""}">{svg(next(icons, "doc"))}</span>', left_html)
    left = (f'<div class="isl left"><div class="dh"><span>{e(left_title)}</span></div>{left_html}</div>'
            if left_title else '')
    return (f'<!doctype html><html lang="en" data-tone="light"><head><meta charset="utf-8"><title>{e(title)}</title>'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style></head><body>'
            f'<div class="top"><div class="logo"></div>{top_menus}<div class="sp"></div><span class="r">EN ▾</span>'
            f'<span class="r">Settings</span><span class="r" onclick="var d=document.documentElement;d.dataset.tone=d.dataset.tone===\'dark\'?\'light\':\'dark\'">Light / Dark</span></div>'
            f'<div class="body"><div class="dock">{dock}</div><div class="area3">{tib_html}'
            f'<div class="main wrap">{left}'
            f'<div class="isl work"><div class="dh"><span>{e(work_title)}</span>{dh_extra}</div>{work_html}</div>{right}</div>'
            f'<div class="isl status">{pills}</div></div></div>'
            f'<div class="cap-bar">{e(cap)}</div><script>{JS}</script></body></html>')


# Reusable Home pieces ------------------------------------------------------------------------------------------
def kpi(value, label, cls=''):
    return f'<div class="kpi {cls}"><b>{e(value)}</b><small>{e(label)}</small></div>'


def band(title, inner, aside=''):
    return f'<div class="band"><h3>{e(title)}<span>{aside}</span></h3>{inner}</div>'


def start_tile(title, sub, icon):
    return f'<div class="tile start"><div class="t"><span class="ic">{svg(icon)}</span>{e(title)}</div><div class="s">{e(sub)}</div></div>'


def li(dot, text, why='', when=''):
    return (f'<div class="li"><span class="dot {dot}"></span><span>{e(text)}</span>'
            f'<span class="why">{e(why)}</span><span class="w">{e(when)}</span></div>')


# Drawer types other than the tree ------------------------------------------------------------------------------
def library(filters, rows):
    """filters: [(label, count, on)], rows: [(dot, name, sub, when)]"""
    f = ''.join(f'<div class="lf{" on" if on else ""}"><span>{e(l)}</span><span class="ct">{e(c)}</span></div>' for l, c, on in filters)
    r = ''.join(f'<div class="lr"><span class="dot {d}"></span><div><b>{e(n)}</b><div class="s">{e(sub)}</div></div><span class="w">{e(w)}</span></div>'
                for d, n, sub, w in rows)
    return f'<div class="lib"><div class="lfs">{f}</div><div class="lrs">{r}</div></div>'


def board(groups):
    """groups: [(title, count, [(dot, name, state)])]"""
    out = ''
    for title, count, items in groups:
        rows = ''.join(f'<div class="br"><span class="dot {d}"></span><span>{e(n)}</span><span class="w">{e(st)}</span></div>' for d, n, st in items)
        out += f'<div class="bg"><div class="bh">{e(title)}<span class="ct">{e(count)}</span></div>{rows}</div>'
    return f'<div class="board">{out}</div>'


def fullscreen(title, work_html, cap=''):
    """The locked dashboard: only the work area, filling the window.  A click opens the unlock dialog."""
    return (f'<!doctype html><html lang="en" data-tone="light"><head><meta charset="utf-8"><title>{e(title)}</title>'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style></head><body class="fs-body">'
            f'<div class="fs" id="fs">{work_html}<div class="hint">Locked. Click anywhere to unlock.</div></div>'
            f'<div class="unlock-back" id="ub"><div class="unlock" onclick="event.stopPropagation()"><h2>Unlock ScratchBird Studio</h2>'
            f'<div class="s">Monitoring continues while Studio is locked.</div>'
            f'<div class="f"><small>User</small>D. Calford</div><div class="f"><small>Password</small>••••••••••</div>'
            f'<div class="go">Unlock</div><div class="alt">Sign out instead</div></div></div>'
            f'<div class="cap-bar">{e(cap)}</div>'
            f'<script>var fs=document.getElementById("fs"),ub=document.getElementById("ub");fs.addEventListener("click",function(){{ub.classList.add("show")}});'
            f'ub.addEventListener("click",function(){{ub.classList.remove("show")}});document.addEventListener("keydown",function(){{ub.classList.add("show")}});</script></body></html>')
