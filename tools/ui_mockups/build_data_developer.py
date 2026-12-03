"""Data Developer: working-screen mockups (docs/DATA_DEVELOPER.md).  Run: python3 tools/ui_mockups/build_data_developer.py"""
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parts import *   # noqa: F401,F403
import lib

# ---- module-specific icons and CSS -----------------------------------------------------------------------------
lib.ICONS.update({
    'commit': '<circle cx="12" cy="12" r="4"/><path d="M3 12h5M16 12h5"/>',
    'merge': '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="12" r="2"/><path d="M6 7v10M6 9c0 3 4 3 10 3"/>',
    'push': '<path d="M12 21V8M7 13l5-5 5 5M5 3h14"/>',
    'pull': '<path d="M12 3v13M7 11l5 5 5-5M5 21h14"/>',
    'mask': '<path d="M4 8c0-2 4-3 8-3s8 1 8 3v4c0 4-3 7-8 8-5-1-8-4-8-8z"/><path d="M8 11h2M14 11h2M9 15c2 1 4 1 6 0"/>',
    'flow': '<rect x="3" y="4" width="6" height="5"/><rect x="15" y="4" width="6" height="5"/><rect x="9" y="15" width="6" height="5"/><path d="M9 6.5h6M6 9v3h12V9M12 12v3"/>',
    'stop': '<rect x="6" y="6" width="12" height="12"/>',
    'undo': '<path d="M9 7L4 12l5 5M4 12h11a5 5 0 010 10"/>',
    'filter': '<path d="M3 5h18l-7 8v6l-4-2v-4z"/>',
    'tag': '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1"/>',
    'dice': '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 8h.5M16 8h.5M12 12h.5M8 16h.5M16 16h.5"/>',
    'table': '<rect x="3" y="4" width="18" height="16"/><path d="M3 9h18M3 14h18M9 4v16"/>',
    'eye': '<path d="M2 12c3-5 6-7 10-7s7 2 10 7c-3 5-6 7-10 7s-7-2-10-7z"/><circle cx="12" cy="12" r="3"/>',
    'list': '<path d="M8 6h13M8 12h13M8 18h13M3 6h.5M3 12h.5M3 18h.5"/>',
})
lib.CSS += """
.right{width:268px}
.st.run{color:var(--accent);border-color:var(--accent)}.st.unk{color:var(--muted);border-style:dashed}.st.skip{color:var(--muted)}
.br.cur{background:var(--accent-soft);font-weight:600}
.banner{display:flex;gap:10px;align-items:flex-start;padding:9px 12px;border-radius:8px;border:1px solid var(--danger);background:rgba(220,38,38,.07);font-size:13px}
.banner.warn{border-color:var(--warn);background:rgba(180,83,9,.08)}.banner.ok{border-color:var(--ok);background:rgba(21,128,61,.07)}.banner.info{border-color:var(--accent);background:var(--accent-soft)}
.banner b{display:block}.banner .bgl{font-size:16px;line-height:1.2}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:10px;min-height:0}
.card{border:1px solid var(--island-border);border-radius:8px;background:var(--island);display:flex;flex-direction:column;min-width:0}
.card>.ch{font-weight:700;font-size:12px;padding:6px 10px;border-bottom:1px solid var(--line);display:flex;gap:8px;align-items:center}
.card>.ch .w{margin-left:auto;font-weight:400;color:var(--muted);font-size:11.5px}
.card.dg{border-color:var(--danger)}.card.dg>.ch{color:var(--danger)}
.ft{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.files{font-size:12.5px;padding:4px 6px;font-family:ui-monospace,Menlo,Consolas,monospace}
.files div{padding:2px 6px;border-radius:4px;display:flex;gap:6px;white-space:nowrap}.files .sel{background:var(--accent-soft)}
.files .m{margin-left:auto;font-weight:700}.files .m.a{color:var(--ok)}.files .m.u{color:var(--warn)}.files .m.d{color:var(--danger)}
.lim{width:100%;border-collapse:collapse;font-size:12px}.lim td{padding:4px 6px;border-bottom:1px solid var(--line);vertical-align:top}.lim td:first-child{color:var(--muted);width:42%}
.pbtn{display:inline-flex;gap:6px;align-items:center;padding:5px 12px;border-radius:var(--ctl);border:1px solid var(--accent);background:var(--accent);color:#fff;font-size:12.5px;font-weight:600}
.gbtn{display:inline-flex;gap:6px;align-items:center;padding:5px 12px;border-radius:var(--ctl);border:1px solid var(--island-border);background:var(--island);font-size:12.5px}
.gbtn.dis{opacity:.5}.pbtn.dis{opacity:.45}.gbtn.dg{border-color:var(--danger);color:var(--danger)}
.p8{padding:8px}.p8c{padding:8px;display:flex;flex-direction:column;gap:6px;align-items:flex-start}.ft2{display:flex;gap:6px;flex-wrap:wrap;padding:0 8px 8px}
.pad>*{flex-shrink:0}.st,.grid td.n{white-space:nowrap}.canvas text{stroke:none}
.st.wr{white-space:normal;border-radius:8px}
.mut{color:var(--muted);font-size:11.5px}.small{font-size:12px}
.bar2{height:8px;border-radius:4px;background:var(--hover);overflow:hidden}.bar2 i{display:block;height:100%;background:var(--accent)}
"""

MENUS = ['Source', 'Compare', 'Deploy', 'Data', 'View', 'Applications', 'Window', 'Help']
GLYPH = {'ok': '✓', 'bad': '✕', 'warn': '▲', 'unk': '?', 'run': '●', 'skip': '–'}


def s(kind, text):
    return f'<span class="st {kind}{" wr" if len(text) > 24 else ""}">{GLYPH[kind]} {e(text)}</span>'


def streams(cur):
    b = board([('Needs action', 3, [('bad', 'Deploy: Billing schema v42', 'step 3 failed'), ('warn', 'Capture: Orders to mart', '2 m behind'), ('warn', 'Drift: Billing', 'differs from files')]),
               ('Running', 2, [('ok', 'Pipeline: orders to mart', '2 m 10 s'), ('ok', 'Replication: Orders replica', 'lag 1.2 s')]),
               ('Idle', 4, [('unk', 'Compare: Orders and staging', 'last run 2 d'), ('unk', 'Pipeline: nightly export', 'next 02:00'), ('unk', 'Masked copy: Orders test', 'ready'), ('unk', 'Import: customers.csv', 'done')])])
    marker = f'<span>{e(cur)}</span>'
    i = b.find(marker)
    if i > 0:
        j = b.rfind('<div class="br">', 0, i)
        b = b[:j] + '<div class="br cur">' + b[j + len('<div class="br">'):]
    return b


def gb(label, icon='doc', dis=False):
    return f'<span class="gbtn{" dis" if dis else ""}">{svg(icon, "width:14px;height:14px")}{e(label)}</span>'


def pb(label, icon='play', dis=False):
    return f'<span class="pbtn{" dis" if dis else ""}">{svg(icon, "width:14px;height:14px")}{e(label)}</span>'


def banner(kind, glyph, title, text):
    return f'<div class="banner {kind}"><span class="bgl">{glyph}</span><div><b>{e(title)}</b>{e(text)}</div></div>'


def card(title, body, extra='', cls=''):
    return f'<div class="card {cls}"><div class="ch"><span>{e(title)}</span><span class="w">{e(extra)}</span></div>{body}</div>'


def limits(rows, engine):
    t = ''.join(f'<tr><td>{e(a)}</td><td>{b if b.startswith("<") else e(b)}</td></tr>' for a, b in rows)
    return f'{sec("Limits for " + engine)}<table class="lim">{t}</table>'


def sparkline(vals, w=300, h=70, color='var(--accent)', thr=None, unit=''):
    mx = max(vals) * 1.15 or 1
    pts = ' '.join(f'{i * (w - 10) / (len(vals) - 1) + 5:.1f},{h - 6 - v / mx * (h - 14):.1f}' for i, v in enumerate(vals))
    t = f'<line x1="0" y1="{h - 6 - thr / mx * (h - 14):.1f}" x2="{w}" y2="{h - 6 - thr / mx * (h - 14):.1f}" stroke="var(--warn)" stroke-dasharray="4 3"/>' if thr else ''
    return f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:{h}px"><polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>{t}</svg>'


M = Module('data_developer', 'Data Developer', menus=MENUS, dock=6, instance='Data Developer #1', left_title='Streams')
SH = 'ENV'

# ---- 10 Source control ------------------------------------------------------------------------------------------
files = ('<div class="files"><div>▾ billing/</div><div style="padding-left:16px">▾ tables/</div>'
         '<div class="sel" style="padding-left:32px">invoice.sql<span class="m u">M</span></div><div style="padding-left:32px">invoice_line.sql<span class="m u">M</span></div>'
         '<div style="padding-left:32px">customer.sql</div><div style="padding-left:32px">payment.sql</div>'
         '<div style="padding-left:16px">▾ types/</div><div style="padding-left:32px">invoice_status.sql<span class="m a">A</span></div>'
         '<div style="padding-left:16px">▸ views/ (4)</div><div style="padding-left:16px">▸ routines/ (7)</div><div style="padding-left:16px">▸ sequences/ (3)</div>'
         '<div>▾ migrations/</div><div style="padding-left:16px">0041_add_payment_index.sql</div><div style="padding-left:16px">0042_invoice_status.sql<span class="m a">A</span></div></div>')
diff1 = code('@@ billing/tables/invoice.sql\n  issued_on date NOT NULL,\n- total numeric(12,2) NOT NULL,\n+ total_amount numeric(14,2) NOT NULL,\n- legacy_ref text,\n- status text DEFAULT \'open\',\n+ status invoice_status DEFAULT \'open\',\n+ due_on date,\n  PRIMARY KEY (id)', {3: 'del', 4: 'add', 5: 'del', 6: 'del', 7: 'add', 8: 'add'})
hist = datagrid(['Commit', 'Message', 'Author', 'When'], [['7be21f0', 'Add invoice status type', 'D. Calford', 'today 09:40'], ['a41c9e2', 'Index payment by invoice (0041)', 'M. Rossi', 'yesterday'],
                                                         ['c0d3a55', 'Export structure from Development', 'D. Calford', '30 Nov'], ['91ff0b4', 'Initial export of Billing', 'D. Calford', '28 Nov']], sel=0)
work = (itabs(['Changes · 3', 'History', 'Branches · 4', 'Remotes · 1'], 0) + pad(
    f'<div class="cols2" style="grid-template-columns:230px 1fr">{card("Structure as files", files, "feature/invoices")}{card("Difference from last commit", f"<div class=p8>{diff1}</div>", "invoice.sql")}</div>',
    f'<div class="cols2" style="grid-template-columns:1fr auto;align-items:end">{field("Commit message", "Add invoice status type and due date", "area")}<div class="ft">{pb("Commit 3 files", "commit")}{gb("Commit and push", "push")}</div></div>',
    card('History', hist, 'feature/invoices'), gap=10))
right = (sec('Branches') + props([('● feature/invoices', 'current · 1 ahead'), ('  main', 'a41c9e2'), ('  release/2026.4', '2 behind'), ('  hotfix/rounding', 'merged')]) +
         sec('Remote') + props([('origin', 'git@git.example.org:billing.git'), ('Credential', 'SSH key in encrypted store'), ('Last fetch', '12 min ago'), ('Ahead / behind', '1 ahead · 0 behind')]) +
         sec('Environment') + props([('Branch for', 'Development'), ('Drift', s('warn', 'Billing differs'))]) +
         limits([('Structure as files', 'Supported'), ('Kinds exported', 'tables, views, routines, sequences, types, triggers, indexes')], 'PostgreSQL'))
M.screen('10-source-control', 'Source control', 'Source', [
    G('Commit', [('Commit', 'commit')], [('Stage all', 'check'), ('Discard', 'undo')]), G('Branch', [('Branch', 'git')], [('Switch', 'refresh'), ('Merge', 'merge'), ('Tag', 'tag')]),
    G('Remote', [('Push', 'push')], [('Pull', 'pull'), ('Fetch', 'refresh')]), G('Structure', [('Save structure', 'export')], [('Compare to files', 'compare')])],
    left=streams('Drift: Billing'), work=work, right_title='Branches and remotes', right=right, menu='Source', status=('Data Developer · Source control', 'Billing · feature/invoices · 3 uncommitted'),
    purpose='DD-GIT-01, 05, 06, 07: the structure as files, uncommitted changes with a diff, history, branches and the remote; limits for the engine of the selected project.')

# ---- 11 Compare -------------------------------------------------------------------------------------------------
rows = [['billing.invoice', 'table', s('warn', 'Changed · 4 columns'), 'Alter'], ['billing.invoice_line', 'table', s('warn', 'Changed · 1 index'), 'Alter'],
        ['billing.invoice_status', 'type', s('ok', 'Only in files'), 'Create'], ['billing.v_open_invoices', 'view', s('warn', 'Changed · definition'), 'Replace'],
        ['billing.invoice_idx_customer', 'index', s('bad', 'Only in database'), 'Keep (drift)'], ['billing.legacy_ref_cleanup', 'routine', s('bad', 'Only in database'), '<b>Drop</b> · destructive']]
sideA = code('CREATE TABLE billing.invoice (\n  id uuid NOT NULL,\n  customer_id uuid NOT NULL,\n  issued_on date NOT NULL,\n  total numeric(12,2) NOT NULL,\n  legacy_ref text,\n  status text NOT NULL,\n  PRIMARY KEY (id)\n);', {5: 'del', 6: 'del', 7: 'del'})
sideB = code('CREATE TABLE billing.invoice (\n  id uuid NOT NULL,\n  customer_id uuid NOT NULL,\n  issued_on date NOT NULL,\n  total_amount numeric(14,2) NOT NULL,\n  status invoice_status NOT NULL,\n  due_on date,\n  PRIMARY KEY (id)\n);', {5: 'add', 6: 'add', 7: 'add'})
work = (toolbar('<span class="chip a">Files to database</span>', '<span class="chip">Database to database</span>', '<span class="chip">Files to files</span>', f'<span class="spacer"></span>{pb("Make change plan", "play")}') + pad(
    f'<div class="cols2"><div class="card"><div class="ch">Source <span class="w">desired state</span></div><div class="small" style="padding:6px 10px"><b>Files</b> · Billing · feature/invoices @ 7be21f0</div></div>'
    f'<div class="card"><div class="ch">Target <span class="w">Staging</span></div><div class="small" style="padding:6px 10px"><b>Database</b> · Billing · pg-staging · read just now</div></div></div>',
    f'<div class="ft">{chips("Whitespace ignored", "Comments ignored", "Grants included", "Case-sensitive names", "System objects off", on=-1)}<span class="chip a">Kinds: all</span><span class="mut">38 objects are the same and hidden</span></div>',
    card('Differences · 6', datagrid(['Object', 'Kind', 'Difference', 'What the plan would do'], rows, sel=0), 'worst first'),
    f'<div class="cols2">{card("Files: billing/tables/invoice.sql", f"<div class=p8>{sideB}</div>", "desired")}{card("Database: billing.invoice", f"<div class=p8>{sideA}</div>", "Staging")}</div>', gap=10))
right = (sec('Rename to confirm') + '<div class="small" style="padding:4px 12px">Column <b>total</b> in the database looks like <b>total_amount</b> in the files (same position, same meaning).</div>'
         f'<div class="ft" style="padding:6px 12px">{gb("Confirm rename", "check")}{gb("Treat as drop and add", "warn")}</div>'
         + sec('Drift') + '<div class="small" style="padding:4px 12px">1 object exists only in Staging and not in the files base: <b>invoice_idx_customer</b>. It is kept unless you choose to drop it. A filter is never a decision to delete.</div>'
         + limits([('Compare', 'Supported'), ('Rename detection', 'Proposed, never silent'), ('Grants and owners', 'Supported'), ('Extensions', 'Compared by name and version only')], 'PostgreSQL'))
M.screen('11-compare', 'Compare', 'Compare', [
    G('Compare', [('Compare', 'compare')], [('Swap sides', 'refresh'), ('To Git', 'git')]), G('Plan', [('Make plan', 'play')], [('Export SQL', 'export'), ('Export migration', 'doc')]), G('Options', [('Options', 'gear')], [('Filter kinds', 'filter')])],
    left=streams('Compare: Orders and staging'), work=work, right_title='Mapping and limits', right=right, menu='Compare', status=('Data Developer · Compare', '6 differences · 1 drift · 1 rename to confirm'),
    purpose='DD-CMP-01..04: files against a live database, object list with difference kinds and the planned action, side-by-side definition, rename confirmation, drift kept separate from deletion.')

# ---- 12 Deploy result / 13 confirm -----------------------------------------------------------------------------
steps = [[1, 'Check the maintenance window', s('warn', 'Outside'), 'Not Sat 01:00 to 04:00; reason recorded'], [2, 'Save a structure snapshot', s('ok', 'Done'), 'snapshot s-0187, structure only'],
         [3, 'Re-read Production, compare with the plan', s('bad', 'Failed'), 'Target changed since the plan'], [4, 'CREATE TYPE invoice_status', s('skip', 'Not run'), ''],
         [5, 'ALTER TABLE invoice: add due_on, status; rename total', s('skip', 'Not run'), ''], [6, 'CREATE INDEX invoice_idx_due', s('skip', 'Not run'), ''],
         [7, 'REPLACE VIEW v_open_invoices', s('skip', 'Not run'), '']]
dest = [[8, 'ALTER TABLE invoice: drop legacy_ref', s('skip', 'Not run'), 'Column data is lost'], [9, 'DROP FUNCTION legacy_ref_cleanup()', s('skip', 'Not run'), 'Can be recreated']]
work = pad(
    banner('', '✕', 'Stopped at step 3 of 9. Nothing was changed in Production.', 'Target changed since the plan: index invoice_idx_customer was added to Production at 08:41 (by app_admin); the plan was made at 08:12. Steps 4 to 9 were not run.'),
    f'<div class="cols2">'
    f'{card("Go forward", "<div class=\"small p8\">Re-read Production and make a new plan that keeps or includes the new index. You review it again.</div>" + "<div class=ft2>" + pb("Re-plan from Production", "refresh") + gb("Show the difference", "compare") + "</div>")}'
    f'{card("Go back", "<div class=\"small p8\">No step changed Production, so there is nothing to reverse. Snapshot s-0187 is kept for 30 days.</div><div class=ft2>" + gb("Reverse plan (none applied)", "undo", True) + gb("Close, no changes", "check") + "</div>")}</div>',
    card('Billing schema v42 to Production · plan 8f2c · 09:03 to 09:04', datagrid(['#', 'Step', 'Result', 'Detail'], steps, sel=2, num=(0,)), 'run by D. Calford'),
    card('Destructive steps · listed separately · confirmed one by one', datagrid(['#', 'Step', 'Result', 'Why it matters'], dest, num=(0,)), '2 steps', 'dg'), gap=10)
right = (sec('Receipt') + props([('Receipt', 'R-2026-1203-014'), ('Plan', 'v42, hash 8f2c1a'), ('Target', 'Billing · Production'), ('Outcome', s('bad', 'Stopped, none applied')), ('Unknown steps', 'none')]) +
         sec('Safeguards') + props([('Drift check', s('bad', 'Target changed')), ('Snapshot', s('ok', 'Taken')), ('Window', s('warn', 'Outside, reason recorded')), ('Confirmation', s('ok', 'Name typed'))]) +
         limits([('Snapshot', 'Structure only: PostgreSQL has no engine snapshot of data'), ('DDL in a transaction', 'Steps 4 to 7 in one; step 6 could use CONCURRENTLY outside it'), ('Reverse plan', 'Offered for create and alter; not for drops')], 'PostgreSQL'))
G12 = [G('Deploy', [('Deploy', 'play')], [('Stop', 'stop'), ('Re-plan', 'refresh')]), G('Plan', [('Change plan', 'list')], [('Reverse plan', 'undo'), ('Export', 'export')]), G('Record', [('Receipt', 'doc')], [('Differences', 'compare')])]
M.screen('12-deploy', 'Deploy result', 'Deploy', G12, left=streams('Deploy: Billing schema v42'), work=work, right_title='Receipt and limits', right=right, menu='Deploy',
         status=('Data Developer · Deploy', 'Billing v42 · Production · stopped at step 3'), work_title='Deploy: Billing schema v42',
         purpose='DD-DEP-01..06, DD-D8: ordered steps, safeguards first, the failed drift check with its message, destructive steps listed separately, go-forward and go-back choices, receipt.')

plan_rows = [[i[0], i[1], s('skip', 'Not run')] for i in steps]
base = pad(card('Plan v42 for Production · 9 steps · made 08:12', datagrid(['#', 'Step', 'State'], plan_rows, num=(0,)), 'review complete'),
           card('Destructive steps · 2', datagrid(['#', 'Step', 'Why it matters'], [[8, 'ALTER TABLE billing.invoice  drop legacy_ref', 'Column data is lost and cannot be recovered'], [9, 'DROP FUNCTION billing.legacy_ref_cleanup()', 'Metadata can be recreated']], num=(0,)), '', 'dg'))
body = (banner('warn', '▲', 'Production · Billing · pg-prod-1', 'This changes the live database. Tuesday 09:03 is outside the usual window (Sat 01:00 to 04:00); the deploy is allowed with a recorded reason.') +
        check('I understand that dropping legacy_ref loses its data; it cannot be undone', True) + check('I understand that dropping legacy_ref_cleanup() removes the function; it can be recreated', False) +
        field('Reason for deploying outside the window', 'Customer invoices blocked; see ticket BILL-212') +
        field('Type the target name to confirm', 'Billing (Production)', help='Type exactly: Billing (Production)'))
dlg = (f'<div class="dlg-back"><div class="dlg" style="width:540px"><div class="h"><span>Deploy to Production</span><span>×</span></div><div class="b">{body}</div>'
       f'<div class="f"><span class="mut" style="margin-right:auto">Deploy stays off until the name and both statements are confirmed</span>{gb("Cancel")}{pb("Deploy", "play", True)}</div></div></div>')
rightc = (sec('Safeguards before running') + props([('Window', s('warn', 'Outside the window')), ('Snapshot', s('unk', 'Not taken yet')), ('Drift check', s('unk', 'Runs as step 3')), ('Confirmation', s('warn', 'Name typed, 1 of 2 steps')), ('Environment', 'Production · confirmation required')]) +
         limits([('Snapshot', 'Structure only: PostgreSQL has no engine snapshot of data'), ('DDL in a transaction', 'Steps 4 to 7 in one; step 6 could use CONCURRENTLY outside it'), ('Reverse plan', 'Offered for create and alter; not for drops')], 'PostgreSQL'))
M.screen('13-deploy-confirm', 'Production confirmation', 'Deploy', G12, left=streams('Deploy: Billing schema v42'), work=over(base, dlg), right_title='Safeguards and limits', right=rightc, menu='Deploy',
         status=('Data Developer · Deploy', 'Waiting for confirmation'), work_title='Deploy: Billing schema v42',
         purpose='DD-D4, DD-D8, DD-ENV: production confirmation by typing the target name, each destructive step acknowledged, outside-window reason; Deploy stays disabled until complete.')

# ---- 14 Migrations and drift ---------------------------------------------------------------------------------
mig = [['0039', 'Add customer region', s('ok', 'Applied'), s('ok', 'Applied'), s('ok', 'Applied'), s('ok', 'Applied')],
       ['0040', 'Add payment table', s('ok', 'Applied'), s('ok', 'Applied'), s('ok', 'Applied'), s('ok', 'Applied')],
       ['0041', 'Index payment by invoice', s('ok', 'Applied'), s('ok', 'Applied'), s('ok', 'Applied'), s('warn', 'Differs: index renamed')],
       ['0042', 'Invoice status and due date', s('ok', 'Applied'), s('warn', 'Pending'), s('warn', 'Pending'), s('skip', 'Pending')]]
work = (itabs(['Migrations', 'Drift · 1', 'Seed data (after 0.4)'], 0) + pad(
    banner('info', 'ⓘ', 'Migrations are numbered scripts, kept in Git', 'The applied record is a table in each target (billing.schema_migrations), mirrored in Robin so a difference between the two shows as drift.'),
    f'<div class="ft">{gb("New migration", "new")}{gb("Generate from difference", "compare")}{gb("Run pending on Test", "play")}<span class="spacer"></span><span class="mut">Order follows the promotion path</span></div>',
    card('Billing · applied by environment', datagrid(['No.', 'Migration', 'Development', 'Test', 'Staging', 'Production'], mig, sel=3), 'record in database and in Robin'),
    f'<div class="cols2">{card("0042_invoice_status.sql · up", "<div class=p8>" + code("CREATE TYPE billing.invoice_status AS ENUM\n  ('open','paid','void');\nALTER TABLE billing.invoice\n  ADD COLUMN due_on date;\nALTER TABLE billing.invoice\n  RENAME total TO total_amount;", {1: 'add', 2: 'add', 3: 'add', 4: 'add', 5: 'add', 6: 'add'}) + "</div>", "generated from files")}'
    f'{card("Steps flagged", "<div class=\"small p8c\">" + s("ok", "Create type: safe") + s("ok", "Add column: safe") + s("warn", "Rename column: breaks code that still reads total") + s("bad", "Drop legacy_ref: destructive, in 0043 draft") + "</div>", "order is by dependency")}</div>', gap=10))
right = (sec('Production, selected') + props([('Record', 's-0186 mirrored'), ('Applied', '0039 to 0041'), ('Differs', 'index name from 0041'), ('Seen', 'today 08:41')]) +
         '<div class="small" style="padding:4px 12px">Someone changed Production directly after 0041. Compare shows the difference; nothing is changed here.</div>' +
         f'<div class="ft" style="padding:6px 12px">{gb("Compare to files", "compare")}</div>' +
         limits([('Applied record', 'One small table is added to the target; the plan says so'), ('Ordered scripts', 'Supported'), ('Down scripts', 'Offered where the steps allow; never an undo')], 'PostgreSQL'))
M.screen('14-migrations', 'Migrations and drift', 'Source control', [
    G('Migration', [('New', 'new')], [('Generate', 'compare'), ('Run pending', 'play')]), G('Record', [('Applied record', 'list')], [('Mirror check', 'refresh')]), G('Remote', [('Push', 'push')], [('Pull', 'pull')])],
    left=streams('Drift: Billing'), work=work, right_title='Environment and limits', right=right, menu='Source', status=('Data Developer · Migrations', '1 pending on 3 environments · 1 drift'),
    purpose='DD-GIT-03, 04, 05, DD-ENV: ordered migrations, applied per environment along the promotion path, the mirrored record and drift, flagged steps.')

# ---- 15 Move data -----------------------------------------------------------------------------------------------
maprows = [['payment_id', '7f1c… (uuid)', 'id', 'uuid', s('ok', 'Matches'), 'none'], ['invoice_no', 'INV-10492', 'invoice_id', 'uuid', s('ok', 'Looked up'), 'by invoice.number'],
           ['paid_on', '03/11/2026', 'paid_on', 'date', s('warn', 'Converted'), 'day/month/year to date'], ['amount', '1,204.50', 'amount', 'numeric(12,2)', s('warn', 'Converted'), 'comma removed'],
           ['method', 'card', 'method', 'text', s('ok', 'Matches'), 'none'], ['note', '(blank)', 'note', 'text', s('unk', 'Unknown'), 'no values in the first 1000 rows']]
work = (wizard(['Source', 'Target', 'Map columns', 'Preview', 'Run'], 2) + toolbar('<span class="chip a">Import</span>', '<span class="chip">Export</span>', '<span class="chip">Transfer</span>', '<span class="spacer"></span><span class="mut">payments_2026-11.csv → billing.payment</span>') + pad(
    f'<div class="cols2" style="grid-template-columns:1fr 1fr 1fr">{field("Source file", "payments_2026-11.csv · CSV · UTF-8")}{field("Target table", "billing.payment (PostgreSQL · Development)", "select")}{field("When a row exists", "Update by id", "select")}</div>',
    card('Column mapping · 6 of 6 mapped', datagrid(['Source column', 'First value', 'Target column', 'Type', 'Conversion', 'Note'], maprows, sel=2), 'automatic match by name'),
    f'<div class="cols2">{card("Preview · first 1000 rows, nothing written", "<div class=\"small p8c\">" + s("ok", "986 rows would import") + s("warn", "14 rows would be skipped: invoice not found (9), date not valid (5)") + s("unk", "Total row count unknown: file is read as a stream") + "</div>")}'
    f'{card("What will change", "<div class=\"small p8\">Insert 931 · update 55 · leave 0 · skip 14.<br>Report of skipped rows is written beside the file.</div>")}</div>',
    f'<div class="ft">{gb("Back", "undo")}{gb("Save as saved import", "doc")}<span class="spacer"></span>{pb("Next: Preview", "play")}</div>', gap=10))
right = (sec('This import') + props([('Chunks', '1000 rows each, resumable'), ('On a failed chunk', 'Stops; outcome shown'), ('Run as', 'D. Calford')]) +
         limits([('Formats', 'CSV, TSV, JSON, XLSX, ODS, SQL'), ('Method', 'COPY into a staging table, then merge'), ('Resume', 'From the last confirmed chunk'), ('Transfer across engines', 'Conversion table, lossy items listed first')], 'PostgreSQL'))
M.screen('15-move-data', 'Move data', 'Move data', [
    G('Move', [('Import', 'import')], [('Export', 'export'), ('Transfer', 'refresh')]), G('Mapping', [('Auto-map', 'compare')], [('Conversions', 'gear'), ('Skipped rows', 'warn')]), G('Saved', [('Saved moves', 'doc')], [('Schedule', 'clock')])],
    left=streams('none'), work=work, right_title='Limits for this target', right=right, menu='Data', status=('Data Developer · Move data', 'Import · step 3 of 5'),
    purpose='DD-IO-01..05: the import wizard at the mapping step with conversions, preview of what changes and skipped rows; export and transfer on the same wizard.')

# ---- 16 Test data ---------------------------------------------------------------------------------------------
mrules = [['customer.email', 'Suggested', 'Fake value from list', 'ana.k@corp.test → user4021@example.test', s('ok', 'Joins kept')], ['customer.full_name', 'Suggested', 'Fake value from list', 'Ana Kowal → Person 4021', s('ok', 'Consistent')],
          ['customer.phone', 'You chose', 'Partial (keep last 2)', '+1 416 555 0142 → ******* 42', s('ok', 'Set')], ['orders.customer_id', 'Key', 'Keep', 'unchanged', s('ok', 'Joins kept')],
          ['orders.total_amount', 'You chose', 'Keep', '1204.50 → 1204.50', s('ok', 'Set')], ['orders.note', 'None', 'No rule yet', 'free text may hold names', s('warn', 'Left unmasked')]]
work = (itabs(['Masked copies', 'Recipes · 3'], 0) + pad(
    f'<div class="cols2" style="grid-template-columns:1fr auto 1fr">{field("From", "Orders · Production (read-only)")}<div style="align-self:end;padding-bottom:8px">→</div>{field("Into", "Orders test · Test environment", "select")}</div>',
    f'<div class="ft">{chips("Same masking every run (so joins match)", "Seed 20251203", "Rows: all 1.2 M", on=0)}<span class="spacer"></span>{gb("Suggest rules from names", "bulb")}</div>',
    card('Masking rules · 5 columns set, 1 not set', datagrid(['Column', 'Origin', 'Rule', 'Example', 'State'], mrules, sel=5), 'suggestions need your confirmation'),
    card('Recipes (generated data)', datagrid(['Recipe', 'Target', 'Rows', 'Seed', 'Last run'], [['orders-small', 'Orders test', '10 000', '42', 'yesterday'], ['customers-edge-cases', 'Orders test', '500', '7', '2 days ago'], ['invoice-lines-large', 'Billing test', '2 M', '99', 'not run']]), 'repeatable with the seed'),
    f'<div class="ft">{pb("Copy with masking", "mask")}{gb("Preview 20 rows", "eye")}{gb("Save rules as recipe", "doc")}</div>', gap=10))
right = (sec('Last copy · verification report') + props([('Run', 'Orders test · 2 Dec 17:20'), ('Rows copied', 'customers 48 210 · orders 1 204 331'), ('Masked', '5 columns'), ('Kept', 'ids, amounts, dates'), ('Not masked', s('warn', 'orders.note'))]) +
         '<div class="small" style="padding:4px 12px">This report says what was done. A masked copy is not described as anonymous.</div>' +
         limits([('Masking rules', 'Keep, null, fixed, hash, list, shuffle, partial'), ('Suggestions', 'From column names only; content checks come later'), ('Generated data', 'Respects keys, uniqueness and checks')], 'PostgreSQL'))
M.screen('16-test-data', 'Test data', 'Test data', [
    G('Create', [('Masked copy', 'mask')], [('Generate', 'dice'), ('Recipe', 'doc')]), G('Rules', [('Suggest', 'bulb')], [('Edit rule', 'gear'), ('Preview', 'eye')]), G('Report', [('Verification', 'check')], [('Export', 'export')])],
    left=streams('Masked copy: Orders test'), work=work, right_title='Report and limits', right=right, menu='Data', status=('Data Developer · Test data', 'Orders test · 1 column not masked'),
    purpose='DD-TD-01..05: a masked copy with per-column rules, suggestions to confirm, deterministic masking, the unmasked column flagged, recipes with seeds and a verification report.')

# ---- 17 Pipeline designer ---------------------------------------------------------------------------------------
inner = DEFS
inner += (node(10, 30, 110, 52, 'Read orders', 'PostgreSQL') + node(10, 150, 110, 52, 'Read customers', 'customers.csv') +
          node(150, 30, 110, 52, 'Filter', "status <> void") + node(150, 150, 110, 52, 'Project', '4 columns') +
          node(290, 90, 110, 52, 'Lookup', 'customer region') + node(430, 90, 110, 52, 'Aggregate', 'by day', fill='var(--accent-soft)') +
          node(570, 90, 110, 52, 'Write mart.orders', 'PostgreSQL', stroke='var(--ok)'))
inner += (edge(120, 56, 150, 56) + edge(120, 176, 150, 176) + edge(260, 56, 290, 108) + edge(260, 176, 290, 124) + edge(400, 116, 430, 116) + edge(540, 116, 570, 116))
inner += '<text x="10" y="232" font-size="10" fill="var(--muted)">Runs as service account svc_pipelines (delegated); never uses an open session.</text>'
pal = ''.join(f'<span class="chip">{n}</span>' for n in ['Filter', 'Project', 'Map', 'Join', 'Lookup', 'Aggregate', 'Sort', 'Union'])
runs = datagrid(['Run', 'Started', 'Time', 'Read', 'Written', 'Errors', 'Outcome'], [['#318', 'today 09:12', '2 m 10 s', '41 204', '38 900', '0', s('run', 'Running')], ['#317', 'today 06:00', '3 m 02 s', '1 204 331', '1 204 120', '0', s('ok', 'Done')],
                                                                                   ['#316', 'yesterday 06:00', '3 m 11 s', '1 198 004', 'unknown', '1', s('unk', 'Outcome unknown at write')], ['#315', '1 Dec 06:00', '2 m 58 s', '1 190 660', '1 190 660', '0', s('ok', 'Done')]], sel=0, num=(3, 4, 5))
work = (toolbar('<span class="chip a">Design</span>', '<span class="chip">Mapping</span>', '<span class="chip">Preview</span>', '<span class="chip">Schedule: daily 06:00</span>', f'<span class="spacer"></span>{gb("Run now", "play")}') + pad(
    f'<div class="ft"><span class="mut">Add:</span>{pal}</div>', canvas(inner, 690, 245, 235),
    card('Run history · orders to mart', runs, 'a failed or unknown run raises an attention item'),
    banner('warn', '▲', 'Run #316: outcome unknown at the write step', 'The target did not confirm the last chunk. Robin does not retry it; check the target, then mark the run or re-run in the safe mode (upsert by key).'), gap=10))
right = (sec('Selected node: Aggregate') + props([('Group by', 'order_date, region'), ('Measures', 'sum(total_amount), count(*)'), ('Output', '3 columns'), ('Preview', 'bounded, read-only')]) +
         sec('Run safety') + props([('Re-run mode', 'Upsert by key (order_date, region)'), ('Rows limit', '5 000 000 per run'), ('Lineage', 'orders, customers → mart.orders')]) +
         limits([('Target write', 'Supported · upsert by key'), ('Transformations', 'filter, project, map, join, lookup, aggregate, sort, union'), ('External systems', 'Not in 0.4: databases and files only')], 'PostgreSQL target'))
M.screen('17-pipeline', 'Pipeline designer', 'Pipelines', [
    G('Pipeline', [('Run', 'play')], [('Stop', 'stop'), ('Schedule', 'clock')]), G('Nodes', [('Add node', 'flow')], [('Mapping', 'compare'), ('Preview', 'eye')]), G('Runs', [('Run monitor', 'pulse')], [('Lineage', 'tree')])],
    left=streams('Pipeline: orders to mart'), work=work, right_title='Node properties', right=right, menu='Data', status=('Data Developer · Pipelines', 'orders to mart · running 2 m 10 s'), work_title='Pipeline: orders to mart',
    purpose='DD-ETL: read, transform and write nodes on a canvas, node properties, run history with an unknown outcome kept as unknown, delegated schedule.')

# ---- 18 CDC ------------------------------------------------------------------------------------------------
flows = datagrid(['Flow', 'Engine', 'Method', 'Sink', 'State', 'Behind', 'Position'], [
    ['Orders to mart', 'PostgreSQL', 'Logical decoding', 'mart', s('warn', 'Behind'), '2 min', 'LSN 0/3A1F2C8'],
    ['Inventory feed', 'Firebird', 'Change-table triggers', 'files', s('ok', 'Running'), '4 s', 'change 884120'],
    ['Billing events', 'MariaDB', 'Binary log', 'mart', s('ok', 'Running'), '1 s', 'bin.231:9120'],
    ['Field sync', 'SQLite', 'Changesets', 'files', s('skip', 'Stopped'), '—', 'saved'],
    ['Sales snapshot', 'DuckDB', 'Polling', 'files', s('unk', 'Not started'), 'unknown', 'none yet']], sel=0)
work = (toolbar('<span class="chip a">Flows · 5</span>', '<span class="chip">Mapping</span>', '<span class="chip">Schema changes · 1</span>', '<span class="chip">Replay</span>', f'<span class="spacer"></span>{gb("New flow", "new")}') + pad(
    card('Capture flows', flows, '2 flows need a look'),
    f'<div class="cols2">{card("Orders to mart: how far behind", "<div class=p8>" + sparkline([5, 8, 6, 12, 25, 48, 70, 96, 110, 120], 320, 80, "var(--warn)", 60) + "<div class=mut>Last 2 hours · dashed line is the 1 minute alert level · now 2 min</div></div>")}'
    f'{card("Events for this flow", "<div class=p8>" + timeline([("09:12", "Behind by more than 1 minute: the mart sink is slow", "warn"), ("08:55", "Resumed from saved position after a restart", "ok"), ("08:50", "Stopped: sink unreachable for 5 minutes", "bad")]) + "</div>")}</div>',
    banner('warn', '▲', 'A schema change is waiting for your decision', 'Column orders.due_on was added. The flow does not apply a breaking change by itself. Choose: add the column to the sink, ignore it, or stop.'), gap=10))
right = (sec('Orders to mart · delivery') + props([('Delivery', 'At least once, with a key to drop duplicates'), ('Order', 'Kept within a table; not across tables'), ('Start', 'From the saved position'), ('Position', 'LSN 0/3A1F2C8 · saved 09:12')]) +
         limits([('Method', 'Logical decoding with a replication slot'), ('Needs', s('ok', 'wal_level = logical')), ('Slot', s('warn', 'Holds back 412 MB of log while behind')), ('Row history', 'Every change, in order'), ('DDL', 'Seen; stops the flow and asks')], 'PostgreSQL') +
         sec('Other engines') + '<div class="small" style="padding:2px 12px 8px;display:flex;flex-direction:column;gap:3px"><span><b>Firebird</b> limited: triggers add write cost and miss DDL</span><span><b>SQLite</b> limited: only changes made through the attached connection</span><span><b>DuckDB</b> limited: polling, no history between polls</span></div>')
M.screen('18-cdc', 'Change capture', 'Change capture', [
    G('Flow', [('Start', 'play')], [('Stop', 'stop'), ('Position', 'clock')]), G('Design', [('Mapping', 'compare')], [('Schema changes', 'warn'), ('Sink', 'db')]), G('Inspect', [('Events', 'list')], [('Replay', 'refresh')])],
    left=streams('Capture: Orders to mart'), work=work, right_title='Limits: PostgreSQL', right=right, menu='Data', status=('Data Developer · Change capture', 'Orders to mart · 2 minutes behind'),
    purpose='DD-CDC, DD-D5, DD-D9: flows across engines, lag, saved positions, delivery guarantee, schema change waiting for a decision, and the limits and reasons for the selected engine.')

# ---- 19 Replication -------------------------------------------------------------------------------------------
topo = DEFS + (node(20, 80, 150, 60, 'Orders', 'primary · pg-prod-1', stroke='var(--ok)') + node(290, 20, 160, 60, 'Orders replica', 'pg-repl-1 · streaming', stroke='var(--ok)') +
               node(290, 130, 160, 60, 'Reports replica', 'pg-repl-2 · streaming', stroke='var(--ok)') + node(540, 130, 130, 60, 'Reports cache', 'cascading · 0.3 s', stroke='var(--muted)'))
topo += edge(170, 100, 290, 52, 'lag 1.2 s') + edge(170, 124, 290, 156, 'lag 0.3 s') + edge(450, 160, 540, 160, 'lag 0.3 s')
topo += '<text x="20" y="215" font-size="10" fill="var(--muted)">Selected link: Orders → Orders replica</text>'
work = (itabs(['Topology', 'Lag history', 'Failover plan', 'Events'], 0) + pad(
    canvas(topo, 700, 225, 225),
    f'<div class="cols2">{card("Lag history · Orders replica", "<div class=p8>" + sparkline([0.4, 0.6, 0.5, 0.9, 1.4, 1.1, 1.3, 1.2, 1.2], 320, 70, "var(--accent)", 5) + "<div class=mut>Last 24 hours · peak 1.4 s · alert level 5 s</div></div>")}'
    f'{card("Conflict handling · standby", "<div class=p8><table class=lim><tr><td>Queries cancelled (24 h)</td><td>3</td></tr><tr><td>Wait before cancelling</td><td>30 s</td></tr><tr><td>Standby feedback</td><td>off</td></tr><tr><td>Rule</td><td>The primary wins; the standby read is cancelled</td></tr></table></div>")}</div>',
    card('Failover plan · plan only', '<div class="small" style="padding:8px">1 Stop writes on Orders · 2 Wait until Orders replica has replayed to the last position · 3 Promote Orders replica · 4 Point Reports replica at it.<br><span class="mut">Robin never fails over by itself. Running this is a reviewed native operation.</span></div>' +
         f'<div class="ft" style="padding:0 8px 8px">{gb("Make failover plan", "list")}{gb("Run as native operation", "play", True)}</div>'),
    '<div class="mut">SQLite and DuckDB: not viable. They are single files with no replication service, so no topology can be made for them.</div>', gap=10))
right = (sec('Orders → Orders replica') + props([('State', s('ok', 'Streaming')), ('Lag', '1.2 s (time) · 380 KB (log)'), ('Sent / replayed', '0/3A1F2C8 / 0/3A1E9A0'), ('Slot', 'orders_repl_1 · keeps 8 MB'), ('Sync mode', 'Asynchronous')]) +
         limits([('Topology', 'Read from the primary, streaming'), ('Failover', 'Plan only; executing is reviewed'), ('Lag', 'Measured in time and log bytes'), ('Standby conflicts', 'Settings shown; changing them is reviewed')], 'PostgreSQL'))
M.screen('19-replication', 'Replication', 'Replication', [
    G('Topology', [('Topology', 'map')], [('Add replica', 'new'), ('Refresh', 'refresh')]), G('Plan', [('Failover plan', 'list')], [('Lag alerts', 'bell')]), G('Inspect', [('Link', 'plug')], [('Events', 'clock')])],
    left=streams('Replication: Orders replica'), work=work, right_title='Link and limits', right=right, menu='Data', status=('Data Developer · Replication', 'Orders replica · lag 1.2 s'),
    purpose='DD-REP: topology, lag history, conflict handling, failover as a plan only, and the not-viable statement for SQLite and DuckDB.')

M.notes = """
## Decisions for the owner

1. **Engine for the fixtures.** Billing, Orders and the replicas are shown on PostgreSQL so one set of limits is visible; each screen's right drawer names its engine. Confirm, or ask for a second pass on Firebird.
2. **Safeguards as the first deploy steps.** The window check, snapshot and drift check appear as steps 1 to 3 of the run, so "target changed since the plan" fails at step 3. The alternative is a separate pre-flight panel before step 1.
3. **Destructive steps in their own card, run last.** They are acknowledged one by one in the production confirmation, and the typed name is the target's display name, not the host name.
4. **Outside the window is a warning with a reason, not a block** (DD-DEP-04 says "warn or block"). Which is the default for Production?
5. **Drift is kept, not dropped.** An object only in the database is shown as drift with the action Keep; dropping it is a separate, destructive choice. This follows "a view filter is never deletion intent".
6. **Go back after a stopped deploy.** When no step ran, the screen says there is nothing to reverse and keeps the snapshot; the reverse plan is offered only when steps have been applied.
7. **Unknown outcomes are shown as unknown** in pipeline runs and are never retried automatically.
8. **One Move data wizard** for import, export and transfer, switched by chips; a separate Transfer wizard is the alternative.

## Gaps found in the specification

* No wording for the promotion path screen itself (setting the order of environments, tags); it is assumed to live in Data & Engine Manager.
* The deploy sequence in section 7 does not say whether the window check, snapshot and drift check are steps or a pre-flight; the mockup treats them as steps.
* DD-DEP-03 snapshot: what a snapshot is for PostgreSQL, MySQL, MariaDB, SQLite and DuckDB is "to establish"; the mockup shows structure only and says so.
* No rule for the retention of a snapshot or of receipts (the mockup shows 30 days as a placeholder).
* The limits table (section 10) has no row for the applied-migration record or the conflict handling of replication; both appear on screens.
* Replication conflict handling is not specified (DD-REP lists surfaces only); the mockup shows PostgreSQL standby conflicts, and other engines need their own statement.
* CDC: how a sink is chosen and how a flow stores credentials is not stated; the schema-change prompt options (add, ignore, stop) are assumed.
* ETL run states (queued, running, done, failed, unknown), the maximum rows per run and the alert levels are not defined; the figures shown are placeholders.
* The mask rule "shuffle within the column" and "hash" need a stated rule for keeping foreign keys consistent across tables (the screen shows "Joins kept").
* Git conflict handling after pull (DD-GIT-07 "conflicts shown plainly") has no surface defined; not drawn.
* Seed data, row-level comparison and engine-to-engine migration are after 0.4 and are not drawn.
"""
M.finish()
