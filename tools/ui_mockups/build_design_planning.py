"""Design & Planning working screens (docs/DESIGN_PLANNING.md, docs/CUBES.md). Fixture data only."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parts import *   # noqa
import lib

lib.ICONS.update({
    'save': '<path d="M5 3h12l2 2v16H5z"/><path d="M8 3v6h8V3M8 21v-7h8v7"/>',
    'link': '<path d="M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1"/>',
    'note': '<path d="M4 4h16v12l-5 5H4z"/><path d="M15 21v-5h5"/>',
    'trash': '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14"/>',
    'select': '<path d="M5 3l14 8-6 2-2 6z"/>',
    'pen': '<path d="M4 20l1-5L16 4l4 4L9 19z"/>',
    'rack': '<rect x="5" y="3" width="14" height="18"/><path d="M5 8h14M5 13h14M8 5.5h.5M8 10.5h.5M8 16h.5"/>',
    'bold': '<path d="M7 4h6a3.5 3.5 0 010 7H7zM7 11h7a3.5 3.5 0 010 7H7z"/>',
    'list': '<path d="M9 6h11M9 12h11M9 18h11M4 6h.5M4 12h.5M4 18h.5"/>',
    'image': '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M3 18l6-5 5 4 3-3 4 4"/>',
    'eye': '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    'undo': '<path d="M9 7L4 12l5 5M4 12h10a6 6 0 010 8"/>',
    'key': '<circle cx="8" cy="12" r="4"/><path d="M12 12h9M18 12v4"/>',
    'layers': '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"/>',
    'tag': '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1"/>',
    'branch': '<circle cx="12" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="19" r="2"/><path d="M12 7v4M12 11c0 3-6 3-6 6M12 11c0 3 6 3 6 6"/>',
})
lib.CSS += """
.left{width:232px}.right{width:262px}
.cv{border:1px solid var(--island-border);border-radius:10px;background:var(--drawer);position:relative;overflow:hidden;flex:1;min-height:0}
.cv svg{display:block;width:100%;height:100%;stroke:none;stroke-width:1;stroke-linecap:butt;fill:none}
.cv svg text{stroke:none}
.cv .tools{position:absolute;left:8px;top:6px;display:flex;flex-direction:row;gap:4px;background:var(--island);border:1px solid var(--island-border);border-radius:8px;padding:4px}
.cv .tools i{width:28px;height:28px;border-radius:6px;display:grid;place-items:center;color:var(--fg)}.cv .tools i.on{background:var(--accent);color:#fff}
.cv .tools svg{width:17px;height:17px;stroke:currentColor;stroke-width:1.6;fill:none;stroke-linecap:round;stroke-linejoin:round}
.cv .zoom{position:absolute;right:8px;top:8px;display:flex;gap:6px;align-items:center;background:var(--island);border:1px solid var(--island-border);border-radius:8px;padding:3px 8px;font-size:11.5px;color:var(--muted)}
.vs{display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:12px}
.vs .v{border:1px solid var(--island-border);border-radius:8px;padding:3px 9px;background:var(--island)}.vs .v b{font-weight:700}.vs .v small{color:var(--muted);margin-left:5px}
.vs .v.cur{border-color:var(--accent);background:var(--accent-soft)}.vs .v.wc{border-style:dashed}.vs .ar{color:var(--muted)}
.bar2{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:12.5px}
.warnbox{border:1px solid var(--warn);background:rgba(180,83,9,.09);border-radius:8px;padding:7px 10px;font-size:12.5px;display:flex;gap:8px;align-items:flex-start}
.warnbox b{color:var(--warn)}
.infobox{border:1px solid var(--island-border);background:var(--accent-soft);border-radius:8px;padding:7px 10px;font-size:12.5px}
.right .itabs{padding:0 6px}.right .itabs .t{padding:6px 7px;font-size:12.5px}.st{white-space:nowrap}
.mut{color:var(--muted)}.sm{font-size:11.5px}
.btnp{padding:5px 14px;border-radius:7px;background:var(--accent);color:#fff;font-weight:600;font-size:12.5px;display:inline-flex;gap:6px;align-items:center;border:1px solid var(--accent)}
.btns{padding:5px 12px;border-radius:7px;border:1px solid var(--island-border);background:var(--island);font-weight:600;font-size:12.5px;display:inline-flex;gap:6px;align-items:center}
.btns.dis,.btnp.dis{opacity:.5}
.cbx{display:inline-block;width:14px;height:14px;border:1px solid var(--island-border);border-radius:3px;vertical-align:-3px;margin-right:6px;background:var(--island);text-align:center;line-height:12px;font-size:11px;color:#fff}
.cbx.on{background:var(--accent);border-color:var(--accent)}
.grid td,.grid th{padding:4px 8px}.grid.dense{font-size:12.5px}
.grid td.wrap{white-space:normal}
.md{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px;line-height:1.55;white-space:pre-wrap;background:var(--drawer);border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow:hidden;flex:1;min-height:0}
.md .h{color:var(--accent);font-weight:700}.md .l{color:#9333ea}.md .c{color:var(--muted)}
.prev{flex:1;min-height:0;overflow:hidden;background:var(--drawer);border:1px solid var(--line);border-radius:8px;padding:12px 10px}
.prev .page-sheet{padding:18px 22px;font-size:12.5px;box-shadow:none}
.prev a{color:#0f62fe;text-decoration:underline}
.cols2{display:grid;grid-template-columns:1fr 1fr;gap:10px;flex:1;min-height:0}
.cell-w{display:flex;flex-direction:column;min-height:0;gap:6px}
.mm{display:flex;flex-direction:column;flex:1;min-height:0;gap:10px;padding:10px 14px}
.stack-v{display:flex;flex-direction:column;gap:8px}
.pl{display:inline-block;border:1px dashed var(--muted);color:var(--muted);border-radius:999px;padding:0 8px;font-size:11px}
.tag.pl2{border-style:dashed}
.ck{display:flex;gap:8px;align-items:flex-start;padding:5px 0;border-bottom:1px solid var(--line);font-size:12.5px}.ck:last-child{border:0}
.ck .i{width:18px;height:18px;border-radius:50%;display:grid;place-items:center;font-size:11px;flex:none;color:#fff;margin-top:1px}
.ck .i.ok{background:var(--ok)}.ck .i.warn{background:var(--warn);border-radius:3px}.ck .i.unk{background:#94a3b8}
"""

MENUS = ['Design', 'Edit', 'Diagram', 'Document', 'View', 'Applications', 'Window', 'Help']
M = Module('design_planning', 'Design & Planning', menus=MENUS, dock=7, instance='Design & Planning #1', left_title='Design Navigator')

# ---------- shared drawer and SVG helpers ----------
def nav(sel=None, open_=('Models', 'Diagrams', 'Landscapes')):
    items = [('Models', 'folder', 3, [('Frappe Books · 4 levels', 'table'), ('Orders · physical', 'table')]),
             ('Diagrams', 'folder', 2, [('Order flow · flowchart', 'chart')]),
             ('Landscapes', 'folder', 1, [('Toronto POP', 'chart')]),
             ('Whiteboards', 'folder', 2, [('Shop redesign sketch', 'chart'), ('Frappe Books · conceptual', 'chart')]),
             ('Mind maps', 'folder', 1, [('Data platform Q1', 'chart')]),
             ('Documents', 'folder', 7, [('Backup runbook', 'doc'), ('Naming standards', 'doc'), ('+ 5 more', 'doc')]),
             ('Cubes', 'folder', 3, [('Sales · draft v3', 'chart'), ('Inventory', 'chart')])]
    nodes = []
    for name, k, c, kids in items:
        o = name in open_ or any(kk[0] == sel for kk in kids)
        nodes.append((0, 'open' if o else 'closed', name, k, c))
        if o:
            for kn, kk in kids:
                nodes.append((1, 'sel' if kn == sel else 'leaf', kn, kk if kn != sel else 'star', ''))
    nodes.append((0, 'sel' if sel == 'Data dictionary' else 'leaf', 'Data dictionary', 'doc', ''))
    return '<div class="ntool"><span class="nt on"></span><span class="nt"></span><span class="nt"></span></div><div class="crumb">All designs</div>' + tree(nodes)


def cv(inner, w, h, tools=None, zoom=None, grid=True):
    bg = ('<pattern id="gp" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="0.8" fill="var(--island-border)" opacity=".55"/></pattern>'
          '<rect width="100%" height="100%" fill="url(#gp)"/>') if grid else ''
    t = ''
    if tools:
        t = '<div class="tools">' + ''.join(f'<i class="{"on" if on else ""}" title="{e(n)}">{lib.svg(ic)}</i>' for n, ic, on in tools) + '</div>'
    z = f'<div class="zoom">{zoom}</div>' if zoom else ''
    if tools or zoom:
        inner, h = f'<g transform="translate(0,46)">{inner}</g>', h + 46
    bg = bg.replace('width="100%" height="100%"', f'width="{w}" height="{h}"')
    return (f'<div class="cv"><svg viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMin meet" xmlns="http://www.w3.org/2000/svg" font-family="Inter,Segoe UI,Arial,sans-serif">'
            f'{ARROWS}{bg}{inner}</svg>{t}{z}</div>')


ARROWS = ('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--muted)"/></marker>'
          '<marker id="ahr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--danger)"/></marker>'
          '<marker id="aha" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--accent)"/></marker></defs>')


def T(x, y, s, size=12, wt=400, fill='var(--fg)', anchor='start', extra=''):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{wt}" fill="{fill}" text-anchor="{anchor}" {extra}>{e(s)}</text>'


def R(x, y, w, h, fill='var(--island)', stroke='var(--island-border)', rx=6, sw=1.4, dash=None, extra=''):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d} {extra}/>'


def PL(pts, label='', lx=None, ly=None, dash=None, color='var(--muted)', arrow=True, sw=1.5, mk='ah', size=11):
    d = ' '.join(('M' if i == 0 else 'L') + f'{x} {y}' for i, (x, y) in enumerate(pts))
    da = f' stroke-dasharray="{dash}"' if dash else ''
    m = f' marker-end="url(#{mk})"' if arrow else ''
    out = f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{m}/>'
    if label:
        mx = lx if lx is not None else (pts[0][0] + pts[-1][0]) / 2
        my = ly if ly is not None else (pts[0][1] + pts[-1][1]) / 2 - 5
        out += (f'<rect x="{mx - len(label) * 3.0 - 4}" y="{my - 11}" width="{len(label) * 6.0 + 8}" height="15" rx="3" fill="var(--drawer)" opacity=".92"/>'
                + T(mx, my, label, size, 400, 'var(--fg)', 'middle'))
    return out


def badge(cx, cy, state, n=None):
    """Status marker whose SHAPE and mark differ by state (never colour alone)."""
    if state == 'ok':
        return f'<circle cx="{cx}" cy="{cy}" r="8" fill="var(--ok)"/><path d="M{cx-4} {cy}l3 3 5-6" stroke="#fff" stroke-width="2" fill="none"/>'
    if state == 'warn':
        return f'<path d="M{cx} {cy-9}L{cx+9} {cy+7}H{cx-9}z" fill="var(--warn)"/><path d="M{cx} {cy-3}v5M{cx} {cy+4.5}v.5" stroke="#fff" stroke-width="1.8"/>'
    if state == 'bad':
        return f'<path d="M{cx-4} {cy-9}h8l5 5v8l-5 5h-8l-5-5v-8z" fill="var(--danger)"/><path d="M{cx-3.5} {cy-3.5}l7 7M{cx+3.5} {cy-3.5}l-7 7" stroke="#fff" stroke-width="1.8"/>'
    if state == 'stale':
        return f'<circle cx="{cx}" cy="{cy}" r="8" fill="var(--island)" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="3 2"/><path d="M{cx} {cy-4}v4l3 2" stroke="#64748b" stroke-width="1.5" fill="none"/>'
    return f'<circle cx="{cx}" cy="{cy}" r="8" fill="var(--island)" stroke="#94a3b8" stroke-width="1.6"/>' + T(cx, cy + 4, '?', 11, 700, '#64748b', 'middle')


def dbadge(cx, cy, n):
    return f'<path d="M{cx} {cy-9}L{cx+9} {cy+7}H{cx-9}z" fill="var(--warn)"/>' + T(cx, cy + 5.5, n, 10, 800, '#fff', 'middle')


def deco(x, y, dx, dy, kind):
    px, py = -dy, dx
    s = 'stroke="var(--fg)" stroke-width="1.4" fill="none"'
    o = ''
    if kind in ('many', 'zmany'):
        bx, by = x + dx * 12, y + dy * 12
        o += f'<path d="M{bx} {by}L{x+px*6} {y+py*6}M{bx} {by}L{x-px*6} {y-py*6}M{bx} {by}L{x} {y}" {s}/>'
        if kind == 'zmany':
            o += f'<circle cx="{x+dx*19}" cy="{y+dy*19}" r="4" fill="var(--drawer)" stroke="var(--fg)" stroke-width="1.4"/>'
    elif kind in ('one', 'zone'):
        for dist in ((8, 12) if kind == 'one' else (8,)):
            o += f'<path d="M{x+dx*dist+px*6} {y+dy*dist+py*6}L{x+dx*dist-px*6} {y+dy*dist-py*6}" {s}/>'
        if kind == 'zone':
            o += f'<circle cx="{x+dx*16}" cy="{y+dy*16}" r="4" fill="var(--drawer)" stroke="var(--fg)" stroke-width="1.4"/>'
    return o


def rel(pts, k1, k2, label='', lx=None, ly=None, dash=None):
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    def unit(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = max(abs(dx), abs(dy)) or 1
        return dx / n, dy / n
    u1, u2 = unit(pts[0], pts[1]), unit(pts[-1], pts[-2])
    out = PL(pts, label, lx, ly, dash=dash, arrow=False, color='var(--fg)', sw=1.3)
    return out + deco(x1, y1, u1[0], u1[1], k1) + deco(x2, y2, u2[0], u2[1], k2)


def entity(x, y, w, title, rows, sel=False, hdr='var(--accent)', note='', ghost=False):
    """rows: (mark, name, type, flag) flag in '', 'diff'; returns svg, height"""
    h = 26 + 19 * len(rows) + 6
    o = (R(x, y, w, h, 'var(--island)', 'var(--accent)' if sel else 'var(--island-border)', 6, 2.4 if sel else 1.4, '5 4' if ghost else None)
         + f'<path d="M{x} {y+26}V{y+6}a6 6 0 016-6h{w-12}a6 6 0 016 6v20z" fill="{hdr}"/>' + T(x + 10, y + 17.5, title, 12.5, 700, '#fff'))
    if note:
        o += T(x + w - 8, y + 17.5, note, 10, 400, '#fff', 'end')
    for i, r in enumerate(rows):
        ry = y + 26 + 19 * i
        if len(r) > 3 and r[3] == 'diff':
            o += f'<rect x="{x+1}" y="{ry+1}" width="{w-2}" height="19" fill="var(--warn)" opacity=".16"/>'
        o += T(x + 8, ry + 14, r[0], 9.5, 700, 'var(--accent)') + T(x + 30, ry + 14, r[1], 11.5, 600 if r[0] == 'PK' else 400) + T(x + w - 8, ry + 14, r[2], 10.5, 400, 'var(--muted)', 'end')
    return o, h


# ============================================================================================================
# 10  ERD / data model designer
# ============================================================================================================
def s_erd():
    W, H = 700, 500
    o = ''
    c, ch = entity(14, 40, 168, 'customers', [('PK', 'id', 'uuid'), ('', 'name', 'varchar(120)'), ('', 'email', 'varchar(255)'), ('', 'created_at', 'timestamptz')])
    o += c
    ordr, oh = entity(250, 40, 196, 'orders', [('PK', 'id', 'uuid'), ('FK', 'customer_id', 'uuid'), ('', 'status', 'varchar(20)', 'diff'), ('', 'placed_at', 'timestamptz'), ('', 'total', 'numeric(12,2)'),
                                                ('idx', 'idx_orders_customer', 'db only', 'diff')], sel=True)
    o += ordr
    sh, shh = entity(522, 40, 164, 'shipments', [('PK', 'id', 'uuid'), ('FK', 'order_id', 'uuid'), ('', 'carrier', 'varchar(40)'), ('', 'shipped_at', 'timestamptz')])
    o += sh
    oi, oih = entity(250, 290, 196, 'order_items', [('PK', 'order_id', 'uuid'), ('PK', 'line_no', 'int'), ('FK', 'product_id', 'uuid'), ('', 'qty', 'int'), ('', 'unit_price', 'numeric(12,2)'), ('', 'discount', 'numeric(5,2)', 'diff')])
    o += oi
    pr, prh = entity(522, 290, 164, 'products', [('PK', 'id', 'uuid'), ('', 'sku', 'varchar(40)'), ('', 'name', 'varchar(120)'), ('', 'price', 'numeric(12,2)')])
    o += pr
    o += rel([(182, 98), (250, 98)], 'one', 'zmany', 'places', 216, 91)
    o += rel([(446, 98), (522, 98)], 'one', 'zmany', 'ships as', 484, 91)
    o += rel([(348, 40 + 26 + 19 * 6 + 6), (348, 290)], 'one', 'many', 'contains', 378, 262)
    o += rel([(446, 349), (522, 349)], 'one', 'zmany', 'sold as', 484, 342)
    o += dbadge(432, 40 + 26 + 19 * 2 + 10, 1) if False else ''
    # difference markers (numbered triangles beside the rows concerned)
    o += dbadge(436, 40 + 26 + 19 * 2 + 9.5, 1) + dbadge(436, 40 + 26 + 19 * 5 + 9.5, 3) + dbadge(436, 290 + 26 + 19 * 5 + 9.5, 2)
    # a stored element note (DDNN)
    o += R(14, 190, 168, 70, '#fff7e0', '#d97706', 4, 1.2) + T(22, 207, 'Note (DDNN)', 10.5, 700, '#7c4a03') + T(22, 222, 'status values are defined in', 10.5, 400, '#5c4a00') + T(22, 235, 'document "Order lifecycle".', 10.5, 400, '#5c4a00') + T(22, 251, 'Open document', 10.5, 600, '#0f62fe')
    o += PL([(98, 190), (98, 160)], dash='3 3', arrow=False)
    # logical-level link
    o += R(14, 300, 168, 64, 'none', 'var(--muted)', 6, 1.2, '5 4') + T(22, 318, 'Logical level (linked)', 10.5, 700, 'var(--muted)') + T(22, 334, 'Order, Order line, Product', 11, 400) + T(22, 349, 'Customer, Shipment', 11, 400)
    o += PL([(182, 332), (250, 332)], dash='4 3', color='var(--accent)', mk='aha')
    # legend
    o += T(14, 462, 'Legend', 10.5, 700, 'var(--muted)') + dbadge(30, 478, 'n') + T(46, 482, 'numbered difference with the database (see Compare)', 11, 400, 'var(--muted)')
    o += T(14, 497, 'PK primary key · FK foreign key · idx index · dashed box: linked level of the same model', 11, 400, 'var(--muted)')
    canvas_ = cv(o, W, H, tools=[('Select', 'select', True), ('Entity', 'box', False), ('Relationship', 'link', False), ('Note', 'note', False)],
                 zoom='Layered layout · 5 entities · 100% · Fit')
    seg = '<div class="seg"><span class="s">Conceptual</span><span class="s">Logical</span><span class="s on">Physical</span><span class="s">Deployment</span></div>'
    top = (f'<div class="bar2">{seg}<span class="chip">Notation: Crow\'s foot ERD ▾</span><span class="chip">PostgreSQL 16 ▾</span><span class="spacer"></span>'
           f'{st("▲ Differs from database: 3 differences", "warn")}<span class="chip a">Compare ▸</span></div>')
    vs = ('<div class="vs"><span class="mut">Save points</span><span class="v"><b>v1</b> Accepted</span><span class="ar">→</span>'
          '<span class="v"><b>v2</b> Accepted</span><span class="ar">→</span><span class="v cur"><b>v3</b> In review</span><span class="ar">→</span>'
          '<span class="v wc">Working copy · 2 changes</span></div>')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{top}{vs}{canvas_}</div>'
    right = (itabs(['General', 'Columns', 'Keys', 'Notes']) + props([('Entity', 'orders'), ('Level', 'Physical'), ('Schema', 'public'), ('Logical', 'Order'), ('Conceptual', 'Order'),
                                                                   ('Description', 'One customer order'), ('Owner', 'Sales operations'), ('Sensitivity', 'Internal'), ('Identity', '01937e2a-…-7c41 (stable)')])
             + sec('Differences with the database') +
             '<div class="list" style="padding:0 12px 8px">' + ''.join(li(d, t, w) for d, t, w in [('warn', '1  status type', 'varchar(20) vs text'), ('warn', '3  index', 'not in model')]) + '</div>'
             + sec('Selected column') + props([('Name', 'status'), ('Type', 'varchar(20)'), ('Null', 'not null'), ('Default', "'new'")]))
    M.screen('10-erd-designer', 'Model designer', 'Models',
             [G('Add', [('Entity', 'box')], [('Relationship', 'link'), ('Note', 'note'), ('Delete', 'trash')]),
              G('Level', [('Level', 'layers')], [('Conceptual', 'bulb'), ('Logical', 'tree'), ('Physical', 'db'), ('Deployment', 'server')]),
              G('Versions', [('Save point', 'save')], [('History', 'clock'), ('Compare', 'compare'), ('Undo', 'undo')]),
              G('Files', [('Import', 'import')], [('Export', 'export'), ('Generate SQL', 'doc')])],
             work, left=nav('Orders · physical'), work_title='Orders · physical model', right_title='Properties: orders', right=right, menu='Design',
             status=('Design & Planning · Orders · physical', 'v3 In review + 2 changes', '3 differences with database'),
             purpose='DP-ERD-01/04/06: the model designer with the four-level switch, notation choice, save-point strip and the "differs from database" indicator (DP-SRC-03). Entities and relationships use the shared DDN viewer; the inspector shows the selected entity and its differences.')


# ============================================================================================================
# 11  Compare and change plan
# ============================================================================================================
def s_compare():
    def cb(on):
        return f'<span class="cbx {"on" if on else ""}">{"✓" if on else ""}</span>'
    B = lambda t: f'<span>{t}</span>'
    rows = [[cb(1), B('▲ Changed · column <b>orders.status</b>'), 'varchar(20)', 'text', 'varchar(20)', 'Model → database', '<span class="st bad">▲ Destructive</span>'],
            [cb(1), B('+ Added · column <b>order_items.discount</b>'), 'numeric(5,2)', 'missing', 'missing', 'Model → database', '<span class="st ok">✓ Safe</span>'],
            [cb(0), B('− Extra · index <b>idx_orders_customer</b>'), 'not in model', 'present', 'present', 'Database → model', '<span class="st">No db change</span>']]
    srcs = ('<div class="bar2"><span class="mut">Compare</span><span class="chip a">Model: Orders · v3 (In review) ▾</span><span class="mut">with</span>'
            '<span class="chip a">Database: shop_prod · PostgreSQL 16 ▾</span><span class="chip">Files: git main · sql/orders/*.sql ▾</span><span class="spacer"></span>'
            f'{st("As of 09:14 · read-only", "")}</div>')
    grid = datagrid(['Carry', 'Difference', 'Model', 'Database', 'Files', 'Direction', 'Effect'], rows, sel=0)
    plan = code("-- Change plan for shop_prod (PostgreSQL 16). Nothing has been applied.\n"
                "ALTER TABLE public.orders\n    ALTER COLUMN status TYPE varchar(20) USING left(status, 20);\n"
                "ALTER TABLE public.order_items\n    ADD COLUMN discount numeric(5,2);\n"
                "-- not carried: index idx_orders_customer (database → model)", marks={3: 'del', 5: 'add'})
    warn = ('<div class="warnbox"><span>▲</span><div><b>May lose data, not reversible.</b> Narrowing <span class="mono">orders.status</span> from text to varchar(20) cuts any value longer than 20 characters. '
            'The column can be changed back; the cut text cannot be recovered unless the database keeps versions. Rows that would be cut: <b>not checked yet</b> (run the check).</div></div>')
    work = (wizard(['Sources', 'Differences', 'Change plan', 'Review'], 1)
            + '<div class="pad" style="gap:9px;flex:1;min-height:0">' + srcs + grid
            + f'<div class="sec" style="padding:0">Generated change plan · 2 of 3 differences carried</div>{warn}{plan}'
            + '<div class="bar2"><span class="btnp">Send to review in Data Developer ▸</span><span class="btns">Check rows affected</span><span class="btns">Save plan as file</span></div>'
              '<div class="chain"><div class="env"><b>1 Choose</b><span class="mut sm">you are here</span></div><span class="arr">→</span><div class="env"><b>2 Review</b><span class="mut sm">exact SQL and approver</span></div><span class="arr">→</span><div class="env"><b>3 Apply and record</b><span class="mut sm">only after approval</span></div></div>'
              '<div class="mut sm">Neither the model nor the database is changed on this screen.</div></div>')
    right = (sec('Summary') + props([('Carried', '2 of 3'), ('Destructive', '1'), ('Safe', '1'), ('Not carried', '1 (to model)')])
             + sec('Direction') + '<div style="padding:0 12px 6px;font-size:12.5px" class="stack-v"><div>' + cb(1) + 'Model → database (change plan)</div><div>' + cb(0) + 'Database → model (update the design)</div><div>' + cb(0) + 'Skip this difference</div></div>'
             + sec('Selected: orders.status') + props([('Model', 'varchar(20)'), ('Database', 'text'), ('Files', 'varchar(20)'), ('History', 'changed in v3 by D. Calford')])
             + '<div class="pad"><div class="infobox">Where the database or the files hold a newer change, it is shown here and never overwritten without your choice.</div></div>'
             + sec('Not comparable') + '<div class="pad" style="padding-top:2px"><div class="mut sm">Conceptual, logical and deployment levels stay in the model; files never overwrite them (DP-SRC-04).</div></div>')
    M.screen('11-compare', 'Compare and change plan', 'Compare',
             [G('Compare', [('Compare', 'compare')], [('Model ↔ database', 'db'), ('Model ↔ files', 'git'), ('Versions', 'clock')]),
              G('Carry', [('Select all', 'check')], [('Model → database', 'export'), ('Database → model', 'import')]),
              G('Plan', [('Change plan', 'doc')], [('Check rows', 'play'), ('Review', 'shield'), ('Save file', 'save')])],
             work, left=nav('Orders · physical'), work_title='Compare: Orders v3, shop_prod and files', right_title='Difference', right=right, menu='Design',
             status=('Design & Planning · Compare', '3 differences · 2 carried', '1 destructive'),
             purpose='DP-SRC-03/05, DP-ERD-06/07: versions, live database and script files side by side; the person chooses which differences to carry and in which direction; a generated change plan with a destructive-change warning that reaches a database only through the native-operation review.')


# ============================================================================================================
# 12  Diagram (flowchart)
# ============================================================================================================
def s_diagram():
    W, H = 700, 590
    o = ''
    cx = 300
    def term(x, y, w, s):
        return R(x - w / 2, y, w, 30, 'var(--accent-soft)', 'var(--accent)', 15, 1.6) + T(x, y + 19.5, s, 12.5, 600, 'var(--fg)', 'middle')
    def proc(x, y, w, s, sub='', sel=False):
        return R(x - w / 2, y, w, 36, 'var(--island)', 'var(--accent)' if sel else 'var(--muted)', 4, 2.4 if sel else 1.5) + T(x, y + (16 if sub else 22.5), s, 12.5, 600, 'var(--fg)', 'middle') + (T(x, y + 29, sub, 10.5, 400, 'var(--muted)', 'middle') if sub else '')
    def dec(x, y, w, h, s):
        return f'<path d="M{x} {y}L{x+w/2} {y+h/2}L{x} {y+h}L{x-w/2} {y+h/2}z" fill="var(--island)" stroke="var(--muted)" stroke-width="1.5"/>' + T(x, y + h / 2 + 4.5, s, 12, 600, 'var(--fg)', 'middle')
    o += term(cx, 12, 110, 'Start')
    o += PL([(cx, 42), (cx, 76)])
    o += proc(cx, 76, 170, 'Receive order')
    o += PL([(cx, 112), (cx, 148)])
    o += dec(cx, 148, 170, 74, 'Stock available?')
    o += PL([(cx, 222), (cx, 262)], 'yes', cx + 18, 246)
    o += proc(cx, 262, 170, 'Take payment', 'card or invoice', sel=True)
    o += PL([(cx, 298), (cx, 334)])
    o += dec(cx, 334, 170, 74, 'Payment accepted?')
    o += PL([(cx, 408), (cx, 448)], 'yes', cx + 18, 432)
    o += proc(cx, 448, 170, 'Pack and ship')
    o += PL([(cx, 484), (cx, 520)])
    o += term(cx, 520, 130, 'Order complete')
    o += PL([(cx + 85, 185), (495, 185)], 'no', 460, 178)
    o += proc(570, 167, 150, 'Create backorder')
    o += PL([(570, 203), (570, 240)])
    o += proc(570, 240, 150, 'Wait for stock')
    o += PL([(570, 276), (570, 296), (cx + 125, 296), (cx + 125, 280), (cx + 85, 280)], dash='4 3')
    o += PL([(cx + 85, 371), (495, 371)], 'no', 460, 364)
    o += proc(570, 353, 150, 'Cancel order')
    o += PL([(570, 389), (570, 535), (cx + 65, 535)])
    o += R(14, 236, 152, 76, '#fff7e0', '#d97706', 4, 1.2) + T(22, 253, 'Note (DDNN)', 10.5, 700, '#7c4a03') + T(22, 268, 'Payment is captured when', 10.5, 400, '#5c4a00') + T(22, 281, 'stock is reserved. See the', 10.5, 400, '#5c4a00') + T(22, 294, 'runbook for retries.', 10.5, 400, '#5c4a00')
    o += PL([(166, 280), (cx - 85, 280)], dash='3 3', arrow=False)
    o += T(14, 572, 'Profile flow.basic@1 · 9 shapes · 11 connectors', 11, 400, 'var(--muted)')
    notations = [('Flowchart (flow.basic@1)', 1), ('Flowchart, documented (flow.documented@2)', 0), ('C4 context / container / component', 0), ('BPMN process (bpmn.process@1)', 0), ('State chart (state.flat@1)', 0),
                 ('Data flow (dfd.yourdon@1)', 0), ('ArchiMate (archimate.basic@1)', 0)]
    nl = '<div style="padding:4px 12px;display:flex;flex-direction:column;gap:5px;font-size:12.5px">' + ''.join(
        f'<div><span class="cbx {"on" if on else ""}" style="border-radius:50%">{"●" if on else ""}</span>{e(n)}</div>' for n, on in notations) + (
        '<div class="mut sm" style="margin-top:2px">Planned, not offered yet:</div><div class="mut sm"><span class="pl">planned</span> Chen ERD · UML class</div></div>')
    pal = '<div class="palette">' + ''.join(f'<div class="pi">{lib.svg(ic)}{n}</div>' for n, ic in [('Start / end', 'play'), ('Process', 'box'), ('Decision', 'compare'), ('Document', 'doc'), ('Data', 'db'), ('Connector', 'link')]) + '</div>'
    right = (sec('Notation') + nl + sec('Shapes') + pal + sec('Selected: Take payment') + props([('Shape', 'Process'), ('Label', 'Take payment'), ('Note', 'DDNN, 3 lines'), ('Links', 'Orders · physical')]))
    top = ('<div class="bar2"><span class="chip a">Order flow</span><span class="chip">Notation: Flowchart ▾</span><span class="spacer"></span>'
           f'{st("● Saved · v2 Accepted", "ok")}<span class="chip">Open in viewer</span></div>')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{top}{cv(o, W, H, tools=[("Select", "select", True), ("Shape", "box", False), ("Connector", "link", False), ("Note", "note", False)], zoom="100% · Fit")}</div>'
    M.screen('12-diagram', 'Diagram', 'Diagrams',
             [G('Add', [('Shape', 'box')], [('Connector', 'link'), ('Note', 'note')]),
              G('Notation', [('Notation', 'layers')], [('Flowchart', 'chart'), ('C4', 'box'), ('BPMN', 'tree')]),
              G('Layout', [('Tidy', 'refresh')], [('Align', 'grid'), ('Pin', 'lock')]),
              G('Save', [('Save point', 'save')], [('History', 'clock'), ('Export', 'export')])],
             work, left=nav('Order flow · flowchart'), work_title='Order flow · flowchart', right_title='Notation and shapes', right=right, menu='Diagram',
             status=('Design & Planning · Order flow', 'flow.basic@1', 'v2 Accepted'),
             purpose='DP-NOT, DP-D6: a named general diagram in one of the offered notations; the palette follows the chosen notation; Chen and UML class are shown as planned, not offered (DP-D9).')


# ============================================================================================================
# 13  Landscape
# ============================================================================================================
def node_card(x, y, w, name, role, state, label, stroke=None, dash=None, fill='var(--island)', strike=False):
    col = {'ok': 'var(--ok)', 'warn': 'var(--warn)', 'bad': 'var(--danger)', 'unk': '#94a3b8', 'stale': '#94a3b8'}.get(state, 'var(--muted)')
    st_ = R(x, y, w, 64, fill, stroke or col, 8, 2, dash) + T(x + 10, y + 21, name, 12.5, 700, 'var(--fg)', extra='text-decoration="line-through"' if strike else '') + T(x + 10, y + 37, role, 10.5, 400, 'var(--muted)')
    st_ += badge(x + 17, y + 51, state if state != 'unk' else 'unk') + T(x + 31, y + 55, label, 11, 600, col if state != 'unk' else 'var(--muted)')
    return st_


def s_landscape():
    W, H = 680, 530
    o = ''
    o += R(250, 6, 100, 30, 'var(--accent-soft)', 'var(--accent)', 15, 1.4) + T(300, 25.5, 'Internet', 12, 600, 'var(--fg)', 'middle')
    o += PL([(300, 36), (300, 56)], arrow=False)
    o += node_card(225, 56, 150, 'fw-tor-01', 'firewall · rack A01 U41', 'ok', 'OK')
    o += PL([(300, 120), (300, 150)], arrow=False)
    o += node_card(225, 150, 150, 'sw-tor-01', 'core switch · rack A01 U42', 'ok', 'OK')
    xs = [8, 181, 354, 527]
    items = [('app-tor-01', 'application · A01 U30', 'ok', 'OK'), ('db-tor-01', 'PostgreSQL primary · U38', 'ok', 'OK'),
             ('db-tor-02', 'PostgreSQL replica · U36', 'warn', 'Lag 38 s'), ('backup-tor-01', 'backup target · A02', 'bad', 'Disk 97%')]
    for x, (n, r, s_, l) in zip(xs, items):
        o += PL([(300, 214), (300, 240), (x + 67, 240), (x + 67, 280)], arrow=False)
        o += node_card(x, 280, 135, n, r, s_, l)
    o += PL([(248, 344), (248, 362), (421, 362), (421, 344)], 'replication · streaming', 335, 358, color='var(--ok)', sw=2)
    o += PL([(248, 344), (248, 386), (594, 386), (594, 344)], 'nightly backup: failed 2 nights', 421, 382, dash='5 3', color='var(--danger)', sw=2, mk='ahr')
    o += T(8, 430, 'DRIFT OVERLAY', 10.5, 700, 'var(--muted)')
    o += node_card(181, 440, 135, 'db-tor-03', 'exists, not drawn', 'unk', 'Not in diagram', stroke='var(--accent)', dash='6 4', fill='var(--accent-soft)')
    o += R(307, 432, 18, 18, 'var(--accent)', 'var(--accent)', 9) + T(316, 445.5, '+', 14, 700, '#fff', 'middle')
    o += node_card(354, 440, 135, 'cache-tor-02', 'drawn, no longer exists', 'stale', 'Not found', stroke='var(--danger)', dash='6 4', strike=True)
    o += T(8, 458, 'Dashed blue: in the estate,', 10.5, 400, 'var(--muted)') + T(8, 472, 'not drawn yet.', 10.5, 400, 'var(--muted)') + T(8, 486, 'Dashed red: drawn, gone.', 10.5, 400, 'var(--muted)')
    o += T(527, 458, 'Nothing is added or removed', 10.5, 400, 'var(--muted)') + T(527, 472, 'until you confirm.', 10.5, 400, 'var(--muted)')
    o += T(8, 520, 'Profile network.basic@1 · generated from registered servers, hand-drawn additions bound to hosts', 10.5, 400, 'var(--muted)')
    o += T(672, 520, 'Status as of 09:12', 10.5, 600, 'var(--muted)', 'end')
    top = ('<div class="bar2"><span class="seg"><span class="s on">Systems</span><span class="s">Rack view</span></span><span class="chip a">✓ Live status</span><span class="chip a">✓ Drift overlay</span>'
           f'<span class="spacer"></span>{st("✕ 1 critical", "bad")}{st("▲ 1 warning", "warn")}{st("as of 09:12", "")}</div>')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{top}{cv(o, W, H, tools=[("Select", "select", True), ("Host", "server", False), ("Link", "link", False), ("Bind", "plug", False)], zoom="Generated + 2 hand-drawn · 100%")}</div>'
    right = (sec('Selected: backup-tor-01') + props([('Status', '<span class="st bad">✕ Critical</span>'), ('Reason', 'Disk 97% full; backup failed 2 nights'), ('As of', '09:12 today · from Health Reporter'),
                                                       ('Connection', 'backup_tor (Data Navigator)'), ('Host asset', 'A-0457 · Project Manager'), ('Rack', 'A02 · U10 · 2U')])
             + '<div class="pad" style="padding-top:0"><div class="rowgap"><span class="btnp">Open alert</span><span class="btns">Open host</span><span class="btns">Open connection</span></div></div>'
             + sec('Drift · 2 found') + '<div class="pad" style="padding-top:2px;gap:8px">'
             + '<div class="infobox"><b>db-tor-03</b> exists, not drawn<div class="rowgap" style="margin-top:6px"><span class="btns">Add to diagram</span><span class="btns">Ignore</span></div></div>'
             + '<div class="infobox"><b>cache-tor-02</b> drawn, not found<div class="rowgap" style="margin-top:6px"><span class="btns">Remove from diagram</span><span class="btns">Keep as planned</span></div></div></div>')
    M.screen('13-landscape', 'Landscape', 'Landscape',
             [G('Add', [('Host', 'server')], [('Database', 'db'), ('Link', 'link'), ('Bind', 'plug')]),
              G('Overlay', [('Status', 'pulse')], [('Drift', 'compare'), ('As of', 'clock')]),
              G('Generate', [('From estate', 'refresh')], [('Profile', 'layers'), ('Layout', 'grid')]),
              G('Save', [('Save point', 'save')], [('Export', 'export'), ('Git', 'git')])],
             work, left=nav('Toronto POP'), work_title='Toronto POP · systems', right_title='Element and drift', right=right, menu='Diagram',
             status=('Design & Planning · Toronto POP', '1 critical · 1 warning', 'status as of 09:12'),
             purpose='DP-LAND-01 to 05: generated landscape with a live status overlay (never saved in the diagram), a drift overlay for what exists but is not drawn and what is drawn but gone, elements opening their connection, host or alert.')


# ============================================================================================================
# 14  Rack view
# ============================================================================================================
def s_rack():
    W, H = 680, 550
    o = ''
    U = 20
    def rack(x, name, devs, sel=None):
        s = R(x, 30, 250, 24 * U + 8, 'var(--island)', 'var(--island-border)', 4, 1.6) + T(x + 125, 20, name + ' · 24U', 12.5, 700, 'var(--fg)', 'middle')
        for u in range(1, 25):
            yy = 34 + (24 - u) * U
            s += f'<line x1="{x+28}" y1="{yy+U}" x2="{x+244}" y2="{yy+U}" stroke="var(--line)" stroke-width="0.8"/>' + T(x + 22, yy + 14, u, 9, 400, 'var(--muted)', 'end')
        for u, h, nm, sub, state in devs:
            yy = 34 + (24 - (u + h - 1)) * U
            hh = h * U
            col = {'ok': 'var(--ok)', 'warn': 'var(--warn)', 'bad': 'var(--danger)', 'unk': '#94a3b8'}[state]
            s += R(x + 29, yy + 1.5, 214, hh - 3, 'var(--hover)', 'var(--accent)' if nm == sel else col, 3, 2.8 if nm == sel else 1.4)
            s += T(x + 36, yy + 14.5, nm, 11, 700) + T(x + 36 + len(nm) * 6.6 + 8, yy + 14.5, sub, 10, 400, 'var(--muted)')
            s += badge(x + 228, yy + 11.5, state).replace('r="8"', 'r="6"') if h == 1 else badge(x + 228, yy + 11.5, state)
        return s
    o += rack(8, 'Rack A01', [(24, 1, 'sw-tor-01', 'core switch', 'ok'), (23, 1, 'fw-tor-01', 'firewall', 'ok'), (20, 2, 'db-tor-01', 'PostgreSQL primary', 'ok'), (18, 2, 'db-tor-02', 'replica · lag 38 s', 'warn'),
                           (14, 2, 'app-tor-01', 'application', 'ok'), (9, 1, 'patch panel', 'passive', 'unk'), (1, 2, 'ups-a01', 'UPS', 'ok')])
    o += rack(278, 'Rack A02', [(24, 1, 'sw-tor-02', 'access switch', 'ok'), (13, 2, 'stor-tor-01', 'storage array', 'ok'), (10, 2, 'backup-tor-01', 'disk 97%', 'bad'), (1, 2, 'ups-a02', 'UPS', 'unk')], sel='backup-tor-01')
    lx = 550
    o += T(lx, 44, 'Legend', 11, 700, 'var(--muted)') + badge(lx + 8, 64, 'ok') + T(lx + 24, 68, 'OK', 11) + badge(lx + 8, 88, 'warn') + T(lx + 24, 92, 'Warning', 11) + badge(lx + 8, 112, 'bad') + T(lx + 24, 116, 'Critical', 11) + badge(lx + 8, 136, 'unk') + T(lx + 24, 140, 'Unknown', 11)
    o += T(lx, 170, 'Passive or unmonitored', 10, 400, 'var(--muted)') + T(lx, 183, 'devices stay "unknown".', 10, 400, 'var(--muted)')
    o += T(lx, 214, 'Free: A01 13 U', 11, 400) + T(lx, 232, 'Free: A02 17 U', 11, 400)
    o += T(8, 540, 'Profile network.rack@1 · status as of 09:12', 10.5, 600, 'var(--muted)')
    top = ('<div class="bar2"><span class="seg"><span class="s">Systems</span><span class="s on">Rack view</span></span><span class="chip">Site: Toronto POP ▾</span><span class="spacer"></span>'
           f'{st("✕ 1 critical", "bad")}{st("as of 09:12", "")}</div>')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{top}{cv(o, W, H, grid=False, tools=None, zoom="2 racks · 11 devices")}</div>'
    right = (sec('Selected: backup-tor-01') + props([('Position', 'Rack A02 · U10–11'), ('Model', 'Dell R750xs'), ('Power', 'ups-a02 · 38% load'), ('Status', '<span class="st bad">✕ Critical</span>'),
                                                      ('Host asset', 'A-0457 · Project Manager'), ('Deployment level', 'Linked to the "Frappe Books" deployment model')])
             + sec('Same device elsewhere') + '<div class="pad" style="padding-top:2px"><div class="list">' + li('bad', 'Landscape: Toronto POP', 'systems view', '') + li('ok', 'Deployment: Orders', 'instance type bare metal', '') + '</div></div>'
             + sec('Free units') + props([('Rack A01', '13 U'), ('Rack A02', '17 U')]))
    M.screen('14-landscape-rack', 'Landscape: rack view', 'Landscape',
             [G('Add', [('Device', 'rack')], [('Rack', 'server'), ('Link', 'link'), ('Bind', 'plug')]),
              G('Overlay', [('Status', 'pulse')], [('Drift', 'compare'), ('As of', 'clock')]),
              G('Save', [('Save point', 'save')], [('Export', 'export'), ('Git', 'git')])],
             work, left=nav('Toronto POP'), work_title='Toronto POP · rack view', right_title='Device', right=right, menu='Diagram',
             status=('Design & Planning · Toronto POP', 'rack view', '1 critical'),
             purpose='DP-LAND-07: deployment-level elements (racks, devices) linked to the same hosts; network.rack@1 physical view with the same status overlay.')


# ============================================================================================================
# 15  Whiteboard
# ============================================================================================================
def s_whiteboard():
    W, H = 700, 520
    o = ''
    def box(x, y, w, h, s, sel=False, q=False, rot=0):
        return (f'<g transform="rotate({rot} {x+w/2} {y+h/2})">' + R(x, y, w, h, 'var(--island)', 'var(--accent)' if sel else 'var(--muted)', 10, 2.6 if sel else 1.8, '7 4' if q else None)
                + T(x + w / 2, y + h / 2 + 5, s, 14, 600, 'var(--muted)' if q else 'var(--fg)', 'middle') + '</g>')
    o += box(110, 60, 130, 54, 'Customer', rot=-1)
    o += box(330, 60, 130, 54, 'Order', sel=True)
    o += box(550, 60, 120, 54, 'Product', rot=1)
    o += box(330, 230, 130, 54, 'Invoice', rot=1)
    o += box(110, 230, 130, 54, 'Basket?', q=True, rot=-1)
    o += box(550, 230, 120, 54, 'Shipping?', q=True)
    o += box(330, 400, 130, 54, 'Returns?', q=True, rot=-1)
    o += PL([(240, 86), (330, 88)], 'places', 285, 78)
    o += PL([(460, 88), (550, 88)], 'contains', 505, 78)
    o += PL([(395, 114), (395, 230)], 'billed on', 428, 176)
    o += PL([(240, 255), (240, 255), (330, 100)], arrow=False, dash='4 4') if False else ''
    o += PL([(175, 230), (175, 135), (250, 100)], dash='5 4', arrow=True)
    o += T(186, 180, 'same as order?', 11.5, 400, 'var(--muted)', extra='font-style="italic"')
    o += PL([(460, 90), (500, 130), (610, 230)], dash='5 4')
    o += PL([(395, 284), (395, 400)], dash='5 4')
    # scribble circle around Order + Invoice
    o += '<path d="M300 40C420 20 490 60 485 130C482 210 470 300 400 310C330 316 305 250 310 170C312 100 290 70 300 40z" fill="none" stroke="#d946ef" stroke-width="2" stroke-dasharray="1 0" opacity=".7"/>'
    o += T(500, 310, 'core of the shop', 12, 400, '#c026d3', extra='font-style="italic"')
    # sticky
    o += R(520, 340, 150, 90, '#fde68a', '#d4a017', 3, 1) + T(530, 362, 'Ask Sam', 12, 700, '#5c4a00') + T(530, 380, 'what is a "basket"?', 11.5, 400, '#5c4a00') + T(530, 396, 'is it an order before', 11.5, 400, '#5c4a00') + T(530, 411, 'payment?', 11.5, 400, '#5c4a00')
    # selection handles on Order
    for hx, hy in [(330, 60), (460, 60), (330, 114), (460, 114)]:
        o += R(hx - 3.5, hy - 3.5, 7, 7, '#fff', 'var(--accent)', 1, 1.4)
    o += T(14, 505, 'Names only: no types, keys or columns. Nothing here touches a database.', 11, 400, 'var(--muted)')
    tools = [('Select', 'select', True), ('Box', 'box', False), ('Link', 'link', False), ('Note', 'note', False), ('Pen', 'pen', False), ('Image', 'image', False)]
    top = ('<div class="bar2"><span class="chip a">Shop redesign sketch</span><span class="mut sm">stand-alone whiteboard</span><span class="spacer"></span>'
           f'<span class="mut sm">7 boxes · 4 links · 1 note</span>{st("● Saved", "ok")}</div>')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{top}{cv(o, W, H, tools=tools, zoom="100% · Fit")}</div>'
    right = (sec('Selected: Order') + props([('Name', 'Order'), ('Kind', 'Whiteboard box'), ('Colour', 'Blue'), ('Notes', '—')])
             + sec('Promote to a design') + '<div class="pad" style="gap:8px;padding-top:2px">' + fields(field('Becomes', 'Entity (logical level)', 'select'), field('In model', 'Frappe Books ▾', 'select'), cols=1)
             + '<div class="rowgap"><span class="btnp">Promote Order</span><span class="btns">Promote all 4 named boxes</span></div>'
             + '<div class="mut sm">Boxes with a question mark stay on the whiteboard until you name them. Promoting adds typed elements to the model; the sketch is kept.</div></div>'
             + sec('Also') + '<div class="pad" style="padding-top:2px"><div class="mut sm">This whiteboard can instead be the conceptual level of a model: <b>Frappe Books · conceptual</b>.</div></div>')
    M.screen('15-whiteboard', 'Whiteboard', 'Whiteboard',
             [G('Draw', [('Box', 'box')], [('Link', 'link'), ('Note', 'note'), ('Pen', 'pen'), ('Image', 'image')]),
              G('Promote', [('Promote', 'export')], [('To model', 'db'), ('Name boxes', 'tag')]),
              G('Save', [('Save point', 'save')], [('Export', 'export'), ('History', 'clock')])],
             work, left=nav('Shop redesign sketch', open_=('Models', 'Whiteboards')), work_title='Shop redesign sketch', right_title='Whiteboard element', right=right, menu='Design',
             status=('Design & Planning · Whiteboard', '7 boxes · 4 links'),
             purpose='DP-WB, DP-ERD-03: free-form sketching with name-only boxes and links before details are known; nothing touches a database; a box can later be promoted to a typed element. Both a stand-alone asset and the conceptual level of a model (DP decision 2).')


# ============================================================================================================
# 16  Mind map
# ============================================================================================================
def s_mindmap():
    W, H = 680, 520
    o = ''
    cxn, cyn = 340, 250
    def leaf(x, y, w, title, kind, status=None, state=''):
        tagc = {'TICKET': '#2563eb', 'TABLE': '#0d9488', 'DIAGRAM': '#9333ea', 'DOC': '#d97706', 'CUBE': '#db2777'}[kind]
        tw = 56 if kind == 'DIAGRAM' else 44
        s = R(x, y, w, 42, 'var(--island)', 'var(--island-border)', 8, 1.3) + T(x + 9, y + 17, title, 11.5, 700)
        s += R(x + 9, y + 25, tw, 12, tagc, tagc, 3, 0) + T(x + 13, y + 34, kind, 8.5, 700, '#fff') + T(x + 9 + tw + 6, y + 34.5, status or '', 10.5, 400, 'var(--muted)')
        if state:
            s += badge(x + w - 13, y + 13, state).replace('r="8"', 'r="6.5"')
        return s
    def branch(x, y, w, s, sel=False):
        return R(x, y, w, 30, 'var(--accent-soft)', 'var(--accent)', 15, 2.6 if sel else 1.5) + T(x + w / 2, y + 19.5, s, 12.5, 700, 'var(--fg)', 'middle')
    def curve(x1, y1, x2, y2):
        mx = (x1 + x2) / 2
        return f'<path d="M{x1} {y1}C{mx} {y1} {mx} {y2} {x2} {y2}" fill="none" stroke="var(--muted)" stroke-width="1.6"/>'
    o += R(cxn - 52, cyn - 24, 104, 48, 'var(--accent)', 'var(--accent)', 24) + T(cxn, cyn - 3, 'Data platform', 13, 700, '#fff', 'middle') + T(cxn, cyn + 14, 'Q1 plan', 11.5, 400, '#fff', 'middle')
    lb = [(30, 'Models', [('PM-142 Describe orders', 'TICKET', 'In progress · 09:05', 'warn'), ('orders', 'TABLE', 'shop_prod · public', '')]),
          (190, 'Documents', [('Backup runbook', 'DOC', 'Markdown · 2 links', ''), ('Dictionary 82%', 'DOC', 'target 95%', '')]),
          (350, 'Landscape', [('Toronto POP', 'DIAGRAM', '1 critical · 09:12', 'bad'), ('PM-150 Replace disk', 'TICKET', 'unknown · tracker offline', 'unk')])]
    for y, name, ls in lb:
        by = y + 44
        o += curve(cxn - 52, cyn, 262, by + 15) + branch(184, by, 78, name, sel=(name == 'Models'))
        for i, (t, k, st_, stt) in enumerate(ls):
            ly = y + i * 54
            o += curve(184, by + 15, 178, ly + 21) + leaf(0, ly, 178, t, k, st_, stt)
    rb = [(70, 'Cubes', [('Sales · draft v3', 'CUBE', 'In review', ''), ('PM-151 Accept cube', 'TICKET', 'To do · 09:05', '')]),
          (230, 'Reports', [('Data dictionary PDF', 'DOC', 'Reporting template', ''), ('Order flow', 'DIAGRAM', 'v2 Accepted', 'ok')])]
    for y, name, ls in rb:
        by = y + 44
        o += curve(cxn + 52, cyn, 418, by + 15) + branch(418, by, 78, name)
        for i, (t, k, st_, stt) in enumerate(ls):
            ly = y + i * 54
            o += curve(496, by + 15, 500, ly + 21) + leaf(500, ly, 176, t, k, st_, stt)
    o += curve(cxn + 52, cyn, 418, 412) + branch(418, 397, 78, 'Later') + R(504, 404, 38, 16, 'var(--island)', 'var(--muted)', 8, 1.3) + T(523, 416, '+3', 11, 700, 'var(--muted)', 'middle')
    o += T(0, 505, 'Profile mindmap.basic@1 · 6 branches · 11 leaves', 10.5, 400, 'var(--muted)') + T(680, 505, 'Ticket status as of 09:05', 10.5, 600, 'var(--muted)', 'end')
    top = ('<div class="bar2"><span class="chip a">Data platform Q1</span><span class="spacer"></span><span class="mut sm">Export</span><span class="btns">Markdown outline</span><span class="btns">SVG</span><span class="btns">PNG</span><span class="btns">PDF</span></div>')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{top}{cv(o, W, H, tools=[("Select", "select", True), ("Branch", "branch", False), ("Link", "link", False), ("Note", "note", False)], zoom="100% · Fit")}</div>'
    right = (sec('Selected branch: Models') + props([('Children', '2'), ('Notes', 'Pass over every model with an owner')])
             + sec('Links') + '<div class="pad" style="padding-top:2px"><div class="list">' + li('warn', 'PM-142 Describe orders', 'In progress', '09:05') + li('ok', 'orders', 'table, shop_prod', '') + li('ok', 'Orders · physical', 'model', '') + '</div></div>'
             + '<div class="pad" style="padding-top:0"><div class="rowgap"><span class="btns">Add link</span><span class="btns">Create work item (local)</span></div><div class="mut sm">Trackers are read-only: new items are local to Project Manager.</div></div>'
             + sec('Outline preview') + '<div class="pad" style="padding-top:2px">' + code("- Data platform Q1\n  - Models\n    - [PM-142] Describe orders\n    - orders (shop_prod)\n  - Documents\n    - Backup runbook") + '</div>')
    M.screen('16-mindmap', 'Mind map', 'Mind maps',
             [G('Branch', [('Branch', 'branch')], [('Child', 'new'), ('Collapse', 'folder'), ('Delete', 'trash')]),
              G('Link', [('Link', 'link')], [('Ticket', 'tag'), ('Asset', 'box'), ('Table', 'grid')]),
              G('Export', [('Outline', 'list')], [('SVG', 'image'), ('PNG', 'image'), ('PDF', 'doc')])],
             work, left=nav('Data platform Q1', open_=('Mind maps',)), work_title='Data platform Q1', right_title='Branch', right=right, menu='Diagram',
             status=('Design & Planning · Data platform Q1', '6 branches · 11 leaves', 'tickets as of 09:05'),
             purpose='DP-MM-01 to 06: a planning map on mindmap.basic@1; branches link to tickets (status with as-of time), assets, tables and diagram elements; collapse and expand; Markdown outline and image export; local work items from branches.')


# ============================================================================================================
# 17  Document
# ============================================================================================================
def s_document():
    src = ('# Backup runbook\n\n<span class="c">Owner: Database operations · reviewed 1 Dec</span>\n\n## Purpose\nRestore the **shop_prod** database in the Toronto POP\nwithin 2 hours.\n\n## Schedule\n| Job | When | Where |\n|---|---|---|\n| Full | Sun 01:00 | backup-tor-01 |\n| Log | every 15 min | backup-tor-01 |\n\n## Steps\n1. Open [[landscape:Toronto POP]] and check\n   backup-tor-01 is green.\n2. Pick the newest full backup.\n3. Restore, then compare with\n   [[model:Orders · physical]].\n\n## Columns that matter\nSee [[dict:orders.status]].')
    srcl = []
    for l in src.split('\n'):
        el = e(l) if not l.startswith('<span') else l
        if l.startswith('#'):
            el = f'<span class="h">{el}</span>'
        srcl.append(el.replace('[[', '<span class="l">[[').replace(']]', ']]</span>'))
    fmt = toolbar('<span class="btns">B</span><span class="btns"><i>I</i></span><span class="btns">H</span><span class="btns">List</span><span class="btns">Table</span><span class="btns">Link</span><span class="btns">Link to diagram ▾</span>', search='Search in documents')
    prev = ('<div class="prev"><div class="page-sheet"><h1>Backup runbook</h1><div style="color:#666;font-size:11px">Owner: Database operations · reviewed 1 Dec</div>'
            '<h2>Purpose</h2>Restore the <b>shop_prod</b> database in the Toronto POP within 2 hours.<h2>Schedule</h2>'
            '<table><tr><th>Job</th><th>When</th><th>Where</th></tr><tr><td>Full</td><td>Sun 01:00</td><td>backup-tor-01</td></tr><tr><td>Log</td><td>every 15 min</td><td>backup-tor-01</td></tr></table>'
            '<h2>Steps</h2><ol><li>Open <a>Toronto POP</a> and check backup-tor-01 is green.</li><li>Pick the newest full backup.</li><li>Restore, then compare with <a>Orders · physical</a>.</li></ol>'
            '<h2>Columns that matter</h2>See <a>orders.status</a>.</div></div>')
    work = (fmt + '<div class="pad" style="flex:1;min-height:0;gap:8px"><div class="bar2"><span class="chip a">Backup runbook</span><span class="mut sm">Markdown · project asset</span><span class="spacer"></span>'
            f'{st("● Saved", "ok")}{st("Git: modified, not committed", "warn")}</div>'
            f'<div class="cols2"><div class="cell-w"><div class="sec" style="padding:0">Markdown</div><div class="md">{chr(10).join(srcl)}</div></div><div class="cell-w"><div class="sec" style="padding:0">Preview · updates as you type</div>{prev}</div></div></div>')
    right = (sec('Links in this document') + '<div class="pad" style="padding-top:2px"><div class="list">' + li('bad', 'Landscape: Toronto POP', '1 critical now', '') + li('warn', 'Model: Orders · physical', '3 differences', '') + li('ok', 'Dictionary: orders.status', 'described', '') + '</div></div>'
             + sec('Where it is kept') + props([('Project', 'Frappe Books'), ('Git', 'docs/runbooks/backup.md'), ('Exclude from Git', 'No')])
             + sec('History') + timeline([('Today', 'D. Calford edited Steps', ''), ('1 Dec', 'Reviewed by A. Roy', 'ok')])
             + '<div class="pad"><div class="rowgap"><span class="btnp">Publish…</span><span class="btns">Through Reporting</span></div><div class="mut sm">PDF, Word, ODT, HTML or Markdown.</div></div>')
    M.screen('17-document', 'Document', 'Documents',
             [G('Format', [('Bold', 'bold')], [('List', 'list'), ('Table', 'grid'), ('Image', 'image')]),
              G('Link', [('Link', 'link')], [('Diagram', 'chart'), ('Dictionary', 'book'), ('Model', 'db')]),
              G('Publish', [('Publish', 'export')], [('Preview', 'eye'), ('Git', 'git'), ('History', 'clock')])],
             work, left=nav('Backup runbook', open_=('Documents',)), work_title='Backup runbook', right_title='Links and history', right=right, menu='Document',
             status=('Design & Planning · Backup runbook', 'Markdown', 'Git: modified'),
             purpose='DP-DOC-04/05/06/07, DP-D3: a Markdown project document with formatting buttons and a live preview; links to diagrams, models and dictionary entries show their current state; Git status; publishing through Reporting.')


# ============================================================================================================
# 18  Data dictionary
# ============================================================================================================
def s_dictionary():
    r = [['orders', 'status', 'varchar(20)', 'Where the order is in its lifecycle', 'Sales ops', 'Internal', '<span class="st warn">▲ differs</span>'],
         ['orders', 'customer_id', 'uuid', 'The customer who placed it', 'Sales ops', 'Personal', '<span class="st ok">✓ same</span>'],
         ['orders', 'total', 'numeric(12,2)', '<span class="mut">no description</span>', '<span class="mut">no owner</span>', '<span class="mut">—</span>', '<span class="st">○ none in db</span>'],
         ['customers', 'email', 'varchar(255)', 'Primary contact address', 'CRM team', 'Personal', '<span class="st ok">✓ same</span>'],
         ['customers', 'name', 'varchar(120)', 'Full name as given', 'CRM team', 'Personal', '<span class="st ok">✓ same</span>'],
         ['order_items', 'discount', 'numeric(5,2)', '<span class="mut">no description</span>', 'Sales ops', '<span class="mut">—</span>', '<span class="st">not in db</span>'],
         ['order_items', 'unit_price', 'numeric(12,2)', 'Price per unit at order time', 'Finance', 'Internal', '<span class="st ok">✓ same</span>'],
         ['products', 'sku', 'varchar(40)', 'Stock keeping unit', 'Catalogue', 'Public', '<span class="st ok">✓ same</span>'],
         ['shipments', 'carrier', 'varchar(40)', '<span class="mut">no description</span>', '<span class="mut">no owner</span>', '<span class="mut">—</span>', '<span class="st">○ none in db</span>'],
         ['shipments', 'shipped_at', 'timestamptz', 'When the carrier collected it', 'Logistics', 'Internal', '<span class="st ok">✓ same</span>']]
    cov = ('<div class="bar2"><div style="width:200px"><div class="bar"><i style="width:82%"></i></div></div><b>82%</b> of columns described<span class="mut">·</span> '
           '<span>2 owners missing</span><span class="mut">·</span><span>Sensitivity: 64% labelled</span><span class="spacer"></span><span class="chip">Source: model + live catalogue ▾</span></div>')
    flt = '<div class="bar2">' + chips('All 118', 'No description 21', 'No owner 2', 'Differs from database 6', on=0) + '<span class="spacer"></span><span class="search">Search descriptions, owners, notes</span></div>'
    work = '<div class="pad" style="flex:1;min-height:0;gap:8px">' + cov + flt + datagrid(['Table', 'Column', 'Type', 'Description', 'Owner', 'Label', 'DB comment'], r, sel=0) + \
           '<div class="mut sm">Showing 10 of 118 columns · Engine: PostgreSQL 16 (native comments supported). SQLite has none: descriptions stay in the model and the limit is stated.</div></div>'
    right = (sec('Edit: orders.status') + '<div class="pad" style="gap:8px;padding-top:2px">' + fields(field('Description', 'Where the order is in its lifecycle: new, paid, packed, shipped or cancelled.', 'area'),
              field('Owner', 'Sales operations', 'select'), field('Sensitivity label', 'Internal', 'select'), cols=1)
             + '<div class="chk"><i class="on"></i>Describe once: apply to 3 columns that use this domain</div></div>'
             + sec('Used in') + '<div class="pad" style="padding-top:2px"><div class="mut sm">orders.status · order_history.status · archive.orders.status</div></div>'
             + sec('Database comment') + '<div class="pad" style="padding-top:2px;gap:6px"><div class="infobox">Database has: <i>"order state"</i><br>Model has: <i>"Where the order is in its lifecycle…"</i></div>'
             + '<div class="rowgap"><span class="btns">Use database text</span><span class="btnp">Write to database…</span></div><div class="mut sm">Writing goes through a reviewed plan; nothing is overwritten silently.</div></div>'
             + sec('History') + '<div class="pad" style="padding-top:2px"><div class="mut sm">Changed 28 Nov by D. Calford (v3)</div></div>')
    M.screen('18-dictionary', 'Data dictionary', 'Documents',
             [G('Edit', [('Describe', 'book')], [('Owner', 'user'), ('Label', 'tag'), ('Describe once', 'link')]),
              G('Database', [('Read comments', 'import')], [('Write comments', 'export'), ('Compare', 'compare')]),
              G('Publish', [('Publish', 'export')], [('Search', 'eye'), ('History', 'clock')])],
             work, left=nav('Data dictionary', open_=('Documents',)), work_title='Data dictionary · Frappe Books', right_title='Column', right=right, menu='Document',
             status=('Design & Planning · Data dictionary', '82% described', '2 owners missing'),
             purpose='DP-DOC-01/02/06, DP-D5: the dictionary generated from the model and the live catalogue side by side; describe a column once and apply it to every use; owners, sensitivity labels, coverage; database comments are read back and written only through a reviewed plan.')


# ============================================================================================================
# Cube screens (19-21)
# ============================================================================================================
def cube_head(active):
    return ('<div class="bar2"><span class="chip a">Sales</span><span class="st warn">▲ Draft v3 · In review</span><span class="mut sm">awaiting acceptance · active in Analytics: v2</span>'
            '<span class="spacer"></span><span class="chip">sales_dw · PostgreSQL 16 ▾</span></div>'
            + itabs(['Model', 'Measures and usage', 'Aggregations', 'Versions and accept'], active))


def s_cube_model():
    W, H = 680, 440
    o = ''
    def dim(x, y, w, title, kind, lines, state='', sel=False):
        h = 30 + 16 * len(lines) + 8
        s = R(x, y, w, h, 'var(--island)', 'var(--accent)' if sel else 'var(--island-border)', 6, 2.4 if sel else 1.4, '6 4' if state == 'inactive' else None)
        s += f'<path d="M{x} {y+24}V{y+6}a6 6 0 016-6h{w-12}a6 6 0 016 6v18z" fill="#0d9488"/>' + T(x + 8, y + 16.5, title, 12, 700, '#fff') + T(x + w - 8, y + 16.5, kind, 9.5, 400, '#fff', 'end')
        for i, l in enumerate(lines):
            usage = l.startswith('Usage')
            s += T(x + 10, y + 42 + 16 * i, l, 11, 700 if usage else 400, 'var(--accent)' if usage else 'var(--fg)')
        return s, h
    L, Rr, w = 0, 466, 214
    parts = [dim(L, 0, w, 'Date', 'time dimension', ['▸ Calendar: Year › … › Day (4 levels)', '▸ Fiscal: Year › Quarter (Apr)', 'Attributes: Weekday, Holiday', 'Usage: regular · order date, active'], sel=True),
             dim(L, 118, w, 'Ship date', 'role of Date', ['Same Date dimension, other role', 'Not used until switched on', 'Usage: role-playing · inactive'], state='inactive'),
             dim(L, 224, w, 'Customer', 'dimension', ['▸ Region › Country › City › Customer', 'Attributes: Segment, Since', 'Key: customer_id', 'Usage: regular'] ),
             dim(Rr, 0, w, 'Product', 'dimension', ['▸ Category › Subcategory › Product', 'Attributes: SKU, Colour, Size', 'Key: product_id · Sort: name', 'Usage: regular']),
             dim(Rr, 118, w, 'Employee', 'parent-child', ['▸ Manager › Sales rep (recursive)', 'Parent key: manager_id', 'Recursive query: limited on SQLite', 'Usage: regular']),
             dim(Rr, 224, w, 'Promotion', 'many-to-many', ['Bridge table: sales_promotion', 'Allocation: split equally', 'Totals are not double counted', 'Usage: many-to-many via bridge'])]
    for sv, hh in parts:
        o += sv
    mx, my, mw = 258, 112, 166
    ms = ['Revenue  (sum)', 'Quantity  (sum)', 'Margin %  (calculated)', 'Stock  (last non-empty)', 'KPI: Revenue vs target']
    mh = 30 + 17 * len(ms) + 8
    o += R(mx, my, mw, mh, 'var(--island)', '#d97706', 6, 2) + f'<path d="M{mx} {my+24}V{my+6}a6 6 0 016-6h{mw-12}a6 6 0 016 6v18z" fill="#d97706"/>' + T(mx + 8, my + 16.5, 'Sales', 12, 700, '#fff') + T(mx + mw - 8, my + 16.5, 'measure group', 9.5, 400, '#fff', 'end')
    for i, m in enumerate(ms):
        o += T(mx + 10, my + 44 + 17 * i, m, 11, 400)
    acc, mk = 'var(--accent)', 'aha'
    o += PL([(214, 50), (236, 50), (236, 135), (258, 135)], color=acc, arrow=False) + PL([(214, 165), (258, 165)], dash='5 4', arrow=False)
    o += PL([(214, 270), (236, 270), (236, 195), (258, 195)], color=acc, arrow=False)
    o += PL([(466, 50), (444, 50), (444, 135), (424, 135)], color=acc, arrow=False) + PL([(466, 165), (424, 165)], color=acc, arrow=False)
    o += PL([(466, 270), (444, 270), (444, 195), (424, 195)], dash='5 4', color=acc, arrow=False)
    o += T(0, 370, 'Solid line: dimension related to the measure group. Dashed: inactive role, or through a bridge. ▸ marks a hierarchy.', 10.5, 400, 'var(--muted)')
    o += T(0, 392, 'Perspectives: none yet · Translations: none yet · Roles: 2 (row filters not shown here; to verify)', 10.5, 600, 'var(--muted)')
    o += T(0, 414, 'Dimension usage matrix and measure details: next tab.', 10.5, 400, 'var(--muted)')
    work = f'<div class="pad" style="flex:1;min-height:0;gap:8px">{cube_head(0)}{cv(o, W, H, tools=[("Select", "select", True), ("Dimension", "box", False), ("Measure", "chart", False), ("Hierarchy", "tree", False)], zoom="Server layout · 100%")}</div>'
    right = (itabs(['Attributes', 'Hierarchies', 'Calendar']) + sec('Dimension: Date') + props([('Kind', 'Time'), ('Key', 'date_key'), ('Name', 'full_date'), ('Sort', 'date_key ascending'), ('Table', 'dw.dim_date')])
             + sec('Hierarchies') + '<div class="pad" style="padding-top:2px"><div class="list">' + li('ok', 'Calendar', '4 levels', '') + li('ok', 'Fiscal', '2 levels · start Apr', '') + '</div></div>'
             + sec('Time intelligence') + props([('Calendar', 'Gregorian'), ('Fiscal year starts', 'April'), ('Available', 'YTD, QTD, prior period, rolling')])
             + '<div class="pad"><div class="infobox">Ragged and unbalanced levels are allowed; the Date hierarchies are balanced.</div></div>')
    M.screen('19-cube-model', 'Cube designer: model', 'Cubes',
             [G('Add', [('Dimension', 'box')], [('Measure', 'chart'), ('Hierarchy', 'tree'), ('Role', 'copy' if False else 'layers')]),
              G('Check', [('Check', 'check')], [('Against connection', 'plug'), ('Try query', 'play')]),
              G('Versions', [('Save point', 'save')], [('Compare', 'compare'), ('History', 'clock')]),
              G('Interchange', [('Import', 'import')], [('SML', 'export'), ('Ossie', 'export')])],
             work, left=nav('Sales · draft v3', open_=('Cubes',)), work_title='Cube: Sales', right_title='Properties: Date', right=right, menu='Design',
             status=('Design & Planning · Cube Sales', 'Draft v3 · In review', 'active in Analytics: v2'),
             purpose='CUBES CB-MOD-01/02/03/06/07/10/11: dimensions with hierarchies, role-playing (active flag), parent-child, many-to-many bridge, the measure group and how each dimension relates to it; cube.dimensional@1.')


def s_cube_usage():
    def c(t, cls=''):
        return f'<span class="st {cls}">{t}</span>' if cls else t
    mat = datagrid(['Dimension', 'Sales', 'Inventory', 'Targets'],
                   [['Date (order date)', '<span>Regular · <b>active</b></span>', 'Regular', 'Regular'], ['Date (ship date)', 'Role · inactive', '<span class="mut">not related</span>', '<span class="mut">not related</span>'],
                    ['Product', 'Regular', 'Regular', 'Regular, at Category'], ['Customer', 'Regular', '<span class="mut">not related</span>', '<span class="mut">not related</span>'],
                    ['Employee', 'Regular · parent-child', '<span class="mut">not related</span>', 'Regular'], ['Promotion', 'Many-to-many · bridge', '<span class="mut">not related</span>', '<span class="mut">not related</span>']], sel=1)
    meas = datagrid(['Measure', 'Group', 'Kind', 'Aggregation', 'Engines'],
                    [['Revenue', 'Sales', 'Base', 'Sum', '<span class="st ok">✓ all 6</span>'], ['Quantity', 'Sales', 'Base', 'Sum', '<span class="st ok">✓ all 6</span>'],
                     ['Online revenue', 'Sales', 'Filtered', 'Sum where channel = Online', '<span class="st ok">✓ all 6</span>'], ['Margin %', 'Sales', 'Calculated', '[Margin] / [Revenue]', '<span class="st">? not checked</span>'],
                     ['Stock balance', 'Inventory', 'Semi-additive', 'Last non-empty over Date', '<span class="st">? not checked</span>'], ['Revenue vs target', 'Sales', 'KPI', 'Value, target, 3 bands', '<span class="st">? not checked</span>']], sel=3)
    work = ('<div class="pad" style="flex:1;min-height:0;gap:8px">' + cube_head(1) + '<div class="sec" style="padding:0">Dimension usage (matrix.relations@1)</div>' + mat
            + '<div class="sec" style="padding:0">Measures</div>' + meas
            + '<div class="sec" style="padding:0">Try it on draft v3 · Revenue by Year and Category</div>'
            + datagrid(['Year', 'Bikes', 'Helmets', 'Margin % (Helmets)'], [['2024', '1,204,300', '88,120', '31.4 %'], ['2025', '1,377,910', '0', '<span class="st">unavailable · revenue is 0</span>']], num=(1, 2)) + '</div>')
    right = (sec('Measure: Margin %') + props([('Kind', 'Calculated'), ('Expression', '[Margin] / [Revenue]'), ('Format', '0.0 %'), ('Groups', 'Sales')])
             + sec('When it cannot be computed') + '<div class="pad" style="gap:8px;padding-top:2px">' + fields(field('Revenue is zero', 'Show as unavailable', 'select'), field('A value is missing', 'Show as unavailable', 'select'), cols=1)
             + '<div class="infobox">Unavailable is shown with its reason, never as zero.</div></div>'
             + sec('Semi-additive: Stock balance') + props([('Over', 'Date'), ('Rule', 'Last non-empty'), ('Engines', 'Per-engine result is not established yet (limits table, CUBES section 9); a limit is shown with its reason')])
             + sec('Roles') + '<div class="pad" style="padding-top:2px"><div class="mut sm">Row filters and hidden measures: not yet exposed in the designer. To verify.</div></div>')
    M.screen('20-cube-usage', 'Cube designer: usage and measures', 'Cubes',
             [G('Add', [('Measure', 'chart')], [('Calculated', 'gear'), ('KPI', 'pulse'), ('Filtered', 'tag')]),
              G('Usage', [('Relate', 'link')], [('Role', 'layers'), ('Bridge', 'branch')]),
              G('Check', [('Check', 'check')], [('Try query', 'play'), ('Engines', 'db')]),
              G('Versions', [('Save point', 'save')], [('Compare', 'compare')])],
             work, left=nav('Sales · draft v3', open_=('Cubes',)), work_title='Cube: Sales', right_title='Measure', right=right, menu='Design',
             status=('Design & Planning · Cube Sales', 'Draft v3', 'engine limits unchecked'),
             purpose='CB-MOD-03/04/08/09/11/14/15, section 9: the dimension usage matrix (matrix.relations@1) and the measure list with kinds, calculated expressions with explicit unavailable rules, semi-additive limits per engine.')


def s_cube_accept():
    agg = datagrid(['Aggregate', 'Grain', 'Measures', 'Strategy', 'Size', 'State'],
                   [['agg_sales_month', 'Date month · Product category', 'Revenue, Quantity', 'Materialised view', '<span class="mut">not estimated</span>', '<span class="st warn">▲ new</span>'],
                    ['agg_sales_day_region', 'Date day · Customer region', 'Revenue', 'Materialised view', '<span class="mut">not estimated</span>', '<span class="st warn">▲ new</span>'],
                    ['agg_stock_week', 'Date week · Product', 'Stock balance', 'Table (refreshed by job)', '3.1 M rows est.', '<span class="st ok">✓ in step</span>']], sel=0)
    ddl = code("-- Database changes from v3 (2). Nothing has been applied.\nCREATE MATERIALIZED VIEW dw.agg_sales_month AS\n  SELECT d.month_key, p.category, sum(f.revenue), sum(f.qty)\n  FROM dw.fact_sales f JOIN dw.dim_date d USING (date_key)\n    JOIN dw.dim_product p USING (product_key)\n  GROUP BY 1, 2;\nCREATE MATERIALIZED VIEW dw.agg_sales_day_region AS …", marks={2: 'add', 3: 'add', 4: 'add', 5: 'add', 6: 'add'})
    vs = ('<div class="vs"><span class="mut">Save points</span><span class="v"><b>v1</b> Accepted</span><span class="ar">→</span><span class="v"><b>v2</b> Accepted · <b>active</b></span><span class="ar">→</span>'
          '<span class="v cur"><b>v3</b> In review<small>based on v2</small></span><span class="ar">→</span><span class="v wc">next: Accepted</span></div>')
    work = ('<div class="pad" style="flex:1;min-height:0;gap:8px">' + cube_head(3) + vs + '<div class="sec" style="padding:0">Aggregation plan (table.records@1)</div>' + agg + ddl
            + '<div class="bar2"><span class="btns">Review database changes in Data Developer ▸</span><span class="mut sm">Aggregates are created only through the native-operation review.</span></div>'
            + '<div class="sec" style="padding:0">Changes from active v2 (DDN diff)</div><div class="list">' + ''.join(li(d, t, w, '') for d, t, w in [('ok', '+ measure Online revenue', 'filtered'), ('ok', '+ measure Margin %', 'calculated'), ('ok', '+ hierarchy Date › Fiscal', 'starts April'), ('warn', '~ measure Stock balance', 'now semi-additive: last non-empty'), ('warn', '~ dimension Customer', 'level City added'), ('warn', '+ aggregate agg_sales_month', 'database change')]) + '</div></div>')
    def ck(cls, mark, t, sub=''):
        return f'<div class="ck"><span class="i {cls}">{mark}</span><div>{t}<div class="mut sm">{sub}</div></div></div>'
    right = (sec('Accept v3') + '<div class="pad" style="padding-top:2px">'
             + ck('ok', '✓', 'Check against sales_dw', 'tables, columns and keys exist') + ck('ok', '✓', 'Differences from active v2: 6', '+2 measures, +1 hierarchy, 2 changed, 1 aggregate')
             + ck('ok', '✓', 'No newer accepted version', 'base v2 is still active; nothing to merge') + ck('warn', '!', 'Database changes: 2 aggregates', 'need review first; accept does not run them')
             + ck('unk', '?', 'Engine limits not all checked', 'Revenue vs target unchecked on 5 engines') + '</div>'
             + sec('Who may accept') + '<div class="pad" style="padding-top:2px"><div class="mut sm">Permission "Accept cubes" · you have it. Accepting is separate from the author.</div></div>'
             + '<div class="pad"><div class="warnbox"><span>▲</span><div><b>Accepted means applied.</b> v3 becomes the active cube in Analytics; v2 stays as a save point and changes nothing in use.</div></div>'
             + '<div class="rowgap"><span class="btnp dis">Accept v3</span><span class="btns">Back to draft</span><span class="btns">Roll back to v2</span></div>'
             + '<div class="mut sm">Accept is off until the database changes are reviewed.</div>'
             + '<div class="rowgap"><span class="btns">Export SML</span><span class="btns">Export Ossie (loss report)</span></div></div>')
    M.screen('21-cube-accept', 'Cube designer: aggregations and accept', 'Cubes',
             [G('Plan', [('Aggregate', 'layers')], [('Estimate', 'chart'), ('DDL', 'doc'), ('Review', 'shield')]),
              G('Versions', [('Accept', 'check')], [('Save point', 'save'), ('Roll back', 'undo'), ('Compare', 'compare')]),
              G('Interchange', [('Export', 'export')], [('SML', 'export'), ('Ossie', 'export'), ('Import', 'import')])],
             work, left=nav('Sales · draft v3', open_=('Cubes',)), work_title='Cube: Sales', right_title='Accept v3', right=right, menu='Design',
             status=('Design & Planning · Cube Sales', 'Draft v3 · In review', '2 aggregates to review'),
             purpose='CB-MOD-05/18, CUBES section 2: aggregation and materialisation plan per engine, database changes shown as a plan that only the native-operation review executes, the directed save-point flow and the accept check list (accepted means applied; roll back or new draft are the person\'s choice).')


s_erd(); s_compare(); s_diagram(); s_landscape(); s_rack(); s_whiteboard(); s_mindmap(); s_document(); s_dictionary(); s_cube_model(); s_cube_usage(); s_cube_accept()

M.notes = """
## Decisions for the owner

1. **Twelve screens, not eleven.** The rack view and the three cube screens are separate so each stays readable. Merge the rack view into Landscape (as a Systems / Rack switch only) if fewer files are wanted.
2. **Notation choice lives in the right drawer for diagrams, and in the work-area bar for the model designer.** Chen and UML class are shown as "planned, not offered" per DP-D9; confirm that listing them greyed is acceptable.
3. **Compare is its own surface tab ("Compare")** rather than a dialog, because it holds a grid, a plan and a warning. Applying is never here: the button hands the plan to Data Developer's native-operation review.
4. **Cube accept is disabled until the database changes are reviewed.** The specification says accept does not run them; confirm that accept should be blocked rather than allowed with a warning.
5. **Status in diagrams uses shape plus word** (circle tick, triangle, octagon cross, hollow question mark, dashed clock) so colour is never the only signal.
6. **Where-used and "Describe once"** are shown as one checkbox in the dictionary editor: one description applied to every column of the same domain. Confirm "domain" is the right grouping (same column name and type across tables, or an explicit shared domain element).
7. **Surface tab names:** Models, Compare, Diagrams, Landscape, Whiteboard, Mind maps, Documents, Cubes. The approved Home shows "Models" as the only surface tab; with eight surfaces the TiB tab for a surface changes with the opened item (3 to 4 tabs rule kept).

## Gaps found in the specification

* **No specification of the Compare surface's three-way model** (model, database, files): DP-SRC-03 says differences are shown and the person decides, but not the per-difference direction choices, a "skip" state, or how a difference in the files that the database lacks is displayed. This design proposes Carry, Direction and Effect columns.
* **Destructive-change check:** DP-ERD and AGENTS say warn on possible data loss, but nothing says how affected-row counts are obtained (a read-only check query) or shown while unknown. The mockup shows "not checked yet".
* **Landscape rack view:** DP-LAND-07 lists `network.rack@1` but defines no device model (U position, height, power link, spare capacity), and which fields the host asset (Project Manager) owns versus the diagram.
* **Drift overlay actions:** DP-LAND-04 says never add or delete without confirmation but not the "ignore" and "keep as planned" states shown here.
* **Landscape link status** (replication lag, failed backup on a link): DP-LAND-03 covers element status only; link status is assumed.
* **Whiteboard:** no specification of freehand pen strokes, images or sticky notes beyond "name-only boxes and links". The pen, sticky note and scribble drawn here are not named in the specification or in DDN profile lists; confirm they exist in DDN or remove them.
* **Mind map:** DP-MM-02 says a branch shows ticket status with "as of"; behaviour when the tracker is offline (shown here as unknown) is not specified. Branch node types (ticket, table, diagram, document, cube) are inferred.
* **Documents:** the link syntax (`[[landscape:...]]`) is invented for the mockup; DP-DOC-04 says "link to diagrams, models and dictionary entries" without a syntax or how broken links show.
* **Dictionary:** "describe once" has no definition in DP-DOC-01/02 (grouping rule, conflicts when columns already have different descriptions); sensitivity labels exist as a default list but not per-engine storage.
* **Cube designer:** CUBES gives no screen model for hierarchies, KPI bands, the perspective editor, translations, or the allocation rule choice (CB-D3, decision 6). Perspectives and translations are not drawn. The "Engines" column (state per engine) is from section 9, whose cells are still "?".
* **Cube accept:** who may accept is "flexible" in the spec; the screen assumes a single named permission.
* **Model designer:** the four levels are one DDN document viewed one at a time here; the spec (DP-ERD-01, finding 44) says today's "all together" view stacks vertically and is unreadable; the level switch is shown as proposed fix, not confirmed.
"""
M.finish()
