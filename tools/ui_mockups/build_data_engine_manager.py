#!/usr/bin/env python3
"""Data & Engine Manager: working-screen mockups.  Run:  python3 tools/ui_mockups/build_data_engine_manager.py

Writes docs/en_US/design_assets/data_engine_manager/1x-*.html/png (light and dark) and docs/UI_DATA_ENGINE_MANAGER_SCREENS.md.
Fixture data only.  The Data Viewer and SQL Editor are NOT drawn here: they are the approved galleries in
docs/en_US/design_assets/data_navigator/ (spec: docs/en_US/data_navigator_surfaces.rst).
"""
from parts import *
import lib

# ---- module-specific icons and CSS (kept in this file) ---------------------------------------------------------
lib.ICONS.update({
    'stop': '<rect x="6" y="6" width="12" height="12" rx="1"/>',
    'save': '<path d="M5 3h12l2 2v16H5z"/><path d="M8 3v6h8V3M8 21v-7h8v7"/>',
    'restore': '<path d="M4 12a8 8 0 108-8M4 4v5h5"/><path d="M12 8v4l3 2"/>',
    'users': '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3.200-5.500 7-5.500s7 2 7 5.500M16 5a3.500 3.500 0 010 7M18 15c2.500.7 4 2.500 4 5"/>',
    'search': '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>',
    'key': '<circle cx="8" cy="14" r="4"/><path d="M11 11l9-8M16 6l3 3"/>',
    'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14"/>',
    'link': '<path d="M10 14a4 4 0 005.700 0l3-3a4 4 0 00-5.700-5.700l-1 1M14 10a4 4 0 00-5.700 0l-3 3a4 4 0 005.700 5.700l1-1"/>',
})
lib.CSS += '''
.left{width:256px}.right{width:322px}.st{white-space:nowrap}.grid.nw td{white-space:nowrap}.pane .code{white-space:pre-wrap}
.dlg>.f .dgb{background:var(--danger)!important;border-color:var(--danger)!important}
.eng7{display:grid;grid-template-columns:repeat(7,1fr);gap:6px}.eng7 .eng{padding:6px 7px;font-size:12px}.eng7 .eng svg{display:none}
.st.unk{color:var(--muted);border-style:dashed}.st.dim{color:var(--muted)}
.right .itabs{padding:0 4px;flex-wrap:wrap}.right .itabs .t{padding:6px 6px 7px;font-size:11.5px}
.eng{border:1px solid var(--island-border);border-radius:8px;padding:7px 9px;font-weight:600;display:flex;gap:7px;align-items:center;background:var(--island);font-size:12.5px}
.eng.on{border-color:var(--accent);background:var(--accent-soft);color:var(--accent)}.eng.off{opacity:.6;border-style:dashed;font-weight:400;color:var(--muted)}
.eng small{font-weight:400;color:var(--muted);font-size:11px}.eng svg{width:15px;height:15px}
.engs{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.chk i.rd{border-radius:50%}.chk i.rd.on{box-shadow:inset 0 0 0 3px var(--island)}
.callout{border:1px solid var(--island-border);border-left-width:4px;border-radius:8px;padding:8px 11px;display:flex;gap:9px;align-items:flex-start;font-size:12.5px;background:var(--drawer)}
.callout b{display:block}.callout.ok{border-left-color:var(--ok)}.callout.warn{border-left-color:var(--warn)}.callout.bad{border-left-color:var(--danger)}.callout.unk{border-left-color:#94a3b8}
.callout .g{font-weight:700;flex:none;width:16px;text-align:center}.callout.ok .g{color:var(--ok)}.callout.warn .g{color:var(--warn)}.callout.bad .g{color:var(--danger)}.callout.unk .g{color:var(--muted)}
.callout small{color:var(--muted);font-size:11.5px}
.strip2 .kpi{min-width:92px;padding:7px 11px}.kpi.unk b{color:var(--muted)}
.mx td,.mx th{text-align:center}.mx td:first-child,.mx th:first-child{text-align:left}.mx td.pend{background:rgba(217,119,6,.18);font-weight:700}
.empty{border:1px dashed var(--island-border);border-radius:10px;padding:18px;text-align:center;color:var(--muted);margin:12px}
.empty b{display:block;color:var(--fg);margin-bottom:3px}
.bb{display:flex;gap:8px;align-items:center;padding:8px 12px;border-top:1px solid var(--line);background:var(--drawer);flex-wrap:wrap}
.ch{position:relative}.ch svg.plot{width:100%;height:110px;display:block}.ch .lab{position:absolute;font-size:10.5px;color:var(--muted)}
.chead{display:flex;justify-content:space-between;align-items:baseline}.chead b{font-size:18px}
.two2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.banner{background:var(--accent-soft);border:1px solid var(--island-border);border-radius:8px;padding:6px 11px;font-size:12px;display:flex;gap:8px;align-items:center}
.btn-row{display:flex;gap:8px;flex-wrap:wrap}.b1.dis{opacity:.45}
.sub2{color:var(--muted);font-size:11.5px}
.pane{border:1px solid var(--line);border-radius:8px;overflow:hidden;display:flex;flex-direction:column}
.pane .code{border:0;border-radius:0}
'''

MENUS = ['Connection', 'Object', 'Query', 'Tools', 'View', 'Applications', 'Window', 'Help']
M = Module('data_engine_manager', 'Data & Engine Manager', menus=MENUS, dock=1, instance='Data Navigator #1', left_title='Data Navigator')

NTOOL = '<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span><span class="nt"></span></div>'


def nav(nodes, crumb):
    return NTOOL + f'<div class="crumb">{e(crumb)}</div>' + tree(nodes)


def sv(kind, text):
    """Status that is never colour-only: a glyph and a word."""
    g = {'ok': '✔', 'warn': '▲', 'bad': '✕', 'unk': '?', 'dim': '○'}[kind]
    return f'<span class="st {kind}">{g} {e(text)}</span>'


def callout(kind, title, text='', small=''):
    g = {'ok': '✔', 'warn': '▲', 'bad': '✕', 'unk': '?'}[kind]
    s = f'<small>{e(small)}</small>' if small else ''
    return f'<div class="callout {kind}"><span class="g">{g}</span><div><b>{e(title)}</b>{e(text)}{("<br>" + s) if small else ""}</div></div>'


def radio(label, on=False):
    return f'<div class="chk"><i class="rd{" on" if on else ""}"></i>{e(label)}</div>'


def eng(name, sub='', on=False, off=False):
    return f'<div class="eng{" on" if on else ""}{" off" if off else ""}">{svg("db")}<div>{e(name)}<br><small>{e(sub)}</small></div></div>'


def btn_row(*items):
    out = ''
    for label, kind in items:
        cls = {'p': 'b2', 's': 'b1', 'd': 'b1 dg', 'x': 'b1 dis'}[kind]
        out += f'<span class="{cls}">{e(label)}</span>'
    return f'<div class="btn-row">{out}</div>'


def lineplot(vals, lo, hi, color='var(--accent)', gap=0, h=110):
    w = 300
    n = len(vals)
    pts = [(i * w / (n - 1), h - 6 - (v - lo) / (hi - lo) * (h - 12)) for i, v in enumerate(vals)]
    line = ' '.join(f'{"M" if i == 0 else "L"}{x:.1f} {y:.1f}' for i, (x, y) in enumerate(pts))
    area = line + f' L{w} {h} L0 {h} Z'
    grid = ''.join(f'<line x1="0" x2="{w}" y1="{y}" y2="{y}" stroke="var(--line)" stroke-width="1" vector-effect="non-scaling-stroke"/>' for y in (h * .25, h * .5, h * .75))
    gp = f'<rect x="0" y="0" width="{gap * w / (n - 1):.1f}" height="{h}" fill="var(--hover)"/>' if gap else ''
    return (f'<svg class="plot" viewBox="0 0 {w} {h}" preserveAspectRatio="none">{gp}{grid}<path d="{area}" fill="{color}" opacity=".12"/>'
            f'<path d="{line}" fill="none" stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>')


# ---- shared fixture: the connection list (used behind the connection dialogs) ----------------------------------
CONN_COLS = ['Connection', 'Engine', 'State', 'Environment', 'Credentials']
CONN_ROWS = [
    ['Orders', 'PostgreSQL 18.3', sv('ok', 'Connected'), 'Production', 'Stored'],
    ['Reports', 'PostgreSQL 13.14', sv('ok', 'Connected'), 'Production', 'Stored'],
    ['Billing', 'MySQL 9.7', sv('bad', 'Dropped 4 min ago'), 'Production', 'Stored'],
    ['Helpdesk', 'MariaDB 11.8', sv('ok', 'Connected'), 'Production', 'Stored'],
    ['Inventory', 'Firebird 5.0', sv('warn', 'Needs verification'), 'Production', 'Password missing'],
    ['Frappe Books', 'SQLite 3.53', sv('ok', 'Open (file)'), 'Personal', 'None needed'],
    ['Sales mart', 'DuckDB 1.4', sv('ok', 'Open (file)'), 'Analysis', 'None needed'],
]


def conn_list():
    return (toolbar(chips('All', 'Connected', 'Problems', on=0), search='Search connections') +
            datagrid(CONN_COLS, CONN_ROWS, sel=None) +
            '<div class="help">Seven servers and files. A file database is opened silently first; a password is requested only if it needs one and none is stored.</div>')


TREE_HOME = [
    (0, 'open', 'Connectors', 'folder', 6), (1, 'open', 'PostgreSQL', 'folder', 2),
    (2, 'closed', 'Orders · 18.3', 'db', ''), (2, 'closed', 'Reports · 13.14', 'db', ''),
    (1, 'closed', 'MySQL', 'folder', 1), (1, 'closed', 'MariaDB', 'folder', 1), (1, 'closed', 'Firebird', 'folder', 1),
    (1, 'closed', 'SQLite', 'folder', 1), (1, 'closed', 'DuckDB', 'folder', 1)]

# =====================================================================================================================
# 10  Table object editor
# =====================================================================================================================
TREE_TABLE = [
    (0, 'open', 'Connectors', 'folder', 6), (1, 'open', 'PostgreSQL', 'folder', 2),
    (2, 'open', 'Orders · 18.3', 'db', ''), (3, 'open', 'orders', 'db', ''),
    (4, 'open', 'Schemas', 'folder', 2), (5, 'open', 'public', 'folder', ''),
    (6, 'open', 'Tables', 'folder', 14), (7, 'leaf', 'customers', 'table', ''), (7, 'leaf', 'lines', 'table', ''),
    (7, 'sel', 'invoices', 'table', ''), (7, 'leaf', 'payments', 'table', ''), (6, 'closed', 'Views', 'folder', 3),
    (6, 'closed', 'Functions', 'folder', 22), (5, 'closed', 'audit', 'folder', ''),
    (2, 'closed', 'Reports · 13.14', 'db', ''), (1, 'closed', 'MySQL', 'folder', 1)]

col_rows = [
    ['1', 'id', 'uuid', '✔', 'uuidv7()', 'Primary key', ''],
    ['2', 'customer_id', 'uuid', '✔', '', 'FK → customers', ''],
    ['3', 'issued_on', 'date', '✔', 'current_date', '', ''],
    ['4', 'total', 'numeric(12,2)', '✔', '0', '', ''],
    ['5', 'status', 'text', '✔', "'open'", 'Check: status', ''],
    ['6', 'notes', 'text → varchar(500)', '', '', '', st('✎ Changed', 'warn')],
    ['7', 'due_on', 'date', '✔', 'current_date + 30', '', st('＋ New', 'ok')],
]
plan_sql = """-- Plan for public.invoices on Orders (PostgreSQL 18.3). Nothing has run yet.
ALTER TABLE public.invoices
  ALTER COLUMN notes TYPE varchar(500),
  ADD COLUMN due_on date NOT NULL DEFAULT (current_date + 30);
COMMENT ON COLUMN public.invoices.due_on IS 'Payment due date';"""
work = (itabs(['General', 'Columns', 'Constraints', 'Indexes', 'Engine', 'SQL ●'], 1) +
        toolbar('<span class="b1">＋ Add column</span>', '<span class="b1">Move up</span>', '<span class="b1">Move down</span>',
                '<span class="spacer"></span>', sv('warn', '2 changes not applied')) +
        datagrid(['#', 'Name', 'Type', 'Required', 'Default', 'Key / rule', 'Change'], col_rows, sel=5) +
        '<div class="sec">SQL preview: what Apply will run (also on the SQL tab)</div>'
        f'<div style="padding:0 12px">{code(plan_sql, {3: "add", 4: "add", 5: "add"})}</div>'
        '<div style="padding:8px 12px;display:flex;flex-direction:column;gap:6px">'
        + callout('warn', 'Changing notes to varchar(500) fails if any value is longer than 500 characters.', 'Longest value now: unknown (not measured).')
        + callout('warn', 'The change locks public.invoices against reads and writes while it runs.', '', 'Orders is Production. Other sessions will wait.')
        + '</div>'
        '<div class="bb">' + check('I have read the warnings', True) + '<span class="spacer"></span>' + btn_row(('Revert all', 's'), ('Apply 2 changes', 'p')) + '</div>')
right = (itabs(['Properties', 'Permissions', 'Structure', 'DDL', 'Depends'], 0) +
         props([('Name', 'invoices'), ('Schema', 'public'), ('Owner', 'orders_app'), ('Rows', 'about 1,284,000 (estimate)'),
                ('Size', '412 MB with indexes'), ('Row identity', 'Primary key (id)'), ('Editable in Data Viewer', sv('ok', 'Yes')),
                ('Last vacuum', sv('unk', 'Unknown')), ('Where used', '3 views, 2 functions')]) +
         sec('Pending on this editor') +
         props([('notes', 'text → varchar(500)'), ('due_on', 'new column')]) +
         '<div class="help">The inspector shows what exists. The editor shows what you have changed but not applied.</div>')
M.screen('10-table-editor', 'Table object editor', 'Edit table',
         [G('Changes', [('Apply', 'check')], [('Revert', 'refresh'), ('Review SQL', 'doc')]),
          G('Edit', [('Add column', 'new')], [('Add constraint', 'lock'), ('Add index', 'chart')]),
          G('Open', [('Browse data', 'grid')], [('Where used', 'tree'), ('Generate SQL', 'doc')])],
         menu='Object', left=nav(TREE_TABLE, 'Orders › orders › public › Tables'), left_title='Data Navigator',
         work_title='Edit table · public.invoices · Orders · PostgreSQL 18.3', work=work,
         right_title='Object inspector · invoices', right=right,
         status=('Orders · PostgreSQL 18.3', 'public.invoices', '2 changes not applied', 'plan has 2 warnings'),
         purpose='The family editor opened from the tree (DM-EDIT-01, DM-TREE-01). Canonical tabs; the SQL preview and plan warnings are on the screen and the SQL tab; apply needs the warnings acknowledged. The right drawer is the inspector (DM-INSP-01).')

# =====================================================================================================================
# 11  New connection (server)
# =====================================================================================================================
body = (f'<div class="sec" style="padding:0">Engine</div><div class="eng7">{eng("PostgreSQL", "server", on=True)}{eng("MySQL", "server")}{eng("MariaDB", "server")}{eng("Firebird", "server or file")}'
        f'{eng("SQLite", "file")}{eng("DuckDB", "file")}{eng("ScratchBird", "planned", off=True)}</div>'
        + fields(field('Name', 'Orders (staging)'), field('Environment tag', 'Staging', 'select'), field('Database', 'orders'),
                 field('Host', 'orders-stg.internal'), field('Port', '5432'), field('Encryption', 'Required, verify cert', 'select'), cols=3)
        + field('Fallback addresses (optional)', 'orders-stg-2.internal:5432', 'text', 'Tried in order, only before a session exists. A running session is never moved silently.')
        + '<div class="sec" style="padding:0">Sign-in</div>'
        + radio('Keep the password in the encrypted credential store', True)
        + fields(field('User', 'orders_app'), field('Password', '••••••••••••'), cols=2)
        + radio('Ask me every time I connect')
        + callout('ok', 'Verified at 10:14:07', 'PostgreSQL 18.3 · answered in 41 ms · encrypted · role orders_app may connect to orders. Version 18 is currently supported by its vendor.', 'Nothing was changed on the server. Passwords never appear in logs or previews.'))
M.screen('11-new-connection', 'New connection', 'Connections',
         [G('Connect', [('New connection', 'plug')], [('Open file', 'folder'), ('Duplicate', 'new')]),
          G('Selected', [('Verify', 'check')], [('Edit', 'gear'), ('Remove', 'trash')]),
          G('Tag', [('Environment', 'bell')], [('Favourite', 'star')])],
         menu='Connection', left=nav(TREE_HOME, 'All connections'), work_title='Connections',
         work=over(conn_list(), dialog('New connection', body, ('Cancel', 'Verify only', 'Save connection'), 760)),
         status=('Data Navigator · Connections', '7 connections · 5 connected', '1 needs verification'),
         purpose='Register a server through its engine form (DM-CONN-01, DM-CONN-03, DM-CONN-04, DM-CONN-05). Engine pick shows only the six beta engines as available; ScratchBird is shown as planned. The verify result states what was checked. Registering does not change a database, so there is no SQL tab (decision 1).')

# =====================================================================================================================
# 12  File database: silent try, then password prompt
# =====================================================================================================================
open_form = pad(
    f'<div class="engs">{eng("SQLite", "file")}{eng("DuckDB", "file")}{eng("Firebird", "embedded file", on=True)}</div>',
    fields(field('File', '/home/dcalford/data/ledger-archive.fdb'), field('Name', 'Ledger archive'),
           field('Environment tag', 'Personal', 'select'), field('Open', 'Read and write', 'select', 'Choose read-only for a file you only want to look at'), cols=2),
    radio('Keep the password in the encrypted credential store', True), radio('Ask me when the file needs one'),
    '<div class="sub2">The file is tried silently first, with stored credentials if there are any. A prompt appears only when none are stored and the file refuses to open without one.</div>')
pw = (timeline([('10:20:41', 'Looked for a stored credential for ledger-archive.fdb: none stored', 'warn'),
                ('10:20:41', 'Tried to open without a password: the file refused (authentication required)', 'bad'),
                ('10:20:41', 'Asking you now. Nothing was changed in the file.', '')]) +
      fields(field('User', 'SYSDBA'), field('Password', ''), cols=2) +
      check('Remember in the encrypted credential store', True) +
      '<div class="sub2">Choose “Ask me each time” on the previous page to keep it out of the store.</div>')
M.screen('12-open-file-password', 'Open a database file: password prompt', 'Connections',
         [G('Connect', [('New connection', 'plug')], [('Open file', 'folder'), ('Duplicate', 'new')]),
          G('Selected', [('Verify', 'check')], [('Edit', 'gear'), ('Remove', 'trash')]),
          G('Tag', [('Environment', 'bell')], [('Favourite', 'star')])],
         menu='Connection', left=nav(TREE_HOME, 'All connections'), work_title='Open a database file',
         work=over(open_form, dialog('Password needed: Ledger archive', pw, ('Cancel', 'Open'), 520)),
         status=('Data Navigator · Open a database file', 'ledger-archive.fdb', 'waiting for a password'),
         purpose='File databases (DM-CONN-03): silent first try, prompt only when no credential is stored and the file refuses; the prompt explains why it appeared and never appears for a stored credential (findings 71, 83).')

# =====================================================================================================================
# 13 / 14  Server administration: sessions (and kill confirm)
# =====================================================================================================================
TREE_SRV = [
    (0, 'open', 'Connectors', 'folder', 6), (1, 'open', 'PostgreSQL', 'folder', 2),
    (2, 'open', 'Orders · 18.3', 'db', ''), (3, 'sel', 'Sessions', 'chart', 42), (3, 'leaf', 'Locks', 'chart', 3),
    (3, 'leaf', 'Server status', 'chart', ''), (3, 'closed', 'orders', 'db', ''), (3, 'closed', 'analytics_dev', 'db', ''),
    (3, 'closed', 'Roles', 'user', 9), (2, 'closed', 'Reports · 13.14', 'db', ''), (1, 'closed', 'MySQL', 'folder', 1)]
sess_rows = [
    ['8790', 'invoice_sync', sv('warn', 'Idle in transaction'), '2 h 14 m', 'blocks 1', 'UPDATE invoices SET …'],
    ['8812', 'orders_app', sv('warn', 'Waiting on a lock'), '3 m 02 s', 'waits 8790', 'UPDATE invoices SET …'],
    ['9001', 'reporting_ro', sv('ok', 'Active'), '12 s', '', 'SELECT date_trunc(…)'],
    ['9044', 'orders_app', sv('ok', 'Active'), '0.4 s', '', 'INSERT INTO lines …'],
    ['9102', 'analyst', sv('dim', 'Idle'), '41 s', '', 'SELECT * FROM cust…'],
    ['7301', 'autovacuum', sv('ok', 'Active'), '58 s', '', 'VACUUM payments'],
]


def sessions_work():
    return (itabs(['Sessions', 'Locks', 'Server status'], 0) +
            toolbar(chips('All 42', 'Active 6', 'Idle in transaction 2', 'Waiting on a lock 1', 'Background 7', on=0)) +
            toolbar('<span class="sub2">As of 10:42:07 · refreshes every 5 s</span>', '<span class="spacer"></span>', search='Search user or query') +
            datagrid(['PID', 'User', 'State', 'For', 'Lock', 'Query'], sess_rows, sel=0, num=(0,)).replace('class="grid"', 'class="grid nw"') +
            '<div class="help">Showing 6 of 42. Longest idle-in-transaction sessions first. Background processes cannot be ended.</div>' +
            '<div class="sec">Blocking chain</div><div style="padding:2px 12px 12px;display:flex;flex-direction:column;gap:6px">'
            '<div class="callout warn"><span class="g">▲</span><div><b>8812 orders_app waits for 8790 invoice_sync</b>8812 has waited 3 m 02 s for a lock on public.invoices. 8790 is idle inside a transaction opened 2 h 14 m ago.'
            '<br><small>Ending 8790 releases 8812. Cancelling 8812 only drops its statement.</small></div></div></div>')


sess_right = (props([('User', 'invoice_sync'), ('Application', 'invoice-sync 2.4'), ('Client', '10.0.4.17'), ('Database', 'orders'),
                     ('Session started', '08:27:51'), ('Transaction open', '2 h 14 m'), ('Rows changed', sv('unk', 'Not reported')),
                     ('Blocking', '1 session (8812)')]) +
              sec('Last statement') +
              '<div style="padding:0 12px">' + code("UPDATE invoices\n   SET status = 'paid'\n WHERE id = $1;") + '</div>' +
              '<div class="bb" style="margin-top:10px;border-top:1px solid var(--line)">' + btn_row(('Cancel query', 'x'), ('End session…', 'd')) + '</div>'
              '<div class="help">Cancel query is off: this session is idle, so no statement is running.</div>')
SESS_GROUPS = [G('Session', [('End session', 'plug')], [('Cancel query', 'stop'), ('Refresh', 'refresh')]),
               G('Show', [('Locks', 'lock')], [('Server status', 'pulse'), ('Dashboard', 'chart')])]
M.screen('13-server-sessions', 'Server administration: sessions', 'Server',
         SESS_GROUPS, menu='Tools', left=nav(TREE_SRV, 'Orders · PostgreSQL 18.3'),
         work_title='Orders · PostgreSQL 18.3 · Sessions', work=sessions_work(),
         right_title='Session 8790', right=sess_right,
         status=('Orders · PostgreSQL 18.3', '42 sessions', '1 blocking another', 'as of 10:42:07'),
         purpose='Per-engine administration tab opened from the tree (DM-MENU-06, DM-OPS-04 area; no requirement ID covers sessions: gap G1). Shows the blocker first. A measure the engine does not report is shown as not reported.')

kill_body = (callout('warn', 'End session 8790 (invoice_sync)?', 'Its open transaction will be rolled back and the application will see its connection close.') +
             props([('Transaction open', '2 h 14 m'), ('Rows changed', sv('unk', 'Not reported by PostgreSQL')), ('Will unblock', 'session 8812 (orders_app)'),
                    ('Alternative', 'Cancel query does nothing here: the session is idle')]) +
             itabs(['Confirm', 'SQL'], 1).replace('class="itabs"', 'class="itabs" style="padding:0"') +
             code("-- Plan. Runs on Orders as the connected user.\nSELECT pg_terminate_backend(8790);") +
             check('I understand uncommitted work in this session is lost', True))
M.screen('14-end-session-confirm', 'End session: confirmation', 'Server', SESS_GROUPS, menu='Tools',
         left=nav(TREE_SRV, 'Orders · PostgreSQL 18.3'), work_title='Orders · PostgreSQL 18.3 · Sessions',
         work=over(sessions_work(), dialog('End session', kill_body, ('Keep session', 'End session'), 540).replace('background:var(--accent);color:#fff;border-color:var(--accent)', 'background:var(--danger);color:#fff;border-color:var(--danger)')),
         right_title='Session 8790', right=sess_right,
         status=('Orders · PostgreSQL 18.3', 'confirming: end session 8790'),
         purpose='A mutating action: plan on a SQL tab, a stated consequence, an explicit acknowledgement, and an unknown shown as unknown (DM-EDIT-02, principle 3).')

# =====================================================================================================================
# 15 / 16  Backup and restore (native operation dialog and receipt)
# =====================================================================================================================
TREE_BK = [
    (0, 'open', 'Connectors', 'folder', 6), (1, 'closed', 'PostgreSQL', 'folder', 2), (1, 'closed', 'MySQL', 'folder', 1),
    (1, 'closed', 'MariaDB', 'folder', 1), (1, 'closed', 'Firebird', 'folder', 1), (1, 'open', 'SQLite', 'folder', 1),
    (2, 'open', 'Frappe Books · 3.53', 'db', ''), (3, 'sel', 'Backup and restore', 'chart', ''), (3, 'closed', 'main', 'folder', 3),
    (1, 'closed', 'DuckDB', 'folder', 1)]
BK_COLS = ['When', 'Kind', 'By', 'Size', 'Verified', 'Restore tested']


def bk_page(rows):
    if rows:
        main = datagrid(BK_COLS, rows)
    else:
        main = '<div class="empty"><b>No backup recorded for Frappe Books</b>Back up now, or restore from a file you already have. Unknown is not the same as fine.</div>'
    return (itabs(['History', 'Schedules ·  not in this release'], 0) +
            toolbar(sv('unk' if not rows else 'ok', 'No backup recorded' if not rows else 'Last backup: today 10:51'), '<span class="spacer"></span>', search='Search history') + main +
            '<div class="help">Each backup and restore is recorded with who ran it, what it checked and where it ran (DM-OPS-05, DM-OPS-06).</div>')


BK_GROUPS = [G('Operation', [('Back up', 'save')], [('Restore', 'restore'), ('Test restore', 'check')]),
             G('History', [('Receipts', 'doc')], [('Refresh', 'refresh')])]
sql_bk = ("-- Native backup. No external tool is run.\n"
          "-- SQLite has no BACKUP statement, so the plan lists the calls it makes.\n"
          "-- 1  sqlite3_backup_init(dest, src='main')\n"
          "-- 2  sqlite3_backup_step(64 pages) until done\n"
          "--    (3,412 pages)\n"
          "-- 3  Check the copy (run on the copy):\n"
          "PRAGMA integrity_check;\n"
          "-- 4  Record the receipt in the operation history")
bk_body = (
    f'<div class="seg" style="align-self:flex-start"><span class="s on">Back up</span><span class="s">Restore</span></div>' +
    '<div style="display:grid;grid-template-columns:1fr 1.1fr;gap:16px">'
    '<div style="display:flex;flex-direction:column;gap:10px">' +
    field('Database', 'Frappe Books (SQLite 3.53.0, 14.2 MB)') + field('Save in', '/home/dcalford/backups') +
    field('File name', 'frappe-books-2026-12-03.sqlite') + field('Where it runs', 'This computer', 'select', 'The file is on this computer. The operation record says where it ran.') +
    check('Check the copy after writing it', True) +
    callout('ok', 'Frappe Books is not changed.', 'One new file of about 14 MB is written. Free space there: 212 GB.') +
    '</div><div class="pane">' + itabs(['Plan', 'SQL'], 1) + code(sql_bk) + '</div></div>')
M.screen('15-backup-dialog', 'Backup and restore: plan', 'Backup',
         BK_GROUPS, menu='Tools', left=nav(TREE_BK, 'Frappe Books › Backup and restore'),
         work_title='Frappe Books · SQLite 3.53 · Backup and restore',
         work=over(bk_page([]), dialog('Back up database', bk_body, ('Cancel', 'Back up now'), 760)),
         status=('Frappe Books · SQLite 3.53', 'backup plan ready · nothing has run'),
         purpose='Native operation dialog (DM-OPS-01, DM-EDIT-02, DM-OPS-05): options, the exact plan on the SQL tab, where it runs, no external tool. Opened from a node; the empty history is stated, not hidden. For API-driven operations the SQL tab shows the native calls (decision 2).')

rec_body = (callout('ok', 'Backup finished and verified', 'frappe-books-2026-12-03.sqlite · 14.2 MB · 2.1 s') +
            itabs(['Receipt', 'Steps', 'SQL'], 0).replace('class="itabs"', 'class="itabs" style="padding:0"') +
            props([('Operation id', '019c1f3e-8a42-7b10-9d5e-3c2f61a7e0b4'), ('Run by', 'D. Calford, on this computer'), ('Started', '10:51:03'),
                   ('Source', 'Frappe Books, 3,412 pages'), ('Destination', '/home/dcalford/backups/…2026-12-03.sqlite'),
                   ('Checksum (SHA-256)', '7f3a1c…e91d04'), ('Integrity check', sv('ok', 'Passed')),
                   ('Restore test', sv('unk', 'Never run')), ('Recorded in', 'Backup history')]) +
            timeline([('10:51:03', 'Opened Frappe Books read-only', 'ok'), ('10:51:03', 'Copied 3,412 pages', 'ok'),
                      ('10:51:05', 'Integrity check on the copy: ok', 'ok'), ('10:51:05', 'Receipt recorded', 'ok')]) +
            '<div class="sub2">A backup that has never been restored is untested. Test restore opens the copy as a scratch database and compares it; it does not touch Frappe Books.</div>')
hist1 = [['today 10:51', 'Back up', 'D. Calford', '14.2 MB', sv('ok', 'Integrity ok'), sv('unk', 'Never')]]
M.screen('16-backup-receipt', 'Backup and restore: receipt', 'Backup',
         BK_GROUPS, menu='Tools', left=nav(TREE_BK, 'Frappe Books › Backup and restore'),
         work_title='Frappe Books · SQLite 3.53 · Backup and restore',
         work=over(bk_page(hist1), dialog('Receipt: back up database', rec_body, ('Close', 'Test restore'), 640)),
         status=('Frappe Books · SQLite 3.53', 'backup finished', 'restore never tested'),
         purpose='The receipt (DM-OPS-05): outcome, evidence and the honest state of the restore test. Feeds backup proof on Home and PM-SYS-02 (DM-OPS-06 gap).')

# =====================================================================================================================
# 17  Database dashboard (display only)
# =====================================================================================================================
TREE_DB = [
    (0, 'open', 'Connectors', 'folder', 6), (1, 'open', 'PostgreSQL', 'folder', 2),
    (2, 'open', 'Orders · 18.3', 'db', ''), (3, 'sel', 'orders', 'db', ''), (3, 'leaf', 'analytics_dev', 'db', ''),
    (2, 'closed', 'Reports · 13.14', 'db', ''), (1, 'closed', 'MySQL', 'folder', 1), (1, 'closed', 'MariaDB', 'folder', 1),
    (1, 'closed', 'Firebird', 'folder', 1), (1, 'closed', 'SQLite', 'folder', 1), (1, 'closed', 'DuckDB', 'folder', 1)]


def chart(title, latest, sub, vals, lo, hi, gap=0, color='var(--accent)', lab=''):
    l = f'<span class="lab" style="left:8px;bottom:6px">{lab}</span>' if lab else ''
    return (f'<div class="card"><div class="h"><span>{e(title)}</span><span class="sub">{e(sub)}</span></div><div class="b"><div class="chead"><b>{e(latest)}</b></div>'
            f'<div class="ch">{lineplot(vals, lo, hi, color, gap)}{l}</div><div class="sub2" style="display:flex;justify-content:space-between"><span>09:42</span><span>10:42</span></div></div></div>')


dash = pad(
    f'<div class="strip2">{kpi("42", "Sessions of 200")}{kpi("312", "Transactions / s")}{kpi("99.1%", "Cache hit")}{kpi("18.4 GB", "Database size")}{kpi("Unknown", "Replica lag", "unk")}</div>',
    '<div class="two2">' +
    chart('Sessions', '42', 'last hour', [38, 40, 41, 39, 44, 47, 45, 43, 41, 40, 42, 42], 0, 100) +
    chart('Transactions per second', '312', 'last hour', [280, 300, 295, 310, 340, 360, 330, 315, 300, 305, 310, 312], 0, 450, color='var(--c2)') +
    chart('Cache hit ratio', '99.1%', 'last hour', [99.4, 99.3, 99.3, 99.2, 98.8, 98.5, 98.9, 99.0, 99.1, 99.1, 99.1, 99.1], 97, 100, color='var(--c4)') +
    chart('Database size', '18.4 GB', 'since 08:02', [18.1, 18.1, 18.2, 18.2, 18.2, 18.3, 18.3, 18.3, 18.4, 18.4, 18.4, 18.4], 17.5, 18.6, gap=3, color='var(--c3)', lab='before 08:02: not kept') + '</div>',
    callout('unk', 'Statement statistics are not available on this server.', 'The extension that records them is not installed. Nothing is estimated in its place.'),
    callout('warn', 'Trend history is kept in memory only.', 'It starts at 08:02 (last restart) and is lost again at the next one.', 'DM-MON-04: persistent history is not yet on by default.'))
dash_right = (sec('This view') + props([('Shows', 'orders on Orders · PostgreSQL 18.3'), ('Metrics', 'PostgreSQL 18 catalogue'), ('Window', 'Last hour')]) +
              sec('Collector') + props([('Runs on', 'its own connection'), ('Sample interval', '15 s'), ('Last sample', '10:42:07'), ('Collecting now', sv('ok', 'Yes, viewer or not')),
                                        ('History kept', sv('warn', 'Since 08:02 only'))]) +
              sec('Alert rules') + '<div class="help" style="padding-top:0">None defined. A rule on a metric or a dropped connection is not available yet.</div>' +
              '<div class="help">This is a viewer. To change its layout or bindings, use Edit dashboard in the right-click menu of the database (needs the edit-dashboard permission).</div>')
M.screen('17-database-dashboard', 'Database dashboard', 'Dashboard',
         [G('Window', [('Last hour', 'clock')], [('24 hours', 'clock'), ('7 days', 'calendar')]),
          G('Refresh', [('Refresh now', 'refresh')], [('Auto 15 s', 'clock'), ('Pause', 'stop')]),
          G('Open', [('Properties', 'doc')], [('SQL editor', 'play'), ('Statistics', 'chart')])],
         menu='View', left=nav(TREE_DB, 'Orders › orders'), work_title='Orders · orders · Database dashboard',
         work=dash, right_title='Collector and source', right=dash_right,
         status=('Orders · PostgreSQL 18.3', 'display only', 'as of 10:42:07', 'history since 08:02'),
         purpose='Display-only monitoring view (DM-MON-01, DM-MON-02, DM-MON-03). No edit or admin control in the viewer; the collector runs independently. Unavailable measures say so (principle 8); history state is stated (DM-MON-04); no alert source yet (DM-MON-06).')

# =====================================================================================================================
# 18  Security: grants grid
# =====================================================================================================================
TREE_SEC = [
    (0, 'open', 'Connectors', 'folder', 6), (1, 'open', 'PostgreSQL', 'folder', 2),
    (2, 'open', 'Orders · 18.3', 'db', ''), (3, 'open', 'Roles', 'user', 9), (4, 'leaf', 'analyst', 'user', ''),
    (4, 'leaf', 'billing_sync', 'user', ''), (4, 'leaf', 'invoice_sync', 'user', ''), (4, 'leaf', 'orders_app', 'user', ''),
    (4, 'leaf', 'reporting_ro', 'user', ''), (3, 'closed', 'orders', 'db', ''), (2, 'closed', 'Reports · 13.14', 'db', ''),
    (1, 'closed', 'MySQL', 'folder', 1)]
D, V, N = '✔', '↳', '–'
PEND, REV = '＋ Grant', '▲ Revoke'
mx_rows = [
    ['orders_app', D, D, D, N, N, D, N],
    ['invoice_sync', D, D, D, N, N, N, N],
    ['reporting_ro', D, N, N, REV, N, N, N],
    ['analyst', V, N, PEND, N, N, N, N],
    ['billing_sync', D, D, N, N, N, N, N],
    ['auditor', D, N, N, N, N, N, N],
    ['bi_readonly', D, N, N, N, N, N, N],
    ['app_admin', D, D, D, D, D, D, D],
    ['dba', D, D, D, D, D, D, D],
]
mx_html = ('<div style="overflow:auto"><table class="grid mx"><thead><tr>' + ''.join(f'<th>{h}</th>' for h in ['Role', 'Select', 'Insert', 'Update', 'Delete', 'Truncate', 'References', 'Trigger']) +
           '</tr></thead><tbody>' + ''.join(
               '<tr class="' + ('sel' if r[0] == 'analyst' else '') + '">' + ''.join(
                   f'<td class="{"pend" if c in (PEND, REV) else ""}">{e(c)}</td>' for c in r) + '</tr>'
               for r in mx_rows) + '</tbody></table></div>')
sec_sql = "GRANT UPDATE ON public.invoices TO analyst;\nREVOKE DELETE ON public.invoices FROM reporting_ro;"
sec_work = (itabs(['Principals', 'Role membership', 'Object grants'], 2) +
            toolbar('<span class="in">public.invoices · table</span>', '<span class="sub2">Object</span>', '<span class="spacer"></span>', search='Search roles') +
            '<div style="padding:6px 12px 0" class="sub2">✔ granted directly · ↳ through a role the user belongs to · – none · ＋ pending grant · ▲ revoke pending</div>' +
            mx_html + '<div class="sec">Plan: 2 changes, not applied</div>' +
            f'<div style="padding:0 12px">{code(sec_sql, {1: "add", 2: "del"})}</div>'
            '<div style="padding:8px 12px">' + callout('warn', 'Revoking Delete from reporting_ro takes effect for its next statement.', 'It can be granted again. Rows already deleted by it are not restored.') + '</div>'
            '<div class="bb"><span class="spacer"></span>' + btn_row(('Revert', 's'), ('Apply 2 changes', 'p')) + '</div>')
sec_right = (itabs(['Properties', 'Membership', 'Grants'], 0) +
             props([('Role', 'analyst'), ('Kind', 'Login role'), ('Can sign in', sv('ok', 'Yes')), ('Password', 'Set (never shown)'),
                    ('Valid until', 'No expiry'), ('Member of', 'reporting_ro'), ('Owns', 'nothing'), ('Last sign-in', sv('unk', 'Not recorded'))]) +
             '<div class="help">The Security Manager is for engines with server principals. SQLite and DuckDB files have none, so they do not offer this screen.</div>')
M.screen('18-security', 'Security: users, roles and grants', 'Security',
         [G('Plan', [('Apply', 'check')], [('Revert', 'refresh'), ('Review SQL', 'doc')]),
          G('Principals', [('New role', 'users')], [('Set password', 'key'), ('Drop role', 'trash')]),
          G('Show', [('Grants by role', 'shield')], [('Grants by object', 'grid')])],
         menu='Object', left=nav(TREE_SEC, 'Orders › Roles'), work_title='Orders · PostgreSQL 18.3 · Security',
         work=sec_work, right_title='Role · analyst', right=sec_right,
         status=('Orders · PostgreSQL 18.3', '9 roles', '2 grant changes not applied'),
         purpose='Security Manager (DM-SEC-01, DM-SEC-04): principals, membership, and a grants grid for one object with the plan and review before apply. Passwords are never shown. Not offered for SQLite and DuckDB (DM-SEC-03). MariaDB has no descriptor (DM-SEC-02, gap) so cannot be drawn.')

# =====================================================================================================================
# 19  Versions and backup proof (proposed)
# =====================================================================================================================
TREE_ALL = [(0, 'sel', 'Connectors', 'folder', 6), (1, 'closed', 'PostgreSQL', 'folder', 2), (1, 'closed', 'MySQL', 'folder', 1),
            (1, 'closed', 'MariaDB', 'folder', 1), (1, 'closed', 'Firebird', 'folder', 1), (1, 'closed', 'SQLite', 'folder', 1), (1, 'closed', 'DuckDB', 'folder', 1)]
cur_rows = [
    ['Orders', 'PostgreSQL 18.3', sv('ok', 'Supported'), '6 h ago', '18 days ago'],
    ['Reports', 'PostgreSQL 13.14', sv('warn', 'Ends in 62 days'), '1 day ago', sv('warn', 'Never')],
    ['Billing', 'MySQL 9.7', sv('ok', 'Supported'), '3 days ago', sv('warn', 'Never')],
    ['Helpdesk', 'MariaDB 11.8', sv('ok', 'Supported'), sv('unk', 'None'), sv('unk', 'Unknown')],
    ['Inventory', sv('unk', 'Unknown'), sv('unk', 'Unverified'), sv('unk', 'None'), sv('unk', 'Unknown')],
    ['Frappe Books', 'SQLite 3.53', sv('ok', 'No end date'), sv('unk', 'None'), sv('unk', 'Unknown')],
    ['Sales mart', 'DuckDB 1.4', sv('unk', 'No lifecycle data'), sv('unk', 'None'), sv('unk', 'Unknown')],
]
cur_work = (f'<div class="strip2" style="padding:10px 12px 0">{kpi(7, "Connections")}{kpi(1, "Version ending", "warn")}{kpi(4, "No backup recorded", "unk")}{kpi(6, "No restore proof", "warn")}</div>' +
            '<div class="banner" style="margin:10px 12px 0">Proposed screen: neither version currency nor backup history has a surface in the specification (gaps G2, G3).</div>' +
            toolbar(chips('All', 'Needs attention', 'Unknown', on=0), '<span class="spacer"></span>', search='Search connections') +
            datagrid(['Connection', 'Engine and version', 'Vendor support', 'Last backup', 'Restore test'], cur_rows, sel=1).replace('class="grid"', 'class="grid nw"') +
            '<div class="help">Support dates are from a lifecycle table dated 1 Dec 2026. An engine with no table entry is shown as unknown, never as supported.</div>')
cur_right = (sec('Reports · PostgreSQL 13.14') +
             callout('warn', 'Vendor support ends in 62 days.', 'After that it receives no security fixes.') +
             props([('Supported majors', '14, 15, 16, 17, 18'), ('Same major as', 'Orders is on 18'), ('Last backup', '1 day ago'), ('Restore tested', sv('warn', 'Never'))]) +
             '<div style="padding:4px 12px;display:flex;flex-direction:column;gap:6px">' + btn_row(('Compare with Orders', 's'), ('Open backup and restore', 's')) + '</div>'
             '<div class="help">Advice only. ScratchRobin does not upgrade servers. Compare opens Data Developer.</div>')
M.screen('19-versions-and-backup-proof', 'Versions and backup proof', 'Estate',
         [G('Show', [('Versions', 'server')], [('Backups', 'save'), ('Restore tests', 'check')]),
          G('Selected', [('Backup and restore', 'save')], [('Compare', 'compare'), ('Properties', 'doc')]),
          G('Export', [('Export list', 'export')], [('Refresh', 'refresh')])],
         menu='View', left=nav(TREE_ALL, 'All connections'), work_title='Versions and backup proof',
         work=cur_work, right_title='Advice · Reports', right=cur_right,
         status=('Data Navigator · Versions and backup proof', '7 connections', '1 version ending', '6 with no restore proof'),
         purpose='Proposed. Version currency (Home needs-attention item) and per-database backup and restore-drill history (DM-OPS-06; PM-SYS-02) as one read-only estate list with advice. Unknown stays unknown.')

# =====================================================================================================================
M.notes = '''
## Reference screens (already approved, not redrawn)

| Surface | Gallery | Specification |
| --- | --- | --- |
| Data Viewer (DM-VIEW-01 to 07) | `docs/en_US/design_assets/data_navigator/data-viewer.html` | `docs/en_US/data_navigator_surfaces.rst` |
| SQL Editor (DM-SQL-01 to 08) | `docs/en_US/design_assets/data_navigator/sql-editor.html` | `docs/en_US/data_navigator_surfaces.rst` |
| Home | `docs/en_US/design_assets/data_engine_manager/00-home.html` | `docs/UI_HOME_DESIGNS.md` |

Not drawn here and why: import wizard (DM-OPS-02, reachability per engine still **verify**, and the file-open and import paths are shared with Data Viewer), test data (lives in Data Developer, DD-TD, decision 4), schema comparison (Data Developer), visual SQL builder and notebooks (inside the SQL Editor gallery).

## Decisions for the owner

1. **Does registering a connection need a SQL tab?** Saving a connection changes no database, so screens 11 and 12 have none. The rule "every mutating dialog has a SQL tab" is read as applying to the database. Confirm.
2. **What does the SQL tab show for an operation that is a native API call, not SQL** (SQLite online backup, Firebird service backup)? Screen 15 shows the numbered native calls as comments plus the one real statement (the integrity check). Confirm, or require an engine-neutral "Plan" tab name.
3. **PostgreSQL backup and restore.** DM-OPS-01 says "host tools". The 2026-11-13 direction bans bundled `pg_dump` and `pg_restore` and wants native backup over the wire. Screen 15 draws SQLite to stay inside that rule. Which is the 0.4 position for PostgreSQL?
4. **Version currency.** Is it a read-only estate list (screen 19) with advice only, or does the module offer upgrade planning? Who maintains the lifecycle table of support dates, and how does an engine without an entry (DuckDB) show?
5. **Session administration.** Ending a session and cancelling a query on every engine: in scope for 0.4 (needs a requirement ID, DM-ADM)? Screens 13 and 14 draw it for PostgreSQL only; the other engines' equivalents are not specified.
6. **Dashboard edit entry.** The viewer shows no edit control; the text on screen 17 points to the context menu. Is the permission wording acceptable?
7. **Connection counts.** Home shows 12 connections defined and 4 engines in use but the tree has 7 servers and 6 engines. Define the unit (server, database target, or file) before the figures are built.
8. **Environment tag.** Is it free text, a fixed set (Production, Staging, Development, Personal, Analysis) or per-project? Screen 11 assumes a short fixed set the user can extend.

## Gaps found in the specification

* **G1.** No requirement ID covers session, lock and server-status administration (kill, cancel, block chains) although the module description and DM-MENU-06 expect per-engine administration tabs. Screens 13 and 14 are drawn without a spec row.
* **G2.** No surface or ID for version currency and upgrade advice, nor for the source of vendor support dates (Home already shows a "support ending" item and the user dashboard consumes it).
* **G3.** DM-OPS-06 (backup and restore-drill history) is a Gap in the matrix; screens 16 and 19 draw its proposed read side. A "Test restore" operation is not specified at all (scratch copy, comparison, what counts as passed).
* **G4.** DM-OPS-01 contradicts the no-external-tools direction for PostgreSQL (host tools) and says DuckDB backup is unverified; no per-engine statement of what backup and restore means for DuckDB and Firebird embedded.
* **G5.** Environment tag, favourite and fallback addresses are mentioned (DM-CONN-05, decision 3) but the registration form fields are not enumerated per engine in this spec.
* **G6.** Alerting (DM-MON-06) is a gap, so the dashboard can only say "no rules"; there is no definition of what a dropped-connection alert shows.
* **G7.** No acceptance for "unknown" presentation across screens beyond Home; screens use ? plus the word and a dashed outline (also ✔ ▲ ✕ ○) as the status set. Confirm that set as the module standard.
* **G8.** DM-SEC-02 MariaDB has no security descriptor, so no MariaDB security screen can be drawn; MySQL, Firebird and PostgreSQL would use the same grid with their own privilege columns.
* **G9.** Row and column security and ScratchBird features are not shown (they wait on SBsql; ScratchBird is shown as planned only).
'''
if __name__ == '__main__':
    M.finish()
