"""Health Reporter working screens (docs/HEALTH_REPORTER.md; HR-* and HR-NAG-* IDs).  Fixture data only.

Run:  python3 tools/ui_mockups/build_health_reporter.py
Writes docs/en_US/design_assets/health_reporter/1x-*.html/png and docs/UI_HEALTH_REPORTER_SCREENS.md.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parts import *   # noqa: F401,F403,E402
import lib            # noqa: E402

lib.ICONS['flag'] = '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>'
lib.ICONS['list'] = '<path d="M8 6h13M8 12h13M8 18h13M3 6h.5M3 12h.5M3 18h.5"/>'
lib.ICONS['photo'] = '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="11" r="2"/><path d="M21 16l-5-5-8 8"/>'
lib.ICONS['stop'] = '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/>'
lib.ICONS['comment'] = '<path d="M4 5h16v11H9l-5 4z"/>'

lib.CSS += """
:root{--okt:#15803d}
:root[data-tone=dark]{--ok:#4ade80;--warn:#fbbf24;--danger:#f87171}
:root:not([data-tone=dark]) .st.bad{background:#fef2f2}:root:not([data-tone=dark]) .st.warn{background:#fffbeb}:root:not([data-tone=dark]) .st.ok{background:#f0fdf4}
.st b{font-size:12px}.st.unk{color:var(--muted);border-style:dashed}.st.dt{color:var(--accent);border-color:var(--accent)}
.hbtn{display:inline-flex;gap:5px;align-items:center;border:1px solid var(--island-border);border-radius:var(--ctl);padding:4px 10px;font-size:12.5px;background:var(--island);white-space:nowrap}
.hbtn svg{width:14px;height:14px;color:var(--accent)}.hbtn.p{background:var(--accent);color:#fff;border-color:var(--accent)}.hbtn.p svg{color:#fff}
.hbtn.d{border-color:var(--danger);color:var(--danger)}
.pad>*{flex-shrink:0}
.tx{display:inline-block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}
.grid td{vertical-align:middle;white-space:nowrap}.grid.fx{table-layout:fixed}.grid.fx td{overflow:hidden;text-overflow:ellipsis}.grid td.sechd{background:var(--hover);font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.grid.tight td,.grid.tight th{padding:4px 8px;font-size:12.5px}
.card2{border:1px solid var(--line);border-radius:10px;background:var(--island);min-width:0;display:flex;flex-direction:column}
.card2>h4{margin:0;padding:7px 12px;font-size:11.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:8px}
.card2>h4 span{font-weight:400;text-transform:none;letter-spacing:0}.card2>.cb{padding:8px 12px;display:flex;flex-direction:column;gap:6px;min-width:0}.card2>.cb.np{padding:0}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:10px;min-height:0}.cols3{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.sb{display:flex;height:12px;border-radius:6px;overflow:hidden;border:1px solid var(--line)}.sb i{display:block}
.sb .o{background:var(--ok)}.sb .w{background:repeating-linear-gradient(135deg,var(--warn) 0 4px,#fde68a 4px 7px)}.sb .c{background:var(--danger)}.sb .u{background:#94a3b8}.sb .t{background:var(--accent);opacity:.55}
.leg{font-size:12px;color:var(--muted);display:flex;gap:12px;flex-wrap:wrap}.leg b{color:var(--fg)}
.itabs .t{white-space:nowrap}.chk i.rd{border-radius:50%;background:var(--island);border-color:var(--island-border)}.chk i.rd.on{background:var(--island);border-color:var(--accent)}
.rd{width:14px;height:14px;border:1px solid var(--island-border);border-radius:50%;display:inline-block;background:var(--island);position:relative;flex:none}.rd.on{border-color:var(--accent)}.rd.on:after{content:"";position:absolute;inset:3px;border-radius:50%;background:var(--accent)}
.sect{display:grid;grid-template-columns:200px 1fr;gap:16px;padding:6px 0;border-top:1px solid var(--line)}.sect:first-child{border-top:0}
.sect .ex b{font-size:13px}.sect .ex p{margin:3px 0 0;font-size:11.5px;color:var(--muted);line-height:1.4}
.inh{font-size:10.5px;color:var(--accent);border:1px solid var(--accent);border-radius:99px;padding:0 6px;margin-left:6px;white-space:nowrap}
.fld .in .inh{margin-left:auto}
.tstrip{display:flex;height:14px;border-radius:3px;overflow:hidden;border:1px solid var(--line)}.tstrip i{display:block}
.tstrip .o{background:var(--ok)}.tstrip .w{background:repeating-linear-gradient(135deg,var(--warn) 0 4px,#fde68a 4px 7px)}.tstrip .c{background:var(--danger)}.tstrip .u{background:#94a3b8}
.ticks{display:flex;justify-content:space-between;font-size:10.5px;color:var(--muted);margin-top:1px}
.callout{border:1px solid var(--island-border);border-left:3px solid var(--accent);background:var(--accent-soft);border-radius:8px;padding:7px 11px;font-size:12.5px}
.callout.w{border-left-color:var(--warn)}.callout.b{border-left-color:var(--danger)}
.tpl{border:1px solid var(--island-border);border-radius:9px;padding:7px 10px;font-size:12.5px;background:var(--island);display:flex;flex-direction:column;gap:2px}
.tpl small{color:var(--muted);font-size:11.5px}.tpl.on{border-color:var(--accent);background:var(--accent-soft);box-shadow:0 0 0 1px var(--accent) inset}
.wk{display:grid;grid-template-columns:34px repeat(24,1fr);gap:1px;font-size:10px;color:var(--muted)}.wk i{height:11px;background:var(--hover);display:block}.wk i.on{background:var(--accent)}.wk i.on2{background:var(--c2)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;padding:6px 2px}
.sec2{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:2px 0 -2px}
.h1{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.h1 h2{margin:0;font-size:18px}.h1 .sub{color:var(--muted);font-size:12.5px}
.sw{display:flex;align-items:center;gap:8px;padding:6px 12px;border-bottom:1px solid var(--line);font-size:12.5px}.sw .tgl{margin-left:auto;font-size:11.5px;border:1px solid var(--island-border);border-radius:99px;padding:1px 9px}
.sw .tgl.on{background:var(--ok);color:#fff;border-color:var(--ok)}
:root[data-tone=dark] .sw .tgl.on{color:#052e16}
.sw small{display:block;color:var(--muted);font-size:11px}
"""

MENUS = ['Monitor', 'Configure', 'Control', 'Reports', 'View', 'Applications', 'Window', 'Help']
M = Module('health_reporter', 'Health Reporter', menus=MENUS, dock=4, instance='Health Reporter #1', left_title='Monitor Navigator')

# ---------- small helpers ----------------------------------------------------------------------------------------
STATE = {'OK': ('ok', '✓'), 'UP': ('ok', '✓'), 'WARNING': ('warn', '▲'), 'CRITICAL': ('bad', '✕'), 'DOWN': ('bad', '✕'),
         'UNKNOWN': ('unk', '?'), 'UNREACHABLE': ('warn', '◇'), 'NOT CHECKED': ('unk', '…'), 'FLAPPING': ('warn', '≈'),
         'DOWNTIME': ('dt', '‖'), 'ACKNOWLEDGED': ('dt', '✎')}


def S(name, label=None):
    cls, g = STATE[name]
    return f'<span class="st {cls}"><b>{g}</b> {e(label or name)}</span>'


def tag(text, cls=''):
    return f'<span class="tag {cls}">{e(text)}</span>'


def tx(text, w=200, bold=False):
    return f'<span class="tx" style="max-width:{w}px{";font-weight:600" if bold else ""}" title="{e(text)}">{e(text)}</span>'


def hb(label, icon='doc', cls=''):
    return f'<span class="hbtn {cls}">{svg(icon)}{e(label)}</span>'


def radio(label, on=False):
    return f'<div class="chk"><i class="rd{" on" if on else ""}"></i>{e(label)}</div>'


def card(title, body, aside='', np=False):
    return f'<div class="card2"><h4><b>{e(title)}</b><span>{aside}</span></h4><div class="cb{" np" if np else ""}">{body}</div></div>'


def sbar(o=0, w=0, c=0, u=0, t=0):
    tot = (o + w + c + u + t) or 1
    p = lambda n: f'{n * 100 / tot:.2f}%'
    return (f'<div class="sb"><i class="o" style="width:{p(o)}"></i><i class="w" style="width:{p(w)}"></i><i class="c" style="width:{p(c)}"></i>'
            f'<i class="u" style="width:{p(u)}"></i><i class="t" style="width:{p(t)}"></i></div>')


def tstrip(segs):
    """segs: (class, percent) in order; class o/w/c/u"""
    return '<div class="tstrip">' + ''.join(f'<i class="{c}" style="width:{p}%"></i>' for c, p in segs) + '</div>'


def gridx(cols, widths, rows, sel=None, num=()):
    """fixed-layout grid; a row that is a plain string is a section heading"""
    cg = ''.join(f'<col style="width:{w}px">' if w else '<col>' for w in widths)
    th = ''.join(f'<th class="{"n" if i in num else ""}">{e(c)}</th>' for i, c in enumerate(cols))
    body = ''
    for r, row in enumerate(rows):
        if isinstance(row, str):
            body += f'<tr><td class="sechd" colspan="{len(cols)}">{e(row)}</td></tr>'
            continue
        tds = ''.join(f'<td class="{"n" if i in num else ""}">{c if isinstance(c, str) and c.startswith("<") else e(c)}</td>' for i, c in enumerate(row))
        body += f'<tr class="{"sel" if sel == r else ""}">{tds}</tr>'
    return f'<table class="grid fx tight"><colgroup>{cg}</colgroup><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def sect(title, expl, body):
    return f'<div class="sect"><div class="ex"><b>{e(title)}</b><p>{e(expl)}</p></div><div>{body}</div></div>'


def inh(src):
    short = src if len(src) <= 14 else 'template'
    return f'<span class="inh" title="Value comes from {e(src)}">◂ {e(short)}</span>'


def fieldi(label, value, src=None, kind='text', help=''):
    """a field whose value is inherited from a template (shown with its source)"""
    cls = {'text': 'in', 'select': 'in sel'}.get(kind, 'in')
    v = f'{e(value)}{inh(src) if src else ""}'
    return f'<div class="fld"><label>{e(label)}</label><div class="{cls}">{v}</div>{f"<div class=hp>{e(help)}</div>" if help else ""}</div>'


def tree_sel(html, label):
    parts = html.split('<div class="n"')
    out = [parts[0]]
    for p in parts[1:]:
        out.append(('<div class="n sel"' if f'<span>{e(label)}</span>' in p.split('</div>')[0] else '<div class="n"') + p)
    return ''.join(out)


def drawer_head(view):
    return ('<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span></div>'
            f'<div style="padding:6px 10px 2px;display:flex;gap:6px">{chips("Containment", "Objects", on=0 if view == "c" else 1)}</div>'
            f'<div class="crumb">{"Problems first · All levels" if view == "c" else "Everything Nagios has, by type"}</div>')


def nav(sel=None):
    nodes = [(0, 'open', 'Acme · 1 critical', 'folder', 218), (1, 'open', 'Retail · 1', 'folder', 142), (2, 'open', 'Toronto POP · 1', 'folder', 80),
             (3, 'open', 'Rack R12 · 1', 'folder', 18), (4, 'open', 'db-host-3 · 1', 'server', 6),
             (5, 'leaf', 'nightly-backup ✕', 'db', ''), (5, 'leaf', 'Disk /data ▲', 'db', ''), (5, 'leaf', 'PostgreSQL ✓', 'db', ''),
             (5, 'leaf', 'Replication lag ✓', 'db', ''), (5, 'leaf', 'Memory ✓', 'db', ''), (5, 'leaf', 'CPU load ✓', 'db', ''),
             (4, 'closed', 'db-host-4', 'server', 5), (3, 'closed', 'Rack R13', 'folder', 20),
             (2, 'open', 'Montreal POP · 1 flapping', 'folder', 62), (3, 'open', 'Rack M2', 'folder', 14), (4, 'closed', 'db-host-9 ≈', 'server', 5),
             (1, 'closed', 'Wholesale', 'folder', 76)]
    h = tree(nodes)
    if sel:
        h = tree_sel(h, sel)
    return drawer_head('c') + h


def objnav(sel=None, open_=('Hosts',)):
    kids = {'Hosts': [('db-host-3', 'server'), ('db-host-4', 'server'), ('db-host-9', 'server')],
            'Contacts': [('J. Okafor', 'user'), ('A. Chen', 'user'), ('DBA lead', 'user')],
            'Time periods': [('24x7', 'folder'), ('Business hours', 'folder'), ('Business hours + on-call', 'folder')],
            'Escalations': [('nightly-backup: DBA lead', 'star')],
            'Templates': [('linux-server', 'folder'), ('Database: backup age', 'folder')]}
    cnt = {'Hosts': 40, 'Host groups': 6, 'Services': 178, 'Service groups': 3, 'Contacts': 9, 'Contact groups': 4, 'Time periods': 6,
           'Commands': 31, 'Templates': 12, 'Dependencies': 3, 'Escalations': 2}
    nodes = []
    for name, n in cnt.items():
        if name in open_:
            nodes.append((0, 'open', name, 'folder', n))
            nodes += [(1, 'leaf', k, ki, '') for k, ki in kids.get(name, [])]
        else:
            nodes.append((0, 'closed', name, 'folder', n))
    nodes.append((0, 'leaf', 'Engine settings', 'folder', ''))
    h = tree(nodes)
    if sel:
        h = tree_sel(h, sel)
    return drawer_head('o') + h


def G_status():
    return [G('Lists', [('Problems', 'warn')], [('Hosts', 'server'), ('Services', 'plug')]),
            G('Views', [('Status map', 'map')], [('Groups', 'grid'), ('Outages', 'pulse')]),
            G('Handle', [('Acknowledge', 'check')], [('Downtime', 'calendar'), ('Check now', 'refresh'), ('Attach', 'photo')]),
            G('Filter', [('Unhandled', 'bell')], [('Soft states', 'clock')])]


def G_conf():
    return [G('Objects', [('Host', 'server')], [('Service', 'plug'), ('Group', 'folder')]),
            G('People', [('Contact', 'user')], [('Time period', 'clock'), ('Escalation', 'bell')]),
            G('Exchange', [('Import', 'import')], [('Export', 'export'), ('Check config', 'check')]),
            G('Settings', [('Engine', 'gear')], [('Commands', 'play')])]


def G_ctl():
    return [G('Downtime', [('Schedule', 'calendar')], [('Rack or group', 'folder'), ('Cancel', 'stop')]),
            G('Problems', [('Acknowledge', 'check')], [('Comment', 'comment'), ('Check now', 'refresh')]),
            G('Switches', [('Global', 'gear')], [('Per object', 'list')])]


STAT = ('Health Reporter · {}', '218 monitored · 1 critical')


# ---------- 10 Status -----------------------------------------------------------------------------------------------
def status_work(selected=True):
    hosts = card('Hosts · 40', sbar(39, 1) + '<div class="leg"><span>✓ <b>39</b> up</span><span>✕ <b>0</b> down</span><span>◇ <b>0</b> unreachable</span><span>≈ <b>1</b> flapping</span></div>', 'all checked')
    svcs = card('Services · 178', sbar(173, 2, 1, 2) + '<div class="leg"><span>✓ <b>173</b> OK</span><span>▲ <b>2</b> warning</span><span>✕ <b>1</b> critical</span><span>? <b>2</b> unknown</span></div>', '2 not yet checked')
    feat = card('Monitoring features', '<div class="leg"><span>Active checks <b>✓ on</b></span><span>Notifications <b>✓ on</b></span><span>Flap detection <b>✓ on</b></span></div>'
                '<div class="leg"><span>Event handlers <b>off</b></span><span>Passive intake <b>off</b></span><span>Network outages <b>none</b></span></div>', 'engine running')
    cols = ['Status', 'Problem', 'Place', 'For', 'Try', 'Status information']
    W = [112, 250, 108, 62, 76, 0]
    rows = ['Needs handling · 5',
            [S('CRITICAL'), tx('nightly-backup on db-host-3', 240, True), 'Toronto · R12', '9 min', 'HARD 3/3', 'Last good backup 30 h ago (critical at 30 h)'],
            [S('WARNING'), tx('Disk /data on db-host-3', 240, True), 'Toronto · R12', '1 h', 'HARD 3/3', '88% used, 41 GB free (warning at 85%)'],
            [S('FLAPPING'), tx('db-host-9 (the host is UP)', 240, True), 'Montreal · M2', '3 h', '—', 'Changed state 34% of last 21 checks; notices held'],
            [S('NOT CHECKED', 'UNKNOWN'), tx('TLS certificate shop.acme on web-02', 240, True), 'Toronto · R13', '—', '—', 'Not yet checked: new since the last import'],
            [S('NOT CHECKED', 'UNKNOWN'), tx('NTP offset on web-02', 240, True), 'Toronto · R13', '—', '—', 'Not yet checked: new since the last import'],
            'Handled · 1 (acknowledged; downtime is listed under Control)',
            [S('WARNING'), tx('Swap used on app-22', 240, True), 'Toronto · R14', '2 days', 'HARD 3/3', '<span><span class="tag ok">Acknowledged · A. Chen</span> Swap 61%</span>']]
    sel_strip = (f'<div class="callout b"><b>Selected: nightly-backup on db-host-3</b> · {S("CRITICAL")} 9 min · not acknowledged, no downtime · started 09:12, notified the DBA on-call at 09:12 '
                 f'<div class="row2" style="margin-top:6px">{hb("Acknowledge", "check", "p")}{hb("Schedule downtime", "calendar")}{hb("Check now", "refresh")}{hb("Add comment", "comment")}{hb("Open host", "server")}</div></div>')
    body = (f'<div class="cols3">{hosts}{svcs}{feat}</div>'
            + itabs(['Problems 6', 'Hosts 40', 'Services 178', 'Groups 9'], 0)
            + toolbar(chips('Unhandled 5', 'All problems 6', 'In downtime 4', 'Hard states only', on=0), search='Filter by name or place')
            + gridx(cols, W, rows, sel=1 if selected else None)
            + sel_strip
            + card('Recent alerts · last 24 hours', gridx(['Time', 'What happened', 'Told'], [64, 0, 190], [
                ['09:12', f'<span>nightly-backup on db-host-3 became {S("CRITICAL")}</span>', 'DBA on-call, tray and e-mail'],
                ['03:14', f'<span>db-host-9 started flapping</span>', 'one notice, then held']]), 'HR-NAG-REP-04', np=True))
    return pad(body, gap=8)


M.screen('10-status', 'Status', 'Status', G_status(), status_work(), left=nav('nightly-backup ✕'), menu='Monitor',
         status=('Health Reporter · Status', '218 monitored · 1 critical · 5 unhandled'),
         purpose='Tactical overview (HR-NAG-VIEW-01) and problem list (VIEW-02, 05): unhandled problems first, handled ones separate; acknowledged and downtime flags shown as words; '
                 'actions on the selected problem (CTL-01, 02, 04).')

# ---------- 11 Host detail ------------------------------------------------------------------------------------------


def host_detail():
    head = (f'<div class="h1"><h2>db-host-3</h2>{S("UP")}{tag("Database host")}<span class="sub">Acme › Retail › Toronto POP › Rack R12 · asset A-0412 (Project Manager) · 10.20.12.33</span></div>'
            f'<div class="row2">{hb("Check now", "refresh", "p")}{hb("Acknowledge", "check")}{hb("Schedule downtime", "calendar")}{hb("Add comment", "comment")}{hb("Disable notifications", "stop")}'
            f'{hb("Edit host", "gear")}{hb("Reports", "chart")}</div>'
            f'<div class="callout"><b>Check now</b> asked for 09:21:04 · result at 09:21:06: {S("UP")} PING OK, round trip 0.4 ms, 0% loss. Next scheduled check 09:26 (every 5 min).</div>')
    info = props([('Status', f'{S("UP")} for 14 days 3 h'), ('Output', 'PING OK · rtt 0.4 ms · loss 0%'), ('Last check', '09:21 (active) · took 0.3 s'),
                  ('Next check', '09:26 · latency 0.1 s'), ('Attempt', '1 of 3 · HARD state'), ('Flapping', 'No · 4% state changes'),
                  ('Notifications', 'On · DBA on-call, 24x7'), ('Event handler', 'Off'), ('Parents', 'r12-tor-sw (UP)'),
                  ('Groups', 'Database hosts, Toronto'), ('Depends on', 'nothing')])
    svc = gridx(['Status', 'Service', 'Type', 'For', 'Information'], [108, 140, 88, 52, 0], [
        [S('CRITICAL'), '<b>nightly-backup</b>', tag('Database'), '9 min', 'Backup 30 h old'],
        [S('WARNING'), '<b>Disk /data</b>', tag('Host'), '1 h', '88% used'],
        [S('OK'), '<b>PostgreSQL 16</b>', tag('Database'), '6 d', 'Up · 4 ms'],
        [S('OK'), '<b>Replication lag</b>', tag('Database'), '6 d', 'Behind 0.8 s'],
        [S('OK'), '<b>Memory</b>', tag('Host'), '14 d', '62% used'],
        [S('OK'), '<b>CPU load</b>', tag('Host'), '14 d', 'Load 1.9 of 8']], sel=0)
    left_col = card('Status information', info, 'HR-NAG-VIEW-02', np=True)
    right_col = card('Services on this host · 6', svc, 'database services sit beside the host’s own', np=True)
    hist = card('Check history · last 24 hours', (
        '<div style="display:grid;grid-template-columns:110px 1fr;gap:5px 10px;align-items:center;font-size:12px">'
        f'<span>Host</span>{tstrip([("o", 100)])}'
        f'<span>nightly-backup</span>{tstrip([("o", 62), ("w", 3), ("o", 1), ("c", 34)])}'
        f'<span>Disk /data</span>{tstrip([("o", 91), ("w", 9)])}'
        f'<span>PostgreSQL</span>{tstrip([("o", 100)])}</div>'
        '<div class="ticks" style="margin-left:120px"><span>09:21 yesterday</span><span>21:00</span><span>03:00</span><span>09:21 now</span></div>'
        '<div class="leg"><span>✓ OK</span><span>▲ warning (hatched)</span><span>✕ critical (solid red)</span><span>? unknown (grey)</span></div>'
        + f'<div class="row2" style="font-size:12px"><span>09:12 nightly-backup</span>{S("CRITICAL")}<span>· 08:20 Disk /data</span>{S("WARNING")}</div>'), 'full history in Reports')
    com = card('Comments · 2', gridx(['When', 'Who', 'Comment'], [90, 70, 0], [['08:02', 'J. Okafor', 'Disk /data: purge job runs tonight at 01:00'],
                                                                      ['yesterday', 'A. Chen', 'Rack R12 PDU swap planned for Friday']]) +
               f'<div class="row2" style="padding:6px 10px">{hb("Add comment", "comment")}</div>', np=True)
    def thumb(label, sub, k):
        art = {'a': '<rect x="10" y="8" width="60" height="44" rx="3" fill="#cbd5e1"/><rect x="16" y="14" width="48" height="6" fill="#64748b"/><rect x="16" y="24" width="48" height="6" fill="#64748b"/><rect x="16" y="34" width="48" height="6" fill="#0f62fe"/>',
               'b': '<rect x="8" y="14" width="64" height="30" rx="3" fill="#94a3b8"/><circle cx="22" cy="29" r="5" fill="#22c55e"/><circle cx="38" cy="29" r="5" fill="#22c55e"/><circle cx="54" cy="29" r="5" fill="#f59e0b"/>',
               'c': '<rect x="20" y="12" width="40" height="36" rx="2" fill="#e2e8f0" stroke="#64748b"/><path d="M26 22h28M26 30h28M26 38h18" stroke="#334155" stroke-width="2"/>'}[k]
        return (f'<div style="width:84px"><svg viewBox="0 0 80 60" style="width:84px;height:58px;border:1px solid var(--island-border);border-radius:6px;background:var(--drawer)">{art}</svg>'
                f'<div style="font-size:12px;font-weight:600">{label}</div><div style="font-size:11px;color:var(--muted)">{sub}</div></div>')
    def doc_tile(label, sub, glyph):
        return (f'<div style="width:84px"><div style="width:84px;height:58px;border:1px solid var(--island-border);border-radius:6px;background:var(--drawer);display:grid;place-items:center;font-weight:700;font-size:13px;color:var(--accent)">{glyph}</div>'
                f'<div style="font-size:12px;font-weight:600">{label}</div><div style="font-size:11px;color:var(--muted)">{sub}</div></div>')
    photos = card('Attachments · 5', '<div style="padding:6px 10px"><div class="row2" style="align-items:flex-start;gap:10px;flex-wrap:nowrap">' + thumb('Rack R12 front', 'J. Okafor · 2 Dec', 'a') + thumb('Cabling, switch side', 'A. Chen · 14 Nov', 'b') + thumb('Asset label', 'J. Okafor · 14 Nov', 'c') + doc_tile('User manual', 'PDF · 8.2 MB', 'PDF') + doc_tile('Drivers page', 'link · not checked', '↗') +
                  f'</div><div class="row2" style="margin-top:8px;gap:10px">{hb("Attach", "photo")}<span class="sub">Photo, document or link. Never sent outside Studio unless you choose.</span></div></div>', 'photos, manuals, links', np=True)
    work = pad(head, itabs(['Overview', 'Services 6', 'History', 'Comments 2', 'Attachments 5', 'Configuration'], 0),
               f'<div style="display:grid;grid-template-columns:330px 1fr;gap:10px">{left_col}<div style="display:flex;flex-direction:column;gap:10px">{right_col}{photos}</div></div>',
               f'<div style="display:grid;grid-template-columns:1.25fr 1fr;gap:10px">{hist}{com}</div>', gap=9)
    return work


M.screen('11-host-detail', 'Host: db-host-3', 'Status', G_status(), host_detail(), left=nav('db-host-3 · 1'), menu='Monitor',
         status=('Health Reporter · db-host-3', '6 services · 1 critical'),
         purpose='Host detail (HR-NAG-VIEW-02): status information, forced check result, check history, comments and the database services on the host (HR-DB, section 6).')

# ---------- 12 Status map -------------------------------------------------------------------------------------------


def hnode(x, y, name, kind, sub=''):
    col = {'ok': 'var(--ok)', 'bad': 'var(--danger)', 'warn': 'var(--warn)', 'unk': '#94a3b8', 'dt': 'var(--accent)'}[kind]
    glyph = {'ok': '✓', 'bad': '✕', 'warn': '≈', 'unk': '?', 'dt': '‖'}[kind]
    w = 96
    thick = 3 if kind != 'ok' else 1.5
    dash = ' stroke-dasharray="4 3"' if kind == 'unk' else ''
    return (f'<rect x="{x}" y="{y}" width="{w}" height="46" rx="8" fill="var(--island)" stroke="{col}" stroke-width="{thick}"{dash}/>'
            f'<circle cx="{x+w-4}" cy="{y+2}" r="10" fill="{col}"/><text stroke="none" x="{x+w-4}" y="{y+6.5}" text-anchor="middle" font-size="12" font-weight="700" fill="#fff">{glyph}</text>'
            f'<text stroke="none" x="{x+w/2}" y="{y+20}" text-anchor="middle" font-size="12" font-weight="600" fill="var(--fg)">{e(name)}</text>'
            f'<text stroke="none" x="{x+w/2}" y="{y+35}" text-anchor="middle" font-size="10.5" fill="var(--muted)">{e(sub)}</text>')


def map_svg():
    n = {}
    pos = {'robin': (412, 14), 'tor-edge': (232, 104), 'mtl-edge': (640, 104), 'sw12': (118, 204), 'sw13': (396, 204), 'swm2': (726, 204),
           'h3': (10, 310), 'h4': (114, 310), 'h5': (218, 310), 'w7': (344, 310), 'w8': (448, 310), 'nas': (552, 310), 'h9': (674, 310), 'h10': (778, 310)}
    P = lambda k: (pos[k][0] + 48, pos[k][1])
    B = lambda k: (pos[k][0] + 48, pos[k][1] + 46)
    s = DEFS + ''
    for a, b in [('robin', 'tor-edge'), ('robin', 'mtl-edge'), ('tor-edge', 'sw12'), ('tor-edge', 'sw13'), ('mtl-edge', 'swm2'), ('sw12', 'h3'), ('sw12', 'h4'), ('sw12', 'h5'),
                 ('sw13', 'w7'), ('sw13', 'w8'), ('sw13', 'nas'), ('swm2', 'h9'), ('swm2', 'h10')]:
        x1, y1 = B(a)
        x2, y2 = P(b)
        s += f'<path d="M{x1} {y1} C{x1} {(y1+y2)/2} {x2} {(y1+y2)/2} {x2} {y2}" fill="none" stroke="var(--muted)" stroke-width="1.5"/>'
    # rack and site frames
    s += '<rect x="4" y="296" width="318" height="76" rx="10" fill="none" stroke="var(--island-border)" stroke-dasharray="5 4"/><text stroke="none" x="12" y="388" font-size="11" fill="var(--muted)">Rack R12</text>'
    s += '<rect x="334" y="296" width="318" height="76" rx="10" fill="none" stroke="var(--island-border)" stroke-dasharray="5 4"/><text stroke="none" x="342" y="388" font-size="11" fill="var(--muted)">Rack R13</text>'
    s += '<rect x="664" y="296" width="222" height="76" rx="10" fill="none" stroke="var(--island-border)" stroke-dasharray="5 4"/><text stroke="none" x="672" y="388" font-size="11" fill="var(--muted)">Rack M2 · Montreal POP</text>'
    nodes = [('robin', 'Studio engine', 'ok', 'checks from here'), ('tor-edge', 'tor-edge-rtr', 'ok', 'Toronto POP'), ('mtl-edge', 'mtl-edge-rtr', 'ok', 'Montreal POP'),
             ('sw12', 'r12-tor-sw', 'ok', '3 hosts below'), ('sw13', 'r13-tor-sw', 'ok', '3 hosts below'), ('swm2', 'm2-sw', 'ok', '2 hosts below'),
             ('h3', 'db-host-3', 'bad', '1 critical'), ('h4', 'db-host-4', 'ok', 'all OK'), ('h5', 'r12-pdu-1', 'ok', 'power'), ('w7', 'web-07', 'dt', 'until 12:00'),
             ('w8', 'web-08', 'ok', 'all OK'), ('nas', 'bk-nas-1', 'unk', 'not yet checked'), ('h9', 'db-host-9', 'warn', 'flapping'), ('h10', 'db-host-10', 'ok', 'all OK')]
    for k, nm, kind, sub in nodes:
        s += hnode(*pos[k], nm, kind, sub)
    return s


def map_work():
    tb = toolbar(chips('By parent', 'By place', on=0), chips('All hosts', 'Problems and their parents', on=0), f'<span class="hbtn">{svg("refresh")}Refresh layout</span>', search='Find a host')
    cv = canvas(map_svg(), w=900, h=400, height=430)
    legend = ('<div class="legend"><span>✓ Up (green outline)</span><span>✕ Has a critical or down (thick red outline)</span><span>≈ Flapping (thick amber outline)</span>'
              '<span>‖ In downtime (blue outline)</span><span>? Not yet checked (dashed grey outline)</span><span>▲ Unreachable (shown on children of a down parent)</span></div>')
    sel = card('Selected: db-host-3', '<div class="row2"><span>' + S('UP') + '</span><span>1 critical service: <b>nightly-backup</b> · 1 warning: Disk /data</span><span class="spacer"></span>'
               f'{hb("Open host", "server", "p")}{hb("Acknowledge", "check")}{hb("Downtime", "calendar")}</div>'
               '<div class="s" style="color:var(--muted);font-size:12px">Parent: r12-tor-sw · Place: Acme › Retail › Toronto POP › Rack R12 · Children: none · Dependencies: none</div>')
    return pad(tb, cv, legend, sel, gap=6)


M.screen('12-status-map', 'Status map', 'Status', G_status(), map_work(), left=nav('db-host-3 · 1'), menu='Monitor',
         status=('Health Reporter · Status map', '40 hosts · 1 with a critical · 1 flapping'),
         purpose='Status map (HR-NAG-VIEW-04, decision 8 of section 11): hosts laid out by parent; status by outline, badge glyph and word, never colour alone; frames show racks from the containment hierarchy.')

# ---------- 13 Configure host ---------------------------------------------------------------------------------------


def host_form():
    head = (f'<div class="h1"><h2>Host: db-host-3</h2>{tag("Saved · version 7")}<span class="sub">◂ name = value comes from a template; change it here to override for this host only</span><span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>')
    s1 = sect('Who it is', 'Name, address and where it sits in the estate.',
              fields(field('Name', 'db-host-3'), field('Address', '10.20.12.33'), field('Place in the estate', 'Toronto POP › Rack R12', 'select'), cols=3))
    s2 = sect('How it is checked', 'The test that decides if the host is up. A failure is retried before it counts (“soft” until then).',
              fields(fieldi('Check', 'Ping', 'linux-server', 'select'), field('Warning at', '100 ms or 20% loss'), field('Critical at', '500 ms or 60% loss'),
                     fieldi('How often', 'every 5 minutes', 'linux-server', 'select'), fieldi('Retry after', '1 minute', 'linux-server', 'select'), field('Confirm after', '3 failed checks', 'select'),
                     fieldi('Check during', '24x7', 'linux-server', 'select'), field('Timeout', '10 seconds'), field('Result from', 'Studio checks', 'select'), cols=3))
    s3 = sect('Who is told', 'Who hears about problems, when and how often. Downtime, acknowledgement and flapping still silence messages.',
              fields(field('Contact groups', 'DBA on-call, Infra team', 'select'), fieldi('Tell them during', '24x7', 'linux-server', 'select'), field('Repeat every', '30 min (0 = once)', 'select'),
                     field('First notice after', '5 minutes down', 'select'), field('Escalation', 'none (see Escalations)', 'select'), '<div class="fld"><label>Tell them when the host is</label><div style="display:flex;gap:10px;flex-wrap:wrap;font-size:12px;padding-top:6px">'
                     + check('Down', True) + check('Unreachable', True) + check('Up again', True) + check('Flapping', True) + '</div></div>', cols=3))
    s4 = sect('Flapping', 'Many state changes in a row: one flapping notice instead of one per change.',
              fields('<div class="fld"><label>Detect flapping</label><div style="padding-top:6px">' + check('On', True) + '</div></div>', field('Start above', '30% changes (last 21 checks)'), field('Stop below', '15% changes'), cols=3))
    s5 = sect('Depends on', 'A down parent makes this host UNREACHABLE, not DOWN. A dependency holds back checks or messages.',
              fields(field('Parents', 'r12-tor-sw  ×', 'select'), field('Dependency', 'PostgreSQL on db-host-4: hold messages while critical', 'select'), cols=2))
    s6 = sect('Templates and custom fields', 'Starting values; the first template wins. Custom fields are your own named values.',
              fields(field('Uses', 'linux-server, generic-host', 'select'), field('Custom fields', '_RACK_UNIT = 22 · _OWNER = DBA team'), cols=2))
    return pad(head, f'<div style="display:flex;flex-direction:column">{s1}{s2}{s3}{s4}{s5}{s6}</div>', gap=2)


M.screen('13-configure-host', 'Configure: host', 'Configure', G_conf(), host_form(), left=objnav('db-host-3'), menu='Configure',
         status=('Health Reporter · Configure', 'Host db-host-3 · saved'),
         purpose='Host form in plain language (HR-NAG-CFG-01, 09, 10, 11, NOT-02, CHK-08): each group of options has its own explanation, inherited values show their template, no configuration text anywhere.')

# ---------- 14 Configure service from template ---------------------------------------------------------------------


def service_form():
    head = f'<div class="h1"><h2>Add a service from a template</h2><span class="sub">Step 2 of 2 · choose what to check, then say where</span><span class="spacer"></span>{hb("Cancel")}{hb("Add service", "check", "p")}</div>'
    tpls = ('<div class="cols3" style="grid-template-columns:repeat(4,1fr)">'
            '<div class="tpl"><b>Ping</b><small>Host answers</small></div><div class="tpl"><b>Disk space</b><small>Used %, per mount</small></div>'
            '<div class="tpl"><b>Database: connection</b><small>Up and latency</small></div><div class="tpl on"><b>✓ Database: backup age</b><small>Hours since last good backup</small></div>'
            '<div class="tpl"><b>Database: replication lag</b><small>Seconds behind</small></div><div class="tpl"><b>Database: long transactions</b><small>Locks and sessions</small></div>'
            '<div class="tpl"><b>TLS certificate</b><small>Days to expiry</small></div><div class="tpl"><b>Remote command (NRPE)</b><small>Agent on the machine</small></div></div>')
    sub = lambda t, h: f'<div class="sec2">{e(t)} <span style="text-transform:none;letter-spacing:0;font-weight:400">· {e(h)}</span></div>'
    where = sub('Where', 'each host gets its own service') + fields(field('Hosts', 'db-host-3  ×  db-host-4  ×', 'select'), field('Service name', 'nightly-backup'), field('Service group', 'Backups', 'select'), cols=3)
    what = sub('What it checks', 'the template’s settings as named fields; ◂ marks a value from the template') + fields(
        field('Database', 'PostgreSQL 16 · orders', 'select'), field('Backup source', 'Studio’s backup record', 'select'), fieldi('Restore drill', 'within 35 days', 'Database: backup age'),
        field('Warn when older than', '26 hours'), field('Critical when older than', '30 hours'), field('No backup recorded', 'Critical', 'select'), cols=3)
    when = sub('When and who', 'from the template until you change it') + fields(
        fieldi('How often', 'every 10 min', 'Database: backup age', 'select'), fieldi('Confirm after', '3 failed checks', 'Database: backup age', 'select'), fieldi('Check during', '24x7', 'Database: backup age', 'select'),
        fieldi('Tell', 'DBA on-call', 'Database: backup age', 'select'), fieldi('Repeat every', '60 minutes', 'Database: backup age', 'select'), field('Credentials', 'encrypted store, by reference', 'select'), cols=3)
    return pad(head, f'<div class="sec2">1 · Template</div>{tpls}', f'<div class="sec2">2 · Settings</div>', where, what, when, gap=8)


def service_right():
    return ('<div class="sec">What this creates</div>'
            + props([('Services', '2 (one per host)'), ('Template', 'Database: backup age'), ('Overrides', '2 values changed'), ('First check', 'within 1 minute'),
                     ('Until then', S('NOT CHECKED', 'UNKNOWN') + ' “not yet checked”')])
            + '<div class="sec">Check before you save</div>'
            + '<div style="padding:4px 12px;font-size:12.5px;display:flex;flex-direction:column;gap:5px"><span>✓ Host db-host-4 exists</span><span>✓ Contact group has a contact</span><span>✓ Command from a configured plugin folder</span>'
            '<span>! Command execution is off: <b>this template’s check is built in, so it still runs</b></span></div>'
            + '<div class="sec">About the template</div>' + props([('Name', 'Database: backup age'), ('Status', tag('APPROVED', 'ok')), ('Used by', '3 services'), ('Command', 'built in, no plugin needed')])
            + '<div class="sec">Try it</div><div style="padding:4px 12px"><div class="row2">' + hb('Run the check once', 'play') + '</div>'
            '<div class="s" style="color:var(--muted);font-size:12px;margin-top:6px">Runs once on db-host-3. The result is shown, not stored.</div></div>')


M.screen('14-configure-service', 'Configure: service from template', 'Configure', G_conf(), service_form(), left=objnav('Database: backup age', open_=('Templates',)),
         right_title='Preview', right=service_right(), menu='Configure', status=('Health Reporter · Configure', 'New service from a template'),
         purpose='Service from template (HR-NAG-CFG-03, 09; HR-DB): a built-in database service type, arguments as named fields, inherited values with their source, credentials by reference, try-it action.')

# ---------- 15 Import wizard ----------------------------------------------------------------------------------------


def import_work():
    w = wizard(['Choose files', 'Read', 'Check the configuration', 'Review changes', 'Import'], 2)
    summary = ('<div class="strip2">' + ''.join(kpi(*x) for x in [('294', 'objects read', ''), ('287', 'import as they are', 'ok'), ('4', 'objects import with a change', 'warn'), ('3', 'cannot be imported', 'bad')]) + '</div>')
    src = '<div class="s" style="color:var(--muted);font-size:12.5px">From <b>/etc/nagios/</b> · nagios.cfg, resource.cfg and 14 object files, read 09:20. Plus 2 settings. Nothing has been changed in Studio yet.</div>'
    rows = [
        [S('CRITICAL', 'ERROR'), 'hosts.cfg line 212 · host db-host-11', 'Its parent host “tor-sw-r14” is not defined in any of these files.', 'Not imported', hb('Pick a parent', 'server')],
        [S('CRITICAL', 'ERROR'), 'services.cfg line 88 · Oracle tablespaces', 'It uses the command “check_oracle_health”, which no file defines.', 'Not imported', hb('Pick a command', 'play')],
        [S('CRITICAL', 'ERROR'), 'contacts.cfg line 14 · contact ops-pager', 'It cannot be reached: no e-mail, no pager, no notification command.', 'Not imported', hb('Add an address', 'mail')],
        [S('WARNING', 'CHANGE'), 'services.cfg line 140 · Disk /data', 'The third argument of the check is empty. Studio uses the template’s default, 5% free.', 'Imported with 5% free', hb('Review', 'check')],
        [S('WARNING', 'CHANGE'), 'commands.cfg · 3 notification commands', 'Commands run only after an administrator turns command execution on. It is off now.', 'Imported, switched off', hb('Explain', 'shield')],
        [S('WARNING', 'SETTING'), 'resource.cfg · $USER1$, $USER3$', 'Resource macros are kept as protected values and never exported in clear.', 'Imported, protected', hb('Review', 'lock')],
        [S('WARNING', 'SETTING'), 'nagios.cfg · check_external_commands', 'Studio does not read the command file; its action interface does the same jobs.', 'Setting not imported', hb('Explain', 'book')]]
    g = gridx(['Result', 'Where', 'What is wrong, in plain words', 'What Studio does', ''], [105, 255, 0, 160, 150], rows, sel=0)
    left_k = gridx(['Kind', 'Read', 'As is', 'Changed', 'Not imported'], [0, 60, 60, 70, 100], [['Hosts', '40', '39', '0', '1'], ['Services', '178', '176', '1', '1'], ['Commands', '31', '28', '3', '0'], ['Contacts', '9', '8', '0', '1'], ['Contact groups', '4', '4', '0', '0']], num=(1, 2, 3, 4))
    right_k = gridx(['Kind', 'Read', 'As is', 'Changed', 'Not imported'], [0, 60, 60, 70, 100], [['Time periods', '6', '6', '0', '0'], ['Templates', '12', '12', '0', '0'], ['Host and service groups', '9', '9', '0', '0'], ['Dependencies', '3', '3', '0', '0'], ['Escalations', '2', '2', '0', '0']], num=(1, 2, 3, 4))
    ign = '<div class="s" style="color:var(--muted);font-size:12px">Also ignored as obsolete: use_large_installation_tweaks (Studio sizes itself) and 2 other options. All of it is in the downloadable report.</div>'
    foot = (f'<div class="row2" style="border-top:1px solid var(--line);padding-top:10px">{hb("Back")}{hb("Save the report as text", "export")}<span class="spacer"></span>'
            f'<span style="font-size:12px;color:var(--muted)">Continuing skips the 3 objects with errors; fix them and import again at any time.</span>{hb("Continue: review the changes", "check", "p")}</div>')
    return (w + pad(summary, src, f'<div class="cols2">{left_k}{right_k}</div>', toolbar(chips('All 7', 'Errors 3', 'Warnings 4', on=0), search='Filter findings'), g, ign, foot, gap=8))


M.screen('15-import-nagios', 'Import a Nagios configuration', 'Import', [
    G('Import', [('Choose files', 'folder')], [('Re-read', 'refresh'), ('Report', 'doc')]),
    G('Check', [('Check config', 'check')], [('Fix items', 'gear')]),
    G('Exchange', [('Export', 'export')], [('Import state', 'clock')])], import_work(), left=None, menu='Configure',
    tib_tabs=[('Home', False), ('Import', True), ('View', False)], status=('Health Reporter · Import', 'Step 3 of 5 · 3 errors · 4 changes'),
    work_title='Import a Nagios configuration',
    purpose='Import wizard on its own screen (HR-NAG-IMP-01, 02; CFG-15): the “check the configuration” result in plain language, what Studio does with each finding, nothing applied until review. The external command file setting is reported, not decided.')

# ---------- 16 Control + downtime dialog -------------------------------------------------------------------------


def control_work():
    tabs = itabs(['Downtime 4', 'Comments 7', 'Acknowledgements 1', 'Per object'], 0)
    g = datagrid(['Target', 'Kind', 'From', 'To', 'By', 'Reason', 'Source'], [
        [tx('web-07 (host)', 90, True), 'Fixed', 'today 08:00', 'today 12:00', 'A. Chen', tx('Kernel update', 90), tag('PM window W-118')],
        [tx('db-host-5: 3 services', 90, True), 'Flexible 2 h', 'today 09:00', 'today 13:00', 'J. Okafor', tx('Index rebuild', 90), tag('by hand')],
        [tx('Rack R14 (4 hosts)', 90, True), 'Fixed', 'Sat 22:00', 'Sun 02:00', 'Project Manager', tx('PDU swap', 90), tag('PM window W-121')]])
    b = card('Scheduled downtime · 3 now or coming', g, 'HR-NAG-CTL-01', np=True)
    c = card('Comments · latest', datagrid(['When', 'On', 'Who', 'Comment'], [
        ['08:02', tx('db-host-3', 70), 'J. Okafor', tx('Disk /data: purge job runs tonight at 01:00', 240)], ['yesterday', tx('app-22', 70), 'A. Chen', tx('Swap: patch window Friday', 240)],
        ['2 days', tx('db-host-9', 70), 'A. Chen', tx('Switch replaced; watching for flapping', 240)]]), 'HR-NAG-CTL-03', np=True)
    return pad(tabs, b, c, f'<div class="row2">{hb("Schedule downtime", "calendar", "p")}{hb("Add comment", "comment")}{hb("Cancel selected", "stop")}</div>', gap=9)


def downtime_dlg():
    body = (fields(field('What', 'Rack R12 (Toronto POP)', 'select', 'A host, a service, a host group or a place in the estate'), field('Reason', 'PDU swap on rack R12'), cols=2)
            + '<div class="callout">Covers <b>4 hosts and 18 monitored objects</b>: db-host-3, db-host-4, r12-pdu-1, r12-tor-sw. '
              'Checks keep running; messages are held; reports count it as scheduled downtime.</div>'
            + '<div class="row2">' + check('Also include hosts that depend on these through a parent', True) + '</div>'
            + fields(field('From', 'Sat 5 Dec 2026 22:00', 'select'), field('Until', 'Sun 6 Dec 2026 02:00', 'select'), cols=2)
            + '<div class="sec2">Kind</div>' + radio('Fixed: exactly between the times above', True) + radio('Flexible: starts when a problem appears, lasts at most', False)
            + fields(field('Link to a Project Manager window', 'W-121 PDU swap, rack R12 (planned)', 'select', 'Windows planned there already count here'), cols=1))
    return dialog('Schedule downtime', body, ('Cancel', 'Schedule downtime'), 560)


def control_right():
    sw = lambda t, sub, on, extra='': f'<div class="sw"><div>{e(t)}<small>{e(sub)}</small></div><span class="tgl{" on" if on else ""}">{"✓ On" if on else "Off"}</span></div>'
    return (sw('Active host checks', 'Studio runs them on schedule', True) + sw('Active service checks', '', True) + sw('Passive results', 'Listener is off; needs a token per sender', False)
            + sw('Notifications', 'Everything that leaves Studio', True) + sw('Event handlers', 'Off until an administrator allows commands', False)
            + sw('Flap detection', '', True) + sw('Performance data', 'Kept for graphs', True) + sw('Obsessive result handling', 'Hands each result to a command', False)
            + '<div class="s" style="padding:8px 12px;color:var(--muted);font-size:11.5px">These apply to the whole engine. Per-object switches are on the “Per object” tab.</div>')


M.screen('16-control-downtime', 'Control: schedule downtime', 'Control', G_ctl(), over(control_work(), downtime_dlg()), left=nav('Rack R12 · 1'), menu='Control',
         right_title='Global switches', right=control_right(), status=('Health Reporter · Control', '3 downtimes · 7 comments'),
         purpose='Control surface (HR-NAG-CTL-01, 03, 04): downtime for a host or a whole rack with propagation and a Project Manager window link; global switches on the right; comments and downtimes listed.')

# ---------- 17 Acknowledge dialog ------------------------------------------------------------------------------


def ack_dlg():
    body = (f'<div class="callout b"><b>nightly-backup on db-host-3</b> · {S("CRITICAL")} 9 min · Toronto POP › Rack R12<br><span style="color:var(--muted)">Last good backup 30 h ago (critical at 30 h)</span></div>'
            + field('Comment', 'Backup job failed at 03:14 after the storage mount dropped. J. Okafor is re-running it by hand.', 'area')
            + check('Keep the acknowledgement until the service recovers (sticky)', True)
            + check('Tell the contacts that someone has taken this', True)
            + check('Keep the comment after Studio restarts (persistent)', True)
            + fields(field('Acknowledgement ends', 'when it recovers', 'select', 'Or at a date and time'), cols=1)
            + '<div class="sec2">Incident</div>'
            + check('Start an incident for this problem', True)
            + fields(field('Title', 'nightly-backup failed on db-host-3'), field('Severity', 'Medium', 'select'), field('Assigned to', 'J. Okafor (DBA on-call until 18:00)', 'select'),
                     field('Runbook beside the alert', 'RB-07 Backup failure', 'select'), cols=2)
            + '<div class="s" style="color:var(--muted);font-size:12px">The incident is created in Project Manager when you press Acknowledge, not before.</div>')
    return dialog('Acknowledge problem', body, ('Cancel', 'Acknowledge and start incident'), 600)


M.screen('17-acknowledge', 'Control: acknowledge problem', 'Status', G_status(), over(status_work(), ack_dlg()), left=nav('nightly-backup ✕'), menu='Control',
         status=('Health Reporter · Status', '218 monitored · 1 critical · 5 unhandled'),
         purpose='Acknowledge dialog (HR-NAG-CTL-02, section 4): sticky, notify, persistent, expiry; offers to start a Project Manager incident with title, severity, assignee from on-call and a runbook.')

# ---------- 18 Availability report ----------------------------------------------------------------------------


def rep_work():
    tabs = itabs(['Availability', 'Trends', 'Histogram', 'Alerts', 'Notices', 'Performance'], 0)
    opts = toolbar(chips('Hosts and services', on=0), f'<span class="chip a">Toronto POP · all levels</span>', '<span class="chip a">Last 7 days · 26 Nov 09:21 to 3 Dec 09:21</span>',
                   '<span class="chip">Report period 24x7</span>', '<span class="chip">Scheduled downtime counts separately</span>', '<span class="chip">Hard states only</span>')

    def ab(*v):
        return sbar(*v)
    HW = [140, 64, 54, 62, 74, 72, 0]
    hosts = gridx(['Host', 'Up', 'Down', 'Unreach.', 'Downtime', 'Unknown', 'Bar'], HW, [
        ['tor-edge-rtr', '100.00%', '0.00%', '0.00%', '0.00%', '0.00%', ab(100)],
        ['r12-tor-sw', '100.00%', '0.00%', '0.00%', '0.00%', '0.00%', ab(100)],
        ['db-host-3', '99.75%', '0.25%', '0.00%', '0.00%', '0.00%', ab(99.75, 0, 0.25)],
        ['db-host-4', '100.00%', '0.00%', '0.00%', '0.00%', '0.00%', ab(100)],
        ['web-07', '99.20%', '0.00%', '0.00%', '0.80%', '0.00%', ab(99.2, 0, 0, 0, 0.8)],
        ['bk-nas-1 (new)', '0.00%', '0.00%', '0.00%', '0.00%', '100.00%', ab(0, 0, 0, 100)],
        ['<b>Average</b>', '<b>94.11%</b>', '0.01%', '0.00%', '0.05%', '5.88%', ab(94.1, 0, 0.02, 5.88)]], num=(1, 2, 3, 4, 5))
    SW = [150, 66, 62, 62, 66, 0]
    svcs = gridx(['Service on db-host-3', 'OK', 'Warning', 'Critical', 'Unknown', 'Bar'], SW, [
        ['nightly-backup', '99.91%', '0.00%', '0.09%', '0.00%', ab(99.91, 0, 0.09)],
        ['Disk /data', '98.80%', '1.20%', '0.00%', '0.00%', ab(98.8, 1.2)],
        ['PostgreSQL 16 orders', '100.00%', '0.00%', '0.00%', '0.00%', ab(100)],
        ['Replication lag', '99.98%', '0.02%', '0.00%', '0.00%', ab(99.98, 0.02)]], num=(1, 2, 3, 4))
    b1 = card('Host availability', hosts, 'HR-NAG-REP-01', np=True)
    b2 = card('Service availability · db-host-3', svcs, 'click a host to list its services', np=True)
    note = ('<div class="callout">Unknown time is shown as unknown, not as up. Time in scheduled downtime is counted separately. '
            'This is an Analytics display over the monitoring history; edit it there, like any display in a job.</div>')
    return pad(tabs, opts, b1, b2, note, gap=8)


def rep_right():
    return ('<div class="sec">Display</div>' + props([('Name', 'Availability: Toronto POP'), ('Job', 'Estate health (Analytics)'), ('Status', tag('WIP')), ('Data source', 'Monitoring history, live'), ('Visible to', 'Private local')])
            + f'<div style="padding:0 12px 8px" class="row2">{hb("Edit in Analytics", "chart", "p")}{hb("Save as new", "doc")}</div>'
            + '<div class="sec">Schedule</div>' + props([('Send', 'Mondays 07:00'), ('As', 'PDF, scope Toronto POP'), ('To', 'Infra team (approved recipients)'), ('Last sent', '30 Nov 07:00 · delivered')])
            + f'<div style="padding:0 12px 8px" class="row2">{hb("Schedule", "clock")}{hb("Send preview", "mail")}</div>'
            + '<div class="sec">Other displays on this data</div><div style="padding:4px 12px;font-size:12.5px;display:flex;flex-direction:column;gap:4px">'
            '<span>Trends: db-host-3</span><span>Alert histogram: Retail division</span><span>Notification history: last 30 days</span></div>')


M.screen('18-availability-report', 'Reports: availability', 'Reports', [
    G('Reports', [('Availability', 'chart')], [('Trends', 'pulse'), ('Alerts', 'bell')]),
    G('Display', [('Edit', 'gear')], [('Save', 'doc'), ('Share', 'user')]),
    G('Deliver', [('Schedule', 'clock')], [('Export', 'export'), ('Preview', 'mail')])], rep_work(), left=nav('Toronto POP · 1'), menu='Reports',
    right_title='Display and schedule', right=rep_right(), status=('Health Reporter · Reports', 'Availability · Toronto POP · last 7 days'),
    purpose='Nagios-style availability report (HR-NAG-REP-01, HR-D12, HR-ORG-07) as an Analytics display: editable, schedulable through Reporting; scoped by the containment tree; unknown and scheduled downtime kept separate.')

# ---------- 19 Engine -----------------------------------------------------------------------------------------


def engine_work():
    head = f'<div class="h1"><h2>Monitoring engine</h2>{S("OK", "RUNNING")}<span class="spacer"></span>{hb("Engine settings", "gear")}{hb("Check configuration", "check")}{hb("Pause checks", "stop", "d")}</div>'
    proc = card('Process status', props([('Running since', 'Sun 22 Nov 05:12 · 11 days 4 h'), ('Process', 'Studio, resident · memory 214 MB'), ('Configuration', 'loaded 08:55 · no errors'),
                                         ('Resident', 'keeps checking while locked or minimised'), ('Command execution', tag('Off: not enabled by an administrator')), ('Passive intake', tag('Off'))]), np=True)
    perf = card('Performance', datagrid(['', 'Least', 'Most', 'Average'], [
        ['Service check run time', '0.01 s', '12.4 s', '0.9 s'], ['Service check latency', '0.00 s', '1.8 s', '0.4 s'], ['Host check run time', '0.01 s', '0.6 s', '0.3 s'], ['Host check latency', '0.00 s', '0.9 s', '0.1 s']], num=(1, 2, 3))
                + '<div class="leg" style="padding:0 12px 4px"><span>Checks run: last minute <b>31</b></span><span>5 min <b>148</b></span><span>15 min <b>440</b></span><span>1 h <b>1,720</b></span></div>'
                + '<div style="padding:2px 12px 8px;font-size:12px">Load on the check schedule <b>34%</b> of target' + '<div class="bar" style="margin-top:3px"><i style="width:34%"></i></div></div>', 'last hour', np=True)
    q = card('Scheduling queue · next checks', datagrid(['Next check', 'What', 'Last check', 'Kind'], [
        ['09:22:10', tx('nightly-backup on db-host-3', 150), '09:12', 'Retry'], ['09:22:40', tx('web-02 · NTP offset', 150), 'not yet', 'First'], ['09:23:00', tx('db-host-9 (host)', 150), '09:18', 'Normal'],
        ['09:23:15', tx('Disk /data on db-host-3', 150), '09:13', 'Normal'], ['09:24:00', tx('PostgreSQL on db-host-4', 150), '09:14', 'Normal']]),
             f'<span>{hb("Check now", "refresh")}</span>', np=True)
    log = card('Event log', datagrid(['Time', 'Kind', 'What happened'], [
        ['09:21', 'Check', tx('Forced check of db-host-3: UP', 250)], ['09:12', 'Alert', tx('nightly-backup on db-host-3 is CRITICAL (hard)', 250)], ['09:12', 'Notice', tx('Sent to the DBA on-call: tray and e-mail', 250)],
        ['08:55', 'Engine', tx('Configuration loaded; 218 checks scheduled', 250)], ['07:40', 'Alert', tx('db-host-9 recovered (UP, soft to hard)', 250)], ['03:14', 'Alert', tx('db-host-9 started flapping', 250)]]), 'HR-NAG-REP-06', np=True)
    store = card('History store · retention', gridx(['Kept as', 'For', 'Now holds', 'Next tidy-up'], [0, 90, 110, 130], [
        ['Full samples', '14 days', '412 MB', 'tonight 00:10'], ['Hourly summaries', '90 days', '96 MB', 'tonight 00:10'], ['Daily summaries', '2 years', '18 MB', 'Sunday 00:10']]), 'HR-D8 · shared with the Analytics data source', np=True)
    return pad(head, f'<div class="cols2">{proc}{perf}</div>', f'<div style="display:grid;grid-template-columns:1fr 1.1fr;gap:10px">{q}{log}</div>', store, gap=9)


M.screen('19-engine', 'Engine', 'Engine', [
    G('Engine', [('Status', 'pulse')], [('Queue', 'clock'), ('Event log', 'doc')]),
    G('Run', [('Check config', 'check')], [('Pause', 'stop'), ('Resume', 'play')]),
    G('Settings', [('Settings', 'gear')], [('Retention', 'calendar')])], engine_work(), left=nav(), menu='Monitor',
    status=('Health Reporter · Engine', 'running · 218 checks · load 34%'),
    purpose='Engine surface (HR-NAG-VIEW-06, REP-06, CHK-11): process status, performance, scheduling queue and event log. The settings form (HR-NAG-CFG-14) is reached from here; not drawn in this set.')

# ---------- 20 Contacts, time periods, escalations -------------------------------------------------------------------


def contacts_work():
    tabs = itabs(['Contacts 9', 'Contact groups 4', 'Time periods 6', 'Escalations 2'], 0)
    lst = card('Contacts · 9', gridx(['Contact', 'Reached by'], [0, 120], [['J. Okafor', 'tray, e-mail'], ['A. Chen', 'tray, e-mail'], ['DBA lead', 'tray, e-mail, SMS'], ['ops-pager', '<b>not set: fix</b>'], ['5 more …', '']], sel=0), np=True)
    grp = card('Contact groups · 4', gridx(['Group', 'Members'], [0, 70], [['DBA on-call', '2'], ['Infra team', '3'], ['DBA leads', '1']]), np=True)
    left = f'<div style="display:flex;flex-direction:column;gap:10px">{lst}{grp}</div>'
    sub = lambda t, h='': f'<div class="sec2">{e(t)}<span style="text-transform:none;letter-spacing:0;font-weight:400"> {e(h)}</span></div>'
    form = (f'<div class="h1"><h2>Contact: J. Okafor</h2><span class="sub">a Studio user</span><span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>'
            + sub('Who') + fields(field('Name', 'J. Okafor'), field('Studio user', 'j.okafor', 'select'), field('On-call rotation', 'DBA on-call', 'select'),
                                  field('E-mail', 'j.okafor@acme.example'), field('Phone or pager', '—'), field('Sent by', 'tray, e-mail', 'select'), cols=3)
            + sub('Host notices', '· which host events reach this person')
            + '<div class="row2">' + check('Down', True) + check('Unreachable', True) + check('Up again', True) + check('Flapping', True) + check('Downtime', False) + '</div>'
            + sub('Service notices')
            + '<div class="row2">' + check('Warning', True) + check('Critical', True) + check('Unknown', True) + check('Up again', True) + check('Flapping', False) + '</div>'
            + fields(field('Host notices during', 'Business hours + on-call', 'select'), field('Service notices during', 'Business hours + on-call', 'select'), cols=2)
            + '<div class="s" style="color:var(--muted);font-size:11.5px">Commands as a way to send need command execution turned on by an administrator; tray and e-mail are built in.</div>')
    tp = card('Time period: Business + on-call', (
        '<div class="wk"><span></span>' + ''.join(f'<span>{h if h % 6 == 0 else ""}</span>' for h in range(24)) + ''.join(
            f'<span>{d}</span>' + ''.join(f'<i class="{"on" if (d not in ("Sat", "Sun") and 8 <= h < 18) else "on2" if d == "Sat" else ""}"></i>' for h in range(24))
            for d in ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']) + '</div>'
        '<div class="leg"><span><span style="color:var(--accent)">■</span> weekdays 08:00 to 18:00</span><span><span style="color:var(--c2)">■</span> Saturday all day</span></div>'
        '<div class="leg"><span>Exception: 25 Dec none</span><span>Excludes: Company holidays</span></div>'), 'calendar editor')
    esc = card('Escalation: nightly-backup', (
        '<div class="s" style="font-size:12px;color:var(--muted)">If a problem goes unanswered, tell more people.</div>'
        + fields(field('For', 'nightly-backup, Database hosts', 'select'), field('Tell', 'DBA lead', 'select'), field('During', '24x7', 'select'),
                 field('From notice', '3'), field('Up to notice', '6'), field('Repeat every', '20 minutes'), cols=3)
        + '<div class="row2">' + check('Critical', True) + check('Unknown', True) + check('Recovery', True) + '</div>'), 'HR-NAG-CFG-12')
    return pad(tabs, f'<div style="display:grid;grid-template-columns:250px 1fr;gap:12px">{left}<div style="display:flex;flex-direction:column;gap:6px">{form}</div></div>', f'<div class="cols2">{tp}{esc}</div>', gap=8)


M.screen('20-contacts-periods-escalations', 'Configure: contacts, time periods, escalations', 'Configure', G_conf(), contacts_work(), left=objnav('J. Okafor', open_=('Contacts', 'Time periods', 'Escalations')),
         menu='Configure', status=('Health Reporter · Configure', 'Contact J. Okafor · saved'),
         purpose='Contacts, time periods and escalations (HR-NAG-CFG-05, 06, 07, 12; NOT-02, 03): the object list with a contact form, a calendar-style time period editor and an escalation, linked to Project Manager on-call (decision 5 of section 11).')

# ======================================================================================================================
# PARITY SCREENS 21-34 (draft for owner review): rows the owner's review found missing from the first eleven screens
# ======================================================================================================================


def objnav_x(sel=None, open_=()):
    kids = {'Host groups': [('Database hosts', 'folder'), ('Web servers', 'folder'), ('Network gear', 'folder')],
            'Service groups': [('Backups', 'folder'), ('Database health', 'folder'), ('Capacity', 'folder')],
            'Commands': [('check_ping', 'folder'), ('check_disk_pct', 'folder'), ('notify-by-email', 'folder'), ('restart-backup-job', 'folder')],
            'Dependencies': [('PostgreSQL → replication lag', 'star'), ('r12-tor-sw → rack R12 hosts', 'star'), ('bk-nas-1 → nightly-backup', 'star')],
            'Hosts': [('db-host-3', 'server'), ('db-host-4', 'server'), ('db-host-9', 'server')],
            'Services': [('nightly-backup on db-host-3', 'db'), ('Disk /data on db-host-3', 'db'), ('PostgreSQL on db-host-4', 'db')]}
    cnt = {'Hosts': 40, 'Host groups': 6, 'Services': 178, 'Service groups': 3, 'Contacts': 9, 'Contact groups': 4, 'Time periods': 6,
           'Commands': 31, 'Templates': 12, 'Dependencies': 3, 'Escalations': 2}
    nodes = []
    for name, n in cnt.items():
        if name in open_:
            nodes.append((0, 'open', name, 'folder', n))
            nodes += [(1, 'leaf', k, ki, '') for k, ki in kids.get(name, [])]
        else:
            nodes.append((0, 'closed', name, 'folder', n))
    nodes.append((0, 'leaf', 'Engine settings', 'folder', ''))
    h = tree(nodes)
    if sel:
        h = tree_sel(h, sel)
    return drawer_head('o') + h


def gl(name, title=None):
    """glyph-only status mark for dense grids (shape, not colour; legend gives the words)"""
    cls, g = STATE[name]
    return f'<span class="st {cls}" title="{e(title or name)}"><b>{g}</b></span>'


def sub(t, h=''):
    return f'<div class="sec2">{e(t)}' + (f' <span style="text-transform:none;letter-spacing:0;font-weight:400">· {e(h)}</span>' if h else '') + '</div>'


def note(t):
    return f'<div class="s" style="color:var(--muted);font-size:12px">{e(t)}</div>'


def plan(text, extra=''):
    return f'<div class="callout"><b>What saving changes</b> · {text}{extra}</div>'


def xfer(avail, members, w=150):
    def col(title, items, on):
        rows = ''.join(f'<div style="padding:2px 8px;font-size:12.5px;border-bottom:1px solid var(--line)">{e(i)}</div>' for i in items)
        return (f'<div style="flex:1;min-width:0;border:1px solid var(--island-border);border-radius:8px;background:var(--island);overflow:hidden">'
                f'<div style="padding:3px 8px;font-size:11px;font-weight:700;color:var(--muted);background:var(--hover)">{e(title)}</div>{rows}</div>')
    mid = '<div style="display:flex;flex-direction:column;gap:4px;justify-content:center"><span class="hbtn">Add ▸</span><span class="hbtn">◂ Remove</span></div>'
    return f'<div style="display:flex;gap:6px;align-items:stretch">{col(f"Available hosts · {len(avail)} shown of 36", avail, 0)}{mid}{col(f"Members · {len(members)}", members, 1)}</div>'


G_rep = [G('Reports', [('Availability', 'chart')], [('Trends', 'pulse'), ('Alerts', 'bell')]),
         G('Display', [('Edit', 'gear')], [('Save', 'doc'), ('Share', 'user')]),
         G('Deliver', [('Schedule', 'clock')], [('Export', 'export'), ('Preview', 'mail')])]
G_eng = [G('Engine', [('Status', 'pulse')], [('Queue', 'clock'), ('Event log', 'doc')]),
         G('Run', [('Check config', 'check')], [('Pause', 'stop'), ('Resume', 'play')]),
         G('Settings', [('Settings', 'gear')], [('Retention', 'calendar')])]
REPTABS = ['Availability', 'Trends', 'Histogram', 'Alerts', 'Notices', 'Performance']

# ---------- 21 Groups ---------------------------------------------------------------------------------------------


def groups_work():
    head = (f'<div class="h1"><h2>Host group: Database hosts</h2>{tag("Saved · version 3")}<span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>')
    hl = card('Host groups · 6', gridx(['Group', 'Hosts', 'Now'], [0, 46, 104], [
        ['Database hosts', '4', S('CRITICAL', 'CRITICAL')], ['Web servers', '9', S('OK')], ['Network gear', '7', S('OK')],
        ['Backup targets', '3', S('UNKNOWN', 'UNKNOWN')], ['Toronto', '24', S('CRITICAL', 'CRITICAL')], ['Montreal', '16', S('FLAPPING')]], sel=0), np=True)
    sl = card('Service groups · 3', gridx(['Group', 'Services', 'Now'], [0, 62, 104], [
        ['Backups', '6', S('CRITICAL', 'CRITICAL')], ['Database health', '22', S('WARNING')], ['Capacity', '41', S('WARNING')]]), np=True)
    left = f'<div style="display:flex;flex-direction:column;gap:8px">{hl}{sl}</div>'
    form = (fields(field('Name', 'Database hosts'), field('Description', 'Machines that carry a database'), field('Also include groups', 'none', 'select', 'A group can contain groups'), cols=3)
            + sub('Members', 'pick from the list; nothing to type')
            + xfer(['db-host-9', 'db-host-10', 'web-02', 'web-07'], ['db-host-3', 'db-host-4', 'db-host-5', 'bk-nas-1'])
            + f'<div class="callout"><b>A group is not a place.</b> Groups are for notices, downtime, dependencies and reports. Sites and racks are in the Containment view.</div>')
    used = card('Where this group is used · 5 places', gridx(['Used by', 'What for'], [190, 0], [
        ['Contact group DBA on-call', 'Receives notices for these hosts'], ['Escalation nightly-backup', 'Applies to this group'],
        ['Report: availability', 'Default scope']]), np=True)
    svc = card('Service group: Backups · 6 services', gridx(['Host', 'Service', 'Now', 'Added by'], [90, 0, 112, 80], [
        ['db-host-3', 'nightly-backup', S('CRITICAL'), 'J. Okafor'], ['db-host-4', 'nightly-backup', S('OK'), 'J. Okafor'],
        ['bk-nas-1', 'Free space', S('NOT CHECKED', 'UNKNOWN'), 'import']])
               + f'<div class="row2" style="padding:5px 10px">{hb("Add services", "plug")}{hb("Remove selected", "stop")}</div>', 'HR-NAG-CFG-04', np=True)
    return pad(head, itabs(['Host groups 6', 'Service groups 3'], 0),
               f'<div style="display:grid;grid-template-columns:290px 1fr;gap:10px;align-items:start">{left}<div style="display:flex;flex-direction:column;gap:6px">{form}</div></div>',
               f'<div class="cols2" style="align-items:start">{used}{svc}</div>', plan('1 group, 4 memberships. No check, notice or state changes; reports and escalations pick the group up on the next engine reload.'), gap=7)


M.screen('21-configure-groups', 'Configure: host and service groups', 'Configure', G_conf(), groups_work(), left=objnav_x('Database hosts', open_=('Host groups', 'Service groups')), menu='Configure',
         status=('Health Reporter · Configure', 'Host group Database hosts · saved'),
         purpose='Group object lists and the group form (HR-NAG-CFG-02 host groups, CFG-04 service groups): membership by pick-list, groups kept distinct from places (HR-ORG-04), where each group is used, and a plan line before saving. Objects view of the drawer (decision 9).')

# ---------- 22 Group views ----------------------------------------------------------------------------------------


def group_views():
    tabs = ''
    opts = toolbar(chips('Host groups', 'Service groups', on=0), '<span class="chip a">All 6 groups</span>', '<span class="chip">Problems only</span>', '<span class="chip a">Overview</span><span class="chip a">Summary</span><span class="chip a">Grid</span>', search='Find a group or host')
    ov = card('Overview · each group with its hosts', (
        '<div class="cols2">'
        f'<div class="tpl"><b>Database hosts · {S("CRITICAL", "1 critical")}</b><small>db-host-3 {S("UP")} · 1 critical, 1 warning</small><small>db-host-4 {S("UP")} · db-host-5 {S("UP")} · all OK</small><small>bk-nas-1 {S("NOT CHECKED", "UNKNOWN")} · not yet checked</small></div>'
        f'<div class="tpl"><b>Montreal · {S("FLAPPING")}</b><small>db-host-9 {S("UP")} is flapping · db-host-10 {S("UP")} · all OK</small><small>m2-sw {S("UP")} · all OK</small></div></div>'), 'HR-NAG-VIEW-03', np=False)
    summ = card('Summary · counts per group', gridx(['Group', 'Hosts up', 'Down', 'Svc OK', 'Warn', 'Crit', 'Unknown'], [0, 76, 54, 72, 54, 54, 74], [
        ['Database hosts', '4', '0', '17', '1', '1', '1'], ['Web servers', '9', '0', '52', '0', '0', '1'], ['Network gear', '7', '0', '21', '0', '0', '0'],
        ['Backup targets', '2', '0', '5', '0', '0', '1'], ['Toronto', '24', '0', '121', '2', '1', '2'], ['Montreal (1 host flapping)', '15', '0', '52', '0', '0', '0']], num=(1, 2, 3, 4, 5, 6)), 'one row per group', np=True)
    svcs = ['Ping', 'Disk', 'PostgreSQL', 'Replic.', 'Memory', 'CPU', 'Backup']
    mat = [('db-host-3', ['UP', 'WARNING', 'OK', 'OK', 'OK', 'OK', 'CRITICAL']), ('db-host-4', ['UP', 'OK', 'OK', 'OK', 'OK', 'OK', 'OK']),
           ('db-host-5', ['UP', 'OK', 'OK', 'OK', 'OK', 'OK', 'OK']), ('bk-nas-1', ['NOT CHECKED', 'NOT CHECKED', None, None, 'NOT CHECKED', 'NOT CHECKED', None])]
    th = ''.join(f'<th>{e(s)}</th>' for s in svcs)
    body = ''.join('<tr><td><b>' + h + '</b></td>' + ''.join('<td style="text-align:center">' + (gl(v) if v else '<span style="color:var(--muted)">—</span>') + '</td>' for v in vs) + '</tr>' for h, vs in mat)
    grid = card('Grid · Database hosts × services', f'<div style="overflow:auto"><table class="grid tight"><thead><tr><th>Host</th>{th}</tr></thead><tbody>{body}</tbody></table></div>'
                '<div class="leg" style="padding:6px 10px"><span>✓ OK or up</span><span>▲ warning</span><span>✕ critical</span><span>? not yet checked</span><span>— service not on this host</span></div>', 'click a cell to open the service · groups are not places: drill by place in the drawer', np=True)
    return pad(opts, ov, summ, grid, gap=7)


M.screen('22-group-views', 'Status: group overview, summary and grid', 'Status', G_status(), group_views(), left=nav('db-host-3 · 1'), menu='Monitor',
         status=('Health Reporter · Status', 'Groups · 6 host groups · 3 service groups'),
         purpose='Group views (HR-NAG-VIEW-03): overview, summary and grid for host and service groups; status as glyph plus word, unknown shown as unknown, a service that does not exist on a host shown as a dash. Containment view of the drawer (status screen).')

# ---------- 23 Dependencies ---------------------------------------------------------------------------------------


def dep_work():
    head = f'<div class="h1"><h2>Dependency: PostgreSQL on db-host-4 → replication lag on db-host-3</h2>{tag("Saved · version 2")}<span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>'
    lst = card('Dependencies · 3', gridx(['Parent → child', 'Kind'], [0, 60], [
        [tx('PostgreSQL → Replication lag (db-host-3)', 270), 'Service'], [tx('r12-tor-sw → hosts in Rack R12', 270), 'Host'],
        [tx('bk-nas-1 → nightly-backup (db-host-3)', 270), 'Service']], sel=0), 'HR-NAG-CFG-11', np=True)
    form = ('<div class="callout" style="font-size:13px">When <b>PostgreSQL on db-host-4</b> is <b>critical or unknown</b>, hold back <b>checks</b> and <b>messages</b> for <b>Replication lag on db-host-3</b>.</div>'
            + fields(field('Parent: the thing that must work first', 'PostgreSQL on db-host-4', 'select'), field('Child: the thing that depends on it', 'Replication lag on db-host-3', 'select'), cols=2)
            + sub('The parent counts as failed when it is')
            + '<div class="row2">' + check('Warning', False) + check('Critical', True) + check('Unknown', True) + check('Down or unreachable (host)', False) + '</div>'
            + sub('What a failed parent holds back')
            + '<div class="row2">' + check('Checks of the child (it is not tested while the parent has failed)', False) + '</div><div class="row2">' + check('Messages about the child', True) + '</div>'
            + fields(field('Applies during', '24x7', 'select'), field('Also through the parent’s own dependencies', 'Yes', 'select'), cols=2))
    # effect table
    eff = card('What happens when the parent fails · simulated, nothing is changed', gridx(['If the parent is', 'Child state shown', 'Checks', 'Messages'], [220, 190, 110, 0], [
        [f'<span>{S("CRITICAL")} or {S("UNKNOWN")}</span>', tx('Keeps its last state', 180), 'still run', '<b>held back</b>, one note in the log'],
        [f'<span>{S("WARNING")} or {S("OK")}</span>', tx('As checked', 180), 'run', 'sent as usual']]), 'HR-NAG-NOT-04', np=True)
    svg_ = (DEFS + node(20, 4, 230, 36, 'bk-nas-1', 'host · not yet checked', stroke='var(--muted)') + node(20, 76, 230, 36, 'nightly-backup · db-host-3', 'child', stroke='var(--danger)')
            + edge(135, 40, 135, 76) + '<text x="145" y="62" font-size="10" fill="var(--muted)">holds back messages</text>' +
            node(335, 4, 230, 36, 'PostgreSQL · db-host-4', 'parent · OK', stroke='var(--ok)') + node(335, 76, 230, 36, 'Replication lag · db-host-3', 'child', stroke='var(--accent)')
            + edge(450, 40, 450, 76) + '<text x="460" y="62" font-size="10" fill="var(--muted)">holds back messages</text>' +
            node(650, 4, 230, 36, 'r12-tor-sw', 'host · OK', stroke='var(--ok)') + node(650, 76, 230, 36, 'Rack R12 hosts', 'children', stroke='var(--accent)')
            + edge(765, 40, 765, 76) + '<text x="775" y="62" font-size="10" fill="var(--muted)">holds back checks</text>')
    svg_ = svg_.replace('<text ', '<text stroke="none" ')
    dv = card('Dependency view · who waits for whom', canvas(svg_, w=900, h=124, height=112), 'host parents are set on the host form', np=True)
    note_ = ('<div class="callout w"><b>Parents are not dependencies.</b> A down parent host (host form) makes children UNREACHABLE. A dependency leaves the child’s state and only holds back checks or messages.</div>')
    return pad(head, f'<div style="display:grid;grid-template-columns:330px 1fr;gap:10px;align-items:start">{lst}<div style="display:flex;flex-direction:column;gap:6px">{form}</div></div>', eff, dv, note_,
               plan('1 dependency. Nothing is tested again by saving. The engine reloads it at the next scheduled configuration load.'), gap=7)


M.screen('23-configure-dependencies', 'Configure: dependencies', 'Configure', G_conf(), dep_work(), left=objnav_x('PostgreSQL → replication lag', open_=('Dependencies',)), menu='Configure',
         status=('Health Reporter · Configure', 'Dependency · saved'),
         purpose='Host and service dependencies (HR-NAG-CFG-11, NOT-04, CHK-05): the rule in a plain sentence, what a failed parent holds back (checks or messages), a simulated effect table and the dependency view; distinguishes parents (UNREACHABLE) from dependencies.')

# ---------- 24 Commands and macros --------------------------------------------------------------------------------


def cmd_work():
    head = f'<div class="h1"><h2>Command: check_disk_pct</h2>{tag("Check command")}{tag("Plugin: monitoring-plugins", "")}<span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>'
    lst = card('Commands · 31', gridx(['Command', 'Kind', 'Runs'], [0, 62, 70], [
        ['check_ping', 'Check', 'plugin'], ['check_disk_pct', 'Check', 'plugin'], ['Database: backup age', 'Check', 'built in'], ['notify-by-email', 'Notify', 'built in'],
        ['notify-by-sms', 'Notify', 'plugin'], ['restart-backup-job', 'Handler', 'plugin'], ['22 more …', '', '']], sel=1), 'HR-NAG-CFG-08', np=True)
    gate = ('<div class="callout w"><b>Command execution is off</b> (administrator, Engine settings). Defining a command needs the <b>Define commands</b> permission; you have it. Built-in checks still run.</div>')
    form = (sub('Kind and program')
            + fields(field('Name', 'check_disk_pct'), field('Used as', 'Check command', 'select'), field('Program', 'check_disk', 'select', 'From /usr/lib/monitoring-plugins only'), cols=3)
            + sub('Arguments', 'each is a named field, so a service using this command shows named boxes, not a text line')
            + gridx(['Position', 'Name shown on the service', 'Kind', 'Default', 'Needed'], [58, 0, 80, 72, 60], [
                ['1', 'Warn when free space is below', 'Percent', '15 %', 'yes'], ['2', 'Critical when free space is below', 'Percent', '10 %', 'yes'], ['3', 'Mount point', 'Text', '/', 'yes'], ['4', 'Ignore file system types', 'List', 'tmpfs', 'no']])
            + f'<div class="row2">{hb("Add argument", "doc")}</div>')
    mac = card('Values it can use (macros)', (
        '<div class="row2">' + chips('Host', 'Service', 'Contact', 'Time', 'Your own', 'Protected', on=0) + '</div>'
        + gridx(['Macro', 'Plain name', 'Example now'], [130, 0, 130], [
            ['$HOSTNAME$', 'Host name', 'db-host-3'], ['$HOSTADDRESS$', 'Host address', '10.20.12.33'],
            ['$ARG1$ … $ARG4$', 'The four arguments', '15, 10, /data, tmpfs'], ['$USER1$', 'Plugin folder (protected)', '••••• not shown']])), 'HR-NAG-CFG-13', np=True)
    tryit = card('Try it · expand with a host', (
        '<div class="row2">' + field('On host', 'db-host-3', 'select')
        + f'{hb("Show what would run", "play", "p")}{hb("Run once", "play")}</div>'
        '<div class="callout"><b>Would run</b> · check_disk with warning 15%, critical 10%, mount /data, ignoring tmpfs · values escaped for the shell · nothing was run</div>'
        '<div class="callout w"><b>Run once is unavailable:</b> command execution is off. Every run, once on, is logged.</div>'), 'dry run always available', np=False)
    return pad(head, gate, f'<div style="display:grid;grid-template-columns:260px 1fr;gap:10px;align-items:start">{lst}<div style="display:flex;flex-direction:column;gap:6px">{form}</div></div>', f'<div class="cols2" style="align-items:start">{mac}{tryit}</div>',
               plan('1 command, used by 41 services; they take the new argument names at the next load. The program is looked up in the plugin folder only.'), gap=7)


M.screen('24-configure-commands', 'Configure: commands and macros', 'Configure', G_conf(), cmd_work(), left=objnav_x('check_disk_pct', open_=('Commands',)), menu='Configure',
         status=('Health Reporter · Configure', 'Command check_disk_pct · saved'),
         purpose='Commands and macros (HR-NAG-CFG-08, 13; HR-D9): typed argument fields, macros as a pick list of named values, protected macros never shown, the command-definition permission, the execution-off notice and a try-it that shows what would run.')

# ---------- 25 Engine settings -----------------------------------------------------------------------------------


def f4(*items):
    return '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px 10px">' + ''.join(items) + '</div>'


def eng_settings():
    head = f'<div class="h1"><h2>Engine settings</h2>{tag("Saved · version 5")}<span class="sub">Whole engine · takes effect at the next load</span><span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>'
    sw = lambda label, text, on=False: f'<div class="fld"><label>{e(label)}</label><div style="padding-top:6px">{check(text, on)}</div></div>'
    s1 = sect('Checking', 'How long a check may take and how checks are spread out so the machine is not flooded.',
              f4(field('Service check timeout', '60 seconds'), field('Host check timeout', '30 seconds'), field('Plugin timeout', '60 seconds'), field('Checks at the same time', 'Studio decides', 'select'),
                 field('Spread first checks over', '5 minutes', 'select'), field('Collect results every', '10 seconds', 'select')))
    s2 = sect('Remembering', 'What is kept, and for how long (HR-D8).',
              f4(field('Full samples', '14 days'), field('Hourly summaries', '90 days'), field('Daily summaries', '2 years'), field('Event log', '90 days'),
                 sw('Keep state over a restart', 'On', True), field('Performance data', 'Kept for graphs', 'select')))
    s3 = sect('Stale results and flapping', 'A check that stops reporting is stale, never OK. Many state changes in a row become one flapping notice.',
              f4(sw('Check freshness', 'On', True), field('Extra wait before stale', '30 seconds'), field('Show a stale check as', 'UNKNOWN (not heard)', 'select'), sw('Detect flapping', 'On', True),
                 field('Hosts start / stop at', '30% / 15% changes'), field('Services start / stop at', '30% / 15% changes'), field('Looks back over', '21 checks')))
    s5 = sect('Commands and outward effects', 'Everything that can run a program or leave this machine. Off until an administrator turns it on.',
              f4(sw('Allow commands to run', 'Off: administrator only'), field('Plugin folders', '/usr/lib/monitoring-plugins +1', 'select'), sw('Event handlers', 'Off'),
                 sw('Hand each result to a command', 'Off'), sw('Passive results listener', 'Off'), sw('Log every command run', 'Always on', True)))
    unm = card('Nagios options Studio does not use · 9 listed', gridx(['Option', 'Why not used'], [250, 0], [
        ['use_large_installation_tweaks, p1_file', 'Obsolete or Nagios internals with no equivalent'], ['check_result_path, temp_path, lock_file', 'Studio keeps results in its own store; not a daemon'],
        ['command_file, check_external_commands', 'Action interface instead; command-file question is open (owner)']]),
        'listed at import, never silently dropped', np=True)
    return pad(head, f'<div style="display:flex;flex-direction:column">{s1}{s2}{s3}{s5}</div>', unm, gap=3)


M.screen('25-engine-settings', 'Engine settings', 'Engine', G_eng, eng_settings(), left=objnav_x('Engine settings'), menu='Monitor',
         status=('Health Reporter · Engine', 'Settings · saved'),
         purpose='Engine settings form (HR-NAG-CFG-14; CHK-03, 11; CHK-06 freshness; CHK-09; HR-D8, D9): the main-configuration options grouped and explained in plain language, outward effects all off by default, and the unmapped or obsolete options listed with reasons. Reached from the Engine surface (screen 19).')

# ---------- 26 Event handlers ------------------------------------------------------------------------------------


def evh_work():
    head = f'<div class="h1"><h2>Event handler: nightly-backup on db-host-3</h2>{S("NOT CHECKED", "NOT ACTIVE")}<span class="sub">Draft · awaiting review</span><span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save draft", "check", "p")}</div>'
    gate = ('<div class="callout b"><b>Nothing runs yet.</b> A handler runs only when (1) command execution is on, (2) the handler switch is on and (3) the command definition is approved. '
            'Today: execution <b>off</b>, handlers <b>off</b>, definition <b>draft</b>.</div>')
    when = (sub('When', 'the state change that starts it')
            + '<div class="row2">' + check('Warning', False) + check('Critical', True) + check('Unknown', False) + check('Recovery', False) + '</div>'
            + '<div class="row2">' + radio('Confirmed state only (hard)', True) + radio('Also first failed check (soft)', False) + '</div>'
            + fields(field('Not more often than', 'once per 60 minutes', 'select'), field('Skip while in downtime', 'Yes', 'select'), cols=2))
    what = (sub('What it runs', 'a reviewed command, never typed here')
            + fields(field('Command', 'restart-backup-job', 'select'), field('Wait at most', '120 seconds'), field('Argument: Job name', 'orders-nightly'), field('Argument: Only if host is', 'UP', 'select'), cols=2)
            + gridx(['Definition', 'Ver.', 'Review', 'By'], [130, 36, 106, 0], [
                ['restart-backup-job', '2', S('NOT CHECKED', 'DRAFT'), 'J. Okafor (defined)'], ['restart-backup-job', '1', S('OK', 'APPROVED'), 'Admin (14 Nov)']]))
    state_vals = card('Values handed to it', props([('State', 'CRITICAL · HARD · attempt 3 of 3'), ('Host', 'db-host-3'), ('Output', 'Backup 30 h old')]), 'HR-NAG-EVT-02', np=True)
    scope = card('Scope', props([('This object', 'nightly-backup on db-host-3'), ('Also', 'Backups (service group): 6 services'), ('Global handler', 'none set')]), 'HR-NAG-EVT-01', np=True)
    log = card('Result log · every attempt, including the ones that did not run', gridx(['When', 'Object', 'Change', 'Result'], [96, 190, 150, 0], [
        ['09:12 today', tx('nightly-backup on db-host-3', 180), 'OK → CRITICAL hard', f'<span>{S("UNKNOWN", "NOT RUN")} execution is off</span>'],
        ['03:14 today', tx('Disk /data on db-host-3', 180), 'OK → WARNING soft', f'<span>{S("UNKNOWN", "NOT RUN")} soft change, hard only</span>'],
        ['28 Nov 03:20', tx('nightly-backup on db-host-4', 180), 'OK → CRITICAL hard', f'<span>{S("OK", "RAN")} exit 0 · 4.2 s · v1 approved</span>']]), 'kept with the event log', np=True)
    return pad(head, gate, f'<div class="cols2" style="align-items:start"><div style="display:flex;flex-direction:column;gap:8px">{when}{scope}<div class="callout"><b>Where it runs:</b> on this Studio machine, as the Studio user, from the plugin folder /usr/lib/monitoring-plugins/handlers. Values are escaped for the shell.</div></div><div style="display:flex;flex-direction:column;gap:8px">{what}{state_vals}</div></div>', log,
               plan('1 handler draft. It cannot run until command version 2 is approved and execution is on.'), gap=6)


M.screen('26-event-handlers', 'Configure: event handlers', 'Configure', G_conf(), evh_work(), left=objnav_x('nightly-backup on db-host-3', open_=('Services',)), menu='Configure',
         status=('Health Reporter · Configure', 'Event handler · draft, not active'),
         purpose='Event handlers (HR-NAG-EVT-01, 02; HR-D9): attach a reviewed command to a service or host state change, soft or hard, what it receives and where it runs, three gates (execution, handler switch, reviewed definition) and a result log that also records runs that did not happen.')

# ---------- 27 Configuration viewer ------------------------------------------------------------------------------


def cfg_viewer():
    head = (f'<div class="h1"><h2>Configuration: nightly-backup on db-host-3</h2>{tag("Service")}{tag("Read only")}<span class="spacer"></span>{hb("Edit this service", "gear", "p")}{hb("Compare with template", "list")}</div>')
    chain = ('<div class="row2" style="flex-wrap:wrap;gap:6px">'
             '<span class="tpl on"><b>This service</b><small>4 values set here</small></span><span>◂</span><span class="tpl"><b>Database: backup age</b><small>template · 9 values</small></span><span>◂</span>'
             '<span class="tpl"><b>generic-service</b><small>template · 6 values</small></span><span>◂</span><span class="tpl"><b>Engine defaults</b><small>Engine settings</small></span></div>')
    def row(label, val, src, ov=False):
        return [label, f'<b>{e(val)}</b>' if ov else val, f'<span class="inh">{"set here" if ov else "◂ " + e(src)}</span>']
    rows = ['Checking',
            row('Check', 'Database: backup age (built in)', 'Database: backup age'), row('Warn when older than', '26 hours', '', True), row('Critical when older than', '30 hours', '', True),
            row('How often', 'every 10 minutes', 'Database: backup age'), row('Retry after', '2 minutes', 'generic-service'), row('Confirm after', '3 failed checks', 'Database: backup age'),
            row('Check during', '24x7', 'Database: backup age'),
            'Who is told',
            row('Contact groups', 'DBA on-call', 'Database: backup age'), row('Repeat every', '60 minutes', 'Database: backup age'), row('Escalation', 'nightly-backup: DBA lead', '', True),
            'Other',
            row('Flap detection', 'On · 30% / 15%', 'Engine defaults'), row('Custom: _RACK_UNIT', '22', '', True)]
    g = gridx(['Setting', 'Effective value', 'Comes from'], [170, 0, 190], rows)
    gc = card('Effective values · what the engine really uses', g, 'HR-NAG-VIEW-07, CFG-09', np=True)
    return pad(head, chain,
               toolbar(chips('All values', 'Set here only', 'Inherited only', on=0), search='Find a setting'), gc,
               '<div class="callout">This is a read-only view. To change a value, edit the service, or edit the template to change every service that uses it (3 services use Database: backup age). No configuration text is shown or edited here.</div>', gap=7)


def cfg_right():
    return ('<div class="sec">Used by and uses</div>' + props([('Uses', 'Database: backup age'), ('Used by', 'nothing (a service)'), ('Host', 'db-host-3'), ('Groups', 'Backups'), ('Dependencies', 'bk-nas-1 → this')])
            + '<div class="sec">Checks before use</div><div style="padding:4px 12px;font-size:12.5px;display:flex;flex-direction:column;gap:5px"><span>✓ Template chain complete</span><span>✓ Contact group has contacts</span><span>! Event handler not set</span></div>'
            + '<div class="sec">Version</div>' + props([('Saved', 'version 7 · 2 Dec 16:40'), ('By', 'J. Okafor'), ('Imported', 'no')]))


M.screen('27-configuration-viewer', 'Configuration viewer', 'Status', G_status(), cfg_viewer(), left=nav('nightly-backup ✕'), menu='Monitor', right_title='Relationships', right=cfg_right(),
         status=('Health Reporter · Configuration viewer', 'nightly-backup on db-host-3 · read only'),
         purpose='Configuration viewer (HR-NAG-VIEW-07, CFG-09): read-only effective configuration of one object, every value with its source (set here, template, engine default), plain-language setting names, no raw text. Opened from the Configuration tab of a status screen (see 11).')

# ---------- 28 Trends and histogram -----------------------------------------------------------------------------


def rep_chips(extra=()):
    return toolbar('<span class="chip a">Toronto POP · all levels</span>', '<span class="chip a">Last 7 days</span>', '<span class="chip">Report period 24x7</span>',
                   '<span class="chip">Scheduled downtime counts separately</span>', '<span class="chip a">Hard states only</span>', *extra)


def trends_hist():
    tabs = itabs(REPTABS, 1)
    ticks = '<div class="ticks"><span>26 Nov</span><span>28 Nov</span><span>30 Nov</span><span>2 Dec</span><span>3 Dec</span></div>'
    lab = lambda t: f'<span style="font-size:12px"><b>{e(t)}</b></span>'
    tr = card('Trends · state over time', (
        '<div style="display:grid;grid-template-columns:150px 1fr;gap:6px 10px;align-items:center">'
        f'{lab("db-host-3")}{tstrip([("o", 99), ("c", 1)])}'
        f'{lab("nightly-backup")}{tstrip([("o", 58), ("u", 2), ("o", 6), ("c", 4), ("o", 30)])}'
        f'{lab("Disk /data")}{tstrip([("o", 22), ("w", 6), ("o", 40), ("w", 12), ("o", 20)])}'
        f'{lab("web-07")}{tstrip([("o", 85), ("o", 10), ("o", 5)])}'
        f'{lab("bk-nas-1 (new)")}{tstrip([("u", 100)])}</div>'
        f'<div style="margin-left:160px">{ticks}</div>'
        '<div class="leg"><span>✓ OK or up</span><span>▲ warning (hatched)</span><span>✕ critical (solid red)</span><span>? unknown or not yet checked (grey)</span></div>'
        f'<div class="row2" style="font-size:12px"><span>Hover a bar for the time and the output. Selected:</span>{S("CRITICAL")}<span>nightly-backup, 30 Nov 03:14 to 30 Nov 07:02 (hard)</span></div>'), 'HR-NAG-REP-02')
    # histogram: alerts per day, stacked
    days = ['26 Nov', '27 Nov', '28 Nov', '29 Nov', '30 Nov', '1 Dec', '2 Dec', '3 Dec']
    data = [(1, 0), (0, 0), (2, 1), (0, 0), (3, 1), (1, 0), (2, 0), (1, 1)]  # (warning, critical)
    s = '<defs></defs>'
    s += '<line x1="40" y1="130" x2="600" y2="130" stroke="var(--muted)"/><line x1="40" y1="10" x2="40" y2="130" stroke="var(--muted)"/>'
    for i in range(4):
        y = 130 - i * 30
        s += f'<line x1="40" y1="{y}" x2="600" y2="{y}" stroke="var(--line)" stroke-dasharray="2 4"/><text stroke="none" x="34" y="{y+4}" text-anchor="end" font-size="10" fill="var(--muted)">{i*2}</text>'
    for i, (w, c) in enumerate(data):
        x = 56 + i * 68
        hw, hc = w * 15, c * 15
        s += f'<rect x="{x}" y="{130-hw}" width="38" height="{hw}" fill="#fcd34d" stroke="var(--warn)"/><rect x="{x}" y="{130-hw-hc}" width="38" height="{hc}" fill="var(--danger)"/>'
        s += f'<text stroke="none" x="{x+19}" y="146" text-anchor="middle" font-size="10" fill="var(--muted)">{days[i]}</text>'
        if w + c:
            s += f'<text stroke="none" x="{x+19}" y="{126-hw-hc}" text-anchor="middle" font-size="10" font-weight="700" fill="var(--fg)">{w+c}</text>'
    hist = card('Histogram of alerts · per day', canvas(s, w=620, h=152, height=170)
                + '<div class="leg"><span>▲ warning alerts (amber, lower)</span><span>✕ critical alerts (red, on top)</span><span>Total 17 alerts in 7 days · busiest day <b>30 Nov</b> (4) · busiest host <b>db-host-3</b> (6)</span></div>'
                + toolbar(chips('Per day', 'Per hour of day', 'Per weekday', on=0), '<span class="chip">Count: services and hosts</span>', '<span class="chip">Add soft states</span>'), 'HR-NAG-REP-03')
    return pad(tabs, rep_chips(), tr, hist, '<div class="callout">Both are Analytics displays over the monitoring history: the same options as the availability report, kept as chips; edit or schedule them in Analytics.</div>', gap=7)


M.screen('28-reports-trends-histogram', 'Reports: trends and histogram', 'Reports', G_rep, trends_hist(), left=nav('Toronto POP · 1'), menu='Reports',
         status=('Health Reporter · Reports', 'Trends and histogram · Toronto POP · last 7 days'),
         purpose='Trends and histogram of alerts (HR-NAG-REP-02, 03; HR-D12, decision 15): state-over-time bars with word and glyph legend, stacked alert counts per day, period, downtime handling and hard-states-only as option chips. Analytics displays.')

# ---------- 29 Alerts and notices -------------------------------------------------------------------------------


def alerts_notices():
    tabs = itabs(REPTABS, 3)
    summ = card('Alert summary · last 7 days', '<div class="leg" style="font-size:13px"><span><b>17</b> alerts</span><span>▲ <b>11</b> warning</span><span>✕ <b>6</b> critical</span><span>◇ <b>0</b> unreachable</span></div>'
                + gridx(['Top problem', 'Alerts', 'Latest'], [0, 60, 130], [[tx('db-host-3 · nightly-backup', 280, True), '6', 'today 09:12'], [tx('db-host-3 · Disk /data', 280, True), '4', 'today 08:20'], [tx('db-host-9 · host', 280, True), '3', 'today 03:14']], num=(1,)),
                'HR-NAG-REP-04', np=False)
    al = card('Alert history', gridx(['Time', 'Status', 'Object', 'Type', 'What'], [86, 108, 0, 52, 150], [
        ['today 09:12', S('CRITICAL'), tx('nightly-backup · db-host-3', 150), 'Hard', 'Backup 30 h old'], ['today 08:20', S('WARNING'), tx('Disk /data · db-host-3', 150), 'Hard', '88% used'],
        ['today 03:14', S('FLAPPING'), tx('db-host-9', 150), 'Hard', 'Changing state'],
        ['2 Dec 21:55', S('WARNING'), tx('Replication lag · db-host-3', 150), 'Hard', 'Behind 41 s']]), np=True)
    nt = card('Notification history · who was told', gridx(['Time', 'About', 'Told', 'By', 'Result'], [86, 0, 100, 96, 130], [
        ['today 09:12', tx('nightly-backup CRITICAL', 150), 'DBA on-call', 'tray, e-mail', S('OK', 'DELIVERED')],
        ['today 09:12', tx('nightly-backup CRITICAL', 150), 'J. Okafor', 'e-mail', S('CRITICAL', 'FAILED')],
        ['today 03:14', tx('db-host-9 FLAPPING', 150), 'Infra team', 'tray', S('OK', 'DELIVERED')],
        ['2 Dec 21:55', tx('Replication lag WARNING', 150), '—', '—', S('UNKNOWN', 'HELD BACK')]], sel=None), 'HR-NAG-REP-05, NOT-05', np=True)
    why = ('<div class="callout"><b>Held back, 2 Dec 21:55:</b> Replication lag WARNING was not sent: the dependency on PostgreSQL on db-host-4 held messages back. '
           '<b>Failed, 09:12:</b> J. Okafor’s e-mail was refused by the mail server (“mailbox full”); the tray notice reached the DBA on-call.</div>')
    return pad(tabs, rep_chips(['<span class="chip">All objects</span>']), summ, al, nt, why, gap=7)


M.screen('29-reports-alerts-notices', 'Reports: alerts and notifications', 'Reports', G_rep, alerts_notices(), left=nav('Toronto POP · 1'), menu='Reports',
         status=('Health Reporter · Reports', 'Alerts and notices · Toronto POP · last 7 days'),
         purpose='Alert history and summary, and notification history (HR-NAG-REP-04, 05; NOT-05): counts, top problems, who was told and by what, and why a message was held back or failed. Analytics displays and lists with the same option chips.')

# ---------- 30 Performance graphs ------------------------------------------------------------------------------


def perf_work():
    tabs = itabs(REPTABS, 5)
    opts = toolbar(chips('Disk /data', 'PostgreSQL latency', 'CPU load', on=0), '<span class="chip a">db-host-3</span>', '<span class="chip a">Last 7 days</span>', '<span class="chip">Hourly summaries</span>', '<span class="chip">Show limits</span>')
    pts = [46, 47, 47, 48, 50, 51, 52, 56, 60, 63, 66, 70, 72, 74, 77, 79, 81, 84, 87, 88, 88, 89]
    x0, w, y0, hh = 50, 540, 190, 160
    xs = [x0 + i * w / (len(pts) - 1) for i in range(len(pts))]
    ys = [y0 - (p - 40) * hh / 60 for p in pts]
    s = '<line x1="50" y1="190" x2="590" y2="190" stroke="var(--muted)"/><line x1="50" y1="30" x2="50" y2="190" stroke="var(--muted)"/>'
    for v in (40, 60, 80, 100):
        y = y0 - (v - 40) * hh / 60
        s += f'<line x1="50" y1="{y}" x2="590" y2="{y}" stroke="var(--line)" stroke-dasharray="2 4"/><text stroke="none" x="44" y="{y+4}" text-anchor="end" font-size="10" fill="var(--muted)">{v}%</text>'
    yw, yc = y0 - (85 - 40) * hh / 60, y0 - (92 - 40) * hh / 60
    s += (f'<line x1="50" y1="{yw}" x2="590" y2="{yw}" stroke="var(--warn)" stroke-width="1.5" stroke-dasharray="6 3"/><text stroke="none" x="56" y="{yw+12}" font-size="10" fill="var(--fg)">warning at 85%</text>'
          f'<line x1="50" y1="{yc}" x2="590" y2="{yc}" stroke="var(--danger)" stroke-width="1.5" stroke-dasharray="2 3"/><text stroke="none" x="56" y="{yc-4}" font-size="10" fill="var(--fg)">critical at 92%</text>')
    s += '<polyline fill="none" stroke="var(--accent)" stroke-width="2.2" points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in zip(xs, ys)) + '"/>'
    s += f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="4" fill="var(--accent)"/><text stroke="none" x="{xs[-1]+8:.1f}" y="{ys[-1]+4:.1f}" font-size="10.5" font-weight="700" fill="var(--fg)">88%</text>'
    for i, t in enumerate(['26 Nov', '28 Nov', '30 Nov', '2 Dec', '3 Dec']):
        s += f'<text stroke="none" x="{50 + i*135}" y="206" text-anchor="middle" font-size="10" fill="var(--muted)">{t}</text>'
    chart = card('Disk /data on db-host-3 · space used', canvas(s, w=620, h=216, height=250)
                 + '<div class="leg"><span><b style="color:var(--accent)">━</b> used %</span><span>╌ warning limit</span><span>┈ critical limit</span><span>Full samples last 14 days; older shown as hourly averages</span></div>', 'HR-NAG-REP-07, CHK-07')
    stats = card('Figures from the performance data', gridx(['Value', 'Now', 'Least', 'Most', 'Unit', 'Limits (warn / crit)'], [110, 56, 56, 56, 52, 0], [
        ['Space used', '88', '46', '89', '%', '85 / 92'], ['Space free', '41', '40', '121', 'GB', '—'], ['Inodes used', '12', '11', '12', '%', '— / —']], num=(1, 2, 3)), np=True)
    note_ = ('<div class="callout">Performance graphs are Analytics displays over the hourly and daily summaries; values are parsed from the plugin’s performance data after the “|” (units, limits, minimum and maximum). '
             'A gap in the line means the check did not report; it is not drawn as a value.</div>')
    return pad(tabs, opts, chart, stats, note_, gap=7)


M.screen('30-reports-performance', 'Reports: performance graph', 'Reports', G_rep, perf_work(), left=nav('db-host-3 · 1'), menu='Reports',
         status=('Health Reporter · Reports', 'Performance · Disk /data · last 7 days'),
         purpose='Performance graphs from performance data (HR-NAG-REP-07, CHK-07): a value over time with its warning and critical limits drawn and labelled, units, least and most, and rollup resolution; gaps are gaps. Analytics display.')

# ---------- 31 Event log ---------------------------------------------------------------------------------------


def evlog():
    head = f'<div class="h1"><h2>Event log</h2><span class="sub">Everything the engine did and decided · kept 90 days</span><span class="spacer"></span>{hb("Download as text", "export")}</div>'
    tb = toolbar(chips('All', 'Alerts', 'Notices', 'Checks', 'Commands', 'Engine', on=0), '<span class="chip a">Today</span>', search='Find in the log')
    rows = [
        ['09:21:06', 'Check', tx('Forced check of db-host-3: UP', 400), 'J. Okafor'], ['09:12:41', 'Notice', tx('Sent to DBA on-call (tray, e-mail); e-mail to J. Okafor refused', 420), 'engine'],
        ['09:12:40', 'Alert', tx('nightly-backup on db-host-3 is CRITICAL (hard, attempt 3 of 3)', 420), 'engine'], ['09:10:00', 'Alert', tx('nightly-backup on db-host-3 is CRITICAL (soft, 2 of 3)', 420), 'engine'],
        ['08:55:02', 'Engine', tx('Configuration loaded; 218 checks scheduled', 420), 'engine'], ['08:20:11', 'Alert', tx('Disk /data on db-host-3 is WARNING (hard)', 420), 'engine'],
        ['07:40:03', 'Alert', tx('db-host-9 recovered (UP, soft to hard)', 420), 'engine'], ['03:14:09', 'Command', tx('Event handler restart-backup-job not run: execution is off', 420), 'engine'],
        ['03:14:08', 'Alert', tx('db-host-9 started flapping (34% over 21 checks)', 420), 'engine'], ['02:00:00', 'Notice', tx('Held back: Replication lag WARNING (dependency on PostgreSQL, db-host-4)', 420), 'engine'],
        ['00:10:00', 'Engine', tx('History tidy-up finished: 412 MB kept', 420), 'engine']]
    g = gridx(['Time', 'Kind', 'What happened', 'By'], [78, 84, 0, 84], rows, sel=1)
    sel = card('Selected: 09:12:41 · notice', props([('About', 'nightly-backup on db-host-3, CRITICAL'), ('Told', 'DBA on-call · tray: delivered · e-mail: delivered'),
                                                     ('Also', 'J. Okafor · e-mail: refused by the mail server (mailbox full)'), ('Why now', 'Hard state reached; first notice after 5 minutes down; contact group DBA on-call'),
                                                     ('Not told', 'DBA leads: escalation starts at notice 3')]), 'HR-NAG-REP-06, NOT-05', np=True)
    return pad(head, tb, g, sel, '<div class="callout">Entries that a person caused (forced check, acknowledgement, downtime) name the person. Commands that ran or were refused are always listed (HR-D9).</div>', gap=7)


M.screen('31-engine-event-log', 'Engine: event log', 'Engine', G_eng, evlog(), left=nav(), menu='Monitor',
         status=('Health Reporter · Engine', 'Event log · today'),
         purpose='Event log in full (HR-NAG-REP-06, NOT-05): alerts, notices (including held back and failed), checks, commands that ran or did not, and engine events, filterable, with the reason for a selected entry. Extends the short log on screen 19.')

# ---------- 32 Control: per object -------------------------------------------------------------------------------


def per_obj():
    tabs = itabs(['Downtime 4', 'Comments 7', 'Acknowledgements 1', 'Per object 5'], 3)
    on = lambda: '<span class="tag ok">✓ on</span>'
    off = lambda: '<span class="tag">✕ off</span>'
    tb = toolbar(chips('Differs from global 5', 'All objects', on=0), '<span class="chip">Hosts and services</span>', search='Find an object')
    g = gridx(['Object', 'Checks', 'Notices', 'Flapping', 'Handler', 'Passive', 'Status now'], [0, 62, 62, 70, 62, 62, 144], [
        [tx('web-07', 120, True), on(), off(), on(), off(), off(), S('DOWNTIME')],
        [tx('Swap · app-22', 120, True), on(), off(), on(), off(), off(), S('ACKNOWLEDGED')],
        [tx('NTP · web-02', 120, True), off(), on(), on(), off(), off(), S('UNKNOWN', 'CHECKS OFF')],
        [tx('db-host-9', 120, True), on(), on(), off(), off(), off(), S('FLAPPING')],
        [tx('bk-nas-1 space', 120, True), off(), on(), on(), off(), on(), S('UNKNOWN', 'STALE')]], sel=2)
    detail = card('Selected: NTP offset on web-02', (
        '<div class="row2" style="gap:14px">' + check('Run checks on schedule', False) + check('Send notices', True) + check('Detect flapping', True) + check('Run the event handler', False) + check('Accept passive results', False) + '</div>'
        + fields(field('Reason', 'NTP service being replaced; back on 8 Dec'), field('Switch back on', '8 Dec 2026 09:00', 'select', 'Optional; otherwise it stays off until someone turns it on'), cols=2)
        + '<div class="callout w"><b>With checks off the service cannot be OK.</b> It shows as UNKNOWN “checks off” and is left out of availability as unknown time, not as up.</div>'
        + '<div class="row2">' + radio('This object only', True) + radio('Also its services (4)', False) + radio('Group Web servers', False) + f'{hb("Apply", "check", "p")}{hb("Back to global", "refresh")}</div>'), 'HR-NAG-CTL-04', np=False)
    who = card('Recent switch changes', gridx(['When', 'Who', 'What'], [84, 80, 0], [['2 Dec 14:10', 'A. Chen', 'NTP offset on web-02: checks off, back 8 Dec'], ['1 Dec 09:00', 'J. Okafor', 'db-host-9: flap detection off while the switch is replaced'], ['28 Nov', 'A. Chen', 'bk-nas-1 free space: passive on']]),
               'in the activity journal', np=True)
    return pad(tabs, tb, card('Per-object switches · 5 differ from the global setting', g, 'every switch says on or off', np=True), detail,
               plan('1 object’s switches, recorded in the activity journal with who and why. Global switches (right) are not changed.'), gap=7)


M.screen('32-control-per-object', 'Control: per-object switches', 'Control', G_ctl(), per_obj(), left=nav('web-02') if False else nav('Rack R12 · 1'), menu='Control',
         right_title='Global switches', right=control_right(), status=('Health Reporter · Control', '5 objects differ from the global switches'),
         purpose='Per-object enable and disable (HR-NAG-CTL-04): the Per object tab of Control; checks, notices, flap detection, event handler and passive results per host or service, with scope (object, its services, group), reason, optional switch-back time and what the status shows meanwhile.')

# ---------- 33 Passive intake ------------------------------------------------------------------------------------


def passive_work():
    head = f'<div class="h1"><h2>Passive results</h2>{S("NOT CHECKED", "LISTENER OFF")}<span class="sub">Other systems push results to Studio · off by default · one token per sender (HR-D14)</span></div>'
    lis = card('Listener', (
        '<div class="sw" style="padding:2px 0"><div>Accept passive results<small>Opens a network port; needs the administrator permission; recorded in the activity journal</small></div><span class="tgl">Off</span></div>'
        + fields(field('Listen on', '127.0.0.1 : 5667 (this machine only)', 'select'), field('Encryption', 'Required (certificate from the store)', 'select'), cols=2)), 'HR-NAG-CHK-06', np=False)
    snd = card('Senders · one token each', gridx(['Sender', 'Token', 'May report on', 'Last used', 'State'], [130, 100, 0, 100, 110], [
        ['Backup scheduler', 'sr-…c41f', tx('Backups group (6)', 140), '2 Dec 17:40', S('OK', 'ACTIVE')],
        ['NAS firmware job', 'sr-…09ae', tx('bk-nas-1 free space', 140), '2 Dec 17:36', S('OK', 'ACTIVE')],
        ['Old cron script', 'sr-…7720', tx('nothing, rotated out', 140), 'never', S('UNKNOWN', 'REVOKED')]], sel=0)
        + f'<div class="row2" style="padding:6px 10px">{hb("New sender", "user", "p")}{hb("Rotate token", "refresh")}{hb("Revoke", "stop", "d")}<span class="s" style="font-size:11.5px;color:var(--muted)">A token is shown once when made, then only its end.</span></div>', 'token per sender', np=True)
    arr = card('What arrived · the last traffic before the listener was switched off', gridx(['Time', 'Sender', 'About', 'Result', 'Accepted?'], [96, 130, 0, 110, 120], [
        ['2 Dec 17:40', 'Backup scheduler', tx('nightly-backup · db-host-4', 160), S('OK'), S('OK', 'ACCEPTED')],
        ['2 Dec 17:36', 'NAS firmware job', tx('bk-nas-1 free space', 160), S('WARNING'), S('OK', 'ACCEPTED')],
        ['2 Dec 17:22', '(unknown token)', tx('nightly-backup · db-host-3', 160), '—', S('CRITICAL', 'REFUSED')]]), 'refusals say why in the detail', np=True)
    fr = card('Freshness · passive services that stopped reporting', gridx(['Service', 'Expected every', 'Last result', 'Shown as'], [0, 110, 160, 250], [
        [tx('nightly-backup · db-host-4', 190), '24 h + 30 s', '2 Dec 17:40 (OK)', S('UNKNOWN', 'STALE · not heard since 17:40')],
        [tx('nightly-backup · db-host-5', 190), '24 h + 30 s', '2 Dec 17:05 (OK)', S('UNKNOWN', 'STALE · not heard since 17:05')],
        [tx('bk-nas-1 free space', 190), '1 h + 30 s', '2 Dec 17:36 (WARNING)', S('UNKNOWN', 'STALE · not heard since 17:36')]]), 'a stale result is never shown as OK', np=True)
    return pad(head, lis, snd, arr, fr, gap=7)


M.screen('33-passive-intake', 'Engine: passive results and senders', 'Engine', G_eng, passive_work(), left=nav(), menu='Monitor',
         status=('Health Reporter · Engine', 'Passive results · listener off · 2 senders active'),
         purpose='Passive intake (HR-NAG-CHK-06, HR-D14): listener off by default, one token per sender (shown once), which objects a sender may report on, what arrived and what was refused, and stale display: a check that stopped reporting shows “not heard since”, never OK.')

# ---------- 34 Export ---------------------------------------------------------------------------------------------


def export_work():
    w = wizard(['What to export', 'Check', 'Preview files', 'Write'], 2)
    kinds = card('What to export', gridx(['', 'Kind', 'Objects'], [30, 0, 70], [
        [check('', True), 'Hosts, host groups', '46'], [check('', True), 'Services, service groups', '181'], [check('', True), 'Contacts, contact groups', '13'],
        [check('', True), 'Time periods, templates', '18'], [check('', True), 'Commands', '31'], [check('', True), 'Dependencies, escalations', '5'], [check('', True), 'Engine settings (main file)', '1']], num=(2,)),
        'HR-NAG-IMP-03', np=True)
    opts = card('Options', fields(field('Scope', 'Everything', 'select'), field('Format', 'Nagios Core object files', 'select'),
                                  field('Files', 'one file per kind', 'select'), field('Write to', '…/nagios-export-2026-12-03', 'select'), cols=2)
                + '<div class="row2">' + check('Also write state retention', False) + '</div>', 'HR-NAG-IMP-04 optional')
    out = card('Files that will be written · 12', gridx(['File', 'Objects', 'Size'], [0, 120, 60], [
        ['nagios.cfg', '14 options', '3 KB'], ['resource.cfg', '4 (values empty)', '1 KB'], ['hosts.cfg, hostgroups.cfg', '46', '24 KB'], ['services.cfg, servicegroups.cfg', '175 of 181', '97 KB'],
        ['commands.cfg', '28 of 31', '9 KB'], ['contacts.cfg, timeperiods.cfg', '19', '7 KB'], ['templates, dependencies, escalations', '17', '6 KB']], num=(1, 2)), 'preview, nothing written yet', np=True)
    out_not = card('Not written, and why', gridx(['Item', 'Reason'], [210, 0], [
        ['6 built-in database services', 'No Nagios plugin exists (owner decision 6)'],
        ['3 built-in notification commands', 'Written by program name only'],
        ['Resource macro values', 'Protected: written empty'],
        ['Credentials, tokens, attachments', 'Never exported'],
        ['Containment (sites, racks)', 'Kept as custom field _PLACE']]), 'HR-NAG-IMP-02, section 10', np=True)
    chk = card('Read-back check · Studio read its own files again, no Nagios Core needed', gridx(['Kind', 'In Studio', 'Written', 'Read back', 'Same?'], [0, 90, 90, 90, 110], [
        ['Hosts and host groups', '46', '46', '46', S('OK', 'SAME')], ['Services and service groups (6 left out)', '181', '175', '175', S('OK', 'SAME')],
        ['Commands (3 left out)', '31', '28', '28', S('OK', 'SAME')]], num=(1, 2, 3)), 'round trip, HR section 12', np=True)
    foot = f'<div class="row2" style="border-top:1px solid var(--line);padding-top:8px">{hb("Back")}{hb("Save the report as text", "export")}<span class="spacer"></span>{hb("Write the files", "export", "p")}</div>'
    return w + pad(f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><div style="display:flex;flex-direction:column;gap:8px">{kinds}{opts}</div><div style="display:flex;flex-direction:column;gap:8px">{out}{out_not}</div></div>', chk, foot, gap=7)


M.screen('34-export-nagios', 'Export a Nagios configuration', 'Export', [
    G('Export', [('Choose kinds', 'folder')], [('Preview', 'list'), ('Report', 'doc')]),
    G('Check', [('Read back', 'check')], [('Compare', 'refresh')]),
    G('Exchange', [('Import', 'import')], [('Export state', 'clock')])], export_work(), left=None, menu='Configure',
    tib_tabs=[('Home', False), ('Export', True), ('View', False)], status=('Health Reporter · Export', 'Step 3 of 4 · 12 files · 9 objects not exported'),
    work_title='Export a Nagios configuration',
    purpose='Export (HR-NAG-IMP-03, 02, 04; CFG-15; section 10): choose kinds and scope, preview the files, see what is not written and why (secrets, built-in services, Studio-only data), read-back check. Own screen without drawer, like the import (decision 16).')

# ---------- notes --------------------------------------------------------------------------------------------------
M.status = "approved by the owner, 3 December 2026 (decisions 1 to 7 answered; 8 still open)"
M.notes = """
## Decisions (owner answers, 3 December 2026)

1. **One drawer with a switch.** The Monitor Navigator switches between *Containment* and *Objects*; configuration screens use Objects. **Decided.**
2. **Acknowledge offers an incident**, ticked by default for a CRITICAL or DOWN hard state, unticked for warnings, created only after Acknowledge is pressed. **Decided (yes).**
3. **Import continues past errors:** skipped objects are listed and can be re-imported. **Decided.**
4. **A flapping host counts as a warning** in roll-ups and Home figures; its Nagios state stays UP; wording "FLAPPING". **Decided (yes).**
5. **Rack downtime includes dependants** by default and offers a Project Manager window link. **Decided (yes).**
   **New requirement from this answer: attachments on items** (photos, documents of any kind and links; HR-ATT-01 to 07 in `docs/HEALTH_REPORTER.md`, shared capability in `docs/ATTACHMENTS.md`). The host detail has an Attachments tab and card, and a Handle > Attach control on every Status screen.
6. **Reports are Analytics displays with the Nagios options as chips.** **Decided.**
7. **The import wizard has no left drawer.** **Decided.**
8. **Still undecided (owner):** the Nagios *external command file*. The wizard reports the setting as "not imported, the action interface does the same jobs"; Control offers every action as a button.

The mockups are **approved** by the owner (3 December 2026).

## Gaps found in the specification

* **No drawer content for configuration objects** next to the containment tree (decision 1); the spec's section 3 and HR-ORG describe two different trees.
* **"Unhandled" is not defined** (not acknowledged, not in downtime, hard state, notifications enabled?). The Status list assumes the Nagios meaning; it should be written into HR-NAG-VIEW-02.
* **No list of statuses and their words and glyphs** (UP, DOWN, UNREACHABLE, OK, WARNING, CRITICAL, UNKNOWN, *not yet checked*, flapping, downtime, acknowledged). The screens use word plus glyph; the spec should fix them (UI_PATTERNS rule 8.5).
* **Acknowledge-to-incident fields** (title, severity, assignee from on-call, runbook link, when created) are not specified in HR section 4 or 7.
* **Permissions for Control actions** (who may acknowledge, schedule downtime, force a check, switch global features off) are not specified; only defining commands has a permission (HR-D9).
* **Per-object enable and disable** (HR-NAG-CTL-04) has no specified screen; the "Per object" tab is named but not drawn, and its storage (configuration or state) is not stated.
* **Report options** for HR-NAG-REP-01 (assumed initial and program-downtime states, soft states, report period, downtime counting) are not listed.
* **Time period editor**: exceptions, exclusions, time zone and daylight saving are not specified beyond "calendar-style".
* **Contact notification channels**: built-in tray and e-mail versus command delivery per contact is not specified as a form.
* **Import mapping of main-configuration options**: which `nagios.cfg` options are mapped to engine settings, skipped or obsolete is not listed, so the wizard's wording for skipped options is provisional.
* **Not drawn in this set** (parity rows still needing a screen): host and service groups (CFG-02, 04, 06) and group overview, summary and grid (VIEW-03), dependencies (CFG-11), commands and macros (CFG-08, 13), engine settings (CFG-14), event handlers (EVT-01), configuration viewer (VIEW-07), trends, histogram, alert and notification reports (REP-02 to 05, 07), export, passive intake and token senders (CHK-06, D14).
* **Stale data**: how a check that stopped reporting (freshness, HR-NAG-CHK-06) looks is not specified; the screens show only "not yet checked".
"""
M.notes += """
## Parity screens added (approved by the owner, 3 December 2026)

Screens `21` to `34` were added after the owner's review found Nagios parity rows without a screen. Screens `10` to `20` are unchanged. All are drawn from fixture data; decisions 1 to 9 are answered; the screens are approved by the owner (3 December 2026).

| Screen | Matrix rows |
| --- | --- |
| `21-configure-groups` | CFG-02, CFG-04 |
| `22-group-views` | VIEW-03 |
| `23-configure-dependencies` | CFG-11, NOT-04, CHK-05 |
| `24-configure-commands` | CFG-08, CFG-13, HR-D9 |
| `25-engine-settings` | CFG-14, CHK-03, CHK-11, CHK-09 |
| `26-event-handlers` | EVT-01, EVT-02 |
| `27-configuration-viewer` | VIEW-07, CFG-09 |
| `28-reports-trends-histogram` | REP-02, REP-03 |
| `29-reports-alerts-notices` | REP-04, REP-05, NOT-05 |
| `30-reports-performance` | REP-07, CHK-07 |
| `31-engine-event-log` | REP-06, NOT-05 |
| `32-control-per-object` | CTL-04 |
| `33-passive-intake` | CHK-06, HR-D14 |
| `34-export-nagios` | IMP-03, IMP-02, IMP-04 |

### Decisions (owner answers, 3 December 2026)

1. **Try it for a command when execution is off:** "Show what would run" always works; "Run once" stays disabled until an administrator turns execution on. **Decided (as drawn).**
2. **Event handlers need three gates:** command execution on, the handler switch on, and an approved command version; a changed command is a new draft until approved. **An administrator approves.** **Decided.**
3. **Dependencies are shown beside parents, not merged;** a parent makes children UNREACHABLE, a dependency only holds back checks or messages. **Decided (as drawn).**
4. **A passive check that stopped reporting** shows "UNKNOWN, STALE: not heard since <time>" and counts as unknown time in availability reports. **Decided.**
5. **Checks switched off on one object** show UNKNOWN "checks off", never OK, and count as unknown time. **Decided.**
6. **Export omits built-in database services with a note** (listed in the preview as not exported); containment is written as a custom field `_PLACE` (proposed). **Decided.**
7. **The passive listener is off in the fixture** (off by default, HR-D14). **Decided.**
8. **Export and Import have no left drawer.** **Decided.**
9. **The full event log is on the Engine surface** (screen 31); the short log stays on screen 19. **Decided.**

### New gaps found in the specification

* **Group views (VIEW-03):** the specification does not say whether a group summary counts a flapping host as up or as a warning (decision 12 applies to roll-ups; the summary here follows it) nor how service groups appear in the grid.
* **Dependencies:** execution-failure versus notification-failure criteria, inheritance through a chain and the dependency period are not described in section 5; the form assumes the Nagios meanings in plain words.
* **Command permission model:** only "Define commands" exists (HR-D9). Approving a changed definition, running a command once, and turning on event handlers need named permissions.
* **Event handler review state:** the "reviewed definition" requirement (this task) is not in HR-NAG-EVT-01; it needs a place in section 5.4 and in the command object (version, reviewer, date).
* **Engine settings:** which `nagios.cfg` options are mapped, kept, skipped or obsolete is still not listed (repeats an earlier gap); the unmapped list drawn is an example.
* **Freshness:** the unit of "expected every" for passive checks, the extra wait and what the state engine does at stale time (UNKNOWN, with or without a notice) are not specified.
* **Passive intake:** the wire format, TLS certificate source, port, rate limits and the mapping from a token to allowed objects are not specified (HR-D14 gives only off by default and a token per sender).
* **Per-object switches:** storage (configuration versus state), retention over restart and whether a switch-back time is allowed are not specified; the "Differs from global" filter is an assumption.
* **Reports:** the Nagios options for trends (assumed states, zoom), histogram (statistics, breakdown by hour or weekday, soft states) and alert summary (report type, top-N) are not listed; the chips show likely ones.
* **Export:** the file layout, handling of templates that use Studio-only fields, check commands for built-in services and the use of `_PLACE` are not specified in HR-NAG-IMP-03.
* **Attachments:** none of these screens carry attachments; HR-ATT places them on item detail and on rack or site, and the group form has no photo area (not in HR-ATT-01 beyond "host or service group"). Confirm whether a group may have attachments.
"""

if __name__ == '__main__':
    M.finish()
