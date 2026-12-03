#!/usr/bin/env python3
"""Reporting module: working-screen mockups.  python3 tools/ui_mockups/build_reporting.py
Writes docs/en_US/design_assets/reporting/1x-*.html/png and docs/UI_REPORTING_SCREENS.md.  Fixture data only."""
from parts import *
import lib

lib.ICONS.update({
    'heading': '<path d="M6 4v16M18 4v16M6 12h12"/>',
    'text': '<path d="M4 6h16M4 10h16M4 14h10M4 18h12"/>',
    'image': '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M4 18l5-5 4 4 3-3 4 4"/>',
    'pagebreak': '<path d="M4 12h3M10 12h4M17 12h3M7 4h10v5M7 20h10v-5"/>',
    'toc': '<path d="M4 6h2M9 6h11M4 12h2M9 12h11M4 18h2M9 18h11"/>',
    'eye': '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    'flag': '<path d="M5 21V4M5 4h12l-2 4 2 4H5"/>',
    'param': '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    'copy': '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 012-2h10"/>',
    'history': '<path d="M4 12a8 8 0 108-8M4 4v5h5M12 8v4l3 2"/>',
    'up': '<path d="M12 19V5M6 11l6-6 6 6"/>',
    'down': '<path d="M12 5v14M6 13l6 6 6-6"/>',
    'trash': '<path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/>',
    'repeat': '<path d="M17 3l3 3-3 3M4 11V9a3 3 0 013-3h13M7 21l-3-3 3-3M20 13v2a3 3 0 01-3 3H4"/>',
    'cond': '<path d="M12 3v6M12 9l-6 6v6M12 9l6 6v6"/>',
    'send': '<path d="M3 11l18-8-8 18-2-8z"/>',
    'pdf': '<path d="M6 3h8l4 4v14H6z"/><path d="M9 15h6M9 18h4"/>',
})

MENUS = ['Report', 'Template', 'Edit', 'Send', 'View', 'Applications', 'Window', 'Help']
M = Module('reporting', 'Reporting', menus=MENUS, dock=5, instance='Reporting #1', left_title='Report Library')

M.cssx = '''
.sheetwrap{background:var(--drawer);padding:14px;flex:1;overflow:auto;min-height:0}
.sheetwrap .page-sheet{max-width:none;padding:20px 26px;font-size:12.5px;line-height:1.45}
.sheetwrap .page-sheet h1{font-size:18px}
.blk{position:relative;border:1px dashed #b6c2d2;border-radius:4px;padding:9px 11px 8px;margin:13px 0 0;font-family:Inter,Arial,sans-serif;font-size:12px}
.blk.sel{border:2px solid #0f62fe;background:#f5f9ff;padding:9px 10px 7px}
.blk .lab{position:absolute;top:-9px;left:8px;background:#fff;color:#475569;font:600 10px Inter,Arial;padding:0 5px;display:flex;gap:4px;align-items:center;white-space:nowrap}
.blk.sel .lab{background:#0f62fe;color:#fff;border-radius:3px}
.blk .flags{position:absolute;top:-9px;right:8px;display:flex;gap:4px}
.flag{font:600 10px Inter,Arial;padding:0 6px;background:#fff;border:1px solid;border-radius:9px;color:#475569;border-color:#94a3b8;white-space:nowrap}
.flag.s{color:#9a3412;border-color:#b45309}
.pill2{background:#dbeafe;color:#1e40af;border-radius:10px;padding:0 6px;font:11px Inter,Arial,sans-serif;white-space:nowrap}
.prompt{border:1.5px dashed #d97706;background:#fffbeb;padding:5px 8px;border-radius:4px;font:12px Inter,Arial,sans-serif;color:#78350f}
.prompt b{font-weight:600}
.gen,.edit{font-family:Inter,Arial,sans-serif;font-size:12px;position:relative;padding:3px 8px;margin:4px 0}
.gen{border-left:3px solid #2563eb;background:#eef6ff}
.edit{border-left:3px double #d97706;background:#fff7e0;outline:1px dashed #d97706}
.mk{font:700 9px Inter,Arial,sans-serif;text-transform:uppercase;letter-spacing:.05em;float:right;margin-left:8px;color:#1d4ed8}
.edit .mk{color:#9a3412}
.gap{border:1.5px solid #64748b;border-style:dotted;background:#f1f5f9;color:#334155;padding:3px 8px;font:12px Inter,Arial,sans-serif;margin:4px 0}
.sheetwrap table{font-family:Inter,Arial,sans-serif;font-size:11.5px}
.sheetwrap th{background:#eef2f7}
.hdr,.ftr{display:flex;justify-content:space-between;font:10.5px Inter,Arial,sans-serif;color:#475569;border-bottom:1px solid #cbd5e1;padding-bottom:4px;margin-bottom:8px}
.ftr{border-bottom:0;border-top:1px solid #cbd5e1;padding:4px 0 0;margin:12px 0 0}
.palbar{display:flex;gap:6px;padding:7px 12px;border-bottom:1px solid var(--line);flex-wrap:wrap;align-items:center}
.palbar .pi{border:1px solid var(--island-border);border-radius:8px;padding:4px 8px;font-size:12px;display:flex;gap:5px;align-items:center;background:var(--island)}
.palbar .pi svg{width:15px;height:15px;color:var(--accent)}
.palbar small{color:var(--muted);margin-right:4px}
.legend{display:flex;gap:14px;align-items:center;font-size:11.5px;color:var(--muted);padding:6px 12px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.legend i{display:inline-block;width:16px;height:11px;margin-right:5px;vertical-align:-1px}
.legend .g1{border-left:3px solid #2563eb;background:#eef6ff}.legend .e1{border-left:3px double #d97706;background:#fff7e0;outline:1px dashed #d97706}
.legend .p1{border:1.5px dashed #d97706;background:#fffbeb}.legend .gp{border:1.5px dotted #64748b;background:#f1f5f9}
.banner{margin:10px 12px 0;border:1px solid var(--warn);border-radius:8px;padding:7px 10px;background:var(--hover);display:flex;gap:10px;align-items:center;font-size:12.5px}
.banner b{font-weight:700}
.bl{display:flex;gap:8px;margin-left:auto}
.panel2{border:1px solid var(--island-border);border-radius:10px;background:var(--island);display:flex;flex-direction:column;min-width:0}
.panel2>.h{padding:7px 12px;font-weight:600;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;font-size:13px}
.panel2>.h small{font-weight:400;color:var(--muted)}
.panel2>.b{padding:8px 12px;min-height:0}
.panel2 .grid{font-size:12.5px}.panel2 .grid td,.panel2 .grid th{padding:4px 8px}
.right .tl{margin-right:14px}.seg2 span{white-space:nowrap}.banner .b1,.banner .b2{white-space:nowrap}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:12px;min-height:0}
.cols21{display:grid;grid-template-columns:1.25fr 1fr;gap:12px;min-height:0}
.step{display:flex;gap:10px;align-items:flex-start;padding:7px 0;border-bottom:1px solid var(--line);font-size:12.5px}
.step:last-child{border:0}.step .num{width:22px;height:22px;border-radius:50%;border:2px solid var(--island-border);display:grid;place-items:center;font-weight:700;font-size:11px;flex:none}
.step .num.ok{border-color:var(--ok);color:var(--ok)}.step .num.warn{border-color:var(--warn);color:var(--warn)}
.sub{color:var(--muted);font-size:11.5px}
.diffr{display:flex;gap:8px;padding:4px 0;border-bottom:1px solid var(--line);font-size:12.5px}.diffr:last-child{border:0}
.diffr .k{width:64px;flex:none;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.04em;padding-top:1px}
.diffr .k.a{color:var(--ok)}.diffr .k.c{color:var(--warn)}.diffr .k.r{color:var(--danger)}
.pk{display:flex;align-items:center;gap:6px;padding:2px 0;font-size:12.5px}
.btnrow{display:flex;gap:8px;flex-wrap:wrap}
.b1.off,.b2.off{opacity:.45}
.cfield{border:1px solid var(--island-border);border-radius:6px;padding:2px 8px;font-size:12px;background:var(--island);display:inline-flex;gap:4px;align-items:center}
.sev{display:inline-flex;gap:4px;align-items:center;font-size:11.5px;color:#9a3412;font-weight:600}
.sev svg{width:12px;height:12px}
.seg2{display:inline-flex;border:1px solid var(--island-border);border-radius:999px;overflow:hidden;font-size:12px}
.seg2 span{padding:3px 11px;border-right:1px solid var(--island-border)}.seg2 span:last-child{border:0}.seg2 .on{background:var(--accent);color:#fff}.seg2 .dim{color:var(--muted);text-decoration:line-through}
'''
lib.CSS += M.cssx


# ---------------------------------------------------------------------------------------------- helpers
def stt(status):
    return st(status, {'APPROVED': 'ok', 'PENDING': 'warn'}.get(status, ''))


def libdrawer(on, rows):
    f = [('Templates', 14, False), ('Templates in progress', 4, False), ('Drafts', 3, False), ('Awaiting sign-off', 2, False), ('Scheduled', 5, False), ('Sent', 41, False)]
    f = [(l, c, l == on) for l, c, _ in f]
    return library(f, rows)


TPL_ROWS = [('ok', 'Incident report', 'standard · APPROVED · v4', 'now'), ('ok', 'Access review and evidence pack', 'standard · APPROVED · v3', ''),
            ('ok', 'Asset register and expiries', 'standard · APPROVED · v2', ''), ('ok', 'Estate summary for management', 'standard · APPROVED · v2', ''),
            ('ok', 'Availability and health', 'standard · APPROVED · v2', ''), ('unk', 'Estate summary (ours)', 'WIP · v3', '1 h')]
DRAFT_ROWS = [('warn', 'Incident report INC-14', 'draft · resolved today', 'today'), ('ok', 'Access review: Q4', 'draft · 6 of 9 sections', 'yesterday'),
              ('unk', 'Asset register: December', 'draft', '2 days ago')]
SIGN_ROWS = [('warn', 'Access review: Q4', 'PENDING · awaits R. Okafor', 'today'), ('warn', 'Estate summary: December', 'PENDING · awaits M. Silva', 'yesterday')]
SCHED_ROWS = [('ok', 'Weekly estate summary', 'Mon 07:00 · draft only', 'next Mon'), ('ok', 'Monthly availability', '1st 06:00 · draft only', '1 Jan'),
              ('ok', 'Incident report on resolve', 'event · draft for responder', 'on event'), ('unk', 'Quarterly access review', 'paused', ''), ('ok', 'Weekly availability', 'Fri 16:00 · draft only', 'Fri')]


def pill(t):
    return f'<span class="pill2">{e(t)}</span>'


def blk(label, inner, icon='text', sel=False, flags=(), cls=''):
    fl = ''.join(f'<span class="flag{" s" if x.startswith("!") else ""}">{e(x.lstrip("!"))}</span>' for x in flags)
    return (f'<div class="blk{" sel" if sel else ""} {cls}"><span class="lab">{svg(icon, "width:11px;height:11px")}{e(label)}</span>'
            f'<span class="flags">{fl}</span>{inner}</div>')


def stbl(cols, rows, extra=''):
    th = ''.join(f'<th>{c}</th>' for c in cols)
    body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<table class="{extra}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def gen(x, tag=True):
    return f'<div class="gen">{"<span class=mk>Generated</span>" if tag else ""}{x}</div>'


def edt(x):
    return f'<div class="edit"><span class="mk">Edited by you</span>{x}</div>'


def panel2(title, body, sub=''):
    return f'<div class="panel2"><div class="h"><span>{e(title)}</span><small>{sub}</small></div><div class="b">{body}</div></div>'


def ipal(active_tab):
    return itabs(['Blocks', 'Data and parameters', 'Header, footer and styles', 'Preview'], active_tab)


def padn(*inner, gap=8):
    return f'<div class="pad" style="gap:{gap}px;flex:none">{"".join(inner)}</div>'


def fld_row(*cells):
    return '<div class="rowgap">' + ''.join(cells) + '</div>'


# Template tabs and icon bar groups ------------------------------------------------------------------------
def tgroups():
    return [G('Blocks', [('Add block', 'new')], [('Move up', 'up'), ('Move down', 'down'), ('Remove', 'trash')]),
            G('Template', [('Save', 'doc')], [('Versions', 'history'), ('Copy', 'copy'), ('Export', 'export')]),
            G('Check', [('Preview', 'eye')], [('Check', 'check'), ('Status', 'flag')])]


INC_ROWS = [('01:00', 'Nightly backup of billing_prod started', 'Health Reporter'), ('01:42', 'Backup failed: no space left on /backup', 'Health Reporter'),
            ('02:10', 'Alert raised; on-call notified', 'Health Reporter'), ('02:25', 'Acknowledged by A. Chen', 'Incident record'),
            ('03:05', 'Space freed; backup re-run', 'Incident record'), ('03:48', 'Backup completed and verified', 'Health Reporter')]


# ================================================================ 10 Template designer
def s10():
    fp = lambda t: pill(t)
    sheet = (
        f'<div class="hdr"><span>Incident report</span><span>Internal · page 1 of 3</span></div>'
        + blk('Heading', f'<h1 style="margin:0;font-family:Inter,Arial">Incident {fp("Incident ID")}: {fp("Incident title")}</h1>', 'heading')
        + blk('Rich text · Summary', f'On {fp("Detected at")} the {fp("Service")} on {fp("Host")} failed. It was resolved at {fp("Resolved at")}, after {fp("Duration")}.', 'text')
        + blk('Table · Timeline', stbl(['Time', 'Event', 'Source'], [[fp('Time'), fp('Event'), fp('Source')], ['<i style="color:#64748b">one row per event, oldest first</i>', '', '']]), 'grid', sel=True,
              flags=['!⚑ Sensitive', 'If rows exist'])
        + blk('Rich text · Impact', '<div class="prompt"><b>You write this.</b> Impact: who or what was affected, and for how long. <span style="opacity:.8">Guidance: name the service, not the cause.</span></div>', 'text', flags=['Prompted'])
        + blk('Rich text · Root cause', '<div class="prompt"><b>You write this.</b> Root cause and cause, in plain words.</div>', 'text', flags=['Prompted'])
        + blk('Chart · Backup duration, last 14 nights', '<svg viewBox="0 0 400 54" style="width:100%;height:54px"><g fill="#60a5fa">' + ''.join(f'<rect x="{10+i*27}" y="{44-h}" width="18" height="{h}"/>' for i, h in enumerate([20, 22, 21, 23, 20, 24, 22, 21, 23, 22, 21, 24, 8, 36])) + '</g></svg>'
              '<div class="sub" style="font-family:Inter">Analytics display "Backup duration" · embedded</div>', 'chart', flags=['Shown if history exists'])
        + blk('Sign-off', '<div style="display:flex;gap:30px"><span>Approved by: <u>Head of IT operations</u></span><span>Date: <u>filled on approval</u></span></div>', 'sign', flags=['Required for send'])
        + '<div class="ftr"><span>Generated {Generated at}</span><span>{Report name} · Page {n}</span></div>')
    pal = ('<div class="palbar"><small>Add a block</small>'
           + ''.join(f'<span class="pi">{svg(i)}{n}</span>' for n, i in [('Heading', 'heading'), ('Rich text', 'text'), ('Table', 'grid'), ('Chart', 'chart'), ('Image', 'image'), ('Page break', 'pagebreak'), ('Sign-off', 'sign'), ('Contents', 'toc')]) + '</div>')
    work = ipal(0) + pal + f'<div class="sheetwrap"><div class="page-sheet">{sheet}</div></div>'
    right = (sec('Data') + padn(
        field('Source', 'Project Manager · Incident timeline', 'select'),
        field('For', 'The Incident chosen when generating', 'select'),
        '<div class="fld"><label>Columns</label><div class="rowgap">' + chips('Time', 'Event', 'Source', 'Actor') + '<span class="chip">+ Add</span></div></div>', gap=8)
        + sec('Layout') + padn(fields(field('Sort', 'Time, oldest first', 'select'), field('Group by', 'None', 'select')), gap=8)
        + sec('Show when and repeat') + padn(
        '<div class="fld"><label>Show this block only if</label><div class="rowgap"><span class="cfield">Timeline</span><span class="cfield">has rows</span></div></div>',
        field('Repeat', 'Do not repeat', 'select', 'Or: once per host, per person'), gap=8)
        + sec('Sensitivity and editing') + padn(
        check('Sensitive block (shown in the send preview)', True), field('Why', 'Names of people and accounts'),
        field('People may', 'Add rows and edit text', 'select'), gap=8))
    M.screen('10-template-designer', 'Template designer', 'Template', tgroups(), work, left=libdrawer('Templates', TPL_ROWS), left_title='Report Library',
             right_title='Block: Timeline table', right=right, menu='Template',
             status=('Reporting · Template: Incident report', 'Editing: Incident report (ours) · WIP · copy of standard v4', 'Block 3 of 7 selected'),
             purpose='RP-TPL-01, 02, 06, 07, 08, 09, 10: block palette, page canvas, the selected block\'s typed properties (source and columns, show-when, repeat, sensitive flag). No template text is a control. Prompted fields show as dashed amber boxes.')


# ================================================================ 11 Data sources and parameters
def s11():
    srcs = datagrid(['Source', 'Kind', 'Used by blocks', 'Access'], [
        ['Incident (INC-14)', 'Project Manager record', 'Heading, Summary', 'Yours'],
        ['Incident timeline', 'Project Manager records', 'Timeline', 'Yours'],
        ['Health alerts, host', 'Health Reporter result', 'Timeline', 'Yours'],
        ['Backup duration', 'Analytics display', 'Chart', 'Yours'],
        ['Catalogue facts: db-host-3', 'Connection catalogue', 'Summary', 'Yours'],
    ], sel=1)
    params = datagrid(['Parameter', 'Question', 'Default', 'Needed'], [
        ['Incident', 'Which incident?', 'Resolved one', 'Yes'],
        ['Host', 'Which host?', 'From incident', 'No'],
        ['Period', 'Not used here', '–', '–']], sel=0)
    prompts = datagrid(['Field', 'Guidance shown', 'To send'], [
        ['Impact', 'Who was affected, how long', 'Needed'],
        ['Cause', 'What happened, plainly', 'Needed'],
        ['Root cause', 'Why it could happen', 'Needed'],
        ['Resolution', 'What fixed it', 'Needed'],
        ['Follow-ups', 'Actions, owners, dates', 'Optional']])
    work = ipal(1) + pad(
        panel2('Data sources', srcs, '<span class="chip a">+ Add a source</span>'),
        '<div class="cols2">' + panel2('Questions asked when generating', params) + panel2('Prompted fields', prompts, '<span class="sub">a person writes these</span>') + '</div>',
        panel2('Data for the preview', '<div class="two" style="display:grid;gap:12px">' + field('Preview with', 'Real incident: INC-14 (you may see it)', 'select') + field('Or', 'Sample incident built into the template', 'select') + '</div>', '<span class="sub">Preview never sends or saves a report</span>'), gap=10)
    right = (sec('Fields of: Incident timeline')
             + '<div class="pad" style="gap:2px;padding-top:4px">' + ''.join(check(x, o) for x, o in [('Time', True), ('Event', True), ('Source', True), ('Actor', True), ('Severity', False), ('Linked alert', False), ('Note', False)]) + '</div>'
             + '<div class="help">Pick fields; do not type them. A field you cannot see shows as a gap in the report, never a guess.</div>'
             + sec('Check') + props([('Permissions', st('Passed', 'ok')), ('Used fields', '4 of 7'), ('Unused source', 'none'), ('Sensitive blocks', '1')]))
    M.screen('11-template-sources', 'Data sources and parameters', 'Template', tgroups(), work, left=libdrawer('Templates', TPL_ROWS), menu='Template',
             right_title='Field picker', right=right, status=('Reporting · Template: Incident report', '5 sources · 3 questions · 5 prompted fields'),
             purpose='RP-TPL-04, 05, 08: where each block\'s data comes from, the questions asked when a report is generated, and the fields a person must write. The field picker is a list of checkboxes, never typed code.')


# ================================================================ 12 Header, footer, styles, preview
def s12():
    form = (pad(
        sec('Header and footer'),
        fields(field('Left of header', 'Report name', 'select'), field('Right of header', 'Classification', 'select'),
               field('Left of footer', 'Generated date and time', 'select'), field('Right of footer', 'Page n of N', 'select')),
        field('Classification', 'Internal', 'select', 'The list your organisation uses'),
        check('Show header on the first page', False), sec('Styles (organisation set: Corporate 2026)'),
        datagrid(['Style', 'Font', 'Size', 'Colour', 'Space after'], [['Body', 'Inter', '11 pt', 'Text', '6 pt'], ['Heading 1', 'Inter bold', '18 pt', 'Dark blue', '10 pt'],
                                                                     ['Heading 2', 'Inter bold', '14 pt', 'Dark blue', '6 pt'], ['Table', 'Inter', '10 pt', 'Text', '0 pt'], ['Caption', 'Inter italic', '9 pt', 'Grey', '4 pt']], sel=1),
        '<div class="help" style="padding:0">Fonts must exist in every output format; unavailable fonts fall back, and Robin says which.</div>',
        sec('Page'), fields(field('Paper', 'A4', 'select'), field('Margins', '20 mm', 'select'), field('Orientation', 'Portrait', 'select'), field('Table of contents', 'Only if over 4 pages', 'select')), gap=8))
    prev = (f'<div class="sheetwrap"><div class="page-sheet"><div class="hdr"><span>Incident report INC-14</span><span>Internal</span></div>'
            f'<h1 style="font-family:Inter,Arial">Incident INC-14: Nightly backup failed on db-host-3</h1>'
            f'<div style="font-family:Inter;font-size:12px">On 02 Dec 2026 at 01:42 the nightly backup on db-host-3 failed. It was resolved at 03:50, after 2 h 8 min.</div>'
            + stbl(['Time', 'Event', 'Source'], [[a, b, c] for a, b, c in INC_ROWS])
            + '<h2 style="font-family:Inter,Arial;font-size:14px">Impact</h2><div class="prompt"><b>You write this.</b> Impact: who or what was affected.</div>'
            + '<div class="ftr"><span>Generated 03 Dec 2026 09:05</span><span>Page 1 of 3</span></div></div></div>')
    sample = ('<div class="tbar" style="padding:6px 12px"><span class="sub">Preview with</span><div class="seg2"><span class="on">Real data</span><span>Sample data</span></div>'
              '<span class="sub" style="margin-left:auto">Page 1 of 3 · A4 · as the PDF will look</span></div>')
    work = (ipal(2) + '<div style="display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);flex:1;min-height:0">'
            f'<div style="display:flex;flex-direction:column;min-height:0;border-right:1px solid var(--line);overflow:auto">{form}</div>'
            f'<div style="display:flex;flex-direction:column;min-height:0">{sample}{prev}</div></div>')
    M.screen('12-template-styles-preview', 'Header, footer, styles and preview', 'Template', tgroups(), work, left=libdrawer('Templates', TPL_ROWS), menu='Template',
             status=('Reporting · Template: Incident report', 'Preview uses real data you may see'),
             purpose='RP-TPL-02, 03, 12: header and footer content, the shared style set, and a live preview with real or sample data beside it.')


# ================================================================ 13 Report editor
def s13():
    leg = ('<div class="legend"><span><i class="g1"></i>Generated by Robin</span><span><i class="e1"></i>Written or edited by you</span>'
           '<span><i class="p1"></i>Waiting for you to write</span><span><i class="gp"></i>Gap: not available</span></div>')
    ban = ('<div class="banner"><span>' + svg('refresh', 'width:16px;height:16px;vertical-align:-3px') + ' <b>Data changed since 03:52.</b> 2 parts would update; your 3 edits are kept; '
           '<b>1 conflict</b> (Timeline row 5).</span><span class="bl"><span class="b1">Show changes</span><span class="b2">Regenerate</span></span></div>')
    sheet = (
        '<div class="hdr"><span>Incident report INC-14</span><span>Internal</span></div>'
        + gen('<h1 style="margin:0;font-family:Inter,Arial">Incident INC-14: Nightly backup failed on db-host-3</h1>')
        + gen('On 02 Dec 2026 at 01:42 the nightly backup of billing_prod on db-host-3 failed. It was resolved at 03:50, after 2 h 8 min. Responder: A. Chen.')
        + '<div class="blk" style="margin-top:12px"><span class="lab">Timeline</span><span class="flags"><span class="flag s">⚑ Sensitive</span></span>'
        + stbl(['Time', 'Event', 'Source'],
               [[a, b, c] for a, b, c in INC_ROWS[:4]]
               + ['<td colspan=3 style="background:#fff7e0;border-left:3px double #d97706"><b style="font-size:9px;color:#9a3412">EDITED BY YOU</b> &nbsp;03:05 Space freed on /backup (old dumps removed by A. Chen); backup re-run &nbsp;<span class="sub">replaces generated row 5 text</span></td>'.replace('<td', '<td', 1)][0:0]
               + [['<span style="background:#fff7e0;border-left:3px double #d97706;padding:0 3px">03:05</span>', '<span style="background:#fff7e0">Old dumps removed from /backup by A. Chen; backup re-run <b style="font-size:9px;color:#9a3412">EDITED</b></span>', 'Incident record'],
                  ['03:48', 'Backup completed and verified', 'Health Reporter']]) + '</div>'
        + '<div class="blk"><span class="lab">Impact</span>' + edt('Billing exports for 3 finance users were delayed by about 2 hours. No data was lost; the previous night\'s backup was intact.') + '</div>'
        + '<div class="blk"><span class="lab">Root cause</span><div class="prompt"><b>Waiting for you.</b> Root cause, in plain words. Needed before this report can be sent.</div></div>'
        + '<div class="blk"><span class="lab">Previous backup size</span><div class="gap"><b>Gap:</b> not available. Backup log of db-host-3 could not be read at 03:52.</div></div>'
        + '<div class="ftr"><span>Generated 03 Dec 2026 03:52</span><span>Page 1 of 3</span></div>')
    work = leg + ban + f'<div class="sheetwrap"><div class="page-sheet">{sheet}</div></div>'
    right = (sec('Sources and as-of times')
             + datagrid(['Source', 'As of', ''], [['Incident record INC-14', '03:52', st('Current', 'ok')], ['Health alerts, db-host-3', '03:52', st('Newer data', 'warn')],
                                                  ['Backup log, db-host-3', 'unknown', st('Unavailable', 'bad')], ['Catalogue facts', '03:50', st('Current', 'ok')]])
             + sec('This report')
             + props([('Template', 'Incident report v4'), ('Version', '2 of this report'), ('Parameters', 'INC-14'), ('Generated by', 'A. Chen · 03:52'), ('Your edits', '3 parts'), ('Waiting for you', '1 field'), ('Gaps', '1 (see Sources)'), ('Sensitive blocks', '1')])
             + sec('Click a part') + '<div class="help">Selecting a generated part shows its source, the field it came from and when. Editing it turns it into your text; Reset puts the generated text back.</div>')
    groups = [G('Report', [('Generate', 'play')], [('Regenerate', 'refresh'), ('Save', 'doc'), ('Versions', 'history')]),
              G('Edit', [('Prompted field', 'flag')], [('Reset part', 'refresh'), ('Add text', 'text'), ('Move block', 'up')]),
              G('Review', [('Review', 'check')], [('Sign-off', 'sign'), ('Send preview', 'mail')]),
              G('Export', [('PDF', 'pdf')], [('Word', 'doc'), ('ODT', 'doc'), ('Markdown', 'text'), ('HTML', 'export')])]
    M.screen('13-report-editor', 'Report editor', 'Report', groups, work, left=libdrawer('Drafts', DRAFT_ROWS), menu='Report', right_title='Sources', right=right,
             status=('Reporting · Report: Incident report INC-14', 'DRAFT v2', '3 edits · 1 field to write · 1 gap'),
             purpose='RP-RPT, Principles 1 and 2: generated and edited text are visibly different (bar, outline and a word, not colour alone); sources with as-of times; regenerate keeps edits and shows the one conflict; a gap is shown as a gap.')


# ================================================================ 14 Review and sign-off
def review(done=False):
    checks = datagrid(['Check', 'Result'], [
        ['Every prompted field is written', st('Passed', 'ok') if done else st('1 left: Root cause', 'warn')], ['No gaps in generated data', st('1 gap: backup size', 'warn')],
        ['Data is newer than 24 h', st('Passed', 'ok')], ['Output formats built', st('Passed', 'ok')], ['No credentials or SQL text', st('Passed', 'ok')],
        ['Report size under 50 MB', st('Passed · 0.4 MB', 'ok')], ['Backup proof for db-host-3', st('Unknown', '')]])
    chg = ('<div class="diffr"><span class="k a">Added</span><span>Impact (your text, 2 sentences)</span></div><div class="diffr"><span class="k c">Changed</span><span>Timeline row 5, your wording replaces the generated text</span></div>'
           '<div class="diffr"><span class="k c">Changed</span><span>Duration 1 h 58 min to 2 h 8 min (new data at 03:52)</span></div><div class="diffr"><span class="k r">Removed</span><span>Previous backup size (gap, source unreachable)</span></div>')
    sens = ('<div class="step"><span class="num warn">!</span><div><b>Timeline</b>: names of people and accounts. Included in the Word and PDF files.<div class="sub">Set by the template; you cannot unset it.</div></div></div>')
    second = ('<div class="step"><span class="num ok">2</span><div><b>M. Silva</b> · Security<div class="sub">Approved version 2 · today 09:40</div></div><span style="margin-left:auto">' + st('Approved', 'ok') + '</span></div>' if done else
              '<div class="step"><span class="num warn">2</span><div><b>M. Silva</b> · Security<div class="sub">Waiting. Approves after step 1</div></div><span style="margin-left:auto">' + st('Waiting') + '</span></div>')
    sign = ('<div class="step"><span class="num ok">1</span><div><b>R. Okafor</b> · Head of IT operations<div class="sub">Approved version 2 · today 09:12</div></div><span style="margin-left:auto">' + st('Approved', 'ok') + '</span></div>'
            + second + '<div class="step"><span class="num">!</span><div><b>A. Chen</b> generated this report<div class="sub">May not approve it (template rule).</div></div></div>')
    comments = ('<div class="step"><div><b>R. Okafor</b> <span class="sub">09:12</span><br>Approved. Please name the owner of each follow-up before the next review.</div></div>'
                + ('<div class="step"><div><b>M. Silva</b> <span class="sub">09:40</span><br>Approved. Backup proof still unknown for db-host-3; track under INC-14.</div></div>' if done else ''))
    work = (wizard(['Checks', 'Changes', 'Sign-off', 'Send preview'], 3 if done else 2) + pad(
        '<div class="cols2">' + panel2('Checks before sign-off', checks, st('All passed or noted', 'ok') if done else st('2 need you', 'warn')) + '<div style="display:flex;flex-direction:column;gap:12px">'
        + panel2('Sign-off · version 2', sign, stt('APPROVED') if done else stt('PENDING')) + panel2('Sensitive blocks included', sens) + '</div></div>',
        '<div class="cols2">' + panel2('What changed since version 1 (sent 02 Dec 17:40)', chg) + panel2('Approver comments', comments) + '</div>', gap=10))
    right = (sec('This version') + props([('Report', 'Incident report INC-14'), ('Version', '2'), ('Template', 'Incident report v4 · APPROVED'), ('Status', stt('APPROVED') if done else stt('PENDING')),
                                          ('Frozen', 'Yes, v2 is frozen' if done else 'When all have approved'), ('Send', 'Needs report.send')])
             + sec('History') + timeline(([('Today 09:40', 'M. Silva approved v2', 'ok')] if done else []) + [('Today 09:12', 'R. Okafor approved v2', 'ok'), ('Today 08:40', 'Sent for sign-off by A. Chen', ''), ('02 Dec 17:40', 'v1 created from INC-14', '')])
             + padn(f'<div class="btnrow"><span class="b2{"" if done else " off"}">Send preview</span></div>',
                    f'<div class="help" style="padding:0">{"All approvers have approved. Nothing has been sent." if done else "Available when every approver has approved and nothing is waiting for you."}</div>'))
    groups = [G('Review', [('Check', 'check')], [('Compare', 'compare'), ('Versions', 'history')]), G('Sign-off', [('Approve', 'sign')], [('Ask for changes', 'warn'), ('Remind', 'bell')]),
              G('Send', [('Send preview', 'mail')], [('Save to folder', 'folder')])]
    return work, right, groups


def s14():
    work, right, groups = review(False)
    M.screen('14-review-signoff', 'Review and sign-off', 'Report', groups, work, left=libdrawer('Awaiting sign-off', SIGN_ROWS), menu='Report', right_title='Version', right=right,
             status=('Reporting · Report: Incident report INC-14', 'PENDING · 1 of 2 approved', 'Not sent'),
             purpose='RP-D4, RP-RPT review and sign-off: checks, what changed since the last version, sensitive blocks, approvers in order with person, time and exact version, the generator barred from approving, and approver comments. Send is not offered until all have approved.')


def s15():
    work, right, groups = review(True)
    body = ('<div class="sub" style="margin-top:-4px">Nothing has been sent. Check what goes where, then send.</div>'
            + fields(field('Subject', 'Incident report INC-14: nightly backup failed on db-host-3'), field('Profile', 'Operations mail (SMTP)', 'select'), cols=1)
            + '<div class="fld"><label>Recipients</label>'
            + datagrid(['Address', 'Approved?'], [['ops-leads@corp.example', st('Approved domain', 'ok')], ['auditors@audit.example', st('Approved domain', 'ok')], ['j.smith@partner.example', st('Blocked: domain not approved', 'bad')]]) + '</div>'
            + '<div class="fld"><label>What is included</label>' + datagrid(['File', 'Sensitive blocks'], [['Incident-INC-14.pdf · 0.4 MB', '⚑ Timeline'], ['Incident-INC-14.docx · 0.1 MB', '⚑ Timeline']]) + '</div>'
            + '<div class="sub">Remove the blocked address, or ask an administrator to approve the domain. Sign-off complete: R. Okafor, M. Silva.</div>')
    groups = [G('Send', [('Send', 'send')], [('Send preview', 'mail'), ('Save to folder', 'folder')]), G('Check', [('Recipients', 'user')], [('Sensitive', 'flag'), ('Formats', 'export')])]
    M.screen('15-send-preview', 'Send preview', 'Send', groups, over(work, dialog('Send preview · Incident report INC-14 v2', body, ('Cancel', 'Send to 2 recipients'), 540)), left=libdrawer('Awaiting sign-off', SIGN_ROWS), menu='Send', right_title='Version', right=right,
             status=('Reporting · Send preview: Incident report INC-14 v2', 'APPROVED · nothing sent', '1 recipient blocked'),
             purpose='RP-D7, section 8: exactly what will be sent to whom. Send is a separate act. An unapproved recipient is blocked with the reason; the button names how many will receive it.')


# ================================================================ 16 Schedules (time) and 17 event trigger
SCHED_GRID = lambda sel: datagrid(['Schedule', 'Starts when', 'Next', 'Result', 'Sends?'], [
    ['Weekly estate summary', 'Weekly, Mon 07:00', 'Mon 07:00', 'Draft for D. Calford', 'No'],
    ['Weekly availability', 'Weekly, Fri 16:00', 'Fri 16:00', 'Draft for A. Chen', 'No'],
    ['Monthly availability', 'Monthly, 1st 06:00', '1 Jan', 'Draft for D. Calford', 'No'],
    ['Incident report on resolve', 'Incident resolved', 'on event', 'Draft for responder', 'No'],
    ['Quarterly access review', 'Quarterly, day 5', 'paused', 'Draft for M. Silva', 'After sign-off']], sel=sel)
SCHED_GROUPS = [G('Schedule', [('New schedule', 'new')], [('Run now', 'play'), ('Pause', 'clock'), ('Delete', 'trash')]), G('Check', [('Test run', 'check')], [('Next runs', 'calendar'), ('History', 'history')])]


def s16():
    form = ('<div class="cols2" style="gap:14px"><div style="display:flex;flex-direction:column;gap:10px">'
            '<div class="fld"><label>Starts</label><div class="seg2"><span>On demand</span><span class="on">On a schedule</span><span>On an event</span><span class="dim">On data condition</span></div><div class="hp">Data conditions come after 0.4</div></div>'
            + fields(field('Repeat', 'Weekly', 'select'), field('On', 'Monday', 'select'), field('At', '07:00'), field('Time zone', 'Europe/London', 'select'))
            + field('Template', 'Estate summary for management · v2 APPROVED', 'select') + '</div>'
            '<div style="display:flex;flex-direction:column;gap:10px">'
            '<div class="fld"><label>Questions answered by rule</label>' + datagrid(['Question', 'Answer'], [['Period', 'Last week (previous calendar week, in that zone)'], ['Host group', 'All production hosts'], ['Include chart', 'Yes']]) + '</div>'
            '<div class="fld"><label>What happens</label>' + check('Make a draft and tell D. Calford', True) + check('Send after sign-off', False)
            + '<div class="hp">Off: sending needs automatic outward delivery, switched on by an administrator (now off)</div></div></div></div>')
    work = pad(panel2('Schedules and triggers', SCHED_GRID(0), '<span class="chip a">+ New schedule</span>'),
               panel2('Weekly estate summary', form, '<span class="chip a">On</span> <span class="b1" style="padding:2px 10px">Run now</span>'), gap=10)
    right = (sec('Next runs') + '<div class="pad" style="gap:2px">' + ''.join(f'<div class="diffr"><span style="width:84px;flex:none;color:var(--muted)">{a}</span><span>{b}</span></div>' for a, b in [('Mon 07 Dec', 'Covers 30 Nov to 06 Dec'), ('Mon 14 Dec', 'Covers 07 to 13 Dec'), ('Mon 21 Dec', 'Covers 14 to 20 Dec')]) + '</div>'
             + sec('Last runs') + timeline([('Mon 07:00', 'Draft made for D. Calford. Nothing sent.', 'ok'), ('30 Nov 07:00', 'Draft made. Reviewed and sent by D. Calford.', 'ok'), ('23 Nov 07:00', 'Draft failed: Health Reporter result unreadable. Next run unaffected.', 'bad')])
             + '<div class="help">A scheduled or triggered report never sends by itself. Missed runs: see the gaps list.</div>')
    M.screen('16-schedules', 'Schedules (time)', 'Schedule', SCHED_GROUPS, work, left=libdrawer('Scheduled', SCHED_ROWS), menu='Report', right_title='Next runs and history', right=right,
             status=('Reporting · Schedules', '5 schedules · automatic sending: off'),
             purpose='RP-D5, RP-TRG: the schedule list and the form for a time schedule: repeat, zone, questions answered by rule ("last week"), result is a draft, send choice disabled with its reason.')


def s17():
    body = ('<div class="cols2" style="gap:14px"><div style="display:flex;flex-direction:column;gap:10px">'
            '<div class="fld"><label>Starts</label><div class="seg2"><span>On demand</span><span>On a schedule</span><span class="on">On an event</span><span class="dim">On data condition</span></div></div>'
            + field('Event', 'An incident is resolved', 'select', 'Project Manager') + field('Only for', 'Any severity · Project: Operations', 'select')
            + field('The draft goes to', 'The incident\'s responder', 'select', 'If none: the incident owner') + '</div>'
            '<div style="display:flex;flex-direction:column;gap:10px">'
            + field('Template', 'Incident report · v4 APPROVED', 'select') + field('Question: Incident', 'The incident that was resolved', 'select')
            + '<div class="fld"><label>What happens</label>' + check('Make a draft and tell the person', True) + check('Send after sign-off', False)
            + '<div class="hp">Disabled: automatic outward delivery is off</div></div></div></div>')
    work = pad(panel2('Schedules and triggers', SCHED_GRID(3), '<span class="chip a">+ New schedule</span>'), gap=10)
    right = (sec('Last runs of this trigger') + timeline([('02 Dec 03:50', 'INC-14 resolved. Draft made for A. Chen. Nothing sent.', 'ok'), ('27 Nov 11:12', 'INC-12 resolved. Draft made for D. Calford.', 'ok'), ('19 Nov 08:30', 'INC-09 resolved. Draft failed: timeline unreadable.', 'bad')])
             + '<div class="help">The trigger sends nothing. The responder reviews, edits and sends.</div>')
    M.screen('17-event-trigger', 'Event trigger', 'Schedule', SCHED_GROUPS, over(work, dialog('Schedule · Incident report on resolve', body, ('Cancel', 'Save'), 620)), left=libdrawer('Scheduled', SCHED_ROWS), menu='Report', right_title='History', right=right,
             status=('Reporting · Schedules', 'Event: incident resolved', 'Automatic sending: off'),
             purpose='RP-D5, RP-TRG: the event trigger (an incident resolved), who gets the draft, and the same send guard. Data-condition triggers shown as after 0.4.')


# ================================================================ 18 Delivery
def s18():
    prof = datagrid(['Profile', 'How', 'Where', 'State'], [['Operations mail', 'E-mail (SMTP)', 'smtp.corp.example', st('Tested', 'ok')],
                                                           ['Audit folder', 'Save to folder', '\\\\files\\reports\\audit', st('Tested', 'ok')],
                                                           ['Board mail', 'E-mail (SMTP)', 'smtp.corp.example', st('Not tested')]], sel=0)
    rec = datagrid(['Recipient', 'Kind', 'Set by'], [['corp.example', 'Domain', 'Administrator'], ['audit.example', 'Domain', 'Administrator'], ['Operations leads (4)', 'Group', 'D. Calford'], ['Auditors (3)', 'Group', 'M. Silva']])
    log = datagrid(['When', 'Report', 'To', 'Profile', 'By', 'Outcome'], [
        ['03 Dec 09:20', 'Monthly summary: Nov', 'j.smith@partner.example', 'Operations mail', 'R. Okafor', st('Blocked: not approved', 'bad')],
        ['02 Dec 17:45', 'Access review: Q3', 'auditors@audit.example', 'Operations mail', 'M. Silva', st('Sent', 'ok')],
        ['02 Dec 07:05', 'Weekly estate summary', 'Audit folder', 'Audit folder', 'D. Calford', st('Saved', 'ok')],
        ['30 Nov 16:02', 'Weekly availability', 'ops-leads@corp.example', 'Operations mail', 'A. Chen', st('Outcome unknown', 'warn')],
        ['27 Nov 11:40', 'Incident report INC-12', 'ops-leads@corp.example', 'Operations mail', 'A. Chen', st('Failed: refused', 'bad')]], sel=3)
    detail = ('<div style="font-size:12.5px"><b>Weekly availability</b> to ops-leads@corp.example · 30 Nov 16:02 by A. Chen<br><span class="sub">The mail server closed the connection after the message was sent. Robin cannot tell whether it arrived.'
              ' It is <b>not retried</b>. Check with the recipients, then record what you found.</span></div>'
              '<div class="btnrow" style="margin-top:8px"><span class="b1">It arrived</span><span class="b1">It did not arrive</span><span class="b1">Leave as unknown</span></div>')
    rules = props([('Outward delivery', 'On (administrator)'), ('Send needs', 'report.send'), ('Blocked address', 'Removed or domain approved first'), ('Kept', 'Reports 2 years · log 1 year'), ('Largest report', '50 MB')])
    work = pad('<div class="cols21">' + panel2('Delivery profiles', prof, '<span class="chip a">+ New profile</span>') + panel2('Approved recipients', rec, '<span class="sub">Anyone else is blocked</span>') + '</div>',
               panel2('Send log', log, '<span class="chip a">All</span> <span class="chip">Problems 3</span>'),
               '<div class="cols21">' + panel2('Selected entry: outcome unknown', detail) + panel2('Rules', rules) + '</div>', gap=10)
    groups = [G('Profile', [('New profile', 'new')], [('Test', 'check'), ('Edit', 'gear'), ('Delete', 'trash')]), G('Recipients', [('Add recipient', 'user')], [('New group', 'user'), ('Remove', 'trash')]),
              G('Log', [('Open entry', 'doc')], [('Confirm outcome', 'check'), ('Export log', 'export')])]
    M.screen('18-delivery', 'Delivery', 'Send', groups, work, left=libdrawer('Sent', [('ok', 'Access review: Q3', 'sent · auditors@audit.example', '02 Dec'), ('bad', 'Monthly summary: November', 'blocked · recipient not approved', 'today'), ('warn', 'Weekly availability', 'outcome unknown', '30 Nov')]), menu='Send',
             status=('Reporting · Delivery', '1 blocked · 1 outcome unknown · 1 failed', 'Outward delivery: on (administrator)'),
             purpose='RP-D6, RP-D7, section 8: e-mail and folder profiles, approved recipients an administrator controls, the send log with blocked, failed and outcome-unknown sends (never retried), and how to record what is known.')


# ================================================================ 19 Library
def s19():
    grid = datagrid(['Template', 'Kind', 'Status', 'Version', 'Used by', 'Changed'], [
        ['Incident report', 'Standard', stt('APPROVED'), 'v4', '12 reports', 'Robin 0.4'], ['Access review and evidence pack', 'Standard', stt('APPROVED'), 'v3', '4 reports', 'Robin 0.4'],
        ['Asset register and expiries', 'Standard', stt('APPROVED'), 'v2', '6 reports', 'Robin 0.4'], ['Estate summary for management', 'Standard', stt('APPROVED'), 'v2', '9 reports', 'Robin 0.4'],
        ['Availability and health', 'Standard', stt('APPROVED'), 'v2', '15 reports', 'Robin 0.4'],
        ['Estate summary (ours)', 'Ours', stt('WIP'), 'v3', 'none yet', '1 h · you'], ['Weekly availability', 'Ours', stt('WIP'), 'v1', 'none yet', 'yesterday · A. Chen'],
        ['Incident report (our layout)', 'Ours', stt('DRAFT'), 'v2', 'none yet', '3 days ago'], ['Access review (ours)', 'Ours', stt('PENDING'), 'v1', 'awaits approval', 'today · M. Silva']], sel=0)
    work = toolbar(chips('All', 'Standard', 'Ours', 'In progress', on=0), search='Search templates') + pad(
        grid, '<div class="sub">Standard templates are read-only and approved with Robin. Copy one to change it. A report remembers the template version it used. WIP is being written, DRAFT is ready to review, PENDING awaits approval, APPROVED can be used.</div>', gap=8)
    right = (sec('Incident report (standard)') + props([('Status', stt('APPROVED')), ('Version', 'v4'), ('Sign-off', 'Optional (a copy may require it)'), ('Formats', 'PDF, Word, ODT, Markdown, HTML'), ('Needs', 'Project Manager incidents'), ('Blocks', '7 · 1 sensitive · 5 prompted fields')])
             + sec('Versions') + timeline([('v4 · Robin 0.4', 'Timeline now includes alerts', 'ok'), ('v3', 'Prompted fields added', ''), ('v2', 'Sign-off block', ''), ('v1', 'First version', '')])
             + sec('Copy to change it') + padn(fields(field('Name', 'Incident report (ours)'), field('Folder', 'Operations', 'select'), cols=1), check('Tell me when the standard template changes', True),
                                              '<div class="btnrow"><span class="b2">Make my copy</span><span class="b1">Preview</span></div>', '<div class="help" style="padding:0">Your copy starts as WIP.</div>'))
    groups = [G('Template', [('New template', 'new')], [('Copy', 'copy'), ('Open', 'doc'), ('Delete', 'trash')]), G('Status', [('Ask approval', 'sign')], [('Approve', 'check'), ('Versions', 'history')]), G('Files', [('Import', 'import')], [('Export', 'export'), ('Git', 'git')])]
    M.screen('19-template-library', 'Template library', 'Template', groups, work, left=libdrawer('Templates', TPL_ROWS), menu='Template', right_title='Selected template', right=right,
             status=('Reporting · Templates', '14 templates', 'APPROVED 7 · PENDING 1 · DRAFT 2 · WIP 4'),
             purpose='RP-LIB, RP-TPL-11, 13: all templates with status and version, the five standard ones read-only, versions, and copying a standard template to change it. Export, import and Git are file actions.')


for f in (s10, s11, s12, s13, s14, s15, s16, s17, s18, s19):
    f()

M.notes = '''
## Decisions for the owner

1. **Generated versus edited** is marked by a bar, an outline *and* a word on the part ("Generated", "Edited by you"), plus dashed amber boxes for fields waiting for a person, and dotted grey for gaps. The unit of marking is the block part (a paragraph, a table row, a prompted field), not single words.
2. **Regenerate keeps edits.** A banner counts what would change and names conflicts; the person chooses per conflict (keep mine / take new / show both). Nothing is overwritten.
3. **Sign-off is in order**, shows person, time and exact version, and the person who generated the report is barred from approving when the template says so (shown, with the rule).
4. **Send preview is a dialog**, not a step that sends. Send names how many recipients will receive it and is disabled until sign-off is complete; a blocked recipient is shown with its reason and must be removed (only an administrator can approve a domain).
5. **Standard templates are read-only.** A copy starts at WIP and has its own life; an option can notify the owner when the standard template changes.
6. **Event and scheduled runs only make drafts**; the "send after sign-off" box is shown but disabled with its reason while automatic outward delivery is off.
7. **Outcome unknown** is a send-log state with a *Confirm outcome* action, never retried.
8. **Library drawer** filters change per screen (templates, drafts, awaiting sign-off, scheduled, sent).
9. The right drawer is the properties of the selected block on the designer, and Sources on the editor.

## Gaps found in the specification

* **Marking unit and conflict rules** for generated versus edited text (paragraph, row, field; what counts as a conflict; can a person reset one part) are not defined.
* **"As of" model:** one data time per report or per source; whether one block can be refreshed alone; what "newer data" means for a report that is already in review.
* **What a person who lacks access to a source sees:** a gap, a hidden block or a refusal (RP-D8 says only that they use data they may already see).
* **Sign-off details:** order versus parallel, reject / ask for changes, delegation, expiry when the report changes, who is named (per template or per report), and the permission for approving a *template* (only `report.signoff` for reports is listed).
* **Report versions** versus template versions: numbering, what freezes, and whether editing after approval makes a new version (section 6 says so, not how it is shown).
* **Header and footer:** the list of fields, the classification values, and whether the first page differs.
* **Styles:** how the organisation style set is shared, which fonts every format has, and the fallback.
* **Conditions and repeats:** the vocabulary of typed conditions (rows exist, value compares, parameter) and what a repeat can group by.
* **Prompted fields:** whether "needed to send" is a per-field setting and whether guidance text is localised.
* **Recipients:** cc/bcc, subject and body templates, e-mail body versus attachment per format, default recipients per template, how a named group links to Project Manager contacts.
* **Folder delivery:** path owner (server or client), naming, overwrite rule, permission to write.
* **Standard template updates:** how a copy learns of a newer standard version and how differences are merged.
* **Event triggers:** filters (severity, project), how the "right person" is chosen, what happens if none; missed schedule runs; how long unreviewed drafts are kept.
* **Preview:** whether real-data preview is logged and what sample data a template carries.
* **Charts in documents:** size, alternative text and what a chart shows when its display is unavailable.
* **Resolution of a blocked send:** whether the draft can be sent to the remaining recipients, or must be fixed first.
'''
M.finish()
