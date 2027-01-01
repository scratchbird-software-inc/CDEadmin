import { computeReturns, returnsCaption } from '../../profiles/src/circular-returns.js';
import { changed, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, line, metadata, polygon, rounded } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * circular.returns@1 (catalogue C154): one returns record. A caption strip (p products, r reasons, d dispositions) stands on top. Under it the loop: five fixed stage boxes in a row (Product returned, Return reason, Assessment, Disposition, Recovery)
 * with an arrow from each to the next and a dashed arrow from the last back under the row to the first (next cycle); each box carries a count of what was written. Under the loop, three tables (the products, the counts and quantities by reason, the counts
 * and quantities by disposition), then the lists of assessments, recovery evidence, notes and what is not counted. The tables, the lists and the checks come from computeReturns (the rules are in CIRCULAR-RETURNS-RULES.md); the picture only
 * counts and adds what the author wrote, in one unit at a time, and never converts units or scores anything. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-circular-returns.md. Notes stand to the right.
 */
export function circularReturns(entries, all, frame, viewProperties, view) {
    void viewProperties;
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), reasonsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeReturns(reasonsIn.map(c => { const x = object(metadata(c.definition.record, 'x_returns')); return { key: key(c), title: typeof c.definition.record.title === 'string' ? c.definition.record.title : '', kind: x.kind, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_returns')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, quantity: x.quantity, unit: x.unit, assessment: x.assessment, disposition: x.disposition, recovered: x.recovered, recovered_unit: x.recovered_unit, evidence: x.evidence, note: x.note, members: members(n) }; }));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15;
    const STAGE_H = 52, STAGE_MIN = 120, STAGE_GAP = 36, HEAD_LEN = 10, HEAD_HALF = 5, RETURN_DROP = 28, COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', slate = '#64748b';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? reasonsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const caption = returnsCaption(result.productCount, result.reasons, result.dispositions), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'returns-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The loop: five stage boxes of one width, a count in each.
    const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
    const stages = [['Product returned', plural(result.productCount, 'product', 'products')], ['Return reason', plural(result.reasons, 'reason', 'reasons')], ['Assessment', `${result.assessed} assessed`],
        ['Disposition', plural(result.dispositions, 'disposition', 'dispositions')], ['Recovery', `${result.withEvidence} with evidence`]];
    const SW = Math.max(STAGE_MIN, 24 + Math.max(...stages.map(([t, c]) => Math.max(whole(t, TITLE), whole(c, TEXT))))), flowW = 5 * SW + 4 * STAGE_GAP, y0 = top + 28 + BLOCK_GAP;
    const stageX = (k) => left + k * (SW + STAGE_GAP), mid = y0 + STAGE_H / 2;
    stages.forEach(([title, count], k) => {
        const b = { x: stageX(k), y: y0, width: SW, height: STAGE_H };
        out.push(mark(owner, view, 'returns-stage-' + k, b, [rounded(b, soft, line_, 8, 1.5), label(title, b.x + SW / 2, y0 + 22, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700 }), label(count, b.x + SW / 2, y0 + 40, TEXT, ink, { 'text-anchor': 'middle' })], `${title}: ${count}`));
    });
    for (let k = 0; k < 4; k++) {
        const a = stageX(k) + SW, z = stageX(k + 1), base = z - HEAD_LEN;
        out.push(mark(owner, view, 'returns-arrow-' + k, { x: a, y: mid - HEAD_HALF, width: z - a, height: 2 * HEAD_HALF }, [line([a, mid], [base, mid], slate, 2), polygon([[z, mid], [base, mid - HEAD_HALF], [base, mid + HEAD_HALF]], slate, slate, 1)], `From ${stages[k][0]} to ${stages[k + 1][0]}`));
    }
    {
        const xa = stageX(4) + SW / 2, xz = stageX(0) + SW / 2, ya = y0 + STAGE_H, yb = ya + RETURN_DROP, base = ya + HEAD_LEN, text = 'next cycle';
        out.push(mark(owner, view, 'returns-arrow-return', { x: xz - HEAD_HALF, y: ya, width: xa - xz + 2 * HEAD_HALF, height: RETURN_DROP }, [line([xa, ya], [xa, yb], slate, 2, '6 4'), line([xa, yb], [xz, yb], slate, 2, '6 4'), line([xz, yb], [xz, base], slate, 2, '6 4'), polygon([[xz, ya], [xz - HEAD_HALF, base], [xz + HEAD_HALF, base]], slate, slate, 1),
            label(text, (xa + xz) / 2, yb - 6, TEXT, ink, { 'text-anchor': 'middle', opacity: .8 })], `From ${stages[4][0]} back to ${stages[0][0]}: ${text}`));
    }
    let y = y0 + STAGE_H + RETURN_DROP;
    // One table: a heading, a header row and the rows, each row an item as wide as the table. A column is as wide as its widest text up to COL_MAX, and never narrower than its widest word.
    let tableWidest = 0;
    const table = (id, title, headers, rows) => {
        if (!rows.length)
            return;
        y += BLOCK_GAP;
        const widths = headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), total = widths.reduce((a, b) => a + b, 0);
        tableWidest = Math.max(tableWidest, total);
        out.push(mark(owner, view, `returns-${id}-title`, { x: left, y, width: Math.max(whole(title, HEAD), 1), height: HEAD + 4 }, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        const colX = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `returns-${id}-head`, { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            out.push(mark(owner, view, `returns-${id}-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    // The rows of a table of quantities: the title and the count on the first line of a group, one line for each unit, a group with no quantity on one line.
    const groupRows = (groups) => groups.flatMap(g => g.lines.length ? g.lines.map((l, i) => [i ? '' : g.title, i ? '' : String(g.count), `${l.quantity} ${l.unit}`, l.share]) : [[g.title, String(g.count), '', '']]);
    table('products', 'Products returned', ['Product', 'Reason', 'Quantity', 'Disposition'], result.products.map(p => [p.title, p.reason, p.quantity, p.disposition]));
    table('by-reason', 'By reason', ['Reason', 'Returns', 'Quantity', 'Share'], groupRows(result.byReason));
    table('by-disposition', 'By disposition', ['Disposition', 'Returns', 'Quantity', 'Share'], groupRows(result.byDisposition));
    const wide = Math.max(flowW, tableWidest, captionW, 360), bandText = wide - 2 * PAD;
    // A section heading with its lines (assessments, recovery evidence, notes, and what is not counted).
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
    section('Assessment', 'returns-assessments', result.assessments);
    section('Recovery evidence', 'returns-recoveries', result.recoveries);
    section('Notes', 'returns-notes', result.notes);
    section('Not counted', 'returns-undrawn', result.notDrawn);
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
//# sourceMappingURL=circular-returns.js.map