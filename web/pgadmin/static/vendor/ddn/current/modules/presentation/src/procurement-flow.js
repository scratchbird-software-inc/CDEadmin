import { themeInfo } from '../../defaults/src/index.js';
import { computeProcurement, procCaption } from '../../profiles/src/procurement.js';
import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { metadata, label, box, rounded, line, polygon } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * procurement.flow@1 (catalogue C152): one needs-to-supplier flow. A caption strip (n needs, a alternatives, c criteria, o orders) stands on top. Under it five columns run from left to right, each under a heading with an arrow
 * between neighbours: Need (a card for each need), Sourcing plan (a card for each plan with the need it is for), Alternatives and evaluation (the matrix: the alternatives as columns, the criteria as rows with their weights and
 * the scores the author wrote, and a last row with the weighted score of each alternative), Supplier handoff (a card for each handoff with the alternative it follows) and Order status (for each handoff, in the order written,
 * a chip for each order with its status word and its as-of date). Under the columns, the list of notes and the list of what is written but not drawn.
 * The lists, the scores and the checks come from computeProcurement (the rules are in PROCUREMENT-FLOW-RULES.md). Every alternative column is drawn the same way and in the order written: nothing is named best, ranked or highlighted.
 * Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-procurement-flow.md. Notes of the drawing stand to the right.
 */
const STATUS_STEP = { planned: 0, requested: 20, ordered: 40, shipped: 60, received: 80, closed: 100, cancelled: undefined };
const FORMULA = 'Weighted score: the sum of weight x score divided by the sum of the weights, to two decimals; n/a when a weight or a score is missing or not read. No alternative is ranked or chosen.';
export const PROCUREMENT_HEADINGS = ['Need', 'Sourcing plan', 'Alternatives and evaluation', 'Supplier handoff', 'Order status'];
export function procurementFlow(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), handoffsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeProcurement(handoffsIn.map(c => { const x = object(metadata(c.definition.record, 'x_procurement')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, alternative: x.alternative, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_procurement')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, need: x.need, weight: x.weight, scores: x.scores, status: x.status, as_of: x.as_of, note: x.note, members: members(n) }; }));
    const CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, PAD = 12, GAP = 36, CARD_GAP = 8;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9';
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true, RAMP0 = dark ? [10, 36, 60] : [200, 224, 242], RAMP1 = dark ? [42, 110, 163] : [102, 163, 210];
    const hex = (c) => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
    const shade = (percent) => hex(RAMP0.map((a, i) => Math.round(a + (RAMP1[i] - a) * percent / 100)));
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
    const owner = objects[0] ?? handoffsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const caption = procCaption(result.needs.length, result.alternatives.length, result.criteria.length, result.orderCount), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'procurement-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The text of each card and chip.
    const needText = (p) => p.need ? `For need: ${p.need}` : 'need not written';
    const altText = (h) => h.alternative ? `Follows: ${h.alternative}` : 'alternative not written';
    const orderLine = (o) => `${o.statusText}, ${o.asOfText}`;
    const orders = result.handoffs.flatMap(h => h.orders), nAlt = result.alternatives.length, drawMatrix = result.criteria.length > 0 || nAlt > 0;
    // The matrix sizes.
    const critW = Math.max(110, 2 * CELL_PAD + Math.max(widest('Criterion', TEXT), widest('Weighted score', TEXT), ...result.criteria.map(c => widest(c.title, TEXT))));
    const weightW = Math.max(60, 2 * CELL_PAD + Math.max(widest('Weight', TEXT), ...result.criteria.map(c => whole(c.weightText, TEXT)), whole(result.totalWeight || 'n/a', TEXT)));
    const altW = Math.max(76, 2 * CELL_PAD + Math.max(0, ...result.alternatives.map(a => widest(a.title, TEXT)), ...result.criteria.flatMap(c => c.scores.map(s => whole(s.text, TEXT))), ...result.weighted.map(w => whole(w, TEXT))));
    const matrixW = critW + weightW + altW * nAlt;
    // The five column widths.
    const widths = [
        Math.max(150, 2 * CELL_PAD + Math.max(0, ...result.needs.map(n => widest(n.title, TITLE)))),
        Math.max(150, 2 * CELL_PAD + Math.max(0, ...result.plans.map(p => Math.max(widest(p.title, TITLE), widest(needText(p), SMALL))))),
        Math.max(240, drawMatrix ? matrixW : 0),
        Math.max(150, 2 * CELL_PAD + Math.max(0, ...result.handoffs.map(h => Math.max(widest(h.title, TITLE), widest(altText(h), SMALL))))),
        Math.max(190, 2 * CELL_PAD + Math.max(0, ...result.handoffs.map(h => widest(h.title, SMALL)), ...orders.map(o => Math.max(widest(o.title, TEXT), widest(orderLine(o), SMALL))))),
    ];
    const colX = [];
    widths.reduce((x, w) => { colX.push(x); return x + w + GAP; }, left);
    const wide = colX[4] + widths[4] - left;
    // The headings.
    const y0 = top + 28 + BLOCK_GAP;
    const headLines = PROCUREMENT_HEADINGS.map((h, k) => wrap(h, widths[k] - 2 * CELL_PAD, TITLE)), headH = 2 * CELL_PAD + TITLE_LINE * Math.max(...headLines.map(l => l.length));
    headLines.forEach((lines, k) => {
        const b = { x: colX[k], y: y0, width: widths[k], height: headH };
        out.push(mark(owner, view, `procurement-head-${k}`, b, [rounded(b, soft, pale, 4, 1), ...lines.map((l, m) => label(l, b.x + CELL_PAD, y0 + CELL_PAD + TITLE + TITLE_LINE * m, TITLE, ink, { 'font-weight': 700 }))], PROCUREMENT_HEADINGS[k]));
        if (k < 4) {
            const ax = b.x + b.width + 8, bx = b.x + b.width + GAP - 8, my = y0 + headH / 2, ab = { x: ax, y: my - 4, width: bx - ax, height: 8 };
            out.push(mark(owner, view, `procurement-arrow-${k}`, ab, [line([ax, my], [bx - 5, my], '#475569', 1.5), polygon([[bx - 6, my - 4], [bx, my], [bx - 6, my + 4]], '#475569', '#475569', 1)], `${PROCUREMENT_HEADINGS[k]} to ${PROCUREMENT_HEADINGS[k + 1]}`));
        }
    });
    const bodyTop = y0 + headH + 12, bottoms = [bodyTop, bodyTop, bodyTop, bodyTop, bodyTop];
    // A card: a title and an optional line of small text.
    const card = (k, id, y, title, sub) => {
        const w = widths[k], tl = wrap(title || '(no title)', w - 2 * CELL_PAD, TITLE), sl = sub ? wrap(sub, w - 2 * CELL_PAD, SMALL) : [], h = Math.max(32, 2 * CELL_PAD + TITLE_LINE * tl.length + SMALL_LINE * sl.length);
        const b = { x: colX[k], y, width: w, height: h }, p = [rounded(b, white, line_, 4, 1)];
        tl.forEach((l, m) => p.push(label(l, b.x + CELL_PAD, y + CELL_PAD + TITLE + TITLE_LINE * m, TITLE, ink, { 'font-weight': 700 })));
        sl.forEach((l, m) => p.push(label(l, b.x + CELL_PAD, y + CELL_PAD + TITLE_LINE * tl.length + SMALL + SMALL_LINE * m, SMALL, ink)));
        out.push(mark(owner, view, id, b, p, [title, sub].filter(Boolean).join(': ')));
        return y + h + CARD_GAP;
    };
    let y = bodyTop;
    result.needs.forEach((n, i) => { y = card(0, `procurement-need-${i}`, y, n.title, ''); });
    bottoms[0] = y;
    y = bodyTop;
    result.plans.forEach((p, i) => { y = card(1, `procurement-plan-${i}`, y, p.title, needText(p)); });
    bottoms[1] = y;
    y = bodyTop;
    result.handoffs.forEach((h, i) => { y = card(3, `procurement-handoff-${i}`, y, h.title, altText(h)); });
    bottoms[3] = y;
    // The orders: for each handoff its title in small bold type and a chip for each order.
    y = bodyTop;
    result.handoffs.forEach((h, i) => {
        const gl = wrap(h.title || '(no title)', widths[4] - 2 * CELL_PAD, SMALL), gb = { x: colX[4], y, width: widths[4], height: SMALL_LINE * gl.length + 4 };
        out.push(mark(owner, view, `procurement-group-${i}`, gb, gl.map((l, m) => label(l, gb.x + CELL_PAD, y + SMALL + SMALL_LINE * m, SMALL, ink, { 'font-weight': 700 })), `Orders of ${h.title}`));
        y += gb.height;
        h.orders.forEach((o, j) => {
            const w = widths[4], tl = wrap(o.title || '(no title)', w - 2 * CELL_PAD, TEXT), sl = wrap(orderLine(o), w - 2 * CELL_PAD, SMALL), ch = Math.max(36, 2 * CELL_PAD + LINE * tl.length + SMALL_LINE * sl.length);
            const step = o.status === undefined ? undefined : STATUS_STEP[o.status], cb = { x: colX[4], y, width: w, height: ch };
            const prim = [rounded(cb, step === undefined ? white : shade(step), line_, 8, 1, o.status === 'cancelled' ? '4 3' : undefined)];
            tl.forEach((l, m) => prim.push(label(l, cb.x + CELL_PAD, y + CELL_PAD + TEXT + LINE * m, TEXT, ink, { 'font-weight': 700 })));
            sl.forEach((l, m) => prim.push(label(l, cb.x + CELL_PAD, y + CELL_PAD + LINE * tl.length + SMALL + SMALL_LINE * m, SMALL, ink)));
            out.push(mark(owner, view, `procurement-order-${i}-${j}`, cb, prim, `${o.title}: ${orderLine(o)}`));
            y += ch + 6;
        });
        y += 6;
    });
    bottoms[4] = y;
    // The matrix.
    if (drawMatrix) {
        const mx = colX[2];
        let my = bodyTop;
        const altHead = result.alternatives.map(a => wrap(a.title || '(no title)', altW - 2 * CELL_PAD, TEXT)), hh = Math.max(28, 2 * CELL_PAD + LINE * Math.max(1, ...altHead.map(l => l.length)));
        const altX = (i) => mx + critW + weightW + altW * i;
        const hp = [rounded({ x: mx, y: my, width: critW, height: hh }, soft, pale, 4, 1), rounded({ x: mx + critW, y: my, width: weightW, height: hh }, soft, pale, 4, 1)];
        hp.push(label('Criterion', mx + CELL_PAD, my + CELL_PAD + TEXT, TEXT, ink, { 'font-weight': 700 }), label('Weight', mx + critW + weightW / 2, my + CELL_PAD + TEXT, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' }));
        altHead.forEach((lines, i) => { hp.push(rounded({ x: altX(i), y: my, width: altW, height: hh }, soft, pale, 4, 1)); lines.forEach((l, m) => hp.push(label(l, altX(i) + altW / 2, my + CELL_PAD + TEXT + LINE * m, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' }))); });
        out.push(mark(owner, view, 'procurement-matrix-head', { x: mx, y: my, width: matrixW, height: hh }, hp, 'Criterion, weight and alternatives: ' + result.alternatives.map(a => a.title).join(', ')));
        my += hh;
        result.criteria.forEach((c, r) => {
            const tl = wrap(c.title || '(no title)', critW - 2 * CELL_PAD, TEXT), rh = Math.max(28, 2 * CELL_PAD + LINE * tl.length), mid_ = my + rh / 2 + 4;
            const p = [rounded({ x: mx, y: my, width: critW, height: rh }, soft, pale, 4, 1), rounded({ x: mx + critW, y: my, width: weightW, height: rh }, white, pale, 4, 1)];
            tl.forEach((l, m) => p.push(label(l, mx + CELL_PAD, my + CELL_PAD + TEXT + LINE * m, TEXT, ink, { 'font-weight': 600 })));
            if (c.weightText)
                p.push(label(c.weightText, mx + critW + weightW / 2, mid_, TEXT, ink, { 'text-anchor': 'middle' }));
            c.scores.forEach((s, i) => { p.push(rounded({ x: altX(i), y: my, width: altW, height: rh }, white, pale, 4, 1)); if (s.text)
                p.push(label(s.text, altX(i) + altW / 2, mid_, TEXT, ink, { 'text-anchor': 'middle' })); });
            out.push(mark(owner, view, `procurement-criterion-${r}`, { x: mx, y: my, width: matrixW, height: rh }, p, `${c.title}: weight ${c.weightText || 'not written'}; ` + result.alternatives.map((a, i) => `${a.title} ${c.scores[i].text || 'blank'}`).join(', ')));
            my += rh;
        });
        if (result.criteria.length) {
            const rh = 32, mid_ = my + rh / 2 + 4, p = [rounded({ x: mx, y: my, width: critW, height: rh }, soft, line_, 4, 1.5), rounded({ x: mx + critW, y: my, width: weightW, height: rh }, soft, line_, 4, 1.5)];
            p.push(label('Weighted score', mx + CELL_PAD, mid_, TEXT, ink, { 'font-weight': 700 }), label(result.totalWeight || 'n/a', mx + critW + weightW / 2, mid_, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' }));
            result.weighted.forEach((w, i) => { p.push(rounded({ x: altX(i), y: my, width: altW, height: rh }, soft, line_, 4, 1.5), label(w, altX(i) + altW / 2, mid_, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' })); });
            out.push(mark(owner, view, 'procurement-weighted', { x: mx, y: my, width: matrixW, height: rh }, p, 'Weighted score: ' + result.alternatives.map((a, i) => `${a.title} ${result.weighted[i]}`).join(', ')));
            my += rh;
            const fl = wrap(FORMULA, widths[2] - 2 * CELL_PAD, SMALL), fh = SMALL_LINE * fl.length + 8;
            out.push(mark(owner, view, 'procurement-formula', { x: mx, y: my + 6, width: widths[2], height: fh }, fl.map((l, m) => label(l, mx, my + 6 + SMALL + SMALL_LINE * m + 2, SMALL, ink)), FORMULA));
            my += 6 + fh;
        }
        bottoms[2] = my;
    }
    // A section heading with its lines (notes, and what is written but not drawn).
    let ly = Math.max(...bottoms) + BLOCK_GAP;
    const bandText = wide - 2 * PAD;
    const section = (title, id, lines) => {
        if (!lines.length)
            return;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title, left, ly + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let yy = ly + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, yy + SMALL + SMALL_LINE * k, SMALL, ink))); yy += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y: ly, width: wide, height: h }, p, title + ': ' + lines.join(' ')));
        ly += h + BLOCK_GAP;
    };
    section('Notes', 'procurement-notes', result.notes);
    section('Not drawn', 'procurement-undrawn', result.notDrawn);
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
//# sourceMappingURL=procurement-flow.js.map