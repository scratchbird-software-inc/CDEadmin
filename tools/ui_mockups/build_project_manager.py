#!/usr/bin/env python3
"""Project Manager working screens (and the User dashboard 'Customise' screens).

    python3 tools/ui_mockups/build_project_manager.py

Writes docs/en_US/design_assets/project_manager/1x-*.{html,png} and docs/UI_PROJECT_MANAGER_SCREENS.md, then
docs/en_US/design_assets/user_dashboard/1x-*.{html,png} and docs/UI_USER_DASHBOARD_SCREENS.md.  Fixture data only,
consistent with the approved Home (docs/en_US/design_assets/project_manager/00-home.png).  Owning spec: docs/PROJECT_MANAGER.md.
"""
import datetime
import calendar
from parts import *   # noqa: F401,F403
import lib

# ---- icons (this file only) ----------------------------------------------------------------------------------
lib.ICONS.update({
    'link': '<path d="M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1"/>',
    'filter': '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
    'paste': '<rect x="6" y="5" width="12" height="16" rx="2"/><path d="M9 5V3h6v2M9 11h6M9 15h6"/>',
    'note': '<path d="M5 4h14v12l-5 5H5z"/><path d="M14 21v-5h5M8 9h8M8 13h4"/>',
    'flag': '<path d="M6 21V4M6 5h12l-2 4 2 4H6"/>',
    'list': '<path d="M8 6h13M8 12h13M8 18h13M3 6h.5M3 12h.5M3 18h.5"/>',
    'cols': '<rect x="3" y="4" width="18" height="16"/><path d="M9 4v16M15 4v16"/>',
    'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14"/>',
    'print': '<path d="M7 9V3h10v6M6 17H4v-7h16v7h-2M7 14h10v7H7z"/>',
    'undo': '<path d="M9 14L4 9l5-5M4 9h11a5 5 0 010 10h-3"/>',
    'eye': '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    'sort': '<path d="M7 4v16M3 16l4 4 4-4M17 20V4M13 8l4-4 4 4"/>',
    'pin': '<path d="M9 4h6l-1 6 4 4H6l4-4zM12 14v7"/>',
    'move': '<path d="M12 3v18M3 12h18M8 7l4-4 4 4M8 17l4 4 4-4M7 8l-4 4 4 4M17 8l4 4-4 4"/>',
})

CSS = """
.dense .grid{font-size:12px}.dense .grid th,.dense .grid td{padding:4px 7px}.dense .grid td{white-space:nowrap}
.grid td.wrap{white-space:normal}
.seg2{display:inline-flex;border:1px solid var(--island-border);border-radius:var(--ctl);overflow:hidden;font-size:12.5px}
.seg2 span{padding:4px 11px;border-right:1px solid var(--island-border)}.seg2 span:last-child{border:0}.seg2 span.on{background:var(--accent);color:#fff}
.st.unk{color:var(--muted);border-style:dashed}
.tag2{font-size:11px;border:1px solid var(--line);border-radius:4px;padding:0 6px;color:var(--muted);background:var(--hover)}
.cell-warn{color:var(--warn);font-weight:600}.cell-bad{color:var(--danger);font-weight:600}.cell-ok{color:var(--ok)}.cell-unk{color:var(--muted);font-style:italic}
.subtle{color:var(--muted);font-size:12px}
.panelh{display:flex;align-items:center;gap:8px;padding:6px 12px;border-bottom:1px solid var(--line);font-weight:600;font-size:12.5px;background:var(--drawer)}
.panelh .r{margin-left:auto;font-weight:400;color:var(--muted);font-size:12px}
.ro{display:inline-flex;gap:4px;align-items:center;font-size:11.5px;color:var(--muted);border:1px solid var(--line);border-radius:99px;padding:0 8px}
.ro svg{width:12px;height:12px}
.canvas text{stroke:none}
.kan2{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;padding:8px 12px}
.kan2 .col{background:var(--drawer);border:1px solid var(--line);border-radius:8px;padding:6px;display:flex;flex-direction:column;gap:5px;min-height:86px}
.kan2 .col>b{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.kan2 .tk{background:var(--island);border:1px solid var(--island-border);border-radius:6px;padding:5px 7px;font-size:12px;line-height:1.3}
.kan2 .tk i{font-style:normal;font-weight:700;display:block;font-size:11.5px}.kan2 .tk small{color:var(--muted)}
.kan2 .tk.stale{border-style:dashed}
.evt{display:grid;grid-template-columns:66px 18px 1fr auto;gap:8px;align-items:start;padding:4px 12px;border-bottom:1px solid var(--line);font-size:12.5px}
.evt .tm{color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap}.evt .sub{color:var(--muted);font-size:11.5px}
.gl{font-weight:700;text-align:center}.gl.ok{color:var(--ok)}.gl.warn{color:var(--warn)}.gl.bad{color:var(--danger)}.gl.unk{color:var(--muted)}.gl.inf{color:var(--accent)}
.src{font:11px/1.5 "Inter","Segoe UI",Arial,sans-serif;border:1px solid var(--line);border-radius:99px;padding:0 8px;color:var(--muted);white-space:nowrap;background:var(--hover)}
.src.person{border-color:#d97706;color:#92400e;background:#fff7e0}
:root[data-tone=dark] .src.person{background:#2b2610;color:#f3e3a0;border-color:#6b5a14}
.flow{display:flex;align-items:center;gap:0;padding:10px 12px}
.flow .s{flex:1;border:1px solid var(--island-border);border-radius:8px;padding:5px 8px;font-size:12px;background:var(--island)}
.flow .s b{display:block;font-size:12.5px}.flow .s small{color:var(--muted)}
.flow .s.done{border-color:var(--ok)}.flow .s.done b:before{content:"✓ ";color:var(--ok)}
.flow .s.now{border-color:var(--accent);background:var(--accent-soft)}
.flow .ar{padding:0 4px;color:var(--muted)}
.sheet{padding:0;font-family:Georgia,serif}
.page-sheet .src{font-family:"Inter","Segoe UI",Arial,sans-serif;margin-right:6px;color:#334155;background:#f1f5f9;border-color:#cbd5e1}
.page-sheet .src.person{color:#92400e;background:#fff7e0;border-color:#d97706}
:root[data-tone=dark] .page-sheet .src.person{color:#92400e;background:#fff7e0;border-color:#d97706}
.page-sheet .gen{border-left-style:solid}.page-sheet .edit{border-left-style:double;border-left-width:5px}
.page-sheet .ask{border:1.5px dashed #64748b;background:#fff;padding:3px 8px;margin:4px 0;color:#475569}
.page-sheet .ask .src{background:#e2e8f0}
.page-sheet h2{font-family:"Inter","Segoe UI",Arial,sans-serif;font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:#334155}
.page-sheet h1{font-family:"Inter","Segoe UI",Arial,sans-serif}
.legend{display:flex;gap:14px;font-size:12px;color:var(--muted);align-items:center;flex-wrap:wrap}
.step{display:flex;gap:10px;padding:6px 0;font-size:13px}.step .n{flex:none;width:22px;height:22px;border-radius:50%;background:var(--accent-soft);color:var(--accent);display:grid;place-items:center;font-weight:700;font-size:12px}
.doc{max-width:640px;margin:0 auto;padding:6px 18px 18px;display:flex;flex-direction:column;gap:8px}
.doc h1{font-size:19px;margin:6px 0 0}.doc h2{font-size:14px;margin:8px 0 0}
.doc p{margin:2px 0;line-height:1.5;font-size:13px}
.lnk{display:flex;gap:7px;align-items:center;padding:5px 12px;font-size:12.5px;border-bottom:1px solid var(--line)}
.lnk svg{width:14px;height:14px;color:var(--accent)}.lnk .w{margin-left:auto;color:var(--muted);font-size:11.5px;text-align:right}
.mcal{display:grid;grid-template-columns:repeat(7,1fr);border-top:1px solid var(--line);border-left:1px solid var(--line);font-size:11px}
.mcal .h{padding:3px 5px;color:var(--muted);font-weight:700;background:var(--drawer);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.mcal .c{min-height:58px;padding:2px 4px;border-right:1px solid var(--line);border-bottom:1px solid var(--line);display:flex;flex-direction:column;gap:1px;overflow:hidden}
.mcal .c.o{background:var(--drawer);color:var(--muted)}.mcal .c b{font-weight:600;font-size:11px}
.mcal .c.today{outline:2px solid var(--accent);outline-offset:-2px}.mcal .c.today b:after{content:" today";color:var(--accent);font-weight:400}
.mcal .e{font-size:10.5px;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-radius:3px;padding:0 3px;background:var(--hover)}
.mcal .e.w{background:rgba(180,83,9,.14)}.mcal .e.r{background:rgba(15,98,254,.14)}.mcal .e.x{background:rgba(220,38,38,.14)}
.oc{display:flex;align-items:center;gap:6px;padding:3px 12px;font-size:12px}
.oc .bar2{height:16px;border-radius:4px;display:flex;align-items:center;padding:0 7px;font-size:11px;white-space:nowrap}
.tgl{display:inline-block;width:30px;height:16px;border-radius:99px;background:var(--island-border);position:relative;vertical-align:middle}
.tgl:after{content:"";position:absolute;left:2px;top:2px;width:12px;height:12px;border-radius:50%;background:#fff}
.tgl.on{background:var(--accent)}.tgl.on:after{left:16px}
.rad{display:flex;gap:7px;align-items:flex-start;font-size:12.5px;padding:2px 0}.rad i{flex:none;width:14px;height:14px;border:1.5px solid var(--island-border);border-radius:50%;margin-top:1px;background:var(--island)}
.rad i.on{border-color:var(--accent);box-shadow:inset 0 0 0 3px var(--island);background:var(--accent)}.rad small{display:block;color:var(--muted);font-size:11.5px}
.grip{color:var(--muted);letter-spacing:-2px;font-size:13px}
.gal{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.gal .gc{border:1px solid var(--island-border);border-radius:9px;padding:8px 10px;display:flex;flex-direction:column;gap:3px;font-size:12px;background:var(--island)}
.gal .gc b{font-size:12.5px}.gal .gc.on{border-color:var(--accent);background:var(--accent-soft)}.gal .gc.off{opacity:.6;background:var(--drawer)}
.gal .gc .m{color:var(--muted);font-size:11.5px}
.banner{display:flex;gap:8px;align-items:center;padding:7px 12px;background:var(--accent-soft);border-bottom:1px solid var(--island-border);font-size:12.5px}
.banner svg{width:16px;height:16px;color:var(--accent)}
.banner.warn{background:rgba(180,83,9,.10)}.banner.warn svg{color:var(--warn)}
.note-box{border:1px solid var(--island-border);border-radius:8px;padding:8px 10px;font-size:12.5px;background:var(--drawer);margin:6px 12px}
.sparkc{display:inline-flex;gap:2px}.sparkc i{font-style:normal;width:12px;text-align:center;font-size:11px;font-weight:700}
.sparkc i.ok{color:var(--ok)}.sparkc i.bad{color:var(--danger)}.sparkc i.unk{color:var(--muted)}
.btnrow{display:flex;gap:8px;padding:8px 12px;flex-wrap:wrap}
"""
lib.CSS += CSS

GLYPH = {'ok': '✓', 'warn': '▲', 'bad': '✕', 'unk': '?', 'inf': '●'}


def sc(kind, text):
    """A status chip that is never colour-only: a glyph and a word."""
    return st(f'{GLYPH[kind]} {text}', kind if kind != 'inf' else '')


def cell(kind, text):
    return f'<span class="cell-{kind}">{e(GLYPH[kind] + " " if kind in ("warn", "bad", "unk") else "")}{e(text)}</span>'


def seg(*names, on=0):
    return '<div class="seg2">' + ''.join(f'<span class="{"on" if i == on else ""}">{e(n)}</span>' for i, n in enumerate(names)) + '</div>'


def ro(text='Read only'):
    return f'<span class="ro">{svg("lock")}{e(text)}</span>'


def lnk(icon, text, w=''):
    return f'<div class="lnk">{svg(icon)}<span>{e(text)}</span><span class="w">{e(w)}</span></div>'


def panelh(title, r=''):
    return f'<div class="panelh">{e(title)}<span class="r">{r if str(r).startswith("<") else e(r)}</span></div>'


def evt(tm, kind, text, src, sub='', person=False):
    s = f'<div class="sub">{e(sub)}</div>' if sub else ''
    return (f'<div class="evt"><span class="tm">{e(tm)}</span><span class="gl {kind}">{GLYPH[kind]}</span><div>{e(text)}{s}</div>'
            f'<span class="src{" person" if person else ""}">{e(src)}</span></div>')


def btnr(*items, primary=None):
    out = ''
    for i in items:
        out += f'<span class="b1">{e(i)}</span>'
    if primary:
        out += f'<span class="b2">{e(primary)}</span>'
    return f'<div class="btnrow">{out}</div>'


# ---- Work Navigator ------------------------------------------------------------------------------------------
SECTIONS = {
    'Work': ('doc', 14, ['My items', 'All open items', 'Linked tickets (Jira OPS)']),
    'Assets': ('db', 86, ['Databases', 'Servers', 'Certificates', 'Licences', 'Contracts', 'Systems checks']),
    'Incidents': ('user', 2, ['INC-15 Reports: slow', 'INC-14 nightly-backup', 'INC-13 nightly-backup', 'Handover log']),
    'Runbooks': ('doc', 9, ['Restore from backup', 'Renew a certificate', 'Free disk space on a host', 'Slow queries: first checks']),
}


def nav(section=None, sel=None, top=None):
    nodes = [(0, 'open', 'Projects', 'folder', 3), (1, 'open', 'Estate operations', 'folder', '')]
    for name, (kind, count, kids) in SECTIONS.items():
        if name == section:
            nodes.append((2, 'open', name, 'folder', count))
            for k in kids:
                nodes.append((3, 'sel' if k == sel else 'leaf', k, 'doc' if name != 'Assets' else 'db', ''))
        else:
            nodes.append((2, 'closed', name, 'folder', count))
    nodes += [(2, 'sel' if top == 'Milestones' else 'leaf', 'Milestones', 'folder', 3), (2, 'leaf', 'Releases', 'folder', 2),
              (1, 'closed', 'Billing migration', 'folder', ''), (1, 'closed', 'Security reviews', 'folder', ''),
              (0, 'sel' if top == 'Calendar' else 'leaf', 'Calendar', 'folder', ''), (0, 'closed', 'Linked trackers', 'folder', 1)]
    return '<div class="ntool"><span class="nt on"></span><span class="nt"></span></div><div class="crumb">All projects</div>' + tree(nodes)


MENUS = ['Work', 'Assets', 'Incidents', 'Edit', 'View', 'Applications', 'Window', 'Help']
M = Module('project_manager', 'Project Manager', menus=MENUS, dock=3, instance='Project Manager #1', left_title='Work Navigator')


# ===================================================================================================================
# 10  Work
# ===================================================================================================================
def work_screen():
    toolbar_ = ('<div class="tbar">' + chips('All open 14', 'Mine 6', 'Due this week 3', 'Overdue 1', on=0) +
                '<span class="spacer"></span><div class="search" style="min-width:110px">Search</div></div>')
    rows = [
        ['WI-18', 'Add a backup-failure alert for db-host-3', sc('warn', 'Open'), 'D. Calford', cell('bad', 'Tue 1 Dec · late'), '2'],
        ['WI-21', 'Add an alert for backup duration', sc('inf', 'In progress'), 'D. Calford', 'Fri 4 Dec', '5'],
        ['WI-22', 'Renew the api.example.com certificate', sc('unk', 'Open'), 'Priya', 'Mon 14 Dec', '3'],
        ['WI-23', 'Prepare the Release 2.4 deployment', sc('inf', 'In progress'), 'D. Calford', 'Wed 9 Dec', '3'],
        ['WI-24', 'Document the Orders restore test', sc('unk', 'Open'), 'Marcus', 'Mon 7 Dec', '2'],
        ['WI-19', 'Plan the PostgreSQL 13 upgrade on Reports', sc('unk', 'Open'), 'Marcus', 'Fri 18 Dec', '2'],
        ['WI-16', 'Review who can reach Billing', sc('unk', 'Open'), 'D. Calford', 'Fri 11 Dec', '1'],
        ['WI-25', 'Rotate the app_orders service password', sc('unk', 'Open'), 'Priya', 'Fri 18 Dec', '1'],
        ['WI-26', 'Test restore of Reports into a copy', sc('unk', 'Open'), 'Marcus', 'Mon 14 Dec', '2'],
        ['WI-27', 'Update the on-call runbook', sc('unk', 'Open'), 'D. Calford', 'Tue 22 Dec', '1'],
        ['WI-15', 'Drop expired audit_log partitions', sc('ok', 'Done'), 'Priya', 'Wed 2 Dec', '2'],
    ]
    grid = '<div class="dense">' + datagrid(['Key', 'Title', 'Status', 'Owner', 'Due'], [r[:5] for r in rows], sel=1) + '</div>'
    board_ = ('<div class="kan2">'
              '<div class="col"><b>To do</b><div class="tk"><i>OPS-415</i>Rotate API keys<br><small>Priya · as of 09:02</small></div><div class="tk stale"><i>OPS-408</i>Renew TLS certificates<br><small>Priya · ? stale, as of 08:10</small></div></div>'
              '<div class="col"><b>In progress</b><div class="tk"><i>OPS-412</i>Upgrade reporting server<br><small>Marcus · as of 09:02</small></div><div class="tk"><i>OPS-430</i>Review Reports indexes<br><small>Marcus · as of 09:02</small></div></div>'
              '<div class="col"><b>Blocked</b><div class="tk"><i>OPS-419</i>Fix nightly backup<br><small>Priya · as of 09:02</small></div></div>'
              '<div class="col"><b>Done</b><div class="tk"><i>OPS-401</i>Retire db-host-2<br><small>Marcus · as of 09:02</small></div></div></div>')
    stale = ('<div class="banner warn">' + svg('warn') + '<span>Jira did not answer for OPS-408; its last snapshot (08:10) is shown and marked stale. Other tickets are as of 09:02.</span></div>')
    work = (toolbar_ + '<div style="flex:none;overflow:auto">' + grid + '</div>' +
            panelh('Linked tickets: Jira, project OPS, Sprint 31', ro('Read only: changed in Jira, never here')) + stale + board_)
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">WI-21 Add an alert for backup duration</b><div>{sc("inf", "In progress")} <span class="tag2">Follow-up</span> <span class="tag2">backup</span></div></div>' +
             props([('Owner', 'D. Calford'), ('Due', 'Fri 4 Dec'), ('Created from', 'INC-14 report'), ('Description', 'Alert when the nightly backup runs longer than 45 minutes.')]) +
             sec('Links (5)') + lnk('warn', 'Incident INC-14', 'resolved') + lnk('git', 'Ticket OPS-419 Fix nightly backup', 'Blocked · as of 09:02') +
             lnk('plug', 'Connection Billing', 'MySQL 9.7 · connected') + lnk('server', 'Asset db-host-3', 'server') + lnk('bell', 'Alert nightly-backup failed', 'critical') +
             btnr('Add link') + sec('History') +
             '<div class="help">Today 08:12 · D. Calford set status In progress<br>Yesterday · created from the INC-14 draft report</div>')
    M.screen('10-work', 'Work', tab='Work', menu='Work', tabs=None, left=nav('Work', 'My items'), right_title='Selected item', right=right,
             groups=[G('Item', [('New item', 'new')], [('Edit', 'sign'), ('Delete', 'trash')]),
                     G('Links', [('Add link', 'link')], [('Link ticket', 'git'), ('Open in tracker', 'export')]),
                     G('View', [('List', 'list')], [('Calendar', 'calendar'), ('Linked board', 'cols')]),
                     G('Filter', [('Saved filters', 'filter')], [('Refresh tickets', 'refresh')])],
             work=work, work_title='Work: My items', status=('Project Manager · Work', '14 open items · 1 overdue', 'Jira OPS as of 09:02'),
             purpose='PM-WI-01 to PM-WI-04. The local work list with filters and saved views; the linked tracker tickets shown read only, on the board as Jira defines it, each with its "as of" time and a stale marker; the selected item with its links in the right drawer. No local boards or sprints.')


# ===================================================================================================================
# 11  Plan
# ===================================================================================================================
def plan_screen():
    d0 = datetime.date(2026, 11, 30)
    X0, X1 = 150, 890
    per = (X1 - X0) / 70

    def x(dt):
        return X0 + (dt - d0).days * per
    s = DEFS
    # axis
    for i in range(0, 10):
        dt = d0 + datetime.timedelta(days=7 * i)
        s += f'<line x1="{x(dt)}" y1="26" x2="{x(dt)}" y2="236" stroke="var(--line)"/><text x="{x(dt)+3}" y="18" font-size="10" fill="var(--muted)">{dt.strftime("%-d %b")}</text>'
    lanes = ['Billing migration', 'Reports upgrade', 'Releases', 'Windows']
    ys = [58, 102, 146, 192]
    for n, y in zip(lanes, ys):
        s += f'<text x="8" y="{y+4}" font-size="12" font-weight="600" fill="var(--fg)">{n}</text><line x1="{X0}" y1="{y}" x2="{X1}" y2="{y}" stroke="var(--island-border)" stroke-dasharray="2 4"/>'
    today = x(datetime.date(2026, 12, 3))
    s += f'<line x1="{today}" y1="22" x2="{today}" y2="236" stroke="var(--accent)" stroke-width="2"/><text x="{today+4}" y="232" font-size="10" fill="var(--accent)" font-weight="700">Today 3 Dec</text>'

    def dia(dt, y, label, done=False, dy=-12, anchor='middle', dx=0):
        cx = x(dt)
        fill = 'var(--ok)' if done else 'var(--island)'
        stroke = 'var(--ok)' if done else 'var(--accent)'
        return (f'<path d="M{cx} {y-8}l8 8-8 8-8-8z" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>'
                f'<text x="{cx+dx}" y="{y+dy}" text-anchor="{anchor}" font-size="10.5" fill="var(--fg)">{e(label)}</text>')

    def sq(dt, y, label, dy=-12, anchor='middle', dx=0):
        cx = x(dt)
        return (f'<rect x="{cx-7}" y="{y-7}" width="14" height="14" fill="var(--c4)" rx="2"/>'
                f'<text x="{cx+dx}" y="{y+dy}" text-anchor="{anchor}" font-size="10.5" fill="var(--fg)">{e(label)}</text>')

    def tri(dt, y, label, dy=-12, anchor='middle', dx=0):
        cx = x(dt)
        return (f'<path d="M{cx} {y-8}l8 14h-16z" fill="var(--warn)"/>'
                f'<text x="{cx+dx}" y="{y+dy}" text-anchor="{anchor}" font-size="10.5" fill="var(--fg)">{e(label)}</text>')
    D = datetime.date
    # lane 1 span
    s += f'<line x1="{x(D(2026,12,1))}" y1="58" x2="{x(D(2027,1,16))}" y2="58" stroke="var(--accent)" stroke-width="3" opacity=".5"/>'
    s += dia(D(2026, 12, 4), 58, 'Plan agreed (done)', True, dy=-13, anchor='start', dx=10) + dia(D(2026, 12, 18), 58, 'Rehearsal', dy=-13) + dia(D(2027, 1, 16), 58, 'Cutover', dy=-13)
    s += f'<line x1="{x(D(2026,12,7))}" y1="102" x2="{x(D(2027,1,29))}" y2="102" stroke="var(--accent)" stroke-width="3" opacity=".5"/>'
    s += dia(D(2026, 12, 14), 102, 'Test on a copy', dy=-13) + dia(D(2027, 1, 29), 102, 'Upgraded, before support ends 3 Feb', dy=-13, anchor='end', dx=16)
    s += sq(D(2026, 12, 9), 146, 'Release 2.4', dy=-12) + sq(D(2027, 1, 27), 146, 'Release 2.5 (planned)', dy=-12, anchor='end', dx=14)
    s += tri(D(2026, 12, 5), 192, 'Orders, Sat 02:00', dy=-12, anchor='start', dx=-14) + tri(D(2026, 12, 12), 192, 'Reports copy', dy=15, anchor='middle') + tri(D(2026, 12, 19), 192, 'Billing rehearsal', dy=-12, anchor='start', dx=-6)
    s += tri(D(2027, 1, 16), 192, 'Billing cutover', dy=-12, anchor='middle')
    legend = ('<div class="legend" style="padding:4px 12px 6px"><span>◆ Milestone (filled and "done" when finished)</span><span>■ Release</span><span>▲ Maintenance window</span>'
              '<span style="margin-left:auto">Weeks start Monday · local milestones only, tracker sprints stay in the tracker</span></div>')
    roadmap = panelh('Roadmap: milestones, releases and windows', 'Project: Estate operations · 30 Nov to 31 Jan') + canvas(s, 900, 244, height=244) + legend

    # calendar
    cal = calendar.Calendar(0)
    ev = {5: ('w', 'Orders'), 9: ('r', 'Release 2.4'), 12: ('w', 'Reports'), 15: ('x', 'api cert'), 19: ('w', 'Billing'), 31: ('x', 'Acme')}
    cells = ''.join(f'<div class="h">{d}</div>' for d in ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'])
    for wk in cal.monthdatescalendar(2026, 12):
        for dt in wk:
            o = dt.month != 12
            inner = f'<b>{dt.day}</b>'
            if not o and dt.day in ev:
                k, t = ev[dt.day]
                glyph = {'w': '▲ ', 'r': '■ ', 'x': '◆ '}[k]
                inner += f'<span class="e {k}">{e(glyph + t)}</span>'
            cells += f'<div class="c{" o" if o else ""}{" today" if dt == D(2026, 12, 3) else ""}">{inner}</div>'
    calh = panelh('Calendar: December 2026', '▲ window  ■ release  ◆ renewal or expiry') + f'<div class="mcal" style="margin:8px 12px">{cells}</div>'

    ms = datagrid(['Milestone', 'Due', 'Local items', 'State'], [
        ['Billing: plan agreed', '4 Dec', '3 of 3', sc('ok', 'Done')],
        ['Billing: rehearsal', '18 Dec', '2 of 5', sc('inf', 'In progress')],
        ['Billing: cutover', '16 Jan', '0 of 4', sc('unk', 'Not started')],
        ['Reports: test on a copy', '14 Dec', '1 of 2', sc('inf', 'In progress')]], num=(2,))
    oc = ('<div class="oc"><span style="width:56px">Priya</span><span class="bar2" style="background:var(--accent);color:#fff;width:210px">now until Fri 4 Dec 09:00</span></div>'
          '<div class="oc"><span style="width:56px">Marcus</span><span class="bar2" style="background:var(--hover);border:1px solid var(--island-border);width:190px;margin-left:0">Fri 4 to Fri 11 Dec</span></div>'
          '<div class="oc"><span style="width:56px">Priya</span><span class="bar2" style="background:var(--hover);border:1px solid var(--island-border);width:190px">Fri 11 to Fri 18 Dec</span></div>'
          '<div class="help">Rotation is kept on this computer. Paging out is not part of 0.4; the on-call name addresses attention items.</div>')
    side = ('<div class="dense">' + panelh('Milestones', 'local items only') + ms + '</div>' + panelh('On call', 'weekly, hands over Fridays 09:00') + oc)
    work = f'<div style="overflow:auto;flex:1;display:flex;flex-direction:column">{roadmap}<div style="display:grid;grid-template-columns:1.7fr 1fr;gap:0;border-top:1px solid var(--line)"><div style="border-right:1px solid var(--line)">{calh}</div><div>{side}</div></div></div>'
    M.screen('11-plan', 'Plan', tab='Plan', menu='Work', left=nav(None, None, top='Calendar'),
             groups=[G('Create', [('Milestone', 'flag')], [('Window', 'calendar'), ('Release', 'box')]),
                     G('On call', [('Rotation', 'user')], [('Handover log', 'book')]),
                     G('Show', [('Roadmap', 'chart')], [('Calendar', 'calendar'), ('Milestones', 'list')]),
                     G('Range', [('Today', 'clock')], [('Zoom in', 'grid'), ('Zoom out', 'grid')])],
             work=work, work_title='Plan: Estate operations', status=('Project Manager · Plan', 'On call now: Priya', 'Next window: Orders, Sat 02:00'),
             purpose='PM-WI-04, PM-WI-05, PM-SCH-01, PM-SCH-02. Milestones with progress of their local items, the roadmap chart of milestones, releases and windows, the window calendar (renewals and expiries included) and the on-call rotation. Full width: no right drawer.')


# ===================================================================================================================
# 12  Assets
# ===================================================================================================================
def assets_screen():
    toolbar_ = ('<div class="tbar">' + chips('All 86', 'Databases 24', 'Servers 31', 'Certificates 12', 'Licences 9', 'Contracts 10', on=0) + '<span class="chip">+ Type</span></div>'
                '<div class="tbar" style="padding:5px 12px"><span class="subtle">Saved view:</span><div class="in sel" style="border:1px solid var(--island-border);border-radius:7px;padding:3px 9px;min-width:150px;font-size:12px;display:flex">Dates that matter</div>'
                '<span class="subtle">Group by: none · Frozen: Name</span><span class="spacer"></span><div class="search" style="min-width:130px">Search assets</div></div>')
    rows = [
        ['api.example.com certificate', 'Certificate', 'Priya', cell('warn', '15 Dec · 12 d'), '', ''],
        ['www.example.com certificate', 'Certificate', 'Priya', '3 Mar 2027', '', ''],
        ['Orders · PostgreSQL 18.3', 'Database', 'Marcus', '', 'Nov 2030', cell('ok', 'Current')],
        ['Reports · PostgreSQL 13', 'Database', 'Marcus', '', cell('warn', '3 Feb · 62 d'), cell('warn', 'Ends soon')],
        ['Billing · MySQL 9.7', 'Database', 'Marcus', '', cell('unk', 'unknown'), cell('unk', 'unknown')],
        ['Frappe Books · SQLite 3.53', 'Database', 'D. Calford', '', 'no end date', cell('ok', 'Current')],
        ['db-host-3', 'Server', 'Priya', '', '30 Jun 2028', ''],
        ['db-host-4', 'Server', 'Priya', '', '30 Jun 2028', ''],
        ['Reporting licence', 'Licence', 'D. Calford', '28 Feb 2027', '', ''],
        ['Acme Hosting support', 'Contract', 'D. Calford', cell('warn', '31 Dec · 28 d'), '', ''],
        ['example.com domain', 'Domain', 'D. Calford', '9 Aug 2027', '', ''],
        ['Sales mart · DuckDB 1.4', 'Database', 'D. Calford', '', 'no end date', cell('ok', 'Current')],
        ['Inventory · MariaDB 11', 'Database', 'Marcus', '', cell('unk', 'unknown'), cell('unk', 'unknown')],
        ['Orders (staging) · PG 18.3', 'Database', 'Marcus', '', 'Nov 2030', cell('ok', 'Current')],
        ['db-host-1', 'Server', 'Priya', '', '31 Mar 2027', ''],
        ['db-host-2 (retired)', 'Server', 'Priya', '', '', ''],
        ['Monitoring licence', 'Licence', 'D. Calford', '14 Jan 2027', '', ''],
        ['Office network contract', 'Contract', 'D. Calford', '1 Apr 2027', '', ''],
    ]
    grid = '<div class="dense">' + datagrid(['Name', 'Type', 'Owner', 'Expires', 'Support ends', 'Currency'], rows, sel=0) + '</div>'
    foot = '<div class="help" style="border-top:1px solid var(--line)">18 of 86 assets shown · 3 need attention · 2 unknown · sorted by Expires · paste, fill down and multi-row edit work in any cell</div>'
    work = toolbar_ + '<div style="flex:1;overflow:auto">' + grid + '</div>' + foot
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">api.example.com certificate</b><div>{sc("warn", "Expires in 12 days")} <span class="tag2">Certificate</span></div></div>' +
             props([('Owner', 'Priya'), ('Expires', '15 Dec 2026 · reminder on'), ('Issuer', 'Example CA'), ('Host', 'db-host-3'), ('Auto-renew', 'No')]) +
             sec('Relationships') + lnk('server', 'Asset db-host-3', 'server') + lnk('git', 'Ticket OPS-408', 'To do · as of 08:10, stale') + lnk('book', 'Runbook: Renew a certificate', '') +
             lnk('doc', 'Work item WI-22', 'Open · due 14 Dec') + sec('Attachments') + lnk('doc', 'csr-2026.pem', '2 KB') +
             sec('History') + '<div class="help">Yesterday 16:40 · Priya changed Expires from 20 Dec to 15 Dec<br>2 Nov · D. Calford created the asset<br><span class="ro">Restore an earlier state</span></div>')
    M.screen('12-assets', 'Assets', tab='Assets', menu='Assets', left=nav('Assets', 'Certificates'), right_title='Selected asset', right=right,
             groups=[G('Asset', [('New asset', 'box')], [('Edit types', 'gear'), ('Delete', 'trash')]),
                     G('Spreadsheet', [('Import', 'import')], [('Export', 'export'), ('Paste', 'paste')]),
                     G('Edit', [('Bulk change', 'cols')], [('Fill down', 'sort'), ('History', 'undo')]),
                     G('Checks', [('Backup proof', 'shield')], [('Access review', 'lock'), ('Currency', 'check')])],
             work=work, work_title='Assets: Estate operations', status=('Project Manager · Assets', '86 assets · 3 need attention', 'Stored on this computer'),
             purpose='PM-AST-01 to PM-AST-10. The asset registry grid that replaces the spreadsheet: type chips, a saved view of the dates that matter (renewal, expiry, support end, version currency), the selected asset with relationships, attachments and history. Unknown is shown as unknown.')


# ===================================================================================================================
# 13  Import wizard
# ===================================================================================================================
def import_screen():
    steps = wizard(['File', 'Sheet and type', 'Map columns', 'Preview', 'Import'], 2)
    mp = datagrid(['Spreadsheet column', 'First values', 'Becomes', 'Kept as'], [
        ['Server', 'db-host-3, db-host-4', '<span class="in" style="padding:2px 8px">Name ▾</span>', 'Text'],
        ['Cert for', 'api.example.com, www.example.com', '<span class="in" style="padding:2px 8px">Name ▾</span>', 'Text'],
        ['Owner', 'Priya, Marcus', '<span class="in" style="padding:2px 8px">Owner ▾</span>', 'Person'],
        ['Cert expiry', '15/12/2026, 03/03/2027', '<span class="in" style="padding:2px 8px">Expires ▾</span> ' + sc('inf', 'expiry reminder'), 'Date'],
        ['Support until', '30/06/2028, TBC', '<span class="in" style="padding:2px 8px">Support ends ▾</span>', 'Date'],
        ['Cost centre', 'CC-210, CC-340', '<span class="in" style="padding:2px 8px">New field: Cost centre</span>', 'Text'],
        ['Notes', 'renew via portal', '<span class="in" style="padding:2px 8px">Notes ▾</span>', 'Text'],
        ['Scratch', '(empty)', '<span class="in cell-unk" style="padding:2px 8px">Do not import</span>', '-']])
    body = ('<div class="dense">' + mp + '</div>' + '<div class="note-box"><b>Dates:</b> day/month/year detected from 12 of 15 rows. Two values could not be read as dates (TBC, n/a); those rows are listed in the report and nothing is guessed.</div>'
            + panelh('First rows as they will be imported', 'the next step shows all 15') + '<div class="dense">' + datagrid(['Name', 'Owner', 'Expires', 'Support ends', 'Cost centre'], [
                ['db-host-3', 'Priya', '', '30 Jun 2028', 'CC-210'], ['db-host-4', 'Marcus', '', cell('unk', 'unreadable: TBC'), 'CC-340'],
                ['api.example.com', 'Priya', '15 Dec 2026', '', 'CC-210']]) + '</div>' + btnr('Back', primary='Next: preview'))
    work = steps + '<div style="flex:1;overflow:auto">' + toolbar(f'<b>estate-assets.xlsx</b>', '<span class="subtle">Sheet</span> <span class="chip a">Certs and domains</span> <span class="chip">Servers</span>') + body + '</div>'
    right = (sec('File') + props([('File', 'estate-assets.xlsx'), ('Sheet', 'Certs and domains'), ('Header', 'row 1'), ('Rows read', '15'), ('Asset type', 'Certificate (starter)')]) +
             sec('Checks so far') + lnk('check', '13 rows ready', '') + lnk('warn', '2 rows have an unreadable date', 'will be reported') + lnk('warn', '1 duplicate name: www.example.com', 'asks what to do') +
             lnk('check', 'Nothing is written until step 5', '') + sec('Afterwards') + '<div class="help">A report lists every row not imported and why. The import can be undone from the asset history. Export gives an equivalent file back.</div>')
    M.screen('13-import', 'Import assets', tab='Assets', menu='Assets', left=nav('Assets', 'Certificates'), right_title='Import details', right=right,
             groups=[G('Import', [('Choose file', 'import')], [('Back', 'undo'), ('Next', 'play')]),
                     G('Mapping', [('Auto-match', 'compare')], [('Clear', 'trash'), ('Save mapping', 'sign')]),
                     G('Report', [('Rows not imported', 'list')], [('Export report', 'export')])],
             work=work, work_title='Import assets from a spreadsheet', status=('Project Manager · Import assets', 'Step 3 of 5', 'Nothing written yet'),
             purpose='PM-AST-04 (Alpha 0.4 must-have). Step 3 of the spreadsheet import: map each column to a field of the chosen asset type, with sample values, date reading, new-field creation and a duplicate check, before the preview and the report of rows not imported.')


# ===================================================================================================================
# 14  Incident timeline
# ===================================================================================================================
def incident_screen():
    flow = ('<div class="flow"><div class="s done"><b>Acknowledged</b><small>02:09 · Priya</small></div><span class="ar">›</span>'
            '<div class="s done"><b>Investigating</b><small>02:12</small></div><span class="ar">›</span>'
            '<div class="s done"><b>Mitigated</b><small>05:20</small></div><span class="ar">›</span>'
            '<div class="s done"><b>Resolved</b><small>06:05 · window closed</small></div></div>')
    kp = '<div class="legend" style="padding:0 12px 8px;color:var(--fg);font-size:12.5px"><span>To acknowledge <b>5 min</b></span><span>To mitigate <b>3 h 16 m</b></span><span>To resolve <b>4 h 1 m</b></span><span class="subtle">calculated from the timeline</span></div>'
    alert = ('<div class="note-box" style="display:flex;gap:10px;align-items:center">' + svg('bell', 'width:18px;height:18px;color:var(--danger)') +
             '<div><b>Alert: nightly-backup failed on db-host-3</b> <span class="st bad">✕ critical</span><div class="subtle">Fired 02:04 · Health Reporter · exit code 1</div></div>'
             '<div style="margin-left:auto;text-align:right"><div class="subtle">Runbook on this alert</div><b style="color:var(--accent)">Restore from backup</b> <span class="tag2">default</span><br><span class="subtle">also: Free disk space on a host</span></div></div>')
    events = ''.join([
        evt('02:04', 'bad', 'Alert fired: nightly-backup failed', 'Alert', 'critical, exit code 1'),
        evt('02:09', 'ok', 'Acknowledged by Priya; incident started', 'Incident'),
        evt('02:20', 'warn', 'Disk /data on db-host-3 at 98%', 'Metrics', 'chart snapshot kept'),
        evt('02:31', 'bad', 'Connection Billing dropped', 'Connection event'),
        evt('02:36', 'inf', 'Query run on Billing: succeeded in 4 s', 'SQL history', 'SQL text not recorded'),
        evt('02:48', 'ok', 'Connection Billing recovered', 'Connection event'),
        evt('03:10', 'unk', 'Reviewed change on Billing: drop expired audit_log partitions', 'Operation receipt', 'OP-2291 · outcome unknown (no confirmation received)'),
        evt('03:15', 'inf', 'Note: "Disk was full of old backups; cleared 40 GB by hand."', 'D. Calford', '', True),
        evt('04:30', 'inf', 'nightly-backup re-run started', 'Job runs'),
        evt('05:08', 'ok', 'nightly-backup re-run succeeded after 38 min', 'Job runs'),
        evt('05:20', 'ok', 'Marked mitigated', 'Priya', '', True),
        evt('06:05', 'ok', 'Resolved; incident window closed', 'Priya', 'draft report offered', True),
    ])
    privacy = '<div class="help" style="border-top:1px solid var(--line)">SQL text, parameter values and credentials are not recorded. Include a statement only on purpose; doing so is itself recorded. Row data is never recorded.</div>'
    work = (itabs(['Timeline', 'Report draft', 'Notes and links']) + flow + kp + alert + panelh('Timeline', 'Thu 3 Dec 2026 · 02:04 to 06:05 · 12 entries · times are local') +
            '<div style="flex:1;overflow:auto">' + events + '</div>' + privacy)
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">INC-14 nightly-backup on db-host-3</b><div>{sc("ok", "Resolved")} <span class="tag2">report not written</span></div></div>' +
             props([('Started', '02:09, when the alert was acknowledged (alert fired 02:04)'), ('People', 'Priya, D. Calford'), ('Cause', 'not yet chosen'), ('Duration', '4 h 1 m')]) +
             sec('Links') + lnk('git', 'Ticket OPS-419 Fix nightly backup', 'Blocked · 09:02') + lnk('server', 'Asset db-host-3', '') + lnk('plug', 'Connection Billing', '') + lnk('book', 'Runbook Restore from backup', 'opened 02:12') +
             btnr('Add link', 'Add note') + sec('Earlier activity') + '<div class="help">Started before you pressed the button? Add earlier activity from your journal; it is marked as added later.</div>' +
             btnr(primary='Open report draft'))
    M.screen('14-incident', 'Incident', tab='Incidents', menu='Incidents', left=nav('Incidents', 'INC-14 nightly-backup'), right_title='Incident', right=right,
             groups=[G('Incident', [('Start incident', 'warn')], [('Add note', 'note'), ('Add earlier activity', 'clock')]),
                     G('State', [('Mark mitigated', 'check')], [('Resolve', 'flag'), ('Reopen', 'undo')]),
                     G('Report', [('Report draft', 'doc')], [('Runbook', 'book'), ('Link ticket', 'git')]),
                     G('Journal', [('My journal', 'clock')], [('Privacy', 'lock')])],
             work=work, work_title='INC-14: nightly-backup failed on db-host-3', status=('Project Manager · Incident INC-14', 'Resolved · 4 h 1 m', 'Report not yet written'),
             purpose='PM-INC-01, PM-INC-02, PM-SUP-01, PM-SUP-05. The incident timeline: states with times, calculated durations, the alert with its linked runbook, and every entry with its time, a state glyph and its source (alert, job runs, connection event, operation receipt, SQL history, person). An unconfirmed change shows as outcome unknown.')


# ===================================================================================================================
# 15  Incident report draft
# ===================================================================================================================
def report_screen():
    def gen(t, s):
        return f'<div class="gen"><span class="src">Generated · {e(s)}</span>{e(t)}</div>'

    def usr(t):
        return f'<div class="edit"><span class="src person">Written by you</span>{e(t)}</div>'

    def ask(t):
        return f'<div class="ask"><span class="src">Needs your answer</span>{e(t)}</div>'
    sheet = ('<div class="page-sheet" style="max-width:none;margin:10px 14px;padding:16px 22px;font-size:12.5px">'
             '<h1 style="font-size:17px">Incident report INC-14: nightly-backup failed on db-host-3</h1>'
             '<div style="font:11.5px Inter,Arial,sans-serif;color:#475569">DRAFT · Thu 3 Dec 2026 · layout: Standard incident report (organisation template)</div>'
             '<h2>Summary</h2>' + gen('The nightly backup on db-host-3 failed at 02:04 and the Billing connection dropped at 02:31. The backup re-run succeeded at 05:08. Resolved at 06:05 after 4 h 1 m.', 'alert, job runs, connection events') +
             '<h2>Impact</h2>' + ask('Who or what was affected, and for how long? Robin knows only that Billing was disconnected 02:31 to 02:48.') +
             '<h2>Durations</h2>' + gen('To acknowledge 5 min · to mitigate 3 h 16 m · to resolve 4 h 1 m', 'calculated from the timeline') +
             '<h2>Detection and response</h2>' + gen('Alert "nightly-backup failed" fired at 02:04 and was acknowledged by Priya at 02:09. The runbook "Restore from backup" was opened at 02:12.', 'alert, incident') +
             usr('Priya found /data on db-host-3 at 98% full of old backups. D. Calford cleared 40 GB by hand and the job was re-run.') +
             gen('Reviewed change OP-2291 (drop expired audit_log partitions on Billing) ran at 03:10; its outcome is unknown.', 'operation receipt') +
             '<h2>Cause and root cause</h2>' + ask('Cause (choose from the list, so reports can be counted): Disk full · Software fault · Network · Human error · Other') +
             ask('Root cause, in your words.') +
             '<h2>Follow-ups</h2>' + ask('Actions, each with an owner and a due date. They become tracked work items linked to this incident.') +
             '</div>')
    leg = ('<div class="legend" style="padding:6px 14px 0"><span><span class="src">Generated</span> by Robin, names its source</span>'
           '<span><span class="src person">Written by you</span> kept on regenerate</span><span><span class="src">Needs your answer</span></span></div>')
    work = itabs(['Timeline', 'Report draft', 'Notes and links'], 1) + leg + '<div style="flex:1;overflow:auto">' + sheet + '</div>'
    right = (sec('Sections') + datagrid(['Section', 'State'], [['Summary', sc('ok', 'Generated')], ['Impact', sc('unk', 'Your answer')], ['Durations', sc('ok', 'Generated')], ['Detection and response', sc('inf', 'Edited by you')],
                                                           ['Cause', sc('unk', 'Your answer')], ['Root cause', sc('unk', 'Your answer')], ['Follow-ups', sc('unk', 'Your answer')], ['Links and appendices', sc('ok', 'Generated')]]) +
             '<div class="help">Regenerate refreshes only the generated text; your edits stay.</div>' +
             sec('Review and send') + '<div class="note-box">Nothing has been sent. Outward delivery is <b>switched off</b>; an administrator turns it on. Sending is its own step that shows recipients, content and format first.</div>' +
             props([('Formats', 'E-mail, PDF, Word, Markdown'), ('Delivery', 'Off')]) + btnr('Regenerate', 'Preview', primary='Review and send') +
             sec('Keep') + '<div class="help">The final report is stored with INC-14. A ticket can link to it by key or URL; nothing is written to the tracker.</div>')
    M.screen('15-incident-report', 'Incident report', tab='Incidents', menu='Incidents', left=nav('Incidents', 'INC-14 nightly-backup'), right_title='Report', right=right,
             groups=[G('Draft', [('Regenerate', 'refresh')], [('Edit text', 'sign'), ('Choose cause', 'list')]),
                     G('Output', [('Preview', 'eye')], [('Print', 'print'), ('Export file', 'export')]),
                     G('Send', [('Review and send', 'mail')], [('Delivery settings', 'gear')]),
                     G('Follow-ups', [('Make work items', 'new')])],
             work=work, work_title='Report draft: INC-14', status=('Project Manager · Report draft INC-14', '4 sections need your answer', 'Not sent'),
             purpose='PM-REP, PM-D5, PM-D8. The generated incident report draft. Generated text names its source, the responder\'s own text is marked and kept apart (a regenerate does not touch it), and the questions only a person can answer are prompted. Sending is a separate reviewed step; delivery is shown as off.')


# ===================================================================================================================
# 16  Runbook
# ===================================================================================================================
def runbook_screen():
    steps = [
        ('Confirm what failed', 'Open the incident and read the alert. Note the backup job, the host and the exit code.'),
        ('Check free space', 'On the host, check the data volume. If it is above 90%, use "Free disk space on a host" before anything else.'),
        ('Check the last good backup', 'In the SQL editor, run the check below against the affected database and write down the time of the last good backup.'),
    ]
    st_html = ''.join(f'<div class="step"><span class="n">{i+1}</span><div><b>{e(t)}</b><br><span class="subtle" style="font-size:12.5px">{e(d)}</span></div></div>' for i, (t, d) in enumerate(steps))
    cell_code = code("-- Billing (MySQL): when did the last backup record finish?\nSELECT MAX(finished_at) FROM backup_log WHERE status = 'ok';")
    doc = ('<div class="doc"><h1>Restore from backup</h1>'
           '<div class="rowgap"><span class="subtle">Linked to</span><span class="chip">Alert: nightly-backup failed</span><span class="chip">Asset: db-host-3</span><span class="chip">Connection: Billing</span><span class="chip">Incident: INC-14</span></div>'
           '<h2>Before you start</h2><p>Use this when a nightly backup failed or a database must be restored from its last good backup. Stop and ask the owner if the target is a live Orders or Billing database.</p>' +
           st_html + '<div style="margin-left:32px">' + cell_code + '<div class="subtle" style="margin-top:3px">Reference only: opens in the SQL editor on request, never runs by itself.</div></div>' +
           '<div class="step"><span class="n">4</span><div><b>Restore a copy first</b><br><span class="subtle" style="font-size:12.5px">Restore into a new, empty database and compare row counts with the source before touching the live database.</span></div></div>'
           '<div class="step"><span class="n">5</span><div><b>Record the result</b><br><span class="subtle" style="font-size:12.5px">Add the restore result to the incident timeline, and record a restore test on the database asset.</span></div></div></div>')
    work = itabs(['Runbook', 'Linked to', 'History']) + '<div style="flex:1;overflow:auto">' + doc + '</div>'
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">Restore from backup</b><div><span class="tag2">Default for nightly-backup failed</span></div></div>' +
             sec('Linked to') + lnk('bell', 'Alert type: nightly-backup failed', 'default') + lnk('server', 'Asset db-host-3', '') + lnk('server', 'Asset db-host-4', '') + lnk('plug', 'Connection Billing', '') +
             btnr('Add link') + sec('Used in incidents') + lnk('warn', 'INC-14', 'opened 02:12 beside the alert') + lnk('warn', 'INC-13', 'opened 27 Nov') +
             sec('Stored in the project') + props([('File', 'runbooks/restore-from-backup'), ('Git', 'committed 2 days ago'), ('Changes', '1 not committed')]) +
             '<div class="help">Runbooks are project documents and can be committed with the project. Several runbooks can sit on one alert type; one is the default.</div>')
    M.screen('16-runbook', 'Runbook', tab='Runbooks', menu='Incidents', left=nav('Runbooks', 'Restore from backup'), right_title='Runbook', right=right,
             groups=[G('Runbook', [('New runbook', 'book')], [('Open as notebook', 'doc'), ('Save', 'sign')]),
                     G('Link', [('Link to alert', 'bell')], [('Link to asset', 'server'), ('Set default', 'star')]),
                     G('Project', [('Commit', 'git')], [('History', 'clock'), ('Compare', 'compare')])],
             work=work, work_title='Runbook: Restore from backup', status=('Project Manager · Runbook', '1 change not committed', 'Linked to 1 alert type · 3 assets'),
             purpose='PM-SUP-01. A runbook as a project notebook or document: ordered steps with one reference query, its links to an alert type, assets, a connection and the incidents that used it, and its Git state. Nothing in it runs by itself.')


# ===================================================================================================================
# 17  Backup and restore proof
# ===================================================================================================================
def spark_c(seq):
    m = {'o': ('ok', '✓'), 'x': ('bad', '✕'), 'u': ('unk', '?')}
    return '<span class="sparkc">' + ''.join(f'<i class="{m[c][0]}">{m[c][1]}</i>' for c in seq) + '</span>'


def systems_tabs(active):
    return itabs(['Version currency', 'Backup and restore proof', 'Access review', 'Capacity'], active)


def backup_screen():
    rows = [
        ['Orders · PostgreSQL 18.3', '3 Dec 02:00 ' + GLYPH['ok'], '12 Nov, passed', 'D. Calford', spark_c('ooooooo')],
        ['Billing · MySQL 9.7', cell('warn', '3 Dec 05:08, after a failure'), '2 Oct, passed', 'Marcus', spark_c('oooooox')],
        ['Reports · PostgreSQL 13', '3 Dec 02:30 ' + GLYPH['ok'], cell('warn', 'never recorded'), '', spark_c('ooooooo')],
        ['Frappe Books · SQLite 3.53', cell('unk', 'unknown'), cell('unk', 'unknown'), '', spark_c('uuuuuuu')],
        ['Sales mart · DuckDB 1.4', cell('unk', 'unknown'), cell('unk', 'unknown'), '', spark_c('uuuuuuu')],
        ['Inventory · MariaDB 11', cell('unk', 'unknown'), cell('unk', 'unknown'), '', spark_c('uuuuuuu')],
        ['Orders (staging) · PG 18.3', '3 Dec 02:10 ' + GLYPH['ok'], cell('warn', 'never recorded'), '', spark_c('ooooooo')],
    ]
    # first spark is the nights; Billing: failed last night but re-run succeeded
    grid = '<div class="dense">' + datagrid(['Database', 'Last backup', 'Last restore test', 'By', 'Last 7 nights'], rows, sel=1) + '</div>'
    note = ('<div class="note-box"><b>No recorded backup is shown as unknown, never as fine.</b> Robin knows only what was recorded here: backups it ran or was told about, '
            'and restore tests someone recorded. Backups made by other tools do not appear unless they are recorded.</div>')
    kp = '<div class="strip2" style="padding:10px 12px 0">' + kpi('4 of 7', 'Backed up last night', 'warn') + kpi('1', 'Failed run last night', 'bad') + kpi('3', 'Unknown', '') + kpi('3', 'Restore tests on record') + '</div>'
    rt = '<div class="dense">' + datagrid(['Date', 'Database', 'Tested by', 'Result', 'Took'], [['12 Nov', 'Orders · PostgreSQL 18.3', 'D. Calford', sc('ok', 'Passed'), '41 min'], ['2 Oct', 'Billing · MySQL 9.7', 'Marcus', sc('ok', 'Passed'), '52 min'], ['14 Sep', 'Orders · PostgreSQL 18.3', 'Marcus', sc('ok', 'Passed'), '44 min']]) + '</div>'
    work = systems_tabs(1) + kp + '<div style="flex:1;overflow:auto;padding-top:6px">' + grid + note + panelh('Restore tests on record', '3') + rt + '</div>'
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">Billing · MySQL 9.7</b><div>{sc("bad", "Night run failed")} {sc("ok", "Re-run succeeded")}</div></div>' +
             sec('History (asset)') + lnk('x' if False else 'warn', '3 Dec 02:04 backup failed', 'INC-14') + lnk('check', '3 Dec 05:08 re-run succeeded', '38 min') + lnk('check', '2 Dec 02:00 backup', '31 min') +
             lnk('check', '2 Oct restore test: passed', 'Marcus · 52 min') + sec('Recording') + '<div class="help">Backup results come from the backup and restore tools in Data &amp; Engine Manager; a restore test is recorded by the person who ran it, with the result and notes.</div>' +
             btnr('Record a restore test', 'Open asset'))
    M.screen('17-backup-proof', 'Backup and restore proof', tab='Assets', menu='Assets', left=nav('Assets', 'Systems checks'), right_title='Selected database', right=right,
             groups=[G('Checks', [('Backup proof', 'shield')], [('Access review', 'lock'), ('Version currency', 'check')]),
                     G('Record', [('Restore test', 'new')], [('Backup result', 'import')]),
                     G('Report', [('Export', 'export')], [('Print', 'print')])],
             work=work, work_title='Systems checks: Backup and restore proof', status=('Project Manager · Backup and restore proof', '1 failed run · 3 unknown'),
             purpose='PM-SYS-02. For each registered database, when it was last backed up and when a restore was last tested, by whom and with what result; a database with no record is shown as unknown. Last seven nights shown with a glyph per night.')


# ===================================================================================================================
# 18  Access review
# ===================================================================================================================
def access_screen():
    rows = [
        ['app_orders', 'Service', 'orders_rw', '14 objects', sc('ok', 'Keep')],
        ['marcus', 'User', 'dba', 'all', sc('ok', 'Keep')],
        ['priya', 'User', 'dba', 'all', sc('ok', 'Keep')],
        ['j.kowalski', 'User', 'orders_ro', '6 objects', sc('unk', 'Query')],
        ['old_import', 'Service', 'orders_rw', '9 objects', sc('unk', 'Not decided')],
        ['report_reader', 'Service', 'orders_ro', '6 objects', sc('unk', 'Not decided')],
    ]
    grid = '<div class="dense">' + datagrid(['Principal', 'Kind', 'Roles', 'Object grants', 'Decision'], rows, sel=3) + '</div>'
    scope = ('<div class="dense">' + datagrid(['Database', 'Engine', 'Principals', 'Review'], [
        ['Orders', 'PostgreSQL 18.3', '6', sc('inf', 'In review')], ['Billing', 'MySQL 9.7', '8', sc('unk', 'Not started')], ['Reports', 'PostgreSQL 13', '5', sc('unk', 'Not started')],
        ['Frappe Books', 'SQLite 3.53', '', cell('unk', 'Not available: no principals')], ['Sales mart', 'DuckDB 1.4', '', cell('unk', 'Not available: no principals')]]) + '</div>')
    hdr = ('<div class="banner">' + svg('shield') + '<span><b>Access review Q4 2026</b> · started 1 Dec · reviewer D. Calford · who-has-what comes from the Security Manager as of 3 Dec 09:10</span></div>')
    work = (systems_tabs(2) + hdr + panelh('Databases in this review', '1 of 3 started') + scope + panelh('Orders · PostgreSQL 18.3: principals', '6 principals · 3 decided') + grid +
            panelh('Past reviews', 'dated records') + '<div class="dense">' + datagrid(['Review', 'Signed off', 'By', 'Databases'], [['Q3 2026', '2 Sep 2026', 'D. Calford', '3 of 3'], ['Q2 2026', '5 Jun 2026', 'D. Calford', '3 of 3']]) + '</div>')
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">j.kowalski</b><div>{sc("unk", "Query")} <span class="tag2">User</span></div></div>' +
             props([('Database', 'Orders'), ('Roles', 'orders_ro'), ('Grants', 'SELECT on 6 tables')]) + sec('Your note') + '<div class="note-box" style="min-height:48px">Left the team in October? Ask HR before keeping.</div>' +
             sec('Sign-off') + '<div class="help">Sign-off is allowed when every principal has a decision. It keeps a dated record of this report and your decisions. Removing access is done in the Security Manager, through a reviewed change.</div>' +
             btnr('Export report', primary='Sign off (3 left)'))
    M.screen('18-access-review', 'Access review', tab='Assets', menu='Assets', left=nav('Assets', 'Systems checks'), right_title='Selected principal', right=right,
             groups=[G('Checks', [('Access review', 'lock')], [('Backup proof', 'shield'), ('Version currency', 'check')]),
                     G('Review', [('Start review', 'new')], [('Refresh from engine', 'refresh'), ('Sign off', 'sign')]),
                     G('Report', [('Export', 'export')], [('Past reviews', 'clock')])],
             work=work, work_title='Systems checks: Access review', status=('Project Manager · Access review', '3 principals undecided', 'SQLite and DuckDB: not available'),
             purpose='PM-SYS-03. A periodic who-has-what review from the Security Manager (principals, roles, object grants) for sign-off, kept as a dated record. SQLite and DuckDB are listed as not available because they have no principals.')


# ===================================================================================================================
# 19  Handover log
# ===================================================================================================================
def handover_screen():
    banner = ('<div class="banner">' + svg('user') + '<span><b>Priya hands over to Marcus</b> · Fri 4 Dec 09:00 (from the rotation) · Marcus sees this page first when he opens Robin on call</span></div>')
    openi = '<div class="dense">' + datagrid(['Incident', 'Title', 'State', 'Next step'], [
        ['INC-15', 'Reports: slow queries', sc('inf', 'Investigating'), 'Check long-running jobs'],
        ['INC-14', 'nightly-backup on db-host-3', sc('ok', 'Resolved'), 'Report not written']], sel=0) + '</div>'
    logs = ''.join([
        evt('Tue 14:30', 'inf', 'Handover received from Marcus: nothing open.', 'Priya', '', True),
        evt('Wed 22:00', 'inf', 'Quiet evening. Orders maintenance window planned for Sat 02:00.', 'Priya', '', True),
        evt('Thu 02:04', 'bad', 'INC-14 started; disk /data on db-host-3 filled by old backups.', 'Incident'),
        evt('Thu 06:05', 'ok', 'INC-14 resolved. OP-2291 outcome still unknown: check Billing partitions.', 'Priya', '', True),
        evt('Thu 08:40', 'warn', 'INC-15 opened: Reports dashboard queries are slow after the overnight run.', 'Incident'),
        evt('Thu 09:20', 'inf', 'Must know: do not restart nightly-backup until OPS-419 is unblocked.', 'Priya', '', True),
    ])
    fu = '<div class="dense">' + datagrid(['Follow-up', 'Owner', 'Due', 'State'], [
        ['WI-18 Backup-failure alert, db-host-3', 'D. Calford', cell('bad', 'Tue 1 Dec'), sc('warn', 'Open')],
        ['WI-21 Alert for backup duration', 'D. Calford', 'Fri 4 Dec', sc('inf', 'In progress')]]) + '</div>'
    work = (itabs(['Handover log', 'Open incidents']) + banner + panelh('Still open', '2 incidents') + openi + panelh('Shift log: Priya, 27 Nov to 4 Dec', '6 entries') +
            '<div style="flex:1;overflow:auto">' + logs + panelh('Follow-up actions', 'tracked until done') + fu + '</div>')
    right = (sec('Recurring causes, last 30 days') + '<div class="dense">' + datagrid(['Cause', 'Count', 'Time'], [['Disk full', '2', '6 h 11 m'], ['Slow queries', '1', 'open'], ['Network', '1', '25 m']], num=(1,)) + '</div>' +
             '<div class="help">Counts follow the Cause chosen in each report. A cause that recurs can be raised as a problem record.</div>' +
             btnr('Raise problem: Disk full') + sec('Response times, 30 days') +
             props([('Acknowledge', 'median 6 min'), ('Mitigate', 'median 2 h 9 m'), ('Resolve', 'median 3 h 3 m')]) +
             sec('Handover') + '<div class="help">The log is local in 0.4. Acknowledging it is recorded; nothing is sent to Marcus.</div>' + btnr(primary='Add entry'))
    M.screen('19-handover', 'Handover log', tab='Incidents', menu='Incidents', left=nav('Incidents', 'Handover log'), right_title='Recurring causes and response times', right=right,
             groups=[G('Log', [('Add entry', 'note')], [('Acknowledge', 'check'), ('Edit', 'sign')]),
                     G('Incidents', [('Open incidents', 'warn')], [('Follow-ups', 'list'), ('Link ticket', 'git')]),
                     G('Analyse', [('Recurring causes', 'chart')], [('Response times', 'clock')])],
             work=work, work_title='Handover log: on call', status=('Project Manager · Handover log', 'Priya now · Marcus from Friday 09:00', '2 incidents open'),
             purpose='PM-SUP-02 to PM-SUP-05. The on-call handover shown to the incoming person: open incidents and their state, the shift log (what happened, what is open, what the next person must know), follow-up actions tracked as work items, recurring causes and response-time figures.')


work_screen(); plan_screen(); assets_screen(); import_screen(); incident_screen(); report_screen(); runbook_screen(); backup_screen(); access_screen(); handover_screen()

M.notes = """
## Decisions for the owner

1. **Where do the systems-manager views and the handover log live?** Section 4 of the specification names five surfaces (Work, Plan, Assets, Incidents, Runbooks). These screens put backup proof and access review under **Assets** (as "Systems checks", reached from the Checks group), and the handover log under **Incidents**. Alternative: a sixth surface "Systems".
2. **Incident and report on one surface?** The incident and its report draft are two views of the same surface (inner tabs Timeline / Report draft / Notes and links) rather than two surfaces. Confirm.
3. **People in a single-user release.** PM-D13 makes 0.4 single-user, yet the fixtures show Priya, Marcus and D. Calford as owners and responders. Are people just names typed or picked from a local list (and does "who acknowledged" simply mean "which name the user chose")? The screens assume a local list of names.
4. **Access review decisions.** The screens give each principal a Keep / Query / Not decided mark, a private note and a sign-off that is allowed when all are decided. The specification only says "a who-has-what report for sign-off, kept as a dated record". Confirm or cut.
5. **Navigator additions.** The approved Home tree has no node for milestones or releases. The screens add "Milestones", "Releases" under the project, "Systems checks" under Assets and "Handover log" under Incidents.
6. **Roadmap content.** The roadmap shows only local milestones, releases and windows (PM-WI-05). Tracker sprints are not drawn on it. Confirm that a linked ticket never appears as a roadmap bar in 0.4.

## Gaps found in the specification

* **Release** is a link target (PM-WI-02) and a roadmap/calendar entry (PM-WI-05, PM-SCH-01) but has no definition: fields, who creates it, how it relates to a deployment of Data Developer.
* **Milestone** is not defined (fields, which items belong, how progress is counted). The screens show "items done of items".
* **Maintenance window** is not defined: target (asset, connection, project), start and end, repeat, and whether it feeds alert suppression.
* **On-call rotation** is not defined beyond "who is on call when": length, handover time, swaps and overrides, more than one tier, how an on-call name addresses attention items.
* **Work item statuses** are "user configured" with no starter set; **saved filters** have no stated storage or sharing.
* **Linked ticket snapshot**: which fields are shown, how stale is signalled and how often tickets refresh are only partly stated (refresh on demand and on an interval).
* **Asset import**: multi-sheet files, matching existing rows (update versus add), duplicate handling, undo of an import, and date format detection are not specified.
* **Asset status and version currency** for non-database types are not defined; the screens leave those cells blank.
* **Person field** needs a directory in a single-user product (see decision 3).
* **Incident**: number format (INC-n), severity source, the states being fixed at four, and whether a second person can join in single-user use.
* **Report**: the cause choice list, how a regenerate matches edited text to generated text, and how provenance is stored per line are not specified; the screens show a source label per generated block.
* **Runbook**: whether a runbook step can run a query or open an editor is not stated; the screen shows reference code only and never runs anything. "Opens beside the alert" needs the alert screen of Health Reporter or Analytics, which is not specified here.
* **Backup and restore proof**: how a restore test is recorded (form, fields) and what counts as a backup made outside Robin; the dependency DM-OPS-01 result recording is "to be added".
* **Access review**: review period, scope selection, what a sign-off record contains, and how removal is requested.
* **Handover log**: entry structure, shift boundaries, how acknowledging works in single-user use.
* **Version currency** and **Capacity** (PM-SYS-01, PM-SYS-04) are named in the tab strip of the systems screens but not drawn here: version currency is a column of the asset grid, capacity waits on persistent history.
"""
M.finish()

# ===================================================================================================================
# User dashboard: Customise
# ===================================================================================================================
U = Module('user_dashboard', 'User Dashboard', menus=['Dashboard', 'Edit', 'View', 'Applications', 'Window', 'Help'], dock=0, instance='User Dashboard',
           left_title='')

UT = [('Dashboard', False), ('Customise', True), ('View', False)]
TILES = [
    ('Session', 'user, sign-in times, lock', 'This Robin', 'Hidden', 'Open 1 min', True, False),
    ('Connections', 'defined, connected, failed', 'This Robin', 'Status only', 'Open 30 s', True, False),
    ('Needs attention', 'alerts, drops, failed runs', 'This Robin', 'Status only', 'Open 30 s', True, True),
    ('Running now', 'refreshes, ETL, CDC, quality', 'This Robin', 'Status only', 'Open 30 s', True, False),
    ('Database health', 'status per connection', 'This Robin', 'Status only', 'Open 1 min', True, False),
    ('Machines and processes', 'hosts and failed processes', 'This Robin', 'Status only', 'Open 1 min', True, False),
    ('My work', 'recent SQL, jobs, items', 'This Robin', 'Hidden', 'Open 5 min', True, False),
    ('Change in flight', 'plans awaiting review', 'This Robin', 'Hidden', 'Open 5 min', False, False),
    ('Quick starts', 'new query, job, connect', 'This Robin', 'Hidden', 'Open 5 min', True, False),
    ('Organisation', 'fleet status from the master', 'Master', 'Status only', 'Open 1 min', True, False),
    ('Executive KPIs', 'Analytics, added by you', 'This Robin', 'Full', 'Open 5 min', True, False),
]


def tiles_rows(sel):
    rows = []
    for i, (n, d, sc_, lk, cost, shown, att) in enumerate(TILES):
        lock = {'Hidden': '✕ Hidden', 'Status only': '● Status only', 'Full': '✓ Full'}[lk]
        rows.append([f'<span class="grip">⋮⋮</span>', f'<b>{e(n)}</b> <span class="subtle">{e(d)}</span>', sc_, lock, cost,
                     f'<span class="tgl{" on" if shown else ""}" title="{"Shown" if shown else "Hidden"}"></span> {"Shown" if shown else "Not shown"}'])
    return datagrid(['', 'Tile', 'Scope', 'While locked', 'Refresh', 'On the dashboard'], rows, sel=sel)


def customise_screen():
    banner = ('<div class="banner">' + svg('gear') + '<span><b>You are editing your dashboard.</b> Changes apply when you press Save; the dashboard itself stays display-only. Saved in your own store.</span></div>')
    tb = '<div class="tbar">' + seg('Tiles', 'Order and size', 'Locked preview') + '<span class="spacer"></span><span class="chip">+ Add tile</span></div>'
    boxes = [('Session', 2), ('Connections', 2), ('Running now', 2), ('Needs attention', 3), ('Database health', 3), ('Machines and processes', 3), ('Organisation', 3), ('My work', 2), ('Quick starts', 2), ('Executive KPIs', 2)]
    mini_ = '<div style="display:grid;grid-template-columns:repeat(6,1fr);gap:5px;padding:6px 12px 8px">' + ''.join(
        f'<div style="grid-column:span {n};border:1px {"solid var(--accent)" if t == "Needs attention" else "dashed var(--island-border)"};border-radius:6px;padding:12px 8px;font-size:11.5px;background:var(--drawer)">{e(t)}</div>' for t, n in boxes) + '</div>'
    gr = '<div class="dense" style="flex:none">' + tiles_rows(2) + '</div>' + panelh('Arrangement when open', 'drag a tile to move it; Change in flight is not shown') + mini_
    note = '<div class="help" style="border-top:1px solid var(--line)">11 tiles · 10 shown · Organisation shows "No master registered" until an administrator registers this Robin.</div>'
    right = (f'<div class="pad" style="gap:4px;padding-bottom:0"><b style="font-size:14px">Needs attention</b><div class="subtle">Standard tile · can raise attention items</div></div>' +
             sec('Scope') + '<div style="padding:2px 12px">' + '<div class="rad"><i class="on"></i><span>This Robin</span></div><div class="rad"><i></i><span>Master<small>Offered when a master is registered</small></span></div></div>' +
             sec('While locked') + '<div style="padding:2px 12px"><div class="rad"><i></i><span>Full<small>names and values</small></span></div>'
             '<div class="rad"><i class="on"></i><span>Status only<small>colour and count, no names or values</small></span></div>'
             '<div class="rad"><i></i><span>Hidden<small>nothing shows</small></span></div></div>' +
             props([('Preview', '1 critical · 3 warnings'), ('Refresh', 'Open 30 s · Resting and Locked 2 min · Minimised 10 min'), ('Needs permission', 'View attention items (you have it)'),
                    ('Source', 'Attention feed'), ('Click goes to', 'Needs attention, after unlocking')]) +
             btnr('Reset this tile') )
    M.__class__  # keep linters quiet
    U.screen('10-edit-tiles', 'Customise', tab='Customise', menu='Dashboard', left=None, tib_tabs=UT,
             groups=[G('Tiles', [('Add tile', 'new')], [('Remove', 'trash'), ('Move', 'move')]),
                     G('Locked', [('Locked settings', 'lock')], [('Preview locked', 'eye')]),
                     G('Layout', [('Save', 'sign')], [('Cancel', 'undo'), ('Reset', 'refresh')])],
             work=banner + tb + gr + note, right_title='Tile settings', right=right, work_title='User Dashboard: Customise',
             status=('User Dashboard · Customise', 'Unsaved changes: none', 'Resting after 10 min, locking after 30 min'),
             purpose='docs/USER_DASHBOARD.md sections 4 and 5. The dashboard designer mode: the user\'s tiles in order, each with scope, the while-locked setting, refresh cost and whether it is shown, and the selected tile\'s contract fields (scope, locked setting with a preview, refresh by mode, permission, source, click target). Reset is per tile and for the whole dashboard.')


def addtile_screen():
    gal = ('<div class="gal">'
           '<div class="gc off"><b>Change in flight</b><span>Open comparison and diagram plans waiting for review</span><span class="m">Source: Schema Comparison sessions · locked: Hidden</span><span class="chip" style="align-self:flex-start">Removed earlier, add back</span></div>'
           '<div class="gc on"><b>Executive KPIs</b><span>An Analytics dashboard, as a tile</span><span class="m">Source: Analytics · locked: Full</span><span class="st" style="align-self:flex-start">● Selected</span></div>'
           '<div class="gc"><b>Sales overview</b><span>An Analytics dashboard, as a tile</span><span class="m">Source: Analytics · locked: Full</span></div>'
           '<div class="gc"><b>Revenue by month</b><span>One Analytics chart, as a tile</span><span class="m">Source: Analytics · locked: Full</span></div>'
           '<div class="gc"><b>On call and due soon</b><span>Who is on call, my items due, expiring assets</span><span class="m">Source: Project Manager · locked: Status only</span></div>'
           '<div class="gc"><b>Open incidents</b><span>Incidents not yet resolved, with state</span><span class="m">Source: Project Manager · locked: Status only</span></div>'
           '</div>')
    dlg_body = ('<div class="two" style="grid-template-columns:150px 1fr;gap:12px"><div><div class="chip a" style="display:flex;margin-bottom:5px">All tiles 6</div><div class="chip" style="display:flex;margin-bottom:5px">Standard 1</div><div class="chip" style="display:flex;margin-bottom:5px">Analytics 3</div><div class="chip" style="display:flex">Project Manager 2</div></div>' +
                '<div>' + gal + '<div style="margin-top:10px;display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">' + field('While locked', 'Full', 'select') + field('Scope', 'This Robin', 'select') + field('Refresh while open', '5 min', 'select') + '</div>'
                '<div class="help" style="padding:6px 0 0">A tile never runs a query on a database by itself. It reads the store named as its source, and shows "as of" and its last value, marked stale, when the source is unreachable.</div></div></div>')
    base = ('<div class="banner">' + svg('gear') + '<span><b>You are editing your dashboard.</b></span></div><div class="tbar">' + seg('Tiles', 'Order and size', 'Locked preview') + '</div>'
            '<div class="dense" style="flex:1;overflow:auto">' + tiles_rows(10) + '</div>')
    work = over(base, dialog('Add a tile', dlg_body, ('Cancel', 'Add tile'), 760))
    U.screen('11-add-tile', 'Add a tile', tab='Customise', menu='Dashboard', left=None, tib_tabs=UT,
             groups=[G('Tiles', [('Add tile', 'new')], [('Remove', 'trash'), ('Move', 'move')]),
                     G('Locked', [('Locked settings', 'lock')], [('Preview locked', 'eye')]),
                     G('Layout', [('Save', 'sign')], [('Cancel', 'undo'), ('Reset', 'refresh')])],
             work=work, work_title='User Dashboard: Customise', status=('User Dashboard · Add a tile',),
             purpose='The add-tile gallery from the tile contract: tiles not yet on the dashboard (standard ones removed earlier, Analytics dashboards and charts, tiles other modules offer), each with source and default while-locked setting, and the per-tile scope, locked setting and refresh before it is added.')


customise_screen(); addtile_screen()
U.notes = """
## Decisions for the owner

1. **Tiles from other modules.** The Project Manager specification (section 11) says the dashboard shows my items, due dates, on-call, open incidents and expiring assets, but `docs/USER_DASHBOARD.md` section 5 lists no such tiles beyond "My work". The gallery offers "On call and due soon" and "Open incidents" as a proposal. Accept, or fold them into My work and Needs attention?
2. **Customise as a mode of the dashboard or a separate designer tab?** The dashboard is display-only and edited in the designer. The mockup shows the designer as a surface tab of the User Dashboard module with an explicit "you are editing" banner and a Save; confirm.
3. **Refresh values** per mode in the tile settings are fixtures; confirm the defaults (the specification gives intervals only as "slower"/"slowest").
4. **Per-tile reset vs whole-dashboard reset**: both are shown; the specification says only that the standard dashboard can be reset.

## Gaps found in the specification

* No tile list for the Resting and Minimised modes: the contract has one `locked` field but the Resting mode (nothing editable, tiles refresh) has no per-tile setting.
* The permission shown per tile (`permission`) has no named permissions; the screen shows a plain sentence only.
* Whether a user can resize a tile (the contract speaks only of move and remove) is not stated; the screen shows order only.
* No definition of what happens to a tile the user may no longer see (permission lost): "absent, not blank" is stated for display, not for the designer list.
"""
U.finish()
# The generated user-dashboard doc names this file as its generator; this one file builds both.
p = U.docfile
p.write_text(p.read_text().replace('build_user_dashboard.py', 'build_project_manager.py'))
