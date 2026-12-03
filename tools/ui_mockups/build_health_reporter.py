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
STATE = {'OK': ('ok', '✓'), 'UP': ('ok', '✓'), 'WARNING': ('warn', '!'), 'CRITICAL': ('bad', '✕'), 'DOWN': ('bad', '✕'),
         'UNKNOWN': ('unk', '?'), 'UNREACHABLE': ('warn', '▲'), 'NOT CHECKED': ('unk', '…'), 'FLAPPING': ('warn', '≈'),
         'DOWNTIME': ('dt', '‖'), 'ACKNOWLEDGED': ('dt', '✔')}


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
             (5, 'leaf', 'nightly-backup ✕', 'db', ''), (5, 'leaf', 'Disk /data !', 'db', ''), (5, 'leaf', 'PostgreSQL ✓', 'db', ''),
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
    hosts = card('Hosts · 40', sbar(39, 1) + '<div class="leg"><span>✓ <b>39</b> up</span><span>✕ <b>0</b> down</span><span>▲ <b>0</b> unreachable</span><span>≈ <b>1</b> flapping</span></div>', 'all checked')
    svcs = card('Services · 178', sbar(173, 2, 1, 2) + '<div class="leg"><span>✓ <b>173</b> OK</span><span>! <b>2</b> warning</span><span>✕ <b>1</b> critical</span><span>? <b>2</b> unknown</span></div>', '2 not yet checked')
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
        '<div class="leg"><span>✓ OK</span><span>! warning (hatched)</span><span>✕ critical (solid red)</span><span>? unknown (grey)</span></div>'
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
                  f'</div><div class="row2" style="margin-top:8px;gap:10px">{hb("Attach", "photo")}<span class="sub">Photo, document or link. Never sent outside Robin unless you choose.</span></div></div>', 'photos, manuals, links', np=True)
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
    nodes = [('robin', 'Robin engine', 'ok', 'checks from here'), ('tor-edge', 'tor-edge-rtr', 'ok', 'Toronto POP'), ('mtl-edge', 'mtl-edge-rtr', 'ok', 'Montreal POP'),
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
                     fieldi('Check during', '24x7', 'linux-server', 'select'), field('Timeout', '10 seconds'), field('Result from', 'Robin checks', 'select'), cols=3))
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
        field('Database', 'PostgreSQL 16 · orders', 'select'), field('Backup source', 'Robin’s backup record', 'select'), fieldi('Restore drill', 'within 35 days', 'Database: backup age'),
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
    src = '<div class="s" style="color:var(--muted);font-size:12.5px">From <b>/etc/nagios/</b> · nagios.cfg, resource.cfg and 14 object files, read 09:20. Plus 2 settings. Nothing has been changed in Robin yet.</div>'
    rows = [
        [S('CRITICAL', 'ERROR'), 'hosts.cfg line 212 · host db-host-11', 'Its parent host “tor-sw-r14” is not defined in any of these files.', 'Not imported', hb('Pick a parent', 'server')],
        [S('CRITICAL', 'ERROR'), 'services.cfg line 88 · Oracle tablespaces', 'It uses the command “check_oracle_health”, which no file defines.', 'Not imported', hb('Pick a command', 'play')],
        [S('CRITICAL', 'ERROR'), 'contacts.cfg line 14 · contact ops-pager', 'It cannot be reached: no e-mail, no pager, no notification command.', 'Not imported', hb('Add an address', 'mail')],
        [S('WARNING', 'CHANGE'), 'services.cfg line 140 · Disk /data', 'The third argument of the check is empty. Robin uses the template’s default, 5% free.', 'Imported with 5% free', hb('Review', 'check')],
        [S('WARNING', 'CHANGE'), 'commands.cfg · 3 notification commands', 'Commands run only after an administrator turns command execution on. It is off now.', 'Imported, switched off', hb('Explain', 'shield')],
        [S('WARNING', 'SETTING'), 'resource.cfg · $USER1$, $USER3$', 'Resource macros are kept as protected values and never exported in clear.', 'Imported, protected', hb('Review', 'lock')],
        [S('WARNING', 'SETTING'), 'nagios.cfg · check_external_commands', 'Robin does not read the command file; its action interface does the same jobs.', 'Setting not imported', hb('Explain', 'book')]]
    g = gridx(['Result', 'Where', 'What is wrong, in plain words', 'What Robin does', ''], [105, 255, 0, 160, 150], rows, sel=0)
    left_k = gridx(['Kind', 'Read', 'As is', 'Changed', 'Not imported'], [0, 60, 60, 70, 100], [['Hosts', '40', '39', '0', '1'], ['Services', '178', '176', '1', '1'], ['Commands', '31', '28', '3', '0'], ['Contacts', '9', '8', '0', '1'], ['Contact groups', '4', '4', '0', '0']], num=(1, 2, 3, 4))
    right_k = gridx(['Kind', 'Read', 'As is', 'Changed', 'Not imported'], [0, 60, 60, 70, 100], [['Time periods', '6', '6', '0', '0'], ['Templates', '12', '12', '0', '0'], ['Host and service groups', '9', '9', '0', '0'], ['Dependencies', '3', '3', '0', '0'], ['Escalations', '2', '2', '0', '0']], num=(1, 2, 3, 4))
    ign = '<div class="s" style="color:var(--muted);font-size:12px">Also ignored as obsolete: use_large_installation_tweaks (Robin sizes itself) and 2 other options. All of it is in the downloadable report.</div>'
    foot = (f'<div class="row2" style="border-top:1px solid var(--line);padding-top:10px">{hb("Back")}{hb("Save the report as text", "export")}<span class="spacer"></span>'
            f'<span style="font-size:12px;color:var(--muted)">Continuing skips the 3 objects with errors; fix them and import again at any time.</span>{hb("Continue: review the changes", "check", "p")}</div>')
    return (w + pad(summary, src, f'<div class="cols2">{left_k}{right_k}</div>', toolbar(chips('All 7', 'Errors 3', 'Warnings 4', on=0), search='Filter findings'), g, ign, foot, gap=8))


M.screen('15-import-nagios', 'Import a Nagios configuration', 'Import', [
    G('Import', [('Choose files', 'folder')], [('Re-read', 'refresh'), ('Report', 'doc')]),
    G('Check', [('Check config', 'check')], [('Fix items', 'gear')]),
    G('Exchange', [('Export', 'export')], [('Import state', 'clock')])], import_work(), left=None, menu='Configure',
    tib_tabs=[('Home', False), ('Import', True), ('View', False)], status=('Health Reporter · Import', 'Step 3 of 5 · 3 errors · 4 changes'),
    work_title='Import a Nagios configuration',
    purpose='Import wizard on its own screen (HR-NAG-IMP-01, 02; CFG-15): the “check the configuration” result in plain language, what Robin does with each finding, nothing applied until review. The external command file setting is reported, not decided.')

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
    return (sw('Active host checks', 'Robin runs them on schedule', True) + sw('Active service checks', '', True) + sw('Passive results', 'Listener is off; needs a token per sender', False)
            + sw('Notifications', 'Everything that leaves Robin', True) + sw('Event handlers', 'Off until an administrator allows commands', False)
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
            + check('Keep the comment after Robin restarts (persistent)', True)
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
    proc = card('Process status', props([('Running since', 'Sun 22 Nov 05:12 · 11 days 4 h'), ('Process', 'Robin, resident · memory 214 MB'), ('Configuration', 'loaded 08:55 · no errors'),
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
    form = (f'<div class="h1"><h2>Contact: J. Okafor</h2><span class="sub">a Robin user</span><span class="spacer"></span>{hb("Revert", "refresh")}{hb("Save", "check", "p")}</div>'
            + sub('Who') + fields(field('Name', 'J. Okafor'), field('Robin user', 'j.okafor', 'select'), field('On-call rotation', 'DBA on-call', 'select'),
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

if __name__ == '__main__':
    M.finish()
