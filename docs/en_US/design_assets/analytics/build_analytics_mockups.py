"""Mockups for the single Analytics module (docs/ANALYTICS_MODULE.md, approved 2026-12-02): pages 24 to 31.

    python3 build_analytics_mockups.py        # then python3 build_fr.py for the French copies

Adds the Library over jobs, the query builder with CTE stages, the window specification, the dashboard grid designer, Delivery
(alerts, embeds), Share and Monitor beside the existing pages (build_mockups.py and build_job_mockups.py are unchanged), and adds
them to index.html. Page 32 (the tabbed-bar sheet) is generated from the specification by
tools/generate_analytics_traceability.py. Static HTML with fixture data in the same kit: they show regions, controls and wording
for review, not working functions. Icons are stand-ins. Licence: PostgreSQL Licence.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mockkit import *  # noqa
from build_mockups import DOCK, write  # noqa

MENUS_AN = ['Library', 'Edit', 'View', 'Query', 'Dashboard', 'Share & Deliver', 'Applications', 'Window', 'Help']


def nav(sel=None):
    """The one Analytics navigator (ANALYTICS_MODULE 4.1)."""
    return (node('My jobs', 'user', 0, open_=True) + node('Private local', 'lock', 1, open_=True, count=6) +
            node('Sales analysis', 'dash', 2, sel=(sel == 'job')) + node('Field service overview', 'dash', 2) +
            node('Quarterly review', 'dash', 2) + node('Executive KPIs', 'dash', 2) +
            node('Private common (beta)', 'db', 1) + node('Private shared (beta)', 'share', 1) + node('Public common (beta)', 'folder', 1) +
            node('Collections', 'folder', 0, open_=True, count=2) + node('Regional sales', 'folder', 1) + node('Finance', 'folder', 1) +
            node('Favourites', 'star', 0, open_=False, count=2) + node('Recents', 'hist', 0, open_=False, count=5) +
            node('Shared with me', 'share', 0, open_=False, count=3) + node('Models', 'cube', 0, open_=False, count=4) +
            node('Trash', 'trash', 0, open_=False, count=2))


def pill(s):
    cls = {'WIP': '', 'DRAFT': 'al', 'PENDING': 'al', 'APPROVED': 'ok', 'DEPRECATED': 'bad'}[s]
    return f'<span class="pill {cls}">{s}</span>'


def chip(text, cls=''):
    return f'<span class="chip {cls}">{e(text)}</span>'


def inspector(title, rows):
    body = ''.join(field(k, v) for k, v in rows)
    return f'<div class="dh"><span>{e(title)}</span>{ic("x")}</div><div style="padding:10px 12px;display:flex;flex-direction:column;gap:9px">{body}</div>'


def an_page(name, caption, tabs, active, groups, work, right='', dlg='', pills=None, tone='light', sel=None, instance='Analytics #1'):
    html = page(name, caption, MENUS_AN, 1, tib(tabs, active, groups, instance=instance), left('Analytics Navigator', 'My jobs > Private local', nav(sel)),
                work, right, status(*(pills or [])), overlay=dlg, tone=tone, dock_icons=DOCK)
    write(name, html)


def code(text, h=None):
    st = 'font-family:monospace;white-space:pre;font-size:12px;line-height:1.5;padding:8px 10px;border:1px solid var(--bd,#d1d5db);border-radius:6px;overflow:auto'
    if h:
        st += f';height:{h}px'
    return f'<div style="{st}">{e(text)}</div>'


# ------------------------------------------------------------------ 24 Library over jobs
def p24():
    groups = (group('Create', btn('New job', 'new', 'job_new'), btn('New collection', 'folder', 'collection_new')) +
              group('Open', btn('Open', 'folder', 'open')) +
              group('Organise', btn('Rename', 'edit', 'rename'), btn('Move to ▾', 'arrows', 'move_to'), btn('Duplicate', 'copy', 'duplicate'),
                    btn('Pin', 'pin', 'pin'), btn('Bookmark', 'bookmark', 'bookmark'), btn('Tags…', 'tag', 'tags')) +
              group('Trash', btn('Trash', 'trash', 'trash'), btn('Restore', 'prev', 'restore', dis=True), btn('Delete…', 'x', 'delete', dis=True),
                    btn('Empty…', 'trash', 'empty', dis=True), btn('Limits…', 'gear', 'limits')) +
              group('Exchange', btn('Import…', 'import', 'import'), btn('Export…', 'download', 'export')))
    rows = [('★ 📌 Sales analysis', 'Job', 'WIP', 'Regional sales', 'sales, weekly', 'r1', '2026-12-02 09:12', '4.2 MB'),
            ('Field service overview', 'Job', 'DRAFT', 'Regional sales', 'operations', 'r1', '2026-12-01 16:40', '0.3 MB'),
            ('Quarterly review', 'Job', 'PENDING', 'Finance', 'finance', 'r1', '2026-11-30 11:02', '0.1 MB'),
            ('★ Executive KPIs', 'Job', 'APPROVED', 'Finance', 'kpi', 'r2', '2026-11-28 14:30', '0.1 MB'),
            ('Revenue by region', 'Display', 'in Sales analysis', 'Regional sales', 'revenue', '', '2026-12-02 09:10', ''),
            ('Sales overview (dashboard)', 'Dashboard', 'in Sales analysis', 'Regional sales', 'sales', '', '2026-12-02 09:05', '')]
    body = ''.join(f'<tr class="{"sel" if i == 0 else ""}"><td class="g0">{i+1}</td><td>{ic("dash", 14)} <b>{e(r[0])}</b></td><td>{r[1]}</td>'
                   f'<td>{pill(r[2]) if r[2] in ("WIP", "DRAFT", "PENDING", "APPROVED") else e(r[2])}</td><td>{r[3]}</td><td>{r[4]}</td><td>{r[5]}</td><td>{r[6]}</td><td>{r[7]}</td></tr>'
                   for i, r in enumerate(rows))
    work = (f'<div class="dh"><span>Collections / Regional sales</span><span style="font-weight:400;display:flex;gap:6px">{chip("Search: sales", "a")}'
            f'{chip("Kind: all ▾")}{chip("Tag: any ▾")}{chip("★ Bookmarked")}{chip("Sort: edited ▾")}</span></div>'
            f'<div style="overflow:auto;flex:1"><table class="grid"><tr><th></th><th>Name</th><th>Kind</th><th>Status</th><th>Collection</th><th>Tags</th><th>Rev.</th>'
            f'<th>Edited</th><th>Size</th></tr>{body}</table></div>'
            f'<div class="help">One library for jobs, and for the displays and dashboards inside them. Search finds names, keys and tags (all words). Pinned items sort first. '
            f'Moving, tagging, trashing a display or dashboard acts on its job. An approved job is archived, never deleted.</div>')
    right = inspector('Properties', [('Name', 'Sales analysis'), ('Kind', 'Job · Private local'), ('Status', pill('WIP')), ('Revision', '1'),
                                     ('Collection', 'Regional sales ▾'), ('Tags', 'sales, weekly'), ('Owner', 'Dalton'), ('Last refresh', '2026-12-02 09:12')])
    an_page('24-library-over-jobs.html', 'Library over jobs: navigator groups, list, properties (ANALYTICS_MODULE 4.1, AN-LIB)', ['Library', 'View'], 'Library',
            groups, work, right, pills=[('Analytics · Regional sales', ''), ('6 items · 1 selected', ''), ('Sort: Last edited', ''), ('Trash: 2 · 1.1 of 256 MB', '')], sel='job',
            instance='Analytics Library')


# ------------------------------------------------------------------ 25 query builder: CTE stages
TABS_DISPLAY = ['Display', 'Query', 'Format & Layout', 'Share & Export']


def display_groups():
    return (group('Builder', btn('Stages', 'layers', 'stages', on=True), btn('Windows', 'grid4', 'windows'), btn('Expressions', 'code', 'expr')) +
            group('SQL', btn('SQL text', 'sql', 'sql'), btn('Preview SQL', 'eye', 'preview'), btn('Open in SQL Editor', 'code', 'open_sql')) +
            group('Check', btn('Run', 'play', 'run'), btn('Explain', 'info', 'explain'), btn('Lineage', 'link', 'lineage'), btn('Parameters', 'tag', 'params')))


def p25():
    stages = ('<div style="width:210px;flex-shrink:0;border-right:1px solid var(--bd,#d1d5db);padding:8px;display:flex;flex-direction:column;gap:6px">'
              '<div style="font-weight:700">Stages</div>'
              f'<div class="chip">{ic("layers", 13)} 1 orders_2026</div><div class="chip a">{ic("layers", 13)} 2 region_totals</div>'
              f'<div class="chip">{ic("layers", 13)} 3 ranked</div><div class="chip" style="border-style:dashed">{ic("plus", 13)} Add stage</div>'
              '<div style="font-weight:700;margin-top:6px">Final select</div><div class="chip">Select from ranked</div>'
              '<div class="help">Each stage is a WITH item. A later stage may use an earlier one. Mark a stage recursive to allow it to reference itself.</div></div>')
    editor = ('<div style="flex:1;padding:8px 12px;display:flex;flex-direction:column;gap:8px;min-width:0">'
              f'<div style="display:flex;gap:8px;align-items:center"><b>Stage 2: region_totals</b>{chip("Recursive: off")}{chip("Materialize: engine default")}'
              f'{chip("Engine: PostgreSQL 18.3", "a")}</div>'
              '<div class="two">' + field('From', 'orders_2026 (stage 1) ▾') + field('Join', 'LEFT JOIN regions ON regions.id = orders_2026.region_id (many to one, safe)') + '</div>'
              '<div style="font-weight:700">Columns and expressions</div>'
              '<table class="grid"><tr><th></th><th>Expression</th><th>Name</th></tr>'
              '<tr><td>⠿</td><td>regions.name</td><td>region</td></tr>'
              '<tr><td>⠿</td><td>SUM(orders_2026.amount)</td><td>revenue</td></tr>'
              '<tr><td>⠿</td><td>CASE WHEN SUM(orders_2026.amount) &gt; 100000 THEN \'high\' ELSE \'normal\' END</td><td>band</td></tr></table>'
              '<div class="two">' + field('Where', '(status = \'paid\' OR status = \'shipped\') AND created_at &gt;= :start') +
              field('Group by', 'regions.name   ·   Having: SUM(orders_2026.amount) &gt; 0') + '</div>'
              '<div class="help">Filters nest with AND / OR. Values are parameters (:start) and are never pasted into the SQL. Options this engine lacks are shown disabled with the reason.</div></div>')
    preview = ('<div style="width:340px;flex-shrink:0;border-left:1px solid var(--bd,#d1d5db);padding:8px;display:flex;flex-direction:column;gap:6px">'
               '<div style="font-weight:700">Preview SQL (what runs)</div>' +
               code('WITH orders_2026 AS (\n  SELECT * FROM orders\n  WHERE created_at >= :start\n), region_totals AS (\n  SELECT r.name AS region,\n    SUM(o.amount) AS revenue\n  FROM orders_2026 o\n  LEFT JOIN regions r ON r.id = o.region_id\n  GROUP BY r.name\n), ranked AS (...)\nSELECT * FROM ranked', 250) +
               '<div style="font-weight:700">Stage preview (20 rows)</div><table class="grid"><tr><th>region</th><th>revenue</th><th>band</th></tr>'
               '<tr><td>North</td><td>128,400</td><td>high</td></tr><tr><td>South</td><td>76,120</td><td>normal</td></tr></table></div>')
    work = f'<div class="dh"><span>Sales analysis / Revenue by region / Query</span><span style="font-weight:400">{chip("Structured ▾", "a")}{chip("Runs: on pg-prod ▾")}</span></div><div style="display:flex;flex:1;min-height:0">{stages}{editor}{preview}</div>'
    an_page('25-query-builder-stages.html', 'Query builder: CTE stages, expressions, filters, Preview SQL (ANALYTICS_MODULE 8, SQ-03 to SQ-08, SQ-15)', TABS_DISPLAY, 'Query',
            display_groups(), work, pills=[('Revenue by region', ''), ('3 stages', ''), ('PostgreSQL 18.3', ''), ('timeout 60 s', ''), ('row cap 10,000', '')], instance='Display #1')


# ------------------------------------------------------------------ 26 windows
def p26():
    spec = ('<div style="flex:1;padding:8px 12px;display:flex;flex-direction:column;gap:8px;min-width:0">'
            f'<div style="display:flex;gap:8px;align-items:center"><b>Windows (stage 3: ranked)</b>{chip("Named windows: 1")}{chip("Engine: PostgreSQL 18.3", "a")}</div>'
            '<table class="grid"><tr><th>Name</th><th>Function</th><th>Argument</th><th>Partition by</th><th>Order by</th><th>Frame</th><th>Output</th></tr>'
            '<tr class="sel"><td>w_region</td><td>SUM</td><td>revenue</td><td>region</td><td>month ▲</td><td>ROWS BETWEEN 2 PRECEDING AND CURRENT ROW</td><td>rev_3m</td></tr>'
            '<tr><td>(w_region)</td><td>RANK</td><td></td><td>(w_region)</td><td>revenue ▼ NULLS LAST</td><td>—</td><td>rank_in_region</td></tr>'
            '<tr><td>—</td><td>LAG</td><td>revenue, 1, 0</td><td>region</td><td>month ▲</td><td>—</td><td>prev_month</td></tr></table>'
            '<div style="font-weight:700">Window specification</div>'
            '<div class="three">' + field('Function', 'SUM ▾', help_='Ranking, offset, value and aggregate functions') + field('Argument', 'revenue') + field('Name (reusable)', 'w_region') + '</div>'
            '<div class="three">' + field('Partition by', 'region, product_group') + field('Order by', 'month ▲ NULLS LAST, id ▲') + field('Frame', 'ROWS ▾  BETWEEN  2 PRECEDING ▾  AND  CURRENT ROW ▾') + '</div>'
            '<div class="three">' + field('Exclude', '— ▾', help_='Available on PostgreSQL, DuckDB') + field('Ignore nulls', 'off', help_='Offset and value functions; not on this engine for SUM') +
            f'<div class="fld"><label>Frame kind GROUPS</label><div class="in" style="opacity:.55">disabled: MariaDB 12.2 has no GROUPS frames</div></div></div>'
            '<div style="font-weight:700">Keep rows where the window result…  (QUALIFY)</div>'
            + field('Qualify', 'rank_in_region &lt;= 3', help_='Top 3 per region. Native QUALIFY on DuckDB; on this engine the builder wraps the select in a derived table. Preview SQL shows exactly what runs.') + '</div>')
    sqlp = ('<div style="width:380px;flex-shrink:0;border-left:1px solid var(--bd,#d1d5db);padding:8px;display:flex;flex-direction:column;gap:6px">'
            f'<div style="display:flex;gap:6px">{chip("PostgreSQL (wrapped)", "a")}{chip("DuckDB (native QUALIFY)")}</div>' +
            code('SELECT * FROM (\n  SELECT region, month, revenue,\n    SUM(revenue) OVER w_region AS rev_3m,\n    RANK() OVER (w_region ORDER BY revenue DESC\n      NULLS LAST) AS rank_in_region\n  FROM region_totals\n  WINDOW w_region AS (\n    PARTITION BY region ORDER BY month\n    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)\n) q\nWHERE rank_in_region <= 3', 270) +
            '<div class="help">A window function in WHERE, GROUP BY or HAVING is refused with the reason: use Qualify.</div></div>')
    work = f'<div class="dh"><span>Sales analysis / Revenue by region / Query / Windows</span></div><div style="display:flex;flex:1;min-height:0">{spec}{sqlp}</div>'
    an_page('26-query-builder-windows.html', 'Window specification: partition, order, frame, named windows, qualify (ANALYTICS_MODULE 8, SQ-09, SQ-10)', TABS_DISPLAY, 'Query',
            display_groups().replace('btn on', 'btn'), work, pills=[('3 windows', ''), ('1 named', ''), ('Qualify: rank_in_region ≤ 3', ''), ('PostgreSQL 18.3', '')], instance='Display #1')


# ------------------------------------------------------------------ 27 dashboard grid designer
def p27():
    def card(x, y, w, h, title, body, sel=False):
        st = (f'grid-column:{x} / span {w};grid-row:{y} / span {h};border:{"2px solid var(--c1)" if sel else "1px solid var(--bd,#d1d5db)"};'
              'border-radius:8px;background:var(--bg2,#fff);padding:6px 8px;display:flex;flex-direction:column;overflow:hidden')
        return f'<div style="{st}"><div style="font-weight:700;font-size:12px">{e(title)}{" ⠿" if sel else ""}</div><div style="flex:1;min-height:0">{body}</div></div>'
    grid = ('<div style="display:grid;grid-template-columns:repeat(24,1fr);grid-auto-rows:30px;gap:6px;padding:10px;flex:1;'
            'background-image:linear-gradient(90deg,rgba(0,0,0,.04) 1px,transparent 1px);background-size:calc(100%/24) 100%">'
            + card(1, 1, 6, 3, 'Total revenue', kpi('Revenue', '$747.6k', '+4%')) + card(7, 1, 6, 3, 'Average order', kpi('Avg', '$2,491', '-1%', good=False)) +
            card(13, 1, 12, 7, 'Revenue by region and channel', bars([5, 7, 4, 8], 300, 150, ['N', 'S', 'E', 'W'], stacked=[[2, 3, 1, 3], [3, 4, 3, 5]]), sel=True) +
            card(1, 4, 12, 7, 'Revenue by month', lines([[3, 5, 4, 6, 5, 7]], 300, 150)) +
            card(13, 8, 6, 6, 'Share by category', donut([40, 30, 20, 10], 110)) + card(19, 8, 6, 6, 'Orders', '<div class="help">Table of 300 rows</div>') +
            card(1, 11, 12, 3, 'Notes (text)', '<div class="help">Markdown text card. Safe markdown: no raw HTML.</div>') + '</div>')
    tabs_bar = (f'<div style="display:flex;gap:6px;padding:6px 10px;border-bottom:1px solid var(--bd,#d1d5db)">{chip("Overview", "a")}{chip("Regions")}{chip("Detail")}'
                f'{chip("+ Tab", "")}<span style="flex:1"></span>{chip("24 columns")}{chip("Snap to grid")}{chip("Preset: 3 columns ▾")}</div>')
    groups = (group('Cards', btn('Add display', 'chart', 'card_display'), btn('Add text', 'text', 'card_text'), btn('Add metric panel', 'dash', 'card_metric'),
                    btn('Add action', 'play', 'card_action')) +
              group('Layout', btn('Grid', 'grid4', 'grid', on=True), btn('Tabs', 'frame', 'tabs'), btn('Presets ▾', 'layers', 'presets')) +
              group('History', btn('Undo', 'undo', 'undo'), btn('Redo', 'redo', 'redo')))
    right = inspector('Card', [('Title', 'Revenue by region and channel'), ('Display', 'Revenue by region and channel ▾'), ('Tab', 'Overview ▾'),
                               ('Position', 'x 13   y 1   w 12   h 7'), ('Click', 'Cross-filter ▾ (inherit)'), ('Link', '—')])
    work = f'<div class="dh"><span>Sales analysis / Sales overview / Design</span></div>{tabs_bar}{grid}'
    an_page('27-dashboard-grid-designer.html', 'Dashboard designer: 24-column grid, tabs, card inspector (ANALYTICS_MODULE AN-DASH-01 to 03, AD-7)',
            ['Design', 'Filters & Interaction', 'Layout & Format', 'Review & Approve'], 'Design', groups, work, right,
            pills=[('Sales overview', ''), ('WIP', ''), ('7 cards', ''), ('3 tabs', ''), ('Selected: Revenue by region and channel', '')], instance='Dashboard #1')


# ------------------------------------------------------------------ 28 delivery: alerts
JOB_TABS = ['Job', 'Data', 'Display', 'Deliver']


def deliver_groups(on=''):
    return (group('Alerts', btn('New alert', 'warn', 'alert_new'), btn('Test', 'play', 'alert_test'), btn('Mute ▾', 'clock', 'alert_mute'), btn('Re-arm', 'refresh', 'alert_rearm')) +
            group('Subscriptions', btn('New subscription', 'mail', 'sub_new'), btn('Run now', 'play', 'sub_run')) +
            group('Embeds', btn('New embed', 'link', 'embed_new'), btn('Rotate key', 'refresh', 'embed_rotate'), btn('Revoke', 'x', 'embed_revoke')) +
            group('Publication', btn('Publish', 'upload', 'publish'), btn('Mint device token', 'lock', 'mint'), btn('Revoke device', 'x', 'device_revoke')))


def p28():
    rows = [('Revenue below target', 'Alert', 'Revenue by region', 'weekdays 08:00 Europe/Paris', 'ok', 'in-app, email'),
            ('Cancelled orders spike', 'Alert', 'Orders by status', 'hourly', 'breach', 'in-app, webhook'),
            ('Weekly sales pack', 'Subscription', 'Sales overview', 'Mon 07:30', 'paused: credential expired', 'email (PDF)')]
    body = ''.join(f'<tr class="{"sel" if i == 0 else ""}"><td class="g0">{i+1}</td><td><b>{r[0]}</b></td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[4]}</td><td>{r[5]}</td></tr>' for i, r in enumerate(rows))
    work = (f'<div class="dh"><span>Sales analysis / Deliver</span><span style="font-weight:400">{chip("Outward effects: off until switched on", "a")}</span></div>'
            f'<table class="grid"><tr><th></th><th>Name</th><th>Kind</th><th>On</th><th>Schedule</th><th>State</th><th>Channels</th></tr>{body}</table>'
            '<div class="help">Approving a job switches on nothing outward. Each alert, subscription, embed and publication is its own reviewed switch. Delivery is at most once; an unknown outcome is recorded, not retried.</div>')
    body_dlg = ('<div class="two">' + field('Name', 'Revenue below target') + field('On', 'display Revenue by region ▾') + '</div>'
                '<div style="font-weight:700">Condition</div><div class="three">' + field('Value', 'sum of revenue ▾') + field('Is', '&lt; ▾') + field('Compared with', 'constant 100,000 ▾') + '</div>'
                '<div class="two">' + field('Fire', 'on transition (edge) ▾', help_='or every evaluation') + field('State now', 'ok · last checked 08:00') + '</div>'
                '<div style="font-weight:700">Schedule</div><div class="three">' + field('Repeat', 'weekdays ▾') + field('At', '08:00') + field('Time zone', 'Europe/Paris ▾') + '</div>'
                '<div style="font-weight:700">Channels</div>'
                '<table class="grid"><tr><th></th><th>Channel</th><th>To</th><th>Format</th></tr><tr><td>☑</td><td>In-app</td><td>me</td><td>—</td></tr>'
                '<tr><td>☑</td><td>Email</td><td>finance@example.org (allow-listed)</td><td>CSV ▾</td></tr>'
                '<tr><td>☐</td><td>Webhook (signed)</td><td>host not on the allow-list</td><td>JSON</td></tr></table>'
                '<div class="help">Test evaluate checks the condition and shows what would be sent; nothing is sent. The message shows at most 5 rows.</div>')
    dlg = dialog('Alert: Revenue below target', body_dlg, primary='Save alert', width=820, tabs=['Alert', 'History'])
    an_page('28-delivery-alerts.html', 'Deliver tab: alerts and subscriptions, alert dialog (ANALYTICS_MODULE AN-DLV-01 to 07)', JOB_TABS, 'Deliver', deliver_groups(), work, dlg=dlg,
            pills=[('Sales analysis', ''), ('3 delivery items', ''), ('1 in breach', 'bad'), ('1 paused', 'al')], sel='job', instance='Analytics Job #1')


# ------------------------------------------------------------------ 29 delivery: embed and publication
def p29():
    work = (f'<div class="dh"><span>Sales analysis / Deliver / Embeds and publication</span></div>'
            '<table class="grid"><tr><th></th><th>Item</th><th>Kind</th><th>State</th><th>Key slots</th><th>Today</th></tr>'
            '<tr class="sel"><td class="g0">1</td><td><b>Sales overview</b></td><td>Embed (signed)</td><td>enabled</td><td>active, previous</td><td>412 views · 0 errors</td></tr>'
            '<tr><td class="g0">2</td><td><b>Sales overview</b></td><td>Dashboard server</td><td>published</td><td>—</td><td>3 devices</td></tr>'
            '<tr><td class="g0">3</td><td><b>Lobby display</b></td><td>Device token</td><td>expires 2027-01-15</td><td>fixed filter: Region = North</td><td>last seen 09:41</td></tr></table>'
            '<div class="help">No public links in the alpha: embeds use signed, short-lived tokens only; a dashboard server device can only narrow the view with fixed filters. Server mode only for embeds.</div>')
    body = ('<div class="two">' + field('Item', 'dashboard Sales overview ▾') + field('State', 'enabled (reviewed by a manager)') + '</div>'
            '<div style="font-weight:700">Where it may be shown</div>' + field('Allowed origins (exact)', 'https://intranet.example.org') +
            '<div style="font-weight:700">Parameters</div><table class="grid"><tr><th>Parameter</th><th>Mode</th><th>Value</th></tr>'
            '<tr><td>region</td><td>locked ▾</td><td>claim region</td></tr><tr><td>period</td><td>editable ▾</td><td>last 30 days</td></tr><tr><td>cost_centre</td><td>hidden ▾</td><td>claim cost_centre</td></tr></table>'
            '<div class="three">' + field('Token lifetime', '600 s', help_='minimum 30 s') + field('Theme', 'auto ▾') + field('Downloads', 'off', help_='needs the server switch, the embed and the display policy') + '</div>'
            '<div style="font-weight:700">Signing key</div><table class="grid"><tr><th>Slot</th><th>State</th><th></th></tr><tr><td>k-2026-12</td><td>active</td><td>Rotate</td></tr>'
            '<tr><td>k-2026-09</td><td>previous (accepts until retired)</td><td>Retire</td></tr></table>'
            '<div class="help">The secret is shown once when a key is created. Runs use the owner’s delegated credentials; if the owner loses manage access the embed turns itself off.</div>')
    dlg = dialog('Embed: Sales overview', body, primary='Save embed', width=820, tabs=['Embed', 'Preview', 'Usage'])
    an_page('29-delivery-embed-publication.html', 'Deliver tab: embeds, dashboard server and devices; embed dialog (ANALYTICS_MODULE AN-DLV-08 to 13)', JOB_TABS, 'Deliver', deliver_groups(), work, dlg=dlg,
            pills=[('Sales analysis', ''), ('1 embed', ''), ('3 devices', ''), ('no public links', 'ok')], sel='job', instance='Analytics Job #1')


# ------------------------------------------------------------------ 30 share
def p30():
    body = ('<div class="help">Levels: <b>view</b> opens and runs (SQL redacted); <b>edit</b> changes; <b>manage</b> also shares, deletes and switches on outward effects.</div>'
            '<div class="two">' + field('Item', 'Job · Sales analysis') + field('Inheritance', '◉ From collection “Regional sales”  ○ This item only') + '</div>'
            '<table class="grid"><tr><th>Who</th><th>Kind</th><th>Level</th><th>From</th><th></th></tr>'
            '<tr><td>Dalton</td><td>User</td><td>manage (owner)</td><td>owner</td><td></td></tr>'
            '<tr><td>Analysts</td><td>Role</td><td>edit ▾</td><td>collection</td><td>Remove</td></tr>'
            '<tr><td>Grace</td><td>User</td><td>view ▾</td><td>direct</td><td>Remove</td></tr>'
            '<tr><td>Project “Regional sales” members</td><td>Project</td><td>by project role</td><td>project</td><td></td></tr></table>'
            '<div class="two">' + field('Add', 'search users and roles you share a role with…', icon='search') + field('Level', 'view ▾') + '</div>'
            '<div style="font-weight:700">Ownership and history</div>'
            '<div class="two">' + field('Transfer ownership to', 'choose a user ▾', help_='Type the job name to confirm.') + field('Audit', 'grant, change, remove, ownership: 14 entries') + '</div>'
            '<div class="help">Shared content runs with the runner’s own connection and credentials. A card without access shows “no access”. Row and column security waits for SBsql.</div>')
    dlg = dialog('Share: Sales analysis', body, primary='Done', secondary='Close', width=800, tabs=['People', 'Audit'])
    work = '<div class="dh"><span>Collections / Regional sales</span></div><div class="help">Library list behind the dialog.</div>'
    groups = (group('Create', btn('New job', 'new', 'job_new'), btn('New collection', 'folder', 'collection_new')) + group('Share', btn('Share…', 'share', 'share')))
    an_page('30-share-dialog.html', 'Share dialog: levels, grants, inheritance, ownership, audit (ANALYTICS_MODULE 6, AN-SHR)', ['Library', 'View'], 'Library', groups, work, dlg=dlg,
            pills=[('Sales analysis', ''), ('3 people', '')], sel='job', instance='Analytics Library')


# ------------------------------------------------------------------ 31 monitor
def p31():
    def bar(pct, label):
        return (f'<div style="display:flex;align-items:center;gap:8px"><span style="width:150px">{e(label)}</span>'
                f'<div style="flex:1;height:10px;background:rgba(0,0,0,.08);border-radius:5px"><div style="width:{pct}%;height:10px;background:var(--c1);border-radius:5px"></div></div><span>{pct}%</span></div>')
    work = (f'<div class="dh"><span>Monitor</span><span style="font-weight:400">{chip("Last 24 h ▾", "a")}{chip("Mine ▾")}</span></div>'
            '<div style="display:flex;gap:10px;padding:8px 10px">' + kpi('Refreshes', '412', '+3', good=True) + kpi('Failed', '2', '', good=False) + kpi('Deliveries', '36', '') + kpi('Devices online', '3 / 3', '') + '</div>'
            '<div style="font-weight:700;padding:0 10px">Refresh state</div>'
            '<table class="grid"><tr><th>Job</th><th>Datasource</th><th>Trigger</th><th>Last</th><th>State</th></tr>'
            '<tr><td>Sales analysis</td><td>sales</td><td>every 15 min</td><td>09:45</td><td>current · 300 rows</td></tr>'
            '<tr><td>Sales analysis</td><td>orders_feed</td><td>Firebird event</td><td>09:41</td><td>current</td></tr>'
            '<tr><td>Field service overview</td><td>work_orders</td><td>daily 06:00</td><td>06:00</td><td style="color:var(--warn)">stale since 06:00 (connection closed)</td></tr></table>'
            '<div style="font-weight:700;padding:6px 10px 0">Delivery failures</div>'
            '<table class="grid"><tr><th>When</th><th>Item</th><th>Channel</th><th>Reason</th></tr><tr><td>08:00</td><td>Weekly sales pack</td><td>email</td><td>delegation expired: paused</td></tr></table>'
            '<div style="font-weight:700;padding:6px 10px 0">Allowance</div><div style="padding:0 10px 10px;display:flex;flex-direction:column;gap:6px">' + bar(43, 'Trash (256 MB)') + bar(12, 'Result sets (256 MB)') + '</div>')
    groups = (group('Refresh', btn('Refresh state', 'refresh', 'mon_refresh'), btn('Retry', 'play', 'mon_retry')) +
              group('Schedules', btn('Queue', 'clock', 'mon_queue'), btn('Pause', 'x', 'mon_pause'), btn('Resume', 'play', 'mon_resume')) +
              group('Delivery', btn('Failures', 'warn', 'mon_failures'), btn('Notifications', 'mail', 'mon_notify')) +
              group('Allowance', btn('Trash', 'trash', 'mon_trash'), btn('Results', 'db', 'mon_results')))
    an_page('31-monitor.html', 'Monitor: refresh state, delivery failures, allowance (ANALYTICS_MODULE AN-MON-01; donor decision D11)', ['Monitor'], 'Monitor', groups, work,
            pills=[('Analytics Monitor', ''), ('2 failures', 'bad'), ('1 stale', 'al')], instance='Analytics Monitor')


NEW = [
    ('24-library-over-jobs.html', 'Library over jobs', 'One navigator: My jobs, Collections, Favourites, Recents, Shared with me, Models, Trash; list; properties.'),
    ('25-query-builder-stages.html', 'Query builder: CTE stages', 'Stages as WITH items, expressions, nested filters, Preview SQL, stage preview.'),
    ('26-query-builder-windows.html', 'Query builder: windows', 'Partition, order, frame, named windows, qualify; native or wrapped per engine.'),
    ('27-dashboard-grid-designer.html', 'Dashboard grid designer', '24-column grid, tabs, card inspector.'),
    ('28-delivery-alerts.html', 'Deliver: alerts', 'Alerts and subscriptions; the alert dialog.'),
    ('29-delivery-embed-publication.html', 'Deliver: embeds and publication', 'Signed embeds, dashboard server, device tokens.'),
    ('30-share-dialog.html', 'Share', 'Levels, grants, inheritance, ownership, audit.'),
    ('31-monitor.html', 'Monitor', 'Refresh state, delivery failures, allowance.'),
    ('32-analytics-tib-sheet.html', 'Tabbed icon bars (generated)', 'Every tab, group and control, generated from the specification.'),
]


def index():
    path = os.path.join(HERE, 'index.html')
    s = open(path, encoding='utf-8').read()
    marker = '<!--analytics-mockups-->'
    start = s.find(marker)
    if start != -1:
        s = s[:start] + s[s.index('</body>'):]
    tiles = ''.join(f'<a class="tile" href="{f}"><b>{e(t)}</b><small>{e(d)}</small></a>' for f, t, d in NEW)
    block = (marker + '<h2>Analytics module (approved specification, 2026-12-02)</h2><div class="note">Pages 24 to 32 draw the single Analytics module: '
             '<a href="../../../ANALYTICS_MODULE.md">ANALYTICS_MODULE.md</a>. Pages 01 to 23 stay as design guidance for the parts they draw; '
             'where a surface is renamed or merged the specification says so. Page 32 is generated, not drawn.</div><div class="gal">' + tiles + '</div>')
    s = s.replace('</body>', block + '</body>')
    open(path, 'w', encoding='utf-8').write(s)


if __name__ == '__main__':
    for f in (p24, p25, p26, p27, p28, p29, p30, p31):
        f()
    index()
    print('built', len(NEW) - 1, 'Analytics pages')
