#!/usr/bin/env python3
"""Writes every UI mockup.  Run from anywhere:  python3 tools/ui_mockups/build_all.py"""
import pathlib
from lib import *

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / 'docs/en_US/design_assets'
CAP = 'MOCKUP · fixture data · '


def write(module, name, content):
    folder = OUT / module
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(content)
    print('wrote', folder / name)


def spark(values):
    return '<div class="spark">' + ''.join(f'<i style="height:{v}%"></i>' for v in values) + '</div>'


def dem_home():
    strip = ''.join([kpi(12, 'Connections defined'), kpi(9, 'Connected now', 'ok'), kpi(1, 'Dropped', 'bad'),
                     kpi(2, 'Need verification', 'warn'), kpi(6, 'Engines in use'), kpi(1, 'Support ending soon', 'warn')])
    cont = band('Continue where you left off', '<div class="list">' + ''.join([
        li('ok', 'Data: public.invoices', 'Orders · PostgreSQL 18.3', '12 min ago'),
        li('ok', 'SQL: month_end.sql', 'Billing · MySQL 9.7', 'yesterday'),
        li('ok', 'Edit table: customers', 'Frappe Books · SQLite', 'yesterday'),
        li('unk', 'Compare: Orders ↔ Orders (staging)', 'structure', '2 days ago'),
    ]) + '</div>')
    attn = band('Needs attention', '<div class="list">' + ''.join([
        li('bad', 'Billing dropped its connection', 'MySQL 9.7 · reconnecting', '4 min ago'),
        li('warn', 'Inventory needs verification', 'saved password missing', 'today'),
        li('warn', 'Reports: PostgreSQL 13 loses support in 62 days', 'version currency', ''),
        li('unk', 'Orders: no backup recorded', 'unknown, not "fine"', ''),
    ]) + '</div>', '<span class="edit-home">All items</span>')
    start = band('Start something', '<div class="tiles">' + ''.join([
        start_tile('Connect to a database', 'Pick an engine, enter details, verify', 'plug'),
        start_tile('Open a database file', 'SQLite, DuckDB or Firebird embedded', 'folder'),
        start_tile('New SQL editor', 'Completion and checking for the engine', 'play'),
        start_tile('Browse a table', 'See and edit rows safely', 'grid'),
        start_tile('Compare two databases', 'Structure, with a reviewed plan', 'compare'),
        start_tile('Import a file', 'CSV, Excel, JSON into a table', 'import'),
    ]) + '</div>')
    health = band('Database health', '<div class="tiles">' + ''.join(
        f'<div class="tile"><div class="t"><span class="dot {d}"></span>{e(n)}</div><div class="s">{e(m)}</div>{spark(v)}</div>'
        for n, d, m, v in [
            ('Orders · PostgreSQL 18.3', 'ok', '42 sessions · cache hit 99.1%', [40, 55, 48, 60, 52, 70, 58, 62]),
            ('Billing · MySQL 9.7', 'bad', 'dropped 4 min ago · last seen 09:41', [60, 62, 58, 64, 20, 0, 0, 0]),
            ('Frappe Books · SQLite', 'ok', 'file 14 MB · 3 tables changed today', [20, 22, 22, 25, 25, 28, 30, 30]),
            ('Sales mart · DuckDB', 'ok', 'file 1.2 GB · no active queries', [10, 10, 12, 10, 40, 80, 20, 10]),
        ]) + '</div>', '<span class="edit-home">Open dashboards</span>')
    proof = band('Backup and restore proof', '<div class="list">' + ''.join([
        li('ok', 'Orders', 'last backup 6 h ago · restore tested 18 days ago', ''),
        li('warn', 'Billing', 'last backup 3 days ago · restore never tested', ''),
        li('unk', 'Frappe Books', 'no backup recorded', ''),
    ]) + '</div>')
    learn = band('Learn', '<div class="tiles">' + ''.join([
        start_tile('Try the sample estate', 'Six sample databases, nothing to lose', 'box'),
        start_tile('Tour this module', 'Three minutes: tree, editors, SQL', 'book'),
        start_tile('Tip: right-click anything', 'Every object has its own actions', 'bulb'),
    ]) + '</div>')
    engines = band('Engines', '<div class="strip2">' + ''.join(
        f'<span class="tag {c}">{e(t)}</span>' for t, c in [
            ('PostgreSQL', 'ok'), ('MySQL', 'ok'), ('MariaDB', 'ok'), ('Firebird', 'ok'), ('SQLite', 'ok'), ('DuckDB', 'ok'),
            ('ScratchBird · planned', ''), ('+17 planned', '')]) + '</div>')
    work = (f'<div class="home">{band("Connections at a glance", f"<div class=strip2>{strip}</div>")}'
            f'<div class="two-col">{cont}{attn}</div>{start}{health}<div class="two-col">{proof}{engines}</div>{learn}</div>')
    nodes = [
        (0, 'open', 'Connectors', 'folder', 12), (1, 'open', 'PostgreSQL', 'folder', 2),
        (2, 'open', 'Orders · :5432 · 18.3', 'db', ''), (3, 'leaf', 'orders', 'db', ''), (3, 'leaf', 'analytics_dev', 'db', ''),
        (2, 'closed', 'Reports · :5433 · 13.14', 'db', ''), (1, 'open', 'MySQL', 'folder', 2),
        (2, 'closed', 'Billing · :3306 · dropped', 'db', ''), (2, 'closed', 'Inventory · :3307', 'db', ''),
        (1, 'closed', 'MariaDB', 'folder', 1), (1, 'closed', 'Firebird', 'folder', 4),
        (1, 'closed', 'SQLite', 'folder', 2), (1, 'closed', 'DuckDB', 'folder', 1)]
    left = ('<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span><span class="nt"></span></div>'
            '<div class="crumb">All connections</div>' + tree(nodes))
    tab_html = tib('Data Navigator #1', [('Home', True), ('View', False)], [
        group('Connect', [('New connection', 'plug')], [('Open file', 'folder'), ('Sample estate', 'box')]),
        group('Start', [('SQL editor', 'play')], [('Browse data', 'grid'), ('Compare', 'compare'), ('Import', 'import')]),
        group('Customise', [('Edit Home', 'gear')], [('Add tile', 'new'), ('Reset Home', 'refresh')])])
    menus = ['Connection', 'Object', 'Query', 'Tools', 'View', 'Applications', 'Window', 'Help']
    return page('Data & Engine Manager: Home', menus, 'Connection', 1, tab_html, 'Data Navigator', left,
                'Home', work, status=('Data Navigator · Home', '12 connections · 9 connected', '1 needs attention'),
                cap=CAP + 'Data & Engine Manager, Home tab (docs/UI_PATTERNS.md)',
                dh_extra='<span style="font-weight:400;color:var(--muted)">Home is always the first tab</span>')


def strip(items):
    return '<div class="strip2">' + ''.join(kpi(*i) for i in items) + '</div>'


def lst(rows):
    return '<div class="list">' + ''.join(li(*r) for r in rows) + '</div>'


def tiles(items):
    return '<div class="tiles">' + ''.join(start_tile(*i) for i in items) + '</div>'


def mini(a, b, c, d=0):
    t = a + b + c + d or 1
    w = lambda n: f'{n * 100 / t:.1f}%'
    return (f'<div class="mini"><i class="a" style="width:{w(a)}"></i><i class="b" style="width:{w(b)}"></i>'
            f'<i class="c" style="width:{w(c)}"></i><i class="d" style="width:{w(d)}"></i></div>')


def panel(title, body, sub=''):
    return f'<div class="tile"><div class="t">{e(title)}</div>{f"<div class=s>{e(sub)}</div>" if sub else ""}{body}</div>'


def two(a, b):
    return f'<div class="two-col">{a}{b}</div>'


# ---- User dashboard ------------------------------------------------------------------------------------------
def user_dashboard(locked=False):
    hide = lambda t: f'<span class="redact">••••••</span>' if locked else e(t)
    modes = ('<div class="modes"><span>Open</span><span>Resting</span><span class="on">Locked</span><span>Minimised</span></div>'
             if locked else '<div class="modes"><span class="on">Open</span><span>Resting</span><span>Locked</span><span>Minimised</span></div>')
    note = ('<div class="locked-note">' + svg('lock', 'width:20px;height:20px') +
            '<div><b>Locked.</b> Monitoring continues for the connections you marked. Names and values are hidden; the password unlocks Studio.</div></div>'
            if locked else '')
    session = '' if locked else band('You', strip([('D. Calford', 'Signed in', ''), ('3 h 12 m', 'This session'), ('Yesterday 17:48', 'Last sign-in')]))
    glance = band('At a glance', strip([(12, 'Connections', ''), (9, 'Connected', 'ok'), (1, 'Dropped', 'bad'), (3, 'Alerts', 'warn'),
                                        (2, 'Running now', ''), (1, 'Awaiting you', 'warn')]))
    attn_rows = ([('bad', 'A connection dropped', 'Data & Engine Manager', '4 min ago'), ('warn', 'A process failed on a monitored machine', 'Health Reporter', '9 min ago'),
                  ('warn', 'A report is waiting for your sign-off', 'Reporting', 'today')] if locked else
                 [('bad', 'Billing dropped its connection', 'Data & Engine Manager', '4 min ago'),
                  ('warn', 'nightly-backup failed on db-host-3', 'Health Reporter', '9 min ago'),
                  ('warn', 'Access review awaits your sign-off', 'Reporting', 'today'),
                  ('warn', 'Certificate for api.example.com expires in 12 days', 'Project Manager', ''),
                  ('unk', 'Orders: no backup recorded', 'Data & Engine Manager', '')])
    attn = band('Needs attention', lst(attn_rows))
    running = band('Running now', lst([('ok', 'Refresh: Sales analysis', 'Analytics · 40 s', ''), ('ok', 'Pipeline: orders to mart', 'Data Developer · 2 m 10 s', '')]))
    health = band('Database health', '<div class="tiles">' + ''.join(
        f'<div class="tile"><div class="t"><span class="dot {d}"></span>{hide(n)}</div><div class="s">{hide(m)}</div></div>'
        for n, d, m in [('Orders · PostgreSQL', 'ok', '42 sessions'), ('Billing · MySQL', 'bad', 'dropped'),
                        ('Frappe Books · SQLite', 'ok', '14 MB'), ('Sales mart · DuckDB', 'ok', '1.2 GB')]) + '</div>')
    machines = band('Machines and processes', f'<div class="tile"><div class="t">{hide("db-host-3 · nightly-backup failed")}</div>'
                    f'<div class="s">{mini(212, 3, 1, 2)}</div><div class="s">218 monitored · 1 critical</div></div>')
    org = band('Organisation', '<div class="tile"><div class="t">No master registered</div><div class="s">Studio works on its own. An administrator can register it with an organisation master to see fleet status here.</div></div>')
    pm_tiles = '' if locked else two(band('On call and due soon', lst([('ok', 'On call now: Priya', 'until Friday', ''), ('warn', 'Follow-up: add alert for backup duration', 'due Friday', ''), ('warn', 'Certificate renewal', 'in 12 days', '')])),
                                     band('Open incidents', lst([('bad', 'INC-14 nightly-backup on db-host-3', 'resolved, report not written', 'today'), ('warn', 'INC-15 slow reports', 'investigating', '2 days')])))
    mywork = '' if locked else band('My work', lst([('ok', 'Follow-up: add alert for backup duration', 'due Friday', ''), ('unk', 'Draft: incident report INC-14', 'awaiting your edits', '')]))
    quick = '' if locked else band('Quick starts', tiles([('New SQL editor', 'for any connection', 'play'), ('New job', 'in Analytics', 'chart'), ('Start an incident', 'with a timeline', 'warn')]))
    if locked:
        work = f'<div class="home">{glance}{two(attn, running)}{health}{two(machines, org)}</div>'
        return fullscreen('User Dashboard (locked)', work, CAP + 'User dashboard, locked: only the work area; a click opens the unlock dialog (docs/USER_DASHBOARD.md section 3)')
    work = (f'<div class="home"><div class="rowgap">{modes}<span class="edit-home" style="margin-left:auto">Customise</span></div>{note}{session}{glance}'
            f'{two(attn, running)}{pm_tiles}{health}{two(machines, org)}{mywork}{quick}</div>')
    tabs = tib('User Dashboard', [('Dashboard', True), ('View', False)], [
        group('Mode', [('Rest on dashboard', 'pulse')], [('Lock Studio', 'lock'), ('Minimise to tray', 'grid')]),
        group('Customise', [('Edit tiles', 'gear')], [('Add tile', 'new'), ('Reset', 'refresh')]),
        group('Show', [('Locked settings', 'lock')], [('Tile sources', 'db')])])
    return page('User Dashboard', ['Dashboard', 'Edit', 'View', 'Applications', 'Window', 'Help'], 'Dashboard', 0, tabs,
                None, '', 'User Dashboard', work, status=('User Dashboard · Open', 'Monitoring: 3 connections marked'),
                cap=CAP + 'User dashboard (open), docs/USER_DASHBOARD.md')


# ---- Analytics -----------------------------------------------------------------------------------------------
def analytics_home():
    nodes = [(0, 'open', 'My jobs', 'user', ''), (1, 'open', 'Private local', 'folder', 6), (2, 'sel', 'Sales analysis · WIP', 'chart', ''),
             (2, 'leaf', 'Quarterly review · PENDING', 'chart', ''), (2, 'leaf', 'Field service overview · DRAFT', 'chart', ''),
             (2, 'leaf', 'Executive KPIs · APPROVED', 'chart', ''), (1, 'closed', 'Private shared', 'folder', ''), (0, 'closed', 'Collections', 'folder', ''),
             (0, 'closed', 'Favourites', 'star', ''), (0, 'closed', 'Recents', 'folder', ''), (0, 'closed', 'Shared with me', 'user', ''),
             (0, 'closed', 'Models and cubes', 'chart', 3), (0, 'leaf', 'Trash', 'folder', 2)]
    left = '<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span></div><div class="crumb">All jobs</div>' + tree(nodes)
    glance = band('Jobs at a glance', strip([(15, 'Jobs', ''), (4, 'WIP', ''), (2, 'DRAFT', ''), (1, 'PENDING', 'warn'), (6, 'APPROVED', 'ok'), (14, 'Datasources', ''), (1, 'Refresh failed', 'bad')]))
    cont = band('Continue where you left off', lst([('ok', 'Sales analysis', 'job · WIP · v1', '12 min ago'), ('ok', 'Revenue by month and category', 'display · edited', 'yesterday'),
                                                    ('ok', 'Executive KPIs', 'dashboard · viewed', 'yesterday')]))
    attn = band('Needs attention', lst([('bad', 'Refresh failed: orders cache', 'Sales analysis · source unreachable', '1 h ago'), ('warn', 'Quarterly review awaits your approval', 'PENDING', 'today'),
                                        ('warn', 'Cache is 3 days old: customers', 'refresh schedule paused', ''), ('unk', 'Alerts are switched off', 'turn on in Settings', '')]))
    start = band('Start something', tiles([('New job', 'connections, datasources, displays', 'new'), ('New display', 'a chart or table from a datasource', 'chart'),
                                           ('New dashboard', 'combine displays with filters', 'grid'), ('Import a dashboard', 'from Metabase or Superset', 'import'),
                                           ('Use a template', 'sales, finance, operations', 'book'), ('Use a cube', 'pivot and drill an accepted cube', 'cube')]))
    pinned = band('Pinned dashboards', '<div class="tiles">' + ''.join(panel(n, spark(v), sub) for n, sub, v in [
        ('Executive KPIs', 'refreshed 08:00', [30, 50, 45, 70, 60, 80, 75]), ('Sales overview', 'refreshed 07:30', [60, 55, 62, 58, 66, 70, 72])]) + '</div>')
    sched = band('Refresh and delivery', two(panel('Next refreshes', lst([('ok', 'customers cache', '', '09:00'), ('warn', 'orders cache', 'failing', '09:15'), ('ok', 'products', '', '10:00')])),
                                             panel('Delivery', '<div class="s">Alerts, subscriptions, embeds and the dashboard server are off until an administrator enables each.</div>')))
    learn = band('Learn', tiles([('Sample sales job', 'ready to explore', 'box'), ('Tour: a job in five minutes', '', 'book'), ('Tip: save a display as a card', '', 'bulb')]))
    work = f'<div class="home">{glance}{two(cont, attn)}{start}{pinned}{sched}{learn}</div>'
    tabs = tib('Analytics #1', [('Home', True), ('Library', False), ('View', False)], [
        group('Create', [('New job', 'new')], [('New display', 'chart'), ('New dashboard', 'grid')]),
        group('Import', [('Import', 'import')], [('Template', 'book'), ('Convert earlier dashboards', 'refresh')]),
        group('Customise', [('Edit Home', 'gear')], [('Reset Home', 'refresh')])])
    return page('Analytics: Home', ['Library', 'Edit', 'View', 'Dashboard', 'Share & Deliver', 'Applications', 'Window', 'Help'], 'Library', 2, tabs,
                'Job Navigator', left, 'Home', work, status=('Analytics · Home', '15 jobs · 1 awaiting you'), cap=CAP + 'Analytics, Home tab (docs/UI_PATTERNS.md)')


# ---- Project Manager -----------------------------------------------------------------------------------------
def pm_home():
    nodes = [(0, 'open', 'Projects', 'folder', 3), (1, 'open', 'Estate operations', 'folder', ''), (2, 'leaf', 'Work', 'doc', 14), (2, 'leaf', 'Milestones', 'flag', 4),
             (2, 'leaf', 'Releases', 'flag', 2), (2, 'open', 'Assets', 'db', 86), (3, 'leaf', 'Systems checks', 'check', ''),
             (2, 'open', 'Incidents', 'user', 2), (3, 'leaf', 'Handover log', 'doc', ''), (2, 'leaf', 'Runbooks', 'doc', 9),
             (1, 'closed', 'Billing migration', 'folder', ''), (1, 'closed', 'Security reviews', 'folder', ''),
             (0, 'closed', 'Calendar', 'folder', ''), (0, 'closed', 'Linked trackers', 'folder', 1)]
    left = '<div class="ntool"><span class="nt on"></span><span class="nt"></span></div><div class="crumb">All projects</div>' + tree(nodes)
    glance = band('At a glance', strip([(14, 'Open items', ''), (3, 'Due this week', 'warn'), (2, 'Open incidents', 'bad'), (5, 'Expiring in 30 days', 'warn'), (86, 'Assets', ''), ('Priya', 'On call now', '')]))
    cont = band('Continue where you left off', lst([('ok', 'Asset: api.example.com certificate', 'edited', '1 h ago'), ('ok', 'Incident INC-14: nightly-backup', 'draft report', 'yesterday'),
                                                    ('ok', 'Runbook: restore from backup', '', '2 days ago')]))
    attn = band('Needs attention', lst([('warn', 'Certificate for api.example.com expires in 12 days', 'renewal', ''), ('bad', 'INC-14 resolved: report not yet written', 'draft ready', 'today'),
                                        ('warn', 'Follow-up overdue: add backup alert', 'due 2 days ago', ''), ('unk', 'PostgreSQL 13 on Reports: support ends in 62 days', '', '')]))
    start = band('Start something', tiles([('New asset', 'a server, certificate, licence, anything', 'box'), ('Import assets', 'from a spreadsheet', 'import'), ('Start an incident', 'with a timeline', 'warn'),
                                           ('New work item', 'with links to objects', 'new'), ('Link a ticket', 'from Jira and similar', 'git'), ('New runbook', 'steps for an alert', 'book')]))
    assets = band('Asset registry', '<div class="tiles">' + ''.join(panel(n, f'<div class="s">{c} · {x}</div>') for n, c, x in [
        ('Databases', '24', '2 support ending'), ('Servers', '31', '1 untracked'), ('Certificates', '12', '3 expiring'), ('Licences', '9', ''), ('Contracts', '10', '1 renewal due')]) + '</div>',
                 '<span class="edit-home">Open grid</span>')
    cal = band('Next 14 days', two(panel('Calendar', lst([('warn', 'Maintenance window: Orders', '', 'Sat 02:00'), ('warn', 'Certificate renewal', '', 'in 12 days'), ('ok', 'Release 2.4', '', 'Wed')])),
                                   panel('On call', lst([('ok', 'Priya', 'now until Friday', ''), ('unk', 'Marcus', 'from Friday', '')]))))
    tick = band('Linked tickets', lst([('ok', 'OPS-412 Upgrade reporting server', 'In progress · as of 09:02', ''), ('warn', 'OPS-419 Fix nightly backup', 'Blocked · as of 09:02', '')]),
                '<span class="edit-home">Read only</span>')
    learn = band('Learn', tiles([('Starter asset types', 'server, database, certificate, licence', 'box'), ('Import your spreadsheet', 'map columns in three steps', 'import'), ('Tip: link a ticket to a table', '', 'bulb')]))
    work = f'<div class="home">{glance}{two(cont, attn)}{start}{assets}{cal}{tick}{learn}</div>'
    tabs = tib('Project Manager #1', [('Home', True), ('Work', False), ('View', False)], [
        group('Create', [('New asset', 'box')], [('New work item', 'new'), ('Start incident', 'warn')]),
        group('Import', [('Import assets', 'import')], [('Link ticket', 'git'), ('New runbook', 'book')]),
        group('Customise', [('Edit Home', 'gear')], [('Reset Home', 'refresh')])])
    return page('Project Manager: Home', ['Work', 'Assets', 'Incidents', 'Edit', 'View', 'Applications', 'Window', 'Help'], 'Work', 3, tabs,
                'Work Navigator', left, 'Home', work, status=('Project Manager · Home', '14 open items · 2 incidents'), cap=CAP + 'Project Manager, Home tab (docs/UI_PATTERNS.md)')


# ---- Health Reporter -----------------------------------------------------------------------------------------
def hr_home():
    nodes = [(0, 'open', 'Acme · 1 critical', 'folder', 218), (1, 'open', 'Retail · 1', 'folder', 142), (2, 'open', 'Toronto POP · 1', 'folder', 80),
             (3, 'open', 'Rack R12 · 1', 'folder', 18), (4, 'open', 'db-host-3 · 1', 'server', 6), (5, 'sel', 'nightly-backup ✕', 'db', ''),
             (5, 'leaf', 'PostgreSQL ✓', 'db', ''), (5, 'leaf', 'Disk /data !', 'db', ''), (4, 'closed', 'db-host-4', 'server', 5),
             (3, 'closed', 'Rack R13', 'folder', 20), (2, 'closed', 'Montreal POP', 'folder', 62), (1, 'closed', 'Wholesale', 'folder', 76)]
    left = '<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span></div><div class="crumb">Problems first · All levels</div>' + tree(nodes)
    glance = band('Estate at a glance', strip([(218, 'Hosts and services', ''), (212, 'OK', 'ok'), (3, 'Warning', 'warn'), (1, 'Critical', 'bad'), (2, 'Unknown', ''), (4, 'In downtime', '')]) +
                  f'<div style="margin-top:8px">{mini(212, 3, 1, 2)}</div>')
    cont = band('Continue where you left off', lst([('ok', 'db-host-3', 'host detail', '9 min ago'), ('ok', 'Check configuration', 'no errors', 'yesterday'), ('ok', 'Availability report: Toronto POP', '', '2 days ago')]))
    attn = band('Needs attention', lst([('bad', 'nightly-backup failed on db-host-3', 'Toronto POP · Rack R12 · unhandled', '9 min ago'),
                                        ('warn', 'Disk /data at 88% on db-host-3', 'same host', '1 h ago'), ('warn', 'db-host-9 flapping', 'Montreal POP', '3 h ago'),
                                        ('unk', '2 services not yet checked', 'new since the last import', '')]))
    start = band('Start something', tiles([('Add a host', 'address, checks, notifications', 'server'), ('Import a Nagios configuration', 'hosts, services, commands, contacts', 'import'),
                                           ('Add a service from a template', 'ping, disk, database, certificate', 'plug'), ('Schedule downtime', 'for a host or a whole rack', 'calendar'),
                                           ('Check the configuration', 'plain-language errors and warnings', 'check'), ('Add a database service', 'connection, lag, backup age', 'db')]))
    mapt = panel('Status map', '<div style="height:90px;display:grid;place-items:center">' + svg('map', 'width:64px;height:64px;color:var(--accent)') + '</div>', 'hosts by parent · 1 critical')
    eng = panel('Check engine', '<div class="s">Running · 218 checks · latency 0.4 s · configuration loaded 08:55</div>' + '<div class="bar" style="margin-top:6px"><i style="width:34%"></i></div>', 'load 34% of target')
    notif = panel('Recent notifications', lst([('bad', 'Critical: nightly-backup', 'sent to the on-call', '09:12'), ('ok', 'Recovery: db-host-9', '', '07:40')]))
    learn = band('Learn', tiles([('Sample estate', 'a small organisation with problems to find', 'box'), ('Tour: from a failing service to its rack', '', 'book'), ('Tip: acknowledge a problem to start an incident', '', 'bulb')]))
    work = f'<div class="home">{glance}{two(attn, cont)}{start}<div class="tiles">{mapt}{eng}{notif}</div>{learn}</div>'
    tabs = tib('Health Reporter #1', [('Home', True), ('Status', False), ('View', False)], [
        group('Add', [('Add host', 'server')], [('Import Nagios', 'import'), ('Add service', 'plug')]),
        group('Control', [('Downtime', 'calendar')], [('Acknowledge', 'check'), ('Check now', 'refresh')]),
        group('Customise', [('Edit Home', 'gear')], [('Reset Home', 'refresh')])])
    return page('Health Reporter: Home', ['Monitor', 'Configure', 'Control', 'Reports', 'View', 'Applications', 'Window', 'Help'], 'Monitor', 4, tabs,
                'Monitor Navigator', left, 'Home', work, status=('Health Reporter · Home', '218 monitored · 1 critical'), cap=CAP + 'Health Reporter, Home tab (docs/UI_PATTERNS.md)')


# ---- Reporting -----------------------------------------------------------------------------------------------
def reporting_home():
    left = library([('Templates', 14, False), ('Templates in progress', 4, False), ('Drafts', 3, True), ('Awaiting sign-off', 2, False), ('Scheduled', 5, False), ('Sent', 41, False)],
                   [('warn', 'Incident report INC-14', 'draft · resolved today', 'today'), ('ok', 'Access review: Q4', 'draft · 6 of 9 sections', 'yesterday'), ('unk', 'Asset register: December', 'draft', '2 days ago')])
    glance = band('At a glance', strip([(3, 'Report drafts', ''), (4, 'Templates in WIP', ''), (2, 'Awaiting sign-off', 'warn'), (5, 'Scheduled', ''), (41, 'Sent this quarter', ''), (0, 'Failed sends', 'ok')]))
    cont = band('Continue where you left off', lst([('ok', 'Incident report INC-14', 'draft', '1 h ago'), ('ok', 'Access review: Q4', 'draft', 'yesterday'), ('ok', 'Template: Estate summary', 'edited', '3 days ago')]))
    attn = band('Needs attention', lst([('warn', 'Access review: Q4 awaits your sign-off', 'named approver', 'today'), ('bad', 'INC-14 report draft is ready', 'incident resolved', 'today'),
                                        ('warn', 'Template Access review awaits approval', 'PENDING', 'today'), ('warn', 'Monthly summary did not send', 'recipient not approved', '1 day ago')]))
    start = band('Start from a standard template', tiles([('Incident report', 'timeline filled from what Studio saw', 'warn'), ('Access review and evidence pack', 'who has what, ready to sign', 'shield'),
                                                         ('Asset register and expiries', 'with renewals', 'box'), ('Estate summary for management', 'one page', 'chart'),
                                                         ('Availability and health', 'by host, service or group', 'pulse'), ('New template', 'from blocks', 'new')]))
    status = band('Template design status', two(
        panel('14 templates', f'<div style="margin:6px 0">{mini(7, 1, 0, 6)}</div><div class="rowgap"><span class="tag ok">APPROVED 7</span><span class="tag warn">PENDING 1</span><span class="tag">DRAFT 2</span><span class="tag">WIP 4</span></div>',
              'standard and your own'),
        panel('In progress', lst([('unk', 'Estate summary', 'WIP · v3 · you', '1 h ago'), ('unk', 'Weekly availability', 'WIP · v1 · A. Chen', 'yesterday'),
                                  ('warn', 'Access review', 'PENDING · awaits approval', 'today'), ('unk', 'Incident report (our layout)', 'DRAFT · v2', '3 days ago')]))),
        '<span class="edit-home">Open Templates</span>')
    sched = band('Scheduled', two(panel('Next runs', lst([('ok', 'Weekly estate summary', 'Mon 07:00', ''), ('ok', 'Monthly availability', '1st 06:00', '')])),
                                   panel('Delivery', '<div class="s">E-mail and save to a folder. Sending is a separate reviewed step. Approved recipients: 2 domains.</div>')))
    learn = band('Learn', tiles([('Sample incident report', 'see a finished one', 'box'), ('Tour: template to sent report', '', 'book'), ('Tip: generated text and your edits stay separate', '', 'bulb')]))
    work = f'<div class="home">{glance}{two(attn, cont)}{start}{status}{sched}{learn}</div>'
    tabs = tib('Reporting #1', [('Home', True), ('Template', False), ('View', False)], [
        group('Create', [('New report', 'doc')], [('From template', 'book'), ('New template', 'new')]),
        group('Review', [('Sign off', 'sign')], [('Send preview', 'mail'), ('Schedule', 'clock')]),
        group('Customise', [('Edit Home', 'gear')], [('Reset Home', 'refresh')])])
    return page('Reporting: Home', ['Report', 'Template', 'Edit', 'Send', 'View', 'Applications', 'Window', 'Help'], 'Report', 5, tabs,
                'Report Library', left, 'Home', work, status=('Reporting · Home', '3 drafts · 2 awaiting sign-off'), cap=CAP + 'Reporting, Home tab (docs/UI_PATTERNS.md)')


# ---- Data Developer ------------------------------------------------------------------------------------------
def dd_home():
    left = board([('Needs action', 3, [('bad', 'Deploy: Billing schema v42', 'step 3 failed'), ('warn', 'Capture: Orders to mart', '2 m behind'), ('warn', 'Drift: Billing', 'differs from files')]),
                  ('Running', 2, [('ok', 'Pipeline: orders to mart', '2 m 10 s'), ('ok', 'Replication: Orders replica', 'lag 1.2 s')]),
                  ('Idle', 4, [('unk', 'Compare: Orders and staging', 'last run 2 d'), ('unk', 'Pipeline: nightly export', 'next 02:00'), ('unk', 'Masked copy: Orders test', 'ready'), ('unk', 'Import: customers.csv', 'done')])])
    glance = band('At a glance', strip([(1, 'Deploy failed', 'bad'), (3, 'Pipelines', ''), (2, 'Capture flows', 'warn'), ('1.2 s', 'Longest lag', ''), (1, 'Drift found', 'warn'), (4, 'Environments', '')]))
    cont = band('Continue where you left off', lst([('ok', 'Compare: Orders and staging', 'structure', '2 days ago'), ('ok', 'Pipeline: orders to mart', 'designer', 'yesterday'), ('ok', 'Source control: Billing', 'branch feature/invoices', 'today')]))
    attn = band('Needs attention', lst([('bad', 'Deploy of Billing v42 stopped at step 3', 'target changed since the plan', '20 min ago'), ('warn', 'Capture Orders to mart is 2 minutes behind', '', 'now'),
                                        ('warn', 'Billing differs from the files in Git', 'drift', '1 h ago')]))
    start = band('Start something', tiles([('Compare two databases', 'live, or against files in Git', 'compare'), ('Save structure to Git', 'one file per object', 'git'), ('Plan and deploy a change', 'reviewed, with safeguards', 'play'),
                                           ('New pipeline', 'read, transform, write', 'chart'), ('Import or export data', 'files and database to database', 'import'), ('Make test data or a masked copy', '', 'box')]))
    env = band('Environments', '<div class="chain"><div class="env"><b>Development</b><span class="s">in step</span></div><span class="arr">→</span><div class="env"><b>Test</b><span class="s">1 behind</span></div><span class="arr">→</span>'
               '<div class="env"><b>Staging</b><span class="s">drift: 1 object</span></div><span class="arr">→</span><div class="env"><b>Production</b><span class="s">2 behind · confirmation required</span></div></div>')
    sc = panel('Source control', '<div class="s">Project: Billing · branch feature/invoices · 3 uncommitted · 1 ahead of origin</div>')
    top = panel('Replication', lst([('ok', 'Orders to replica', 'lag 1.2 s', ''), ('ok', 'Reports to replica', 'lag 0.3 s', '')]))
    learn = band('Learn', tiles([('Sample environments', 'dev, test and production copies', 'box'), ('Tour: from a change to a deploy', '', 'book'), ('Tip: compare to Git before you deploy', '', 'bulb')]))
    work = f'<div class="home">{glance}{two(attn, cont)}{start}{env}<div class="tiles">{sc}{top}</div>{learn}</div>'
    tabs = tib('Data Developer #1', [('Home', True), ('Compare', False), ('View', False)], [
        group('Compare', [('Compare', 'compare')], [('To Git', 'git'), ('Plan', 'play')]),
        group('Move data', [('Import', 'import')], [('Export', 'export'), ('Test data', 'box')]),
        group('Customise', [('Edit Home', 'gear')], [('Reset Home', 'refresh')])])
    return page('Data Developer: Home', ['Source', 'Compare', 'Deploy', 'Data', 'View', 'Applications', 'Window', 'Help'], 'Source', 6, tabs,
                'Streams', left, 'Home', work, status=('Data Developer · Home', '1 deploy failed · 2 capture flows'), cap=CAP + 'Data Developer, Home tab (docs/UI_PATTERNS.md)')


# ---- Design & Planning ---------------------------------------------------------------------------------------
def dp_home():
    nodes = [(0, 'open', 'Models', 'folder', 3), (1, 'leaf', 'Frappe Books · 4 levels', 'table', ''), (1, 'leaf', 'Orders · physical', 'table', ''), (0, 'open', 'Diagrams', 'folder', 2),
             (1, 'leaf', 'Order flow · flowchart', 'chart', ''), (0, 'open', 'Landscapes', 'folder', 1), (1, 'leaf', 'Toronto POP', 'chart', ''), (0, 'closed', 'Whiteboards', 'folder', 2),
             (0, 'closed', 'Mind maps', 'folder', 1), (0, 'closed', 'Documents', 'folder', 7), (0, 'closed', 'Cubes', 'folder', 3), (0, 'leaf', 'Data dictionary', 'doc', '')]
    left = '<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span></div><div class="crumb">All designs</div>' + tree(nodes)
    glance = band('At a glance', strip([(3, 'Models', ''), (2, 'Diagrams', ''), (1, 'Landscapes', ''), (7, 'Documents', ''), (3, 'Cubes', ''), ('82%', 'Dictionary described', 'warn')]))
    cont = band('Continue where you left off', lst([('ok', 'Model: Frappe Books', 'logical level', '1 h ago'), ('ok', 'Document: Backup runbook', 'Markdown', 'yesterday'), ('ok', 'Cube: Sales', 'draft v3', '2 days ago')]))
    attn = band('Needs attention', lst([('warn', 'Orders model differs from the database', '3 differences', 'today'), ('warn', 'Cube: Sales awaits acceptance', 'review', 'today'), ('unk', '18% of columns have no description', 'dictionary', '')]))
    start = band('Start something', tiles([('Model from a database', 'read tables, keys and relationships', 'db'), ('New landscape', 'servers, databases and hosts with live status', 'map'), ('New whiteboard', 'sketch before you know the details', 'new'),
                                           ('New mind map', 'plan and link to work and assets', 'tree'), ('New document', 'Markdown with a live preview', 'doc'), ('New cube', 'dimensions, measures, hierarchies', 'cube')]))
    land = panel('Toronto POP', '<div style="height:70px;display:grid;place-items:center">' + svg('map', 'width:56px;height:56px;color:var(--accent)') + '</div>', 'live status · 1 critical · as of 09:12')
    dic = panel('Data dictionary', f'<div class="bar"><i style="width:82%"></i></div><div class="s">82% of columns described · 2 owners missing</div>')
    diff = panel('Model, files and database', lst([('warn', 'Orders', '3 differences', ''), ('ok', 'Frappe Books', 'in step', '')]))
    learn = band('Learn', tiles([('Sample four-level model', 'conceptual to deployment', 'box'), ('Tour: model to files', '', 'book'), ('Tip: describe a column once', '', 'bulb')]))
    work = f'<div class="home">{glance}{two(attn, cont)}{start}<div class="tiles">{land}{dic}{diff}</div>{learn}</div>'
    tabs = tib('Design & Planning #1', [('Home', True), ('Models', False), ('View', False)], [
        group('Create', [('New model', 'db')], [('Landscape', 'map'), ('Whiteboard', 'new'), ('Mind map', 'tree')]),
        group('Document', [('New document', 'doc')], [('Dictionary', 'book'), ('New cube', 'cube')]),
        group('Customise', [('Edit Home', 'gear')], [('Reset Home', 'refresh')])])
    return page('Design & Planning: Home', ['Design', 'Edit', 'Diagram', 'Document', 'View', 'Applications', 'Window', 'Help'], 'Design', 7, tabs,
                'Design Navigator', left, 'Home', work, status=('Design & Planning · Home', '3 models · 7 documents'), cap=CAP + 'Design & Planning, Home tab (docs/UI_PATTERNS.md)')


if __name__ == '__main__':
    write('data_engine_manager', '00-home.html', dem_home())
    write('user_dashboard', '01-open.html', user_dashboard())
    write('user_dashboard', '02-locked.html', user_dashboard(True))
    write('analytics', '00-home.html', analytics_home())
    write('project_manager', '00-home.html', pm_home())
    write('health_reporter', '00-home.html', hr_home())
    write('reporting', '00-home.html', reporting_home())
    write('data_developer', '00-home.html', dd_home())
    write('design_planning', '00-home.html', dp_home())
