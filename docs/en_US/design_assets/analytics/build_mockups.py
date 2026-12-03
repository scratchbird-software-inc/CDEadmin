"""Builds the BI module review mockups (static HTML, fixture data) into this folder.

    python3 build_mockups.py

The TiB sheet is generated from spec_data.py, the same data the specification tables come from, so the two cannot drift.
Mockups are for visual review only. They are not runtime code and do not show that any function works.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mockkit import *  # noqa
import spec_data as D

MENUS = ['Library', 'Edit', 'View', 'Query', 'Share', 'Applications', 'Window', 'Help']
MENUS_DB = ['Library', 'Edit', 'View', 'Dashboard', 'Share', 'Applications', 'Window', 'Help']
DOCK = ['db', 'dash', 'compass', 'cube', 'frame', 'code']   # dock; BI is index 1 here, data navigator index 0

GLYPH = [('chart_bar', 'chart'), ('chart_line', 'line'), ('chart_pie', 'chart'), ('chart', 'chart'), ('gallery', 'grid4'),
         ('filter', 'filter'), ('sort', 'sort'), ('save', 'save'), ('undo', 'undo'), ('redo', 'redo'), ('new', 'new'),
         ('refresh', 'refresh'), ('execute', 'play'), ('cancel', 'x'), ('sql', 'sql'), ('data', 'table'), ('grid', 'table'),
         ('metadata', 'info'), ('information', 'info'), ('messages', 'mail'), ('builder', 'wand'), ('fields', 'layers'),
         ('export', 'download'), ('copy', 'copy'), ('import', 'import'), ('delete', 'trash'), ('drop', 'trash'), ('duplicate', 'copy'),
         ('edit', 'edit'), ('history', 'hist'), ('bookmark', 'bookmark'), ('pin', 'pin'), ('tag', 'tag'), ('link', 'link'),
         ('alert', 'bell'), ('report', 'mail'), ('kiosk', 'embed'), ('share', 'share'), ('card', 'frame'), ('canvas', 'arrows'),
         ('zoom', 'search'), ('find', 'search'), ('search', 'search'), ('lock', 'lock'), ('security', 'user'), ('user', 'user'),
         ('window', 'clock'), ('autorefresh', 'clock'), ('datetime', 'cal'), ('cube', 'cube'), ('measure', 'metric'), ('segment', 'filter'),
         ('check', 'check'), ('gov_accept', 'check'), ('gov', 'hist'), ('diff', 'layers'), ('open', 'folder'), ('folder', 'folder'),
         ('cat_create', 'plus'), ('record', 'edit'), ('nav_', 'next'), ('pane', 'panel'), ('align', 'sql'), ('wrap', 'text'),
         ('numeric', 'metric'), ('colour', 'wand'), ('parameters', 'code'), ('explain', 'eye'), ('prepare', 'eye'), ('visible', 'eye'),
         ('mini', 'frame'), ('hybrid', 'frame'), ('single', 'frame'), ('layout', 'frame'), ('where_used', 'link'), ('git', 'layers'),
         ('ddn', 'download'), ('pdf', 'download'), ('quick_find', 'search'), ('failing', 'warn'), ('cache', 'db'), ('revoke', 'x'),
         ('pause', 'clock'), ('send', 'mail'), ('join', 'link'), ('summar', 'metric'), ('custom', 'code'), ('source', 'db'),
         ('goal', 'line'), ('trend', 'line'), ('compare', 'layers'), ('rolling', 'line'), ('stack', 'layers'), ('legend', 'text'),
         ('labels', 'text'), ('breakout', 'layers'), ('fullscreen', 'frame'), ('highlight', 'star'), ('drill', 'search'),
         ('tab_', 'plus'), ('width', 'frame'), ('grid_density', 'grid4'), ('move', 'arrows'), ('semantic', 'tag'), ('display_map', 'sql'),
         ('certified', 'check'), ('clear', 'x')]

def glyph(slug):
    s = slug.replace('NEW:', '')
    for k, g in GLYPH:
        if k in s:
            return g
    return 'info'

def tib_spec(surface, active):
    s = D.SURFACES[surface]
    tabs = [t for t, _ in s['tabs']]
    groups_html = ''
    for tab, groups in s['tabs']:
        if tab != active:
            continue
        for gname, ctls in groups:
            items = []
            small = []
            def flush():
                if small:
                    items.append(stack(*[btn(c['label'], glyph(c['icon']), c['icon'], small=True) for c in small]))
                    small.clear()
            segs = []
            for c in ctls:
                if c['kind'] == 'SEG':
                    flush(); segs.append(c)
                    continue
                if segs:
                    items.append(seg(*[(glyph(x['icon']), x['label'], i == 0) for i, x in enumerate(segs)])); segs.clear()
                if c['kind'] in ('L', 'SPLIT'):
                    flush(); items.append(btn(c['label'] + (' ▾' if c['kind'] == 'SPLIT' else ''), glyph(c['icon']), c['icon']))
                else:
                    small.append(c)
                    if len(small) == 3:
                        flush()
            flush()
            if segs:
                items.append(seg(*[(glyph(x['icon']), x['label'], i == 0) for i, x in enumerate(segs)]))
            groups_html += group(gname, *items)
    return tabs, groups_html

def tib_for(surface, active, instance='Analytics #1'):
    tabs, g = tib_spec(surface, active)
    return tib(tabs, active, g, instance)

def write(name, html):
    with open(os.path.join(HERE, name), 'w', encoding='utf-8') as f:
        f.write(html)

def nav_tree(sel=None):
    return (node('Favourites', 'star', 0, open_=True) + node('Sales overview', 'dash', 1) + node('Revenue by region', 'chart', 1) +
            node('Recent', 'hist', 0, open_=False) +
            node('Collections', 'folder', 0, open_=True) + node('Shared (Our analytics)', 'folder', 1, open_=True) +
            node('Sales', 'folder', 2, sel=(sel == 'Sales'), open_=True) + node('Sales overview', 'dash', 3, sel=(sel == 'Sales overview')) +
            node('Revenue by region', 'chart', 3, sel=(sel == 'Revenue by region')) + node('Monthly orders', 'chart', 3) +
            node('Finance', 'folder', 2, open_=False) + node('Operations', 'folder', 2, open_=False) +
            node('Personal', 'folder', 1, open_=False) +
            node('Models', 'model', 0, open_=True) + node('Sales (orders)', 'model', 1, sel=(sel == 'model')) + node('Inventory', 'model', 1) +
            node('Metrics', 'metric', 0, open_=False) + node('Data Sources', 'db', 0, open_=False) + node('Trash', 'trash', 0, count=2))

def inspector_props(name='Sales overview', kind='Dashboard', ver='v12 · Accepted'):
    return (f'<div class="dh"><span>Properties</span>{ic("x")}</div><div style="padding:10px 12px;display:flex;flex-direction:column;gap:9px">'
            f'<div><b>{e(name)}</b><div class="sub" style="color:var(--muted)">{e(kind)} · {e(ver)}</div></div>'
            + field('Description', 'Weekly revenue, orders and returns by region') + field('Collection', 'Shared / Sales', icon='folder')
            + field('Owners', '<span class="chip">D. Calford</span> <span class="chip">Finance team</span>')
            + field('Tags', '<span class="chip">revenue</span> <span class="chip">weekly</span>')
            + field('Certified', '<span class="chip a">Certified by Finance · 2026-11-20</span>')
            + field('Used by', '2 subscriptions · 1 publication · 0 alerts')
            + '</div>')

# ---------------------------------------------------------------- 01 Library
def m01():
    rows = [('Sales overview', 'Dashboard', 'Sales', 'D. Calford', '12 · Accepted', '2026-11-28 09:12', True),
            ('Revenue by region', 'Question', 'Sales', 'D. Calford', '7 · Draft', '2026-11-27 16:40', False),
            ('Monthly orders', 'Question', 'Sales', 'A. Chen', '3 · Accepted', '2026-11-25 11:02', False),
            ('Return rate by product', 'Question', 'Sales', 'A. Chen', '5 · In review', '2026-11-24 14:30', False),
            ('Sales (orders)', 'Model', 'Sales', 'D. Calford', '4 · Accepted', '2026-11-22 08:55', False),
            ('Revenue (metric)', 'Metric', 'Sales', 'D. Calford', '2 · Accepted', '2026-11-22 08:50', False),
            ('Q4 pipeline', 'Dashboard', 'Sales', 'B. Okafor', '2 · Draft', '2026-11-20 10:15', False)]
    body = ''.join(
        f'<tr class="{"sel" if r[6] else ""}"><td class="g0">{i+1}</td><td>{ic({"Dashboard":"dash","Question":"chart","Model":"model","Metric":"metric"}[r[1]],14)} <b>{e(r[0])}</b></td>'
        f'<td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[4]}</td><td>{r[5]}</td></tr>' for i, r in enumerate(rows))
    work = (f'<div class="dh"><span>Shared / Sales</span><span style="font-weight:400;display:flex;gap:6px"><span class="chip a">Dashboards ✕</span>'
            f'<span class="chip">Owner: any ▾</span><span class="chip">Tag ▾</span><span class="chip">Certified ▾</span></span></div>'
            f'<div style="overflow:auto;flex:1"><table class="grid"><tr><th></th><th>Name</th><th>Type</th><th>Collection</th><th>Owner</th><th>Version</th><th>Last edited</th></tr>{body}</table></div>'
            f'<div class="help">Drag an item onto a collection in the navigator to move it. Press Enter to open, Ctrl+Enter to open in a new tab.</div>')
    html = page('Analytics Library', 'Library surface, Library tab (spec 6.1)', MENUS, 1, tib_for('library', 'Library'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')), work, inspector_props(),
                status(*D.SURFACES['library']['status']), dock_icons=DOCK)
    write('01-library.html', html)

# ---------------------------------------------------------------- 02 Question
def question_work(tone_extra=''):
    chart = (f'<div class="card" style="flex:1;margin:10px"><div class="h"><span>Revenue by region <span class="sub">· Bar · Last 12 months</span></span>'
             f'<span class="sub">1,250 rows · 0.42 s · cached 4 min ago</span></div><div class="b" style="display:flex;flex-direction:column;gap:6px">'
             f'<div style="flex:1;min-height:150px">{bars([84, 61, 47, 39, 28, 19, 12], labels=["EMEA","NA","APAC","LATAM","DACH","UK","ANZ"], colour=0)}</div>'
             + legend(['Revenue (k$)']) + '</div></div>')
    steps = ''
    def step(n, title, body, on=True):
        return (f'<div style="display:flex;gap:8px;align-items:center;padding:7px 10px;border:1px solid var(--island-border);border-radius:9px;background:var(--island)">'
                f'<b style="width:76px">{n} {e(title)}</b><div style="flex:1;display:flex;gap:6px;flex-wrap:wrap">{body}</div>'
                f'<span style="color:var(--muted);display:flex;gap:6px">{ic("play",14)}{ic("x",14)}</span></div>')
    steps = ('<div style="display:flex;flex-direction:column;gap:6px;padding:0 10px 10px">' +
             step('1', 'Source', '<span class="chip a">Model: Sales (orders)</span>') +
             step('2', 'Filter', '<span class="chip">Order date: previous 12 months</span><span class="chip">Status ≠ cancelled</span><span class="chip">+ add</span>') +
             step('3', 'Summarize', '<span class="chip">Sum of Revenue</span><span class="chip">by Region</span><span class="chip">+ metric</span><span class="chip">+ group</span>') +
             step('4', 'Sort', '<span class="chip">Revenue ↓</span>') + step('5', 'Limit', '<span class="chip">1,000 rows</span>') + '</div>')
    return (f'<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--line)"><b style="font-size:15px">Revenue by region</b>'
            f'<span class="chip">Draft v7</span><span class="chip">Shared / Sales</span><span class="sub" style="color:var(--muted)">active v6 · edited 09:30</span></div>'
            f'<div style="display:flex;flex-direction:column;flex:1;min-height:0;overflow:auto">{chart}'
            f'<div class="dh" style="border-top:1px solid var(--line)"><span>Query <span class="sub" style="font-weight:400;color:var(--muted)">(visual builder · second display area)</span></span></div>{steps}</div>')

def fields_drawer():
    items = [('Region', 'tag'), ('Country', 'tag'), ('Product', 'tag'), ('Order date', 'cal'), ('Status', 'tag'), ('Customer', 'user')]
    metrics = [('Revenue', 'metric'), ('Orders', 'metric'), ('Return rate', 'metric')]
    row = lambda n, i: f'<div class="n" style="display:flex;gap:7px;padding:4px 8px;border:1px solid var(--line);border-radius:8px;margin:3px 0;background:var(--island)">{ic("drag",13)}{ic(i,14)}<span>{e(n)}</span></div>'
    return (f'<div class="dh"><span>Fields · Sales (orders)</span>{ic("x")}</div><div style="padding:8px 10px">'
            f'<div class="fld"><div class="in">{ic("search",14)}<span style="color:var(--muted)">Search fields and metrics</span></div></div>'
            f'<div class="sub" style="margin:10px 0 2px;font-weight:700;font-size:12px">Metrics</div>' + ''.join(row(*m) for m in metrics) +
            f'<div class="sub" style="margin:10px 0 2px;font-weight:700;font-size:12px">Fields</div>' + ''.join(row(*i) for i in items) + '</div>')

def m02():
    html = page('Analytics Question', 'Question surface, Question tab: Visualization above, Query below (spec 6.2)', MENUS, 1, tib_for('question', 'Question'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Revenue by region')), question_work(), fields_drawer(),
                status(*D.SURFACES['question']['status']), dock_icons=DOCK)
    write('02-question.html', html)

# ---------------------------------------------------------------- 03 Visualize with chart settings drawer
def settings_drawer():
    def sect(title, *rows, open_=True):
        return (f'<div style="border-bottom:1px solid var(--line);padding:7px 12px"><div style="font-weight:700;display:flex;justify-content:space-between">'
                f'<span>{e(title)}</span><span style="color:var(--muted)">{"−" if open_ else "+"}</span></div>' + ''.join(rows) + '</div>')
    return (f'<div class="dh"><span>Chart settings · Bar</span>{ic("x")}</div>' +
            sect('Data', field('X axis', 'Region', icon='tag'), field('Y axis', 'Sum of Revenue', icon='metric'), field('Breakout (series)', '<span style="color:var(--muted)">none</span>')) +
            sect('Display', '<div class="fld row" style="margin-top:6px"><div class="in" style="min-height:18px;width:18px;padding:0;justify-content:center">✓</div><label>Show values on bars</label></div>',
                 field('Stacking', 'None ▾'), field('Goal line', '<span style="color:var(--muted)">off</span>')) +
            sect('Axes', field('Y scale', 'Linear ▾'), field('Range', 'Auto ▾'), open_=False) +
            sect('Colours', field('Colour scheme', '<span style="display:flex;gap:3px">' + ''.join(f'<i style="width:14px;height:14px;border-radius:3px;background:{c}"></i>' for c in PAL[:6]) + '</span> Scheme default ▾',
                                  help_='Taken from the active colour scheme, so it follows light and dark.'), open_=True) +
            sect('Analysis', field('Compare to', 'None ▾'), open_=False))

def m03():
    work = (f'<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--line)"><b style="font-size:15px">Revenue by region</b><span class="chip">Draft v7</span></div>'
            f'<div class="card" style="flex:1;margin:10px"><div class="h"><span>Bar chart</span><span class="sub">Last 12 months</span></div><div class="b" style="display:flex;flex-direction:column;gap:6px">'
            f'<div style="flex:1;min-height:200px">{bars([84,61,47,39,28,19,12], labels=["EMEA","NA","APAC","LATAM","DACH","UK","ANZ"])}</div>{legend(["Revenue (k$)"])}</div></div>')
    html = page('Analytics Visualize', 'Question surface, Visualize tab with chart settings in the right drawer (spec 6.2)', MENUS, 1, tib_for('question', 'Visualize'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Revenue by region')), work, settings_drawer(),
                status(*D.SURFACES['question']['status']), dock_icons=DOCK)
    write('03-visualize.html', html)

# ---------------------------------------------------------------- 04 Chart gallery
def m04():
    tiles = [('Table', 'table'), ('Pivot table', 'grid4'), ('Number', 'metric'), ('Trend', 'line'), ('Progress', 'metric'), ('Gauge', 'metric'),
             ('Bar', 'chart'), ('Line', 'line'), ('Area', 'line'), ('Combo', 'chart'), ('Scatter', 'grid4'), ('Waterfall', 'chart'),
             ('Pie', 'chart'), ('Donut', 'chart'), ('Funnel', 'filter'), ('Treemap', 'grid4'), ('Heatmap', 'grid4'), ('Box plot', 'chart'),
             ('Histogram', 'chart'), ('Map (later)', 'compass')]
    cells = ''.join(f'<div class="card" style="padding:8px;align-items:center;gap:4px;{"border-color:var(--accent);background:var(--accent-soft)" if n=="Bar" else ""}{"opacity:.5" if "later" in n else ""}">'
                    f'{ic(g,30)}<div style="font-weight:600">{e(n)}</div></div>' for n, g in tiles)
    body = (f'<div class="two" style="grid-template-columns:180px 1fr;gap:14px"><div style="display:flex;flex-direction:column;gap:4px">'
            + ''.join(f'<div class="n" style="padding:5px 8px;border-radius:7px;{"background:var(--accent-soft);font-weight:700" if i==0 else ""}">{e(t)}</div>' for i, t in
                      enumerate(['All charts', 'Recommended for this data', 'Tables & numbers', 'Compare categories', 'Over time', 'Part of a whole', 'Distribution', 'Relationships', 'Maps (later)']))
            + f'</div><div style="display:flex;flex-direction:column;gap:10px"><div class="fld"><div class="in">{ic("search",14)}<span style="color:var(--muted)">Search chart types</span></div></div>'
            f'<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:8px">{cells}</div>'
            f'<div class="help">Bar: compares a measure across categories. Needs one category and one number. Your current settings that apply to Bar are kept.</div></div></div>')
    dlg = dialog('Choose a chart type', body, primary='Select', width=860)
    html = page('Analytics Chart gallery', 'FM09 Chart type gallery over the Question surface (spec 7)', MENUS, 1, tib_for('question', 'Visualize'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Revenue by region')), question_work(), fields_drawer(),
                status(*D.SURFACES['question']['status']), overlay=dlg, dock_icons=DOCK)
    write('04-chart-gallery.html', html)

# ---------------------------------------------------------------- 05 Dashboard viewer
def dash_cards(dark=False):
    k = ''.join(f'<div class="card"><div class="b">{kpi(a,b,c,g)}</div></div>' for a, b, c, g in
                [('Revenue (12 mo)', '$4.82 M', '▲ 8.4 % vs prior', True), ('Orders', '31,204', '▲ 3.1 %', True), ('Return rate', '4.2 %', '▼ 0.4 pt (better)', True), ('Open invoices', '$318 k', '▲ 12 % (worse)', False)])
    ch = lambda title, inner, sub='': f'<div class="card"><div class="h"><span>{title}<span class="sub"> {sub}</span></span><span style="color:var(--muted)">{ic("drag",14)}</span></div><div class="b">{inner}</div></div>'
    return (f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:10px">{k}</div>'
            f'<div style="display:grid;grid-template-columns:2fr 1fr;gap:10px;margin-bottom:10px">'
            + ch('Revenue by month', f'<div style="height:150px">{lines([[30,34,33,40,44,43,52,55,58,61,66,72],[22,25,27,26,31,35,34,39,41,44,47,50]], area=True)}</div>' + legend(['Revenue', 'Cost']), 'last 12 months')
            + ch('Revenue by region', f'<div style="height:150px">{bars([84,61,47,39,28,19], labels=["EMEA","NA","APAC","LATAM","DACH","UK"])}</div>', '· click a bar to filter')
            + '</div><div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">'
            + ch('Orders by channel', f'<div style="display:flex;gap:10px;align-items:center">{donut([48,27,15,10])}{legend(["Web","Partner","Retail","Other"])}</div>')
            + ch('Top products', '<table class="grid"><tr><th>Product</th><th class="n">Revenue</th></tr><tr><td>Harbour 400</td><td class="n">$612k</td></tr><tr><td>Anchor Pro</td><td class="n">$544k</td></tr><tr><td>Keel S</td><td class="n">$401k</td></tr><tr><td>Bow Lite</td><td class="n">$377k</td></tr></table>')
            + ch('Returns by reason', f'<div style="height:110px">{bars([40,26,18,9,7], colour=2)}</div>')
            + '</div>')

def viewer_work(filters=True):
    fb = (f'<div style="display:flex;gap:8px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line);flex-wrap:wrap">'
          f'<span class="chip">{ic("cal",13)} Date: previous 12 months ▾</span><span class="chip a">Region: EMEA ✕</span><span class="chip">Product: all ▾</span><span class="chip">Channel: all ▾</span>'
          f'<span style="flex:1"></span><span class="sub" style="color:var(--muted)">auto-apply on</span><span class="b1" style="padding:3px 10px">Clear all</span></div>'
          f'<div style="display:flex;gap:6px;padding:6px 12px;align-items:center;border-bottom:1px solid var(--line)"><span class="sub" style="color:var(--muted)">Cross-filters:</span><span class="chip a">Region = EMEA ✕</span></div>')
    head = (f'<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--line)"><b style="font-size:16px">Sales overview</b>'
            f'<span class="chip">v12 · Accepted</span><span class="chip a">Certified</span><span class="sub" style="color:var(--muted)">updated 09:42 · refresh every 5 min</span><span style="flex:1"></span>'
            f'<span style="color:var(--muted)">{ic("star")}</span></div>')
    tabs = '<div class="tabs" style="padding:0 12px"><div class="t on">Overview</div><div class="t">Regions</div><div class="t">Products</div></div>'
    return head + fb + tabs + f'<div style="padding:10px 12px;overflow:auto;flex:1">{dash_cards()}</div>'

def m05(tone='light', name='05-dashboard-viewer.html'):
    html = page('Analytics Dashboard Viewer', 'Dashboard Viewer, Dashboard tab (spec 6.3)' + (' · dark tone' if tone == 'dark' else ''), MENUS_DB, 1,
                tib_for('viewer', 'Dashboard'), left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')), viewer_work(), None,
                status(*D.SURFACES['viewer']['status']), tone=tone, dock_icons=DOCK)
    write(name, html)

# ---------------------------------------------------------------- 06 Dashboard designer
def m06():
    grid = ('<div style="position:relative;flex:1;margin:10px;border:1px dashed var(--island-border);border-radius:8px;'
            'background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:36px 36px;padding:10px;overflow:auto">'
            f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:10px">'
            + ''.join(f'<div class="card" style="{"outline:2px solid var(--accent)" if i==1 else ""}"><div class="b">{kpi(a,b,c)}</div></div>' for i, (a, b, c) in enumerate(
                [('Revenue (12 mo)', '$4.82 M', '▲ 8.4 %'), ('Orders', '31,204', '▲ 3.1 %'), ('Return rate', '4.2 %', '▼ 0.4 pt'), ('Open invoices', '$318 k', '▲ 12 %')]))
            + '</div><div style="display:grid;grid-template-columns:2fr 1fr;gap:10px">'
            f'<div class="card"><div class="h"><span>Revenue by month</span><span style="color:var(--muted)">{ic("drag",14)}</span></div><div class="b"><div style="height:140px">{lines([[30,34,33,40,44,43,52,55,58,61,66,72]], area=True)}</div></div></div>'
            f'<div class="card" style="border:1px dashed var(--accent);align-items:center;justify-content:center"><div class="b" style="display:grid;place-items:center;color:var(--accent)">{ic("plus",28)}<div>Drop a question here</div></div></div>'
            '</div></div>')
    dtabs = '<div class="tabs" style="padding:0 12px"><div class="t on">Overview</div><div class="t">Regions</div><div class="t">Products</div><div class="t">+ Add tab</div></div>'
    head = (f'<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--line)"><b style="font-size:15px">Sales overview</b>'
            f'<span class="chip">Draft v13</span><span class="sub" style="color:var(--muted)">base v12 · active v12 · edited by D. Calford</span></div>')
    right = (f'<div class="dh"><span>Card · Orders</span>{ic("x")}</div><div style="padding:10px 12px;display:flex;flex-direction:column;gap:9px">'
             + field('Title', 'Orders') + field('Question', 'Orders (count)', icon='chart') + field('Visualization', 'Number ▾')
             + '<div class="fld row"><div class="in" style="min-height:18px;width:18px;padding:0;justify-content:center"></div><label>Hide card when there is no result</label></div>'
             + '<div style="font-weight:700;margin-top:4px">Click behaviour</div>' + field('When clicked', 'Cross-filter ▾', help_='Cross-filter (default), Highlight, Open target, or None.')
             + '<div style="font-weight:700;margin-top:4px">Filter mapping</div>'
             + '<table class="grid"><tr><th>Filter</th><th>Field</th></tr><tr><td>Date</td><td>Order date ✓</td></tr><tr><td>Region</td><td>Region ✓</td></tr><tr><td>Product</td><td><span style="color:var(--warn)">not mapped</span></td></tr></table></div>')
    html = page('Analytics Dashboard Designer', 'Dashboard Designer, Design tab (spec 6.4)', ['Library', 'Edit', 'View', 'Dashboard', 'Share', 'Applications', 'Window', 'Help'], 1,
                tib_for('designer', 'Design', instance='Analytics #1'), left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')),
                head + dtabs + grid, right, status(*D.SURFACES['designer']['status']), dock_icons=DOCK,
                note='Opened from the viewer\'s authorised <b>Edit dashboard</b>. Same library, drawers and design store; the viewer never offers these controls.')
    write('06-dashboard-designer.html', html)

def m06b():
    review = ('<div style="padding:12px;display:flex;flex-direction:column;gap:12px;overflow:auto">'
              '<div class="card"><div class="h"><span>Checks</span><span class="chip">0 errors · 2 warnings</span></div><div class="b">'
              '<div style="display:flex;gap:8px;align-items:center;padding:4px 0">' + ic('warn', 16) + ' Filter “Product” is not mapped on 3 cards (Regions tab).</div>'
              '<div style="display:flex;gap:8px;align-items:center;padding:4px 0">' + ic('warn', 16) + ' Card “Top products” uses model Sales v3 (active v4).</div></div></div>'
              '<div class="card"><div class="h"><span>Draft v13 against active v12</span><span class="chip">DDN diff</span></div><div class="b" style="font-family:var(--font-mono,monospace);font-size:12px;line-height:1.6">'
              '<div style="background:rgba(21,128,61,.14)">+ card orders-kpi  at 4,0  w=3 h=2  source=question:orders-count</div>'
              '<div style="background:rgba(21,128,61,.14)">+ filter product  type=category  default=all</div>'
              '<div style="background:rgba(220,38,38,.12)">- card legacy-note  (text)</div>'
              '<div style="background:rgba(217,119,6,.14)">~ card revenue-by-month  width 6 → 8</div></div></div>'
              '<div class="card"><div class="h"><span>Accept version</span></div><div class="b" style="display:flex;flex-direction:column;gap:8px">'
              '<div>Accepting makes v13 the active dashboard. It does not switch on subscriptions, alerts or publications; those stay as they are and are reviewed separately.</div>'
              '<div style="display:flex;gap:8px"><span class="chip">Status: In review</span><span class="chip">Approver: Finance leads (permission bi.item.accept)</span></div>'
              '<div style="display:flex;gap:8px"><span class="b1">Return to draft</span><span class="b2">Accept version…</span></div></div></div></div>')
    html = page('Analytics Designer Review', 'Dashboard Designer, Review & Accept tab (spec 6.4)', ['Library', 'Edit', 'View', 'Dashboard', 'Share', 'Applications', 'Window', 'Help'], 1,
                tib_for('designer', 'Review & Accept', instance='Analytics #1'), left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')), review, None,
                status(*D.SURFACES['designer']['status']), dock_icons=DOCK)
    write('07-review-accept.html', html)

# ---------------------------------------------------------------- 08 Filter configuration dialog
def m08():
    left_list = ''.join(f'<div class="n" style="display:flex;align-items:center;gap:6px;padding:6px 8px;border:1px solid var(--line);border-radius:8px;margin-bottom:4px;{"background:var(--accent-soft);border-color:var(--accent)" if i==1 else ""}">{ic("drag",13)} {e(n)}<span class="sub" style="margin-left:auto;color:var(--muted)">{e(t)}</span></div>'
                        for i, (n, t) in enumerate([('Date', 'Date range'), ('Region', 'Category'), ('Product', 'Category'), ('Channel', 'Category')]))
    body = (f'<div class="two" style="grid-template-columns:230px 1fr;gap:16px"><div><div style="display:flex;gap:6px;margin-bottom:8px"><span class="b1">+ Add filter ▾</span></div>{left_list}</div>'
            f'<div><div class="tabs" style="padding:0;margin-bottom:10px"><div class="t on">Settings</div><div class="t">Scoping</div><div class="t">Mapping</div></div>'
            + '<div class="two">' + field('Label', 'Region') + field('Filter type', 'Category ▾') + '</div>'
            + '<div class="two" style="margin-top:10px">' + field('Values come from', 'Model field: Sales (orders) · Region ▾', icon='db') + field('People can pick', 'One or several ▾') + '</div>'
            + '<div class="two" style="margin-top:10px">' + field('Default value', 'All', help_='A default applies to everyone until they change it.')
            + '<div class="fld"><label>Options</label><div style="display:flex;flex-direction:column;gap:6px"><div class="fld row"><div class="in" style="min-height:18px;width:18px;padding:0;justify-content:center"></div><span>Always require a value</span></div>'
              '<div class="fld row"><div class="in" style="min-height:18px;width:18px;padding:0;justify-content:center">✓</div><span>Show search box</span></div></div></div></div>'
            + '<div style="margin-top:10px">' + field('Limit choices by another filter', 'Date ▾', help_='Choices shown are those that exist in the selected date range.') + '</div>'
            + '<div style="margin-top:12px;font-weight:700">Mapping to cards</div><table class="grid"><tr><th>Card</th><th>Tab</th><th>Field or parameter</th><th>State</th></tr>'
              '<tr><td>Revenue by month</td><td>Overview</td><td>Region</td><td style="color:var(--ok)">connected</td></tr>'
              '<tr><td>Revenue by region</td><td>Overview</td><td>Region</td><td style="color:var(--ok)">connected</td></tr>'
              '<tr><td>Top products</td><td>Overview</td><td><span style="color:var(--muted)">choose…</span></td><td style="color:var(--warn)">not connected</td></tr></table>'
              '<div style="margin-top:8px"><span class="b1">Auto-connect matching fields</span></div></div></div>')
    dlg = dialog('Dashboard filters', body, primary='Save filters', width=980, tabs=None)
    html = page('Analytics Filter configuration', 'FM29-FM30 Filter configuration over the Dashboard Designer (spec 7)', MENUS_DB, 1, tib_for('designer', 'Filters & Interaction', instance='Analytics #1'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')), viewer_work(), None, status(*D.SURFACES['designer']['status']), overlay=dlg, dock_icons=DOCK)
    write('08-filter-configuration.html', html)

# ---------------------------------------------------------------- 09 Model editor
def m09():
    rows = [('order_id', 'integer', 'Entity key', 'Everywhere', 'Normal', 'Order ID'), ('region', 'varchar(40)', 'Category', 'Everywhere', 'Search box', 'Region'),
            ('order_date', 'date', 'Creation date', 'Everywhere', 'Date range', 'Order date'), ('amount', 'numeric(12,2)', 'Currency', 'Everywhere', 'Input', 'Revenue'),
            ('customer_id', 'integer', 'Foreign key → customers', 'Detail only', 'None', 'Customer'), ('status', 'varchar(20)', 'Category', 'Everywhere', 'List', 'Status'),
            ('notes', 'text', 'Description', 'Detail only', 'None', 'Notes')]
    body = ''.join(f'<tr><td class="g0">{i+1}</td><td><b>{r[0]}</b></td><td>{r[1]}</td><td>{r[5]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[4]}</td></tr>' for i, r in enumerate(rows))
    work = ('<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--line)"><b style="font-size:15px">Sales (orders)</b><span class="chip">Draft v4</span>'
            '<span class="chip">PostgreSQL 18.3 · sales.public.orders</span><span class="chip a">Certified</span></div>'
            '<div style="overflow:auto;flex:1"><table class="grid"><tr><th></th><th>Column</th><th>Database type</th><th>Display name</th><th>Meaning</th><th>Appears in</th><th>Filter input</th></tr>' + body + '</table>'
            '<div style="padding:10px 12px;display:flex;gap:8px"><span class="b1">+ Calculated column</span><span class="b1">Display values…</span></div></div>')
    right = ('<div class="dh"><span>Column · amount</span>' + ic('x') + '</div><div style="padding:10px 12px;display:flex;flex-direction:column;gap:9px">'
             + field('Display name', 'Revenue') + field('Meaning', 'Currency ▾', help_='Drives default formats and the filters offered.')
             + field('Number format', '$#,##0.00 ▾') + field('Description', 'Order value before tax', help_='Shown below the field when it has focus.')
             + field('Appears in', 'Everywhere ▾') + '</div>')
    html = page('Analytics Model', 'Model surface, Model tab (spec 6.5)', ['Library', 'Edit', 'View', 'Share', 'Applications', 'Window', 'Help'], 1, tib_for('model', 'Model'),
                left('Job Navigator', 'Models > Sales (orders)', nav_tree('model')), work, right, status(*D.SURFACES['model']['status']), dock_icons=DOCK)
    write('09-model.html', html)

# ---------------------------------------------------------------- 10 Delivery + subscription dialog
def m10(dialog_on=True):
    rows = [('Weekly sales PDF', 'Subscription', 'Sales overview', 'Mon 08:00 · Toronto', 'finance@, 3 more', 'Success 2026-11-24', 'active'),
            ('Stock below threshold', 'Alert', 'Inventory low stock', 'every hour', 'ops@', 'Not triggered', 'active'),
            ('Revenue goal reached', 'Alert', 'Revenue by region', 'daily 07:00', 'Slack #sales', 'Sent 2026-11-27', 'active'),
            ('Q4 pipeline digest', 'Subscription', 'Q4 pipeline', 'Fri 16:00', 'sales-leads@', 'Failed: SMTP refused', 'paused')]
    body = ''.join(f'<tr class="{"sel" if i==0 else ""}"><td>{ic("bell" if r[1]=="Alert" else "mail",14)} <b>{r[0]}</b></td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[4]}</td><td style="{"color:var(--danger)" if "Failed" in r[5] else ""}">{r[5]}</td><td>{r[6]}</td></tr>' for i, r in enumerate(rows))
    work = ('<div class="dh"><span>Delivery · Subscriptions and alerts</span></div><div style="overflow:auto;flex:1"><table class="grid"><tr><th>Name</th><th>Kind</th><th>Item</th><th>Schedule</th><th>Recipients</th><th>Last run</th><th>State</th></tr>'
            + body + '</table></div><div class="help">Nothing here starts by itself when a version is accepted. Each item is switched on here, after review.</div>')
    sub = (field('Name', 'Weekly sales PDF') + '<div class="two">' + field('Content', 'Dashboard: Sales overview ▾', icon='dash') + field('Format', 'PDF ▾') + '</div>'
           + '<div class="two">' + field('Schedule', 'Every week on Monday ▾') + field('Time and time zone', '08:00 · America/Toronto ▾') + '</div>'
           + field('Filter values', 'Date: previous 12 months · Region: all', help_='Choose values for this delivery, different from the dashboard defaults.')
           + field('Recipients', '<span class="chip">finance@example.test ✕</span><span class="chip">sales-leads@example.test ✕</span> + add')
           + '<div class="fld row"><div class="in" style="min-height:18px;width:18px;padding:0;justify-content:center">✓</div><label>Do not send if there is no data</label></div>'
           + '<div class="fld row"><div class="in" style="min-height:18px;width:18px;padding:0;justify-content:center"></div><label>Attach data as CSV for each table card</label></div>')
    dlg = dialog('Subscription · Sales overview', sub, primary='Save and switch on…', width=640, tabs=['Content', 'Schedule', 'Delivery', 'SQL / plan']) if dialog_on else ''
    html = page('Analytics Delivery', 'Delivery surface and FM44 Subscription dialog (spec 6.6)', MENUS_DB, 1, tib_for('delivery', 'Delivery'), left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')),
                work, None, status(*D.SURFACES['delivery']['status']), overlay=dlg, dock_icons=DOCK)
    write('10-delivery-subscription.html', html)

# ---------------------------------------------------------------- 11 Publish dialog
def m11():
    body = ('<div class="tabs" style="padding:0;margin-bottom:6px"><div class="t">Link</div><div class="t on">Embed</div><div class="t">Dashboard server</div></div>'
            + '<div class="two">' + field('Publish as', 'Signed embed ▾', help_='Public link, signed embed or dashboard server device.') + field('Allowed sites', 'https://portal.example.test') + '</div>'
            + '<div style="font-weight:700">Parameters</div><table class="grid"><tr><th>Filter</th><th>Treatment</th><th>Value</th></tr>'
              '<tr><td>Date</td><td>Locked ▾</td><td>previous 12 months</td></tr><tr><td>Region</td><td>Editable ▾</td><td>All</td></tr><tr><td>Product</td><td>Hidden ▾</td><td>—</td></tr></table>'
            + '<div class="two">' + field('Appearance', 'Follow site theme ▾') + field('Show title, tabs, filters', 'Title, tabs ▾') + '</div>'
            + '<div class="fld"><label>This is an outward effect</label><div class="hp">Publishing exposes this dashboard\'s data to people outside this application. It is recorded, can be revoked at once, and does not change when a new version is accepted until you review it.</div></div>')
    dlg = dialog('Publish · Sales overview', body, primary='Review and publish…', width=720, tabs=None)
    html = page('Analytics Publish', 'FM42 Publish dialog over the Dashboard Viewer (spec 7)', MENUS_DB, 1, tib_for('viewer', 'Share & Export'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Sales overview')), viewer_work(), None, status(*D.SURFACES['viewer']['status']), overlay=dlg, dock_icons=DOCK)
    write('11-publish.html', html)

# ---------------------------------------------------------------- 12 SQL + data stacked (shared surface content)
def m12():
    sqltxt = ('<div style="font-family:var(--font-mono,monospace);font-size:12.5px;line-height:1.55;padding:10px 12px;background:var(--drawer);flex:1">'
              '<span style="color:var(--accent)">SELECT</span> region, <span style="color:var(--accent)">SUM</span>(amount) <span style="color:var(--accent)">AS</span> revenue<br>'
              '<span style="color:var(--accent)">FROM</span> sales.orders<br><span style="color:var(--accent)">WHERE</span> order_date &gt;= :from_date <span style="color:var(--accent)">AND</span> status &lt;&gt; \'cancelled\'<br>'
              '<span style="color:var(--accent)">GROUP BY</span> region <span style="color:var(--accent)">ORDER BY</span> revenue <span style="color:var(--accent)">DESC</span></div>')
    grid = ('<table class="grid"><tr><th></th><th>region</th><th class="n">revenue</th></tr><tr class="sel"><td class="g0">1</td><td>EMEA</td><td class="n">1,204,882.40</td></tr><tr><td class="g0">2</td><td>NA</td><td class="n">884,610.15</td></tr>'
            '<tr><td class="g0">3</td><td>APAC</td><td class="n">702,114.00</td></tr><tr><td class="g0">4</td><td>LATAM</td><td class="n">411,900.55</td></tr></table>')
    work = ('<div style="display:flex;align-items:center;gap:8px;padding:8px 12px;border-bottom:1px solid var(--line)"><b>Revenue by region</b><span class="chip">SQL mode</span>'
            '<span class="chip a">Conversion: exact</span></div><div style="display:flex;flex-direction:column;flex:1;min-height:0">'
            f'<div style="flex:1;display:flex;flex-direction:column;min-height:0;border-bottom:1px solid var(--line)">{sqltxt}</div><div style="flex:1;overflow:auto">{grid}</div></div>')
    html = page('Analytics Question SQL', 'Question surface with SQL and Data stacked: the Data Navigator SQL Editor reused (spec 6.2, DN-07, DN-09)', MENUS, 1, tib_for('question', 'Question'),
                left('Job Navigator', 'Shared > Sales', nav_tree('Revenue by region')), work, fields_drawer(),
                status('PostgreSQL 18.3 on pg-prod / sales', 'Draft v7', 'Rows 6 · 0.09 s', 'Parameters 1', 'Conversion exact'), dock_icons=DOCK)
    write('12-question-sql-data.html', html)

# ---------------------------------------------------------------- 13 Import dialog
def m13():
    body = ('<div class="two">' + field('File', 'sales_bundle.zip', icon='import') + field('Format', 'Superset export (ZIP) ▾', help_='Detected: Apache Superset dashboard export.') + '</div>'
            + '<div class="two">' + field('Put items in', 'Shared / Sales / Imported ▾') + field('Status of imported items', 'Draft (fixed)') + '</div>'
            + '<div style="font-weight:700">Data sources</div><table class="grid"><tr><th>In the file</th><th>Use here</th><th>State</th></tr>'
              '<tr><td>Database “warehouse”</td><td>PostgreSQL · pg-prod ▾</td><td style="color:var(--ok)">matched</td></tr>'
              '<tr><td>Dataset “orders”</td><td>Model: Sales (orders) ▾</td><td style="color:var(--ok)">matched</td></tr></table>'
            + '<div style="font-weight:700">Conversion report</div><table class="grid"><tr><th>Item</th><th>Result</th></tr>'
              '<tr><td>Dashboard “Sales overview” (8 charts, 3 filters)</td><td style="color:var(--ok)">converted</td></tr>'
              '<tr><td>Chart “Orders map” (deck.gl)</td><td style="color:var(--warn)">replaced by a table: map not supported yet</td></tr>'
              '<tr><td>Dashboard CSS</td><td style="color:var(--danger)">dropped: custom CSS is not supported</td></tr>'
              '<tr><td>Native filter scoping (2)</td><td style="color:var(--ok)">converted</td></tr></table>')
    dlg = dialog('Import bundle', body, primary='Import as Drafts', width=760)
    html = page('Analytics Import', 'FM47 Import bundle over the Library (spec 7)', MENUS, 1, tib_for('library', 'Library'), left('Job Navigator', 'Shared > Sales', nav_tree('Sales')),
                '<div class="dh"><span>Shared / Sales</span></div><div class="help">Library list behind the dialog.</div>', inspector_props(), status(*D.SURFACES['library']['status']), overlay=dlg, dock_icons=DOCK)
    write('13-import.html', html)

# ---------------------------------------------------------------- 14 TiB sheet (all surfaces, all tabs from the spec data)
def sheet():
    parts = []
    for k in D.SURFACE_ORDER:
        s = D.SURFACES[k]
        parts.append(f'<h2>{e(s["title"])}</h2><p>{e(s["purpose"])}</p>')
        for tab, _ in s['tabs']:
            tabs, g = tib_spec(k, tab)
            parts.append(f'<div class="sheet-item"><div class="cap">{e(s["title"])} · TiB tab “{e(tab)}”</div>'
                         f'<div class="isl tib" style="margin-bottom:10px"><div class="tabs">' + ''.join(f'<div class="t{" on" if t == tab else ""}">{e(t)}</div>' for t in tabs)
                         + f'</div><div class="groups" style="min-height:84px;overflow-x:auto">{g}</div></div></div>')
        parts.append('<div class="cap" style="margin-bottom:18px">Status line: ' + ' · '.join(e(p) for p in s['status']) + '</div>')
    css = CSS.replace('body{', 'body.x{').replace('overflow:hidden}', '}', 1)
    html = (f'<!doctype html><html lang="en" data-tone="light"><head><meta charset="utf-8"><title>Analytics TiB sheet</title><style>{CSS}'
            'body{height:auto;overflow:auto;display:block;padding:18px 24px;max-width:1500px;margin:auto}h2{margin:26px 0 4px}.cap{font-size:12px;color:var(--muted);margin:6px 0 3px}'
            f'</style></head><body><h1>Analytics tabbed icon bars: every surface, every tab</h1><p>Generated from the specification data. Hover a control to see its registry icon key; '
            'icons here are stand-ins drawn for review. The real icons come from the three-tone catalogue; proposed new ones are listed in the specification (section 9).</p>'
            + ''.join(parts) + '<div class="cap-bar" style="position:static;margin-top:20px">TiB sheet · fixture labels · for review</div></body></html>')
    write('14-tib-sheet.html', html)

def index():
    items = [
        ('00-home.html', 'Home (opening tab)', 'The Analytics Home: jobs at a glance, needs attention, start something, pinned dashboards, refresh and delivery. Approved 3 December 2026.'),
        ('01-library.html', 'Library', 'Library surface: navigator, item list with filter chips, properties inspector. TiB tab Library.'),
        ('02-question.html', 'Question', 'Question surface: chart above, visual query builder below, Fields drawer. TiB tab Question.'),
        ('03-visualize.html', 'Question: Visualize', 'Visualize tab with chart settings in the right drawer.'),
        ('04-chart-gallery.html', 'Chart type gallery', 'Dialog FM09: categories, search, tiles, keep-settings note.'),
        ('12-question-sql-data.html', 'Question: SQL and Data', 'SQL and Data stacked in the two display areas (the Data Navigator SQL Editor reused), with the conversion badge.'),
        ('05-dashboard-viewer.html', 'Dashboard Viewer', 'Display-only dashboard: filter bar, cross-filter chips, tabs, cards.'),
        ('05b-dashboard-viewer-dark.html', 'Dashboard Viewer (dark)', 'The same screen in the dark tone, to check scheme-driven chart colours.'),
        ('06-dashboard-designer.html', 'Dashboard Designer', 'Canvas, tabs, card panel with click behaviour and filter mapping. Opened from the viewer\'s authorised Edit.'),
        ('07-review-accept.html', 'Designer: Review & Accept', 'Checks, DDN diff against the active version, and Accept (applies; outward effects stay off).'),
        ('08-filter-configuration.html', 'Filter configuration', 'Dialog FM29 and FM30: filters list, settings, scoping, mapping to cards.'),
        ('09-model.html', 'Model', 'Model surface: fields grid with meaning, visibility and filter input; column panel.'),
        ('10-delivery-subscription.html', 'Delivery and subscription', 'Delivery list and the subscription dialog FM44, with the SQL / plan tab.'),
        ('11-publish.html', 'Publish', 'Dialog FM42: link, embed, dashboard server; outward-effect statement.'),
        ('13-import.html', 'Import bundle', 'Dialog FM47: Superset bundle import with source matching and a conversion report.'),
        ('14-tib-sheet.html', 'TiB sheet (all tabs)', 'Every TiB tab of all seven surfaces, generated from the specification data.'),
    ]
    li = ''.join(f'<a class="tile" href="{f}"><b>{e(t)}</b><small>{e(d)}</small></a>' for f, t, d in items)
    html = ('<!doctype html><html><head><meta charset="utf-8"><title>Analytics module mockups</title><style>body{font:15px Arial,sans-serif;margin:24px;background:#f5f8fc;color:#19364d;max-width:1200px}'
            'h1{font-size:26px}.note{border-left:4px solid #41769f;background:#fff;padding:12px;line-height:1.6;margin:12px 0}.gal{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}'
            '.tile{display:block;text-decoration:none;color:inherit;background:#fff;border:1px solid #b5c9df;border-radius:7px;padding:12px}.tile b{display:block;margin-bottom:5px;color:#205d89}'
            '.tile small{color:#60758a;line-height:1.5}a{color:#205d89}</style></head><body><h1>Analytics module · review mockups</h1>'
            '<div class="note">Approved as design guidance by the owner, 2026-12-01. Mocked data; no database was used. The layout, drawers, tabbed icon bar, menus, islands and dialogs follow the Data Navigator. '
            'Icons are stand-ins; the real ones come from the application registry (hover a control for its key). A mockup does not show that a function works. '
            'Documents: <a href="../../analytics_ui_design_definition.rst">UI definition</a> · <a href="../../analytics_ui_donor_review.rst">donor review</a> · <a href="../../analytics_ui_specification.rst">specification</a>.</div>'
            f'<div class="gal">{li}</div></body></html>')
    write('index.html', html)

if __name__ == '__main__':
    m01(); m02(); m03(); m04(); m05(); m05('dark', '05b-dashboard-viewer-dark.html'); m06(); m06b(); m08(); m09(); m10(); m11(); m12(); m13(); sheet(); index()
    print('built', len([f for f in os.listdir(HERE) if f.endswith('.html')]), 'pages')
