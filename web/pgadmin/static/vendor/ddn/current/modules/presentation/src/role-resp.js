import { computeRoleResp, roleCaption } from '../../profiles/src/role-resp.js';
import { changed, endEntry, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, metadata, rounded } from './graph-glyphs.js';
import { object, refKey, titleOf } from './model.js';
/**
 * role.resp@1 (catalogue C119): one role and responsibility record. A caption strip (r roles, p responsibilities, n assignments) stands on top. Under it the roles stand as columns of one width, in the order written:
 * a header (the role, its purpose) and under it one card for each responsibility the role holds, in the order written (the letters the role holds on it, the responsibility, its decision word). Under the columns two tables
 * (the responsibilities by role with the letters and the plain checks, and the counts of the letters each role holds), then the lists of the links to processes and assets, the notes and what is not drawn. The table, the
 * counts, the lists and the checks come from computeRoleResp (the rules are in ROLE-RESP-RULES.md); the picture only states what was written and counts it. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-role-resp.md. Notes stand to the right.
 */
export function roleResp(entries, all, frame, viewProperties, view) {
    void viewProperties;
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), rolesIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const text = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const x = (e) => object(metadata(e.definition.record, 'x_role'));
    const result = computeRoleResp(rolesIn.map(c => { const v = x(c); return { key: key(c), title: text(c), kind: v.kind, purpose: v.purpose, note: v.note, members: members(c) }; }), objects.map(n => { const v = x(n); return { key: key(n), title: text(n), kind: v.kind, decision: v.decision, process: v.process, asset: v.asset, note: v.note, members: members(n) }; }), edges.flatMap(e => { const a = endEntry(e, 0, nodes, all), b = endEntry(e, 1, nodes, all), v = x(e); return a && b ? [{ key: key(e), from: key(a), to: key(b), kind: v.kind, raci: v.raci, note: v.note }] : []; }));
    const PAD = 12, CELL_PAD = 6, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, TITLE = 13, TITLE_LINE = 17, BLOCK_GAP = 16, HEAD = 15;
    const COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24, ROLE_MIN = 160, ROLE_GAP = 16, INSET = 8, CARD_GAP = 8, HEADER_MIN = 40;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9';
    const wrap = (value, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of value.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines;
    };
    const widest = (value, size) => Math.max(0, ...value.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (value, size) => Math.ceil(graphLabelBounds(value, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? rolesIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const caption = roleCaption(result.roleCount, result.responsibilityCount, result.assignmentCount), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'role-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = top + 28, columnsWidth = 0;
    // The role columns: one width for all, as wide as the widest word needs (never under 160); a header of one height; the cards stacked under it.
    const roles = result.roles;
    if (roles.length) {
        y += BLOCK_GAP;
        const CW = Math.max(ROLE_MIN, 2 * INSET + Math.max(...roles.map(r => Math.max(widest(r.title, TITLE), widest(r.purpose, SMALL), ...r.cards.flatMap(c => [widest(c.title, TEXT), widest(c.letters, TEXT), widest(c.decision, SMALL)])))));
        const limit = CW - 2 * INSET, colX = (k) => left + k * (CW + ROLE_GAP);
        const heads = roles.map(r => ({ t: wrap(r.title, limit, TITLE), p: wrap(r.purpose, limit, SMALL) }));
        const HH = Math.max(HEADER_MIN, ...heads.map(h => 2 * INSET + TITLE_LINE * h.t.length + (h.p.length ? 4 + SMALL_LINE * h.p.length : 0)));
        let tallest = 0;
        roles.forEach((r, k) => {
            const hb = { x: colX(k), y, width: CW, height: HH }, h = heads[k], pStart = y + INSET + TITLE_LINE * h.t.length + 4;
            out.push(mark(owner, view, `role-head-${k}`, hb, [rounded(hb, soft, line_, 8, 1.5), ...h.t.map((l, i) => label(l, hb.x + INSET, y + INSET + TITLE + TITLE_LINE * i, TITLE, ink, { 'font-weight': 700 })),
                ...h.p.map((l, i) => label(l, hb.x + INSET, pStart + SMALL + SMALL_LINE * i, SMALL, ink))], r.purpose ? `${r.title}: ${r.purpose}` : r.title));
            let cy = y + HH + CARD_GAP;
            r.cards.forEach((c, j) => {
                const tl = wrap(c.title, limit, TEXT), h2 = INSET + LINE + LINE * tl.length + (c.decision ? SMALL_LINE : 0) + INSET, cb = { x: colX(k), y: cy, width: CW, height: h2 };
                out.push(mark(owner, view, `role-card-${k}-${j}`, cb, [rounded(cb, white, pale, 6, 1), label(c.letters, cb.x + INSET, cy + INSET + TEXT, TEXT, ink, { 'font-weight': 700 }),
                    ...tl.map((l, i) => label(l, cb.x + INSET, cy + INSET + LINE + TEXT + LINE * i, TEXT, ink)),
                    ...(c.decision ? [label(c.decision, cb.x + INSET, cy + INSET + LINE + LINE * tl.length + SMALL, SMALL, ink)] : [])], `${r.title}, ${c.letters}: ${c.title}${c.decision ? ', ' + c.decision : ''}`));
                cy += h2 + CARD_GAP;
            });
            tallest = Math.max(tallest, cy - CARD_GAP - y);
        });
        columnsWidth = roles.length * CW + (roles.length - 1) * ROLE_GAP;
        y += tallest;
    }
    // One table: a heading, a header row and the rows, each row an item as wide as the table. A column is as wide as its widest text up to COL_MAX, and never narrower than its widest word.
    let tableWidest = 0;
    const table = (id, title, headers, rows) => {
        if (!rows.length)
            return;
        y += BLOCK_GAP;
        const widths = headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), total = widths.reduce((a, b) => a + b, 0);
        tableWidest = Math.max(tableWidest, total);
        out.push(mark(owner, view, `role-${id}-title`, { x: left, y, width: Math.max(whole(title, HEAD), 1), height: HEAD + 4 }, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        const cx = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `role-${id}-head`, { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: cx(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, cx(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            out.push(mark(owner, view, `role-${id}-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: cx(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, cx(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    table('matrix', 'Responsibilities by role', ['Responsibility', 'Decision', ...roles.map(r => r.title), 'Checks'], result.rows.map(r => [r.title, r.decision, ...r.cells, r.checks]));
    table('counts', 'Counts by role', ['Role', 'R', 'A', 'C', 'I', 'Responsibilities'], result.counts.map(c => [c.title, ...c.counts.map(String), String(c.held)]));
    const wide = Math.max(columnsWidth, tableWidest, captionW, 360), bandText = wide - 2 * PAD;
    // A section heading with its lines (links to processes and assets, notes, and what is not drawn).
    const section = (title, id, lines) => {
        if (!lines.length)
            return;
        y += BLOCK_GAP;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let ly = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, ly + SMALL + SMALL_LINE * k, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, title + ': ' + lines.join(' ')));
        y += h;
    };
    section('Processes and assets', 'role-references', result.references);
    section('Notes', 'role-notes', result.notes);
    section('Not drawn', 'role-undrawn', result.notDrawn);
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
//# sourceMappingURL=role-resp.js.map