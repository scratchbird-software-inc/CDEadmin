import { computeEmissions, emissionsCaption } from '../../profiles/src/emissions.js';
import { changed, endEntry, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, metadata, rounded } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * emissions.inventory@1 (catalogue C157): one emissions inventory, drawn as a stack of blocks. A caption strip (n activities, m factors); the boundary (organisation, period and consolidation approach, as written) with the words
 * "Documentation of the author's arithmetic."; the table of the activities with the multiplication across the row (amount, x factor, = kg CO2e, = t CO2e) and the evidence; the totals per scope and overall; the table of the factors
 * with their sources; and the lists of how it was computed, what is not computed and what is not counted. The tables, the lists and the checks come from computeEmissions (the rules are in EMISSIONS-INVENTORY-RULES.md); nothing is
 * converted, bundled, judged or certified. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-emissions-inventory.md.
 * Notes stand to the right.
 */
export function emissionsInventory(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_emissions'));
    const linkEnds = edges.map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const opt = (name) => pathValue(viewProperties, 'projection.options.' + name);
    const result = computeEmissions(objects.map(n => ({ key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x(n).kind, value: x(n).value, per: x(n).per, source: x(n).source, year: x(n).year, scope: x(n).scope, amount: x(n).amount, unit: x(n).unit, evidence: x(n).evidence, members: members(n) })), linkEnds.map(([e, a, b]) => ({ key: key(e), from: a ? key(a) : '', to: b ? key(b) : '', kind: x(e).kind })), { organisation: opt('organisation'), period_start: opt('period_start'), period_end: opt('period_end'), approach: opt('approach') });
    const CELL_PAD = 6, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24, PAD = 12, BOUND_W = 640;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', faint = '#f8fafc';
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
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const caption = emissionsCaption(result.activities.length, result.factors.length), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'emissions-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = top + 28;
    // The heading of a block.
    const heading = (id, text) => {
        y += BLOCK_GAP;
        out.push(mark(owner, view, `emissions-${id}-title`, { x: left, y, width: Math.max(whole(text, HEAD), 1), height: HEAD + 4 }, [label(text, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], text));
        y += HEAD + 6;
    };
    // The boundary: one panel of three wrapped lines.
    heading('boundary', 'Boundary');
    {
        const lines = [`Organisation: ${result.organisation || 'not written'}`, `Period: ${result.period}`, `Approach: ${result.approach || 'not written'}`].map(l => wrap(l, BOUND_W - 2 * PAD, TEXT));
        const count = lines.reduce((s, l) => s + l.length, 0), h = 2 * CELL_PAD + LINE * count, b = { x: left, y, width: BOUND_W, height: h }, prims = [rounded(b, white, pale, 4, 1)];
        let k = 0;
        for (const l of lines)
            for (const t of l) {
                prims.push(label(t, left + PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink));
                k++;
            }
        out.push(mark(owner, view, 'emissions-boundary', b, prims, lines.map(l => l.join(' ')).join(' ')));
        y += h + 4;
        const says = "Documentation of the author's arithmetic.";
        out.push(mark(owner, view, 'emissions-boundary-says', { x: left, y, width: BOUND_W, height: SMALL_LINE }, [label(says, left, y + SMALL, SMALL, ink, { opacity: .85 })], says));
        y += SMALL_LINE;
    }
    let tableWidest = 0;
    // One table: a heading, a header row and the rows, each row an item as wide as the table. The last row is bold when `total` is set.
    const table = (id, title, headers, rows, total = false) => {
        if (!rows.length)
            return;
        heading(id, title);
        const widths = headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), sum = widths.reduce((a, b) => a + b, 0);
        tableWidest = Math.max(tableWidest, sum);
        const colX = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `emissions-${id}-head`, { x: left, y, width: sum, height: headH }, headers.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length))), bold = total && i === rows.length - 1;
            out.push(mark(owner, view, `emissions-${id}-row-${i}`, { x: left, y, width: sum, height: h }, r.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: h }, bold ? soft : white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, bold ? { 'font-weight': 700 } : {}))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    table('activities', 'Activities', ['No.', 'Activity', 'Scope', 'Amount', 'x Factor', '= kg CO2e', '= t CO2e', 'Evidence'], result.activities.map(a => [`A${a.number}`, a.title, a.scopeText, a.unit ? `${a.amountText} ${a.unit}` : `${a.amountText} (no unit written)`, a.factorText, a.kgText, a.tText, a.evidence]));
    table('totals', 'Totals', ['Scope', 'Activities', 'Computed', 'kg CO2e', 't CO2e'], result.totals.map(t => [t.label, String(t.activities), String(t.computed), t.kgText, t.tText]), true);
    table('factors', 'Factors', ['No.', 'Factor', 'Value (kg CO2e)', 'per', 'Source', 'Year', 'Used by'], result.factors.map(f => [`F${f.number}`, f.title, f.valueText, f.per || 'not written', f.source || 'not written', f.yearText, String(f.usedBy)]));
    const wide = Math.max(tableWidest, captionW, BOUND_W, 360), bandText = wide - 2 * PAD;
    const section = (id, title, lines) => {
        if (!lines.length)
            return;
        y += BLOCK_GAP;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let ly = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, ly + SMALL + SMALL_LINE * k, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, title + ': ' + lines.join(' ')));
        y += h;
    };
    section('emissions-how', 'How it is computed', ['Each value is the amount times the factor value, in kg CO2e (kilograms of carbon dioxide equivalent).', 'Tonnes (t CO2e) are kg CO2e divided by 1000, rounded half away from zero to three decimals.', 'A total adds the unrounded kg CO2e of its activities and rounds once. Nothing is converted between units.']);
    section('emissions-notcomputed', 'Not computed', result.notComputed);
    section('emissions-notcounted', 'Not counted', result.notCounted);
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
//# sourceMappingURL=emissions-inventory.js.map