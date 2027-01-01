"""Mockups for the BI job layer: types, jobs, status, connections, datasources, cache, refresh, run-as, Kafka, joins.

    python3 build_job_mockups.py

Adds pages 15 to 23 beside the approved BI mockups (build_mockups.py is unchanged) and adds them to index.html.
Static HTML with fixture data, drawn in the same kit. They show regions, controls and wording for review; they are not
runtime code and do not show that any function works. Icons are stand-ins. Specification: docs/ANALYTICS_JOB_MODEL.md.
Licence: PostgreSQL Licence.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mockkit import *  # noqa
from build_mockups import MENUS, DOCK, write  # noqa

JOB_TABS = ['Job', 'Connections', 'DataSources', 'Displays']


def tibs(active):
    g = {
        'Job': (group('Job', btn('New job', 'new', 'job_new'), btn('Open', 'folder', 'job_open'), btn('Duplicate', 'copy', 'job_duplicate'),
                      btn('Import', 'import', 'job_import'), btn('Export', 'download', 'job_export')) +
                group('Status', btn('Move status ▾', 'check', 'job_status'), btn('New revision', 'copy', 'job_revision'),
                      btn('Send back', 'prev', 'job_back')) +
                group('Where it lives', btn('Move to type ▾', 'arrows', 'job_type'), btn('Attach to project', 'link', 'job_project'),
                      btn('Git…', 'layers', 'job_git')) +
                group('Run', btn('Refresh caches', 'refresh', 'job_refresh'), btn('Run as…', 'user', 'job_runas'))),
        'Connections': (group('Connections', btn('Choose open connections…', 'db', 'conn_choose'), btn('Test', 'check', 'conn_test'),
                              btn('Open in Data Navigator', 'compass', 'conn_open'), btn('Remove', 'trash', 'conn_remove'))),
        'DataSources': (group('DataSource', btn('New datasource…', 'plus', 'ds_new'), btn('Edit…', 'edit', 'ds_edit'),
                              btn('Preview', 'eye', 'ds_preview'), btn('Duplicate', 'copy', 'ds_duplicate')) +
                        group('Cache', btn('Refresh now', 'refresh', 'cache_refresh'), btn('Cache options…', 'gear', 'cache_options'),
                              btn('Clear cache', 'trash', 'cache_clear')) +
                        group('Combine', btn('Join builder…', 'link', 'join_builder'), btn('Kafka source…', 'embed', 'ds_kafka'))),
        'Displays': (group('Display', btn('New display', 'plus', 'display_new'), btn('Open designer', 'frame', 'display_open'),
                           btn('Duplicate', 'copy', 'display_duplicate'), btn('Delete', 'trash', 'display_delete'))),
    }[active]
    return tib(JOB_TABS, active, g, instance='Analytics #1')


def job_tree(sel=None):
    return (node('My jobs', 'user', 0, open_=True) +
            node('Private local', 'lock', 1, open_=True, count=6) + node('Sales overview', 'dash', 2, sel=(sel == 'job')) +
            node('Regional margins', 'dash', 2) + node('Scratch: returns', 'dash', 2) +
            node('Private common', 'db', 1, open_=False, count=3) + node('Private shared', 'share', 1, open_=False, count=2) +
            node('Public common', 'folder', 1, open_=False, count=5) +
            node('This job', 'dash', 0, open_=True) +
            node('Connections', 'db', 1, open_=True, count=3) + node('pg-prod (PostgreSQL 18.3)', 'db', 2) +
            node('fb-local (Firebird 5.0.4)', 'db', 2) + node('mariadb-eu (MariaDB 12.2.2)', 'db', 2) +
            node('DataSources', 'table', 1, open_=True, count=4) + node('orders  · cached · pg-prod', 'table', 2, sel=(sel == 'ds')) +
            node('customers · cached · fb-local', 'table', 2) + node('open_work_orders · live · fb-local', 'table', 2) +
            node('regional_targets · cached · mariadb-eu', 'table', 2) +
            node('Displays', 'frame', 1, open_=True, count=3) + node('Overview (dashboard)', 'dash', 2) +
            node('Margin by region', 'chart', 2) + node('Orders by status', 'chart', 2))


def active_tab(dlg_html, index):
    """The dialog helper marks the first tab active; mark another one."""
    dlg_html = dlg_html.replace('<div class="t on">', '<div class="t">', 1)
    parts = dlg_html.split('<div class="t">')
    out = parts[0]
    for i, p in enumerate(parts[1:]):
        out += ('<div class="t on">' if i == index else '<div class="t">') + p
    return out


def chip(text, cls=''):
    return f'<span class="chip {cls}">{e(text)}</span>'


def pill_status(s):
    colours = {'WIP': '', 'DRAFT': 'al', 'PENDING': 'al', 'APPROVED': 'ok', 'DEPRECATED': 'bad'}
    return f'<span class="pill {colours[s]}">{s}</span>'


def inspector(title, rows):
    body = ''.join(field(k, v) for k, v in rows)
    return f'<div class="dh"><span>{e(title)}</span>{ic("x")}</div><div style="padding:10px 12px;display:flex;flex-direction:column;gap:9px">{body}</div>'


def job_page(name, caption, tab, work, dlg='', sel=None, right=None, pills=None, tone='light'):
    right = right or inspector('Job properties', [
        ('Name', 'Sales overview'), ('Type', 'Private local ▾'), ('Status', pill_status('DRAFT')),
        ('Project', 'Regional sales ▾'), ('Git', 'Project setting (override: none)'), ('Run as', 'Current user ▾'),
        ('Description', 'Weekly revenue and orders by region')])
    pills = pills or [('Sales overview', ''), ('DRAFT', 'al'), ('Private local', ''), ('Project: Regional sales', ''), ('3 connections', ''), ('4 datasources', ''),
                      ('last refresh 09:42', 'ok')]
    html = page(name, caption, MENUS, 1, tibs(tab), left('Job Navigator', 'My jobs > Private local', job_tree(sel)), work, right,
                status(*pills), overlay=dlg, tone=tone, dock_icons=DOCK)
    write(name, html)


# ------------------------------------------------------------------ 15 job library, grouped by type
def m15():
    rows = [('Sales overview', 'Private local', 'DRAFT', 'Regional sales', '2026-12-01 09:12'),
            ('Regional margins', 'Private local', 'DRAFT', 'Regional sales', '2026-11-30 16:40'),
            ('Scratch: returns', 'Private local', 'WIP', '', '2026-11-29 11:02'),
            ('Finance close', 'Private common', 'PENDING', 'Finance', '2026-11-28 14:30'),
            ('Inventory health', 'Private shared', 'DRAFT', 'Operations', '2026-11-27 10:15'),
            ('Company KPIs', 'Public common', 'APPROVED', 'Company', '2026-11-20 08:55'),
            ('Company KPIs (old)', 'Public common', 'DEPRECATED', 'Company', '2026-10-02 08:55')]
    body = ''.join(f'<tr class="{"sel" if i == 0 else ""}"><td class="g0">{i+1}</td><td>{ic("dash", 14)} <b>{e(r[0])}</b></td><td>{r[1]}</td>'
                   f'<td>{pill_status(r[2])}</td><td>{r[3]}</td><td>{r[4]}</td></tr>' for i, r in enumerate(rows))
    work = (f'<div class="dh"><span>My jobs / Private local</span><span style="font-weight:400;display:flex;gap:6px">{chip("Type: all ▾", "a")}{chip("Status: any ▾")}'
            f'{chip("Project: any ▾")}{chip("Owner: me ▾")}</span></div>'
            f'<div style="overflow:auto;flex:1"><table class="grid"><tr><th></th><th>Job</th><th>Type</th><th>Status</th><th>Project</th><th>Last edited</th></tr>{body}</table></div>'
            f'<div class="help">Jobs are grouped by type in the navigator: Private local, Private common, Private shared, Public common. '
            f'DEPRECATED is kept in the project, with a pointer to the replacement or to the archive; it is not part of the job file.</div>')
    job_page('15-job-library.html', 'Job library grouped by type, with status and project (ANALYTICS_JOB_MODEL 2, 8, 9)', 'Job', work, sel='job')
    job_page('15b-job-library-dark.html', 'The same screen in the dark tone (ANALYTICS_JOB_MODEL 11b)', 'Job', work, sel='job', tone='dark')


# ------------------------------------------------------------------ 16 status, revision, deprecate
def m16():
    flow = ('<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">'
            f'{pill_status("WIP")} → {pill_status("DRAFT")} → {pill_status("PENDING")} → {pill_status("APPROVED")}'
            '</div><div class="help">WIP: partly implemented. DRAFT: implemented far enough to share. PENDING: in review; may be sent back to DRAFT. '
            'APPROVED: ready for use and production; frozen.</div>')
    body = (flow + '<div class="two">' + field('Current status', pill_status('DRAFT')) + field('Move to', 'PENDING ▾', help_='Allowed by the Common Store policy for your role.') + '</div>'
            + field('Comment', 'Ready for finance review', help_='Kept in git history with the change.')
            + '<div style="font-weight:700;margin-top:6px">Checks before PENDING</div>'
              '<table class="grid"><tr><th>Check</th><th>Result</th></tr>'
              '<tr><td>Every display resolves to a datasource</td><td style="color:var(--ok)">passed</td></tr>'
              '<tr><td>Cached datasources have a refresh rule</td><td style="color:var(--ok)">passed</td></tr>'
              '<tr><td>No credentials in the job file</td><td style="color:var(--ok)">passed</td></tr>'
              '<tr><td>Filter “Product” mapped to every card</td><td style="color:var(--warn)">warning: 3 cards unmapped</td></tr></table>'
            + '<div style="font-weight:700;margin-top:6px">After APPROVED</div>'
              '<div class="help">An approved job cannot be edited. Use <b>New revision</b> to make a copy that goes through WIP, DRAFT, PENDING and APPROVED again. '
              'When the revision is approved, the project marks the old job <b>DEPRECATED</b> and records either its replacement or Archive.</div>')
    dlg = dialog('Job status: Sales overview', body, primary='Move to PENDING', width=700)
    work = '<div class="dh"><span>My jobs / Private local</span></div><div class="help">Job list behind the dialog.</div>'
    job_page('16-job-status.html', 'Status dialog: move, checks, revision rule (ANALYTICS_JOB_MODEL 8; SBN change request R2)', 'Job', work, dlg=dlg, sel='job')


def m16b():
    body = (field('Job', 'Company KPIs (old)') + '<div class="two">' + field('Status in the project', pill_status('DEPRECATED'))
            + field('Reason', 'Replaced by revision 2') + '</div>'
            + '<div style="font-weight:700">What happens to it</div>'
              '<div class="fld"><div class="in">◉ Replaced by <b>Company KPIs</b> (revision 2, APPROVED) ▾</div></div>'
              '<div class="fld"><div class="in">○ Archive</div></div>'
              '<div class="help">The project stores this status and the pointer. The job’s SBN keeps only its current display status; git holds its history, '
              'which was frozen when it was approved.</div>')
    dlg = dialog('Deprecate approved job (project record)', body, primary='Deprecate', width=640)
    work = '<div class="dh"><span>Project: Company</span></div><div class="help">Project components behind the dialog.</div>'
    job_page('16b-job-deprecate.html', 'Deprecate: stored in the project, with a pointer to the replacement or Archive (ANALYTICS_JOB_MODEL 8, 9)', 'Job', work, dlg=dlg)


# ------------------------------------------------------------------ 17 connections
def m17():
    rows = [('☑', 'pg-prod', 'PostgreSQL 18.3', 'open', 'sales_ro', 'Data Navigator #1'),
            ('☑', 'fb-local', 'Firebird 5.0.4', 'open', 'SYSDBA', 'Data Navigator #1'),
            ('☑', 'mariadb-eu', 'MariaDB 12.2.2', 'open', 'reporting', 'Data Navigator #2'),
            ('☐', 'mysql-crm', 'MySQL 9.7.0', 'open', 'crm_read', 'Data Navigator #2'),
            ('☐', 'duck-lake', 'DuckDB', 'open', '(file)', 'Data Navigator #1')]
    body = ('<div class="help">Only connections currently open in a Data Navigator are listed. Choosing one saves its settings in the configuration store '
            '(the account, database and engine); passwords stay in the vault.</div>'
            '<table class="grid"><tr><th></th><th>Connection</th><th>Engine</th><th>State</th><th>Default account</th><th>Opened in</th></tr>'
            + ''.join(f'<tr><td>{r[0]}</td><td><b>{r[1]}</b></td><td>{r[2]}</td><td style="color:var(--ok)">{r[3]}</td><td>{r[4]}</td><td>{r[5]}</td></tr>' for r in rows) + '</table>'
            '<div class="help">A job opened later with a connection that is not open shows it as <b>not connected</b> and offers to open it; it never runs on another connection.</div>')
    dlg = dialog('Connections for this job', body, primary='Use selected', secondary='Cancel', width=820)
    work = '<div class="dh"><span>Connections</span></div><div class="help">Connection list behind the dialog.</div>'
    job_page('17-connections.html', 'Connections dialog: choose among the open connections (ANALYTICS_JOB_MODEL 4)', 'Connections', work, dlg=dlg)


# ------------------------------------------------------------------ 18-21 datasource dialog
DS_TABS = ['Source', 'Columns', 'Filter & sort', 'Account', 'Mode & cache', 'Refresh', 'Security']


def ds_dialog(index, body, primary='Save datasource', title='Datasource: orders', width=860):
    return active_tab(dialog(title, body, primary=primary, width=width, tabs=DS_TABS), index)


def ds_work():
    return ('<div class="dh"><span>DataSources</span></div><div style="overflow:auto;flex:1"><table class="grid"><tr><th>Name</th><th>Connection</th><th>Object</th><th>Mode</th>'
            '<th>Last refresh</th><th>Rows</th><th>State</th></tr>'
            '<tr class="sel"><td><b>orders</b></td><td>pg-prod</td><td>public.orders (table)</td><td>cached</td><td>09:42</td><td class="n">184,220</td><td style="color:var(--ok)">current</td></tr>'
            '<tr><td><b>customers</b></td><td>fb-local</td><td>CUSTOMERS (table)</td><td>cached</td><td>09:40</td><td class="n">12,408</td><td style="color:var(--ok)">current</td></tr>'
            '<tr><td><b>open_work_orders</b></td><td>fb-local</td><td>OPEN_WORK_ORDERS (view)</td><td>live</td><td>n/a</td><td class="n">n/a</td><td>queried on use</td></tr>'
            '<tr><td><b>regional_targets</b></td><td>mariadb-eu</td><td>targets (table)</td><td>cached</td><td>yesterday 23:00</td><td class="n">96</td><td style="color:var(--warn)">stale since 08:00</td></tr>'
            '</table></div>')


def m18():
    body = ('<div class="two">' + field('Connection', 'pg-prod (PostgreSQL 18.3) ▾') + field('Database', 'sales ▾') + '</div>'
            + '<div class="two">' + field('Object type', '◉ Table  ○ View  ○ Selectable procedure') + field('Object', 'public.orders ▾', help_='Browse tables, views and procedures of the connection.') + '</div>'
            + field('Name in this job', 'orders', help_='Displays and joins refer to this name.')
            + '<div style="font-weight:700">Preview (first 5 rows, read-only)</div>'
              '<table class="grid"><tr><th>order_id</th><th>region</th><th>amount</th><th>order_date</th></tr>'
              '<tr><td>10241</td><td>EMEA</td><td class="n">1,204.00</td><td>2026-11-30</td></tr><tr><td>10242</td><td>APAC</td><td class="n">310.50</td><td>2026-11-30</td></tr>'
              '<tr><td>10243</td><td>AMER</td><td class="n">88.00</td><td>2026-11-30</td></tr><tr><td>10244</td><td>EMEA</td><td class="n">2,950.00</td><td>2026-12-01</td></tr>'
              '<tr><td>10245</td><td>AMER</td><td class="n">415.75</td><td>2026-12-01</td></tr></table>'
              '<div class="help">The preview runs on the remote engine with the account chosen on the Account tab. Procedure parameters are entered on the Filter & sort tab.</div>')
    job_page('18-datasource-source.html', 'Datasource dialog, Source tab (ANALYTICS_JOB_MODEL 5)', 'DataSources', ds_work(), dlg=ds_dialog(0, body), sel='ds')


def m19():
    body = ('<div class="two">' + field('Mode', '○ Live (query the remote engine on use)  ◉ Cached (copy into the local Analytics database)  ○ Local (cache-only table, editable)')
            + field('Sharing', '◉ Private to this job  ○ Shareable with other jobs', help_='A shared cache is identified by connection, object, columns and filter.') + '</div>'
            + '<div class="two">' + field('Remote filter before the copy', 'order_date >= :since', help_='Filter and sort run on the remote engine, so only needed rows are pulled.')
            + field('First pull limit', '500,000 rows', help_='Then continue in the background.') + '</div>'
            + '<div style="font-weight:700">Retention and size</div><div class="three">' + field('Keep rows for', '400 days ▾') + field('Maximum size', '2,000,000 rows / 1.5 GB')
            + field('At the limit', 'Drop oldest ▾') + '</div>'
            + '<div class="three">' + field('History', 'Keep 7 snapshots ▾', help_='Full snapshots; also limited by age.') + field('Keep snapshots for', '30 days ▾')
            + field('Stale after', '6 hours ▾', help_='Displays show a stale marker after this age.') + '</div>'
            + '<div style="font-weight:700">Local structure</div>'
              '<table class="grid"><tr><th>Remote column</th><th>Type here</th><th>Note</th></tr><tr><td>order_id integer</td><td>INTEGER</td><td></td></tr>'
              '<tr><td>amount numeric(12,2)</td><td>NUMERIC(12,2)</td><td></td></tr><tr><td>order_date timestamptz</td><td>TIMESTAMP</td><td style="color:var(--warn)">time zone dropped: choose UTC or keep as text</td></tr></table>'
              '<div class="help">The local table is created from the remote metadata. A lossy mapping needs an explicit choice.</div>'
            + '<div class="two">' + field('When the remote table changes shape', 'Stop and ask ▾') + field('Protection', '☑ Encrypt cached data at rest   ☑ Never cache redacted columns') + '</div>')
    job_page('19-datasource-cache.html', 'Datasource dialog, Mode & cache tab (ANALYTICS_JOB_MODEL 5; cache options)', 'DataSources', ds_work(), dlg=ds_dialog(4, body), sel='ds')


def m20():
    body = ('<div class="help">A cached datasource refreshes when any of these happens. Refresh runs while ScratchBird Studio is open in the alpha.</div>'
            '<table class="grid"><tr><th></th><th>Trigger</th><th>Setting</th><th>State</th></tr>'
            '<tr><td>☑</td><td>Interval</td><td>every 15 minutes</td><td style="color:var(--ok)">next 09:57</td></tr>'
            '<tr><td>☑</td><td>Schedule</td><td>weekdays 06:00, time zone Toronto</td><td style="color:var(--ok)">next Tue 06:00</td></tr>'
            '<tr><td>☑</td><td>Server event</td><td>ORDERS_CHANGED (raised by server-side code on pg-prod)</td><td style="color:var(--ok)">listening</td></tr>'
            '<tr><td>☐</td><td>Kafka topic</td><td>(beta)</td><td style="color:var(--muted)">not available</td></tr>'
            '<tr><td>☑</td><td>Manual</td><td>Refresh now</td><td></td></tr></table>'
            '<div class="two">' + field('Refresh method', '◉ Replace all rows  ○ Add and update by key (key: order_id, column: updated_at)')
            + field('When a refresh fails', 'Keep the last good copy, show stale, retry 3 times, back off 5 min ▾') + '</div>'
            + '<div class="two">' + field('Pause while the connection is closed', '☑') + field('Alert after', '3 failed refreshes ▾') + '</div>'
            + '<div class="help">Event names come from the engine: Firebird events now, SBsql events in the beta. A server-published event is raised by code on the server; ScratchBird Studio only listens.</div>')
    job_page('20-datasource-refresh.html', 'Datasource dialog, Refresh tab: interval, schedule, server event, Kafka, manual (ANALYTICS_JOB_MODEL 5.1)', 'DataSources', ds_work(), dlg=ds_dialog(5, body), sel='ds')


def m21():
    body = ('<div style="font-weight:700">Run as</div>'
            '<div class="fld"><div class="in">◉ Current user: the account of whoever opens the job</div></div>'
            '<div class="fld"><div class="in dis">○ As user (service account): <b>svc_reporting</b> ▾</div>'
            '<div class="hp">Available only on an APPROVED job attached to an approved project. Service accounts are registered by an administrator and hold their own credentials.</div></div>'
            '<div class="two">' + field('Account (pre-filled from the connection)', 'sales_ro') + field('Credentials', 'Saved in the vault for this connection  [Change…]') + '</div>'
            + '<div style="font-weight:700">Row and column security (Domain level)</div>'
              '<table class="grid"><tr><th>Rule</th><th>Applies to</th><th>Expression</th><th>Where enforced</th></tr>'
              '<tr><td>Region rows</td><td>role Sales</td><td>region = user.region</td><td>engine (SBsql) / cache (local)</td></tr>'
              '<tr><td>Hide amount</td><td>role Interns</td><td>column amount</td><td>cache (local)</td></tr></table>'
              '<div class="help">Rules are policy, held outside the job file and referenced by name. On a cached datasource the rule is applied locally when a viewer reads the cache; '
              'engines with their own row and column security apply it on the remote query.</div>')
    job_page('21-datasource-account.html', 'Datasource dialog, Account and Security tabs: current user or service account, row and column rules (ANALYTICS_JOB_MODEL 6)',
             'DataSources', ds_work(), dlg=ds_dialog(3, body), sel='ds')


# ------------------------------------------------------------------ 22 kafka
def m22():
    body = ('<div class="help">Forms for review in the alpha. Receiving messages is a beta feature.</div>'
            '<div class="two">' + field('Connection', 'kafka-main (Kafka 3.8) ▾') + field('Topic', 'orders.events ▾') + '</div>'
            + '<div class="two">' + field('Consumer group', 'scratchrobin-sales-overview') + field('Start from', 'Latest ▾  (Earliest · From time…)') + '</div>'
            + '<div class="two">' + field('Key format', 'Text ▾') + field('Value format', 'JSON ▾  (Avro · Protobuf · Text)') + '</div>'
            + field('Schema', 'Registry: orders-value v3 ▾')
            + '<div style="font-weight:700">Message fields to columns</div>'
              '<table class="grid"><tr><th>Message field</th><th>Column</th><th>Type</th></tr><tr><td>$.order.id</td><td>order_id</td><td>INTEGER</td></tr>'
              '<tr><td>$.order.region</td><td>region</td><td>VARCHAR(20)</td></tr><tr><td>$.order.total</td><td>amount</td><td>NUMERIC(12,2)</td></tr>'
              '<tr><td>timestamp</td><td>event_time</td><td>TIMESTAMP</td></tr></table>'
            + '<div class="three">' + field('Keep messages for', '7 days ▾') + field('Maximum size', '1,000,000 rows') + field('Warn when lag exceeds', '10,000 messages') + '</div>'
            + '<div class="help">Indicators shown on the datasource: lag, last message time, messages per minute, last error.</div>')
    dlg = dialog('Kafka datasource', body, primary='Save datasource', width=820)
    job_page('22-kafka-datasource.html', 'Kafka datasource form (ANALYTICS_JOB_MODEL 5.3; SBN change request R11)', 'DataSources', ds_work(), dlg=dlg)


# ------------------------------------------------------------------ 23 cross-connection join
def m23():
    body = ('<div class="help">A join across connections runs on the local cache. Every input must be cached; a live input is shown as an error.</div>'
            '<div class="two">' + field('Left', 'orders (pg-prod, cached) ▾') + field('Right', 'regional_targets (mariadb-eu, cached) ▾') + '</div>'
            + '<div class="three">' + field('Join type', 'LEFT ▾') + field('On', 'orders.region = regional_targets.region') + field('Cardinality', 'many to one (safe) ▾') + '</div>'
            + '<div style="font-weight:700">Output columns</div><table class="grid"><tr><th></th><th>Column</th><th>From</th><th>Name</th></tr>'
              '<tr><td>☑</td><td>region</td><td>orders</td><td>region</td></tr><tr><td>☑</td><td>amount</td><td>orders</td><td>amount</td></tr>'
              '<tr><td>☑</td><td>target</td><td>regional_targets</td><td>target</td></tr></table>'
            + '<div style="font-weight:700">Local query (FirebirdSQL)</div>'
              '<div class="fld"><div class="in" style="font-family:monospace;white-space:pre">SELECT o.region, o.amount, t.target\nFROM orders o\nLEFT JOIN regional_targets t ON t.region = o.region</div>'
              '<div class="hp">Generated from the join builder. SBsql in the beta changes this text only slightly.</div></div>'
            + '<div class="two">' + field('Result is', '◉ A new datasource “orders_vs_targets” (local)  ○ Used only by one display') + field('Status', 'cache current for both inputs') + '</div>')
    dlg = dialog('Join builder', body, primary='Create datasource', width=820)
    job_page('23-join-builder.html', 'Cross-connection join builder, run locally on the cache (ANALYTICS_JOB_MODEL 5; Q-J)', 'DataSources', ds_work(), dlg=dlg)


NEW = [
    ('15-job-library.html', 'Job library by type', 'Types as groups, status, project, job properties (draft 3).'),
    ('15b-job-library-dark.html', 'Job library (dark)', 'The same screen in the dark tone, to check scheme-driven colours and status pills.'),
    ('16-job-status.html', 'Job status', 'WIP, DRAFT, PENDING, APPROVED: move, checks, the revision rule.'),
    ('16b-job-deprecate.html', 'Deprecate (project record)', 'DEPRECATED with a pointer to the replacement or Archive, kept in the project.'),
    ('17-connections.html', 'Connections', 'Choose among the open Data Navigator connections.'),
    ('18-datasource-source.html', 'Datasource: Source', 'Connection, table, view or procedure, with a read-only preview.'),
    ('19-datasource-cache.html', 'Datasource: Mode & cache', 'Live or cached, sharing, retention, size, history, structure, drift.'),
    ('20-datasource-refresh.html', 'Datasource: Refresh', 'Interval, schedule, server event, Kafka, manual; failure policy.'),
    ('21-datasource-account.html', 'Datasource: Account & Security', 'Current user or service account; row and column rules.'),
    ('22-kafka-datasource.html', 'Kafka datasource', 'Forms only in the alpha; ingestion is beta.'),
    ('23-join-builder.html', 'Join builder', 'Cross-connection join, run locally on the cache as FirebirdSQL.'),
]


def index():
    path = os.path.join(HERE, 'index.html')
    s = open(path, encoding='utf-8').read()
    marker = '<!--job-mockups-->'
    start = s.find(marker)
    if start != -1:
        s = s[:start] + s[s.index('</body>'):]
    tiles = ''.join(f'<a class="tile" href="{f}"><b>{e(t)}</b><small>{e(d)}</small></a>' for f, t, d in NEW)
    block = (marker + '<h2>Job layer (draft, 2026-12-01)</h2><div class="note">Added after the owner’s 2026-12-01 direction: types, jobs, connections, datasources, cache and run-as. '
             'Specification: <a href="../../../ANALYTICS_JOB_MODEL.md">ANALYTICS_JOB_MODEL.md</a>. Approved (2026-12-01). Every page has an EN / FR chip; the French copies are in <code>fr/</code> (rebuild with <code>build_fr.py</code>). '
             'Numbers and dates are shown in the French locale there; names from the fixture data are not translated.</div><div class="gal">' + tiles + '</div>')
    s = s.replace('</body>', block + '</body>')
    open(path, 'w', encoding='utf-8').write(s)


if __name__ == '__main__':
    for f in (m15, m16, m16b, m17, m18, m19, m20, m21, m22, m23):
        f()
    index()
    print('built', len(NEW), 'job pages')
