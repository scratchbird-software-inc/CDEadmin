import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, line, label, box, path, polygon, rounded } from './graph-glyphs.js';
import { computeProduction, productionCaption, PRODUCTION_STATUSES } from '../../profiles/src/production.js';
/**
 * production.flow@1 (catalogue C153): one production or fulfilment plan. A caption strip (s steps, w work records, h handoffs) stands on top. Under it the steps stand left to right in the order written, each a column with a header (the step title),
 * its constraints in a small box (the type word, then the text) and its work records as cards, one under the other, each with a stripe and a fill of its status colour and its status also written as text. Handoffs are arrows between the headers
 * of two steps with their observed count: between neighbours (left to right) a straight arrow in the gap; every other handoff (backward, or skipping a step) a bracket over the steps. Under the columns a table counts the work records by status for
 * each step, with the work in progress (in-progress + blocked) and the handoff counts, and a last row for all steps. Under that the list of notes and the list of what is written but not drawn. The steps, the counts and the checks come from
 * computeProduction (the rules are in PRODUCTION-FLOW-RULES.md); nothing is scheduled, sequenced, optimised or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-production-flow.md. Notes stand to the right.
 */
export function productionFlow(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), stepsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeProduction(stepsIn.map(c => { const x = object(metadata(c.definition.record, 'x_production')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_production')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, type: x.type, id: x.id, quantity: x.quantity, status: x.status, asOf: x.as_of, from: x.from, to: x.to, count: x.count, note: x.note, members: members(n) }; }));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, COL_MIN = 190, GAP_MIN = 72, LANE = 22, CARD_GAP = 8, CARD_L = 12, CARD_R = 6, ARROW = 10, ARROW_HALF = 4;
    // The fills that no theme repairs (the status colours, the header and the heavy cells) have a light and a deep form; the theme repairs white and the two palest greys and the ink itself.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
    const fills = dark ? { planned: ['#16233a', '#94a3b8'], 'in-progress': ['#1e3a5f', '#3b82f6'], blocked: ['#5b1f1f', '#dc2626'], done: ['#1a3d2b', '#16a34a'] }
        : { planned: ['#e2e8f0', '#94a3b8'], 'in-progress': ['#dbeafe', '#3b82f6'], blocked: ['#fee2e2', '#dc2626'], done: ['#dcfce7', '#16a34a'] };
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
    const owner = objects[0] ?? stepsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, steps = result.steps, n = steps.length;
    const caption = productionCaption(n, steps.reduce((a, s) => a + s.work.length, 0), result.handoffs.length), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'production-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    const y0 = top + 28 + BLOCK_GAP;
    let wide = Math.max(captionW, 360), yEnd = y0 - BLOCK_GAP + 28;
    if (n) {
        // The text of a card (four groups of lines), of a constraint, and the widths they need.
        const cardText = (w) => ({
            id: w.id || 'no id', item: w.item || 'no item',
            quantity: 'Quantity ' + (w.quantity ? w.quantity + (w.quantityRead ? '' : ' (not read)') : 'not written'),
            status: w.status ? w.status : w.statusWritten ? w.statusWritten + ' (not read)' : 'status not written',
            date: w.asOf ? 'as of ' + w.asOf + (w.asOfRead ? '' : ' (not read)') : 'no date',
        });
        const constraintText = (c) => [c.type, c.text].filter(Boolean).join(': ') || 'no type and no text';
        const words = [];
        for (const s of steps) {
            words.push(2 * PAD + widest(s.title, TITLE));
            for (const c of s.constraints)
                words.push(2 * PAD + 2 * CELL_PAD + widest(constraintText(c), SMALL));
            for (const w of s.work) {
                const t = cardText(w);
                words.push(2 * PAD + CARD_L + CARD_R + Math.max(widest(t.id, TEXT), widest(t.item, TEXT), widest(t.quantity, SMALL), widest(t.status, SMALL), widest(t.date, SMALL)));
            }
        }
        const colW = Math.max(COL_MIN, ...words), cardW = colW - 2 * PAD, textW = cardW - CARD_L - CARD_R, innerW = colW - 2 * PAD - 2 * CELL_PAD;
        const adjacent = result.handoffs.filter(h => h.to === h.from + 1), lanes = result.handoffs.map((h, i) => ({ h, i })).filter(({ h }) => h.to !== h.from + 1).sort((a, b) => Math.abs(a.h.to - a.h.from) - Math.abs(b.h.to - b.h.from) || a.i - b.i);
        const gap = Math.max(GAP_MIN, ...adjacent.map(h => whole(String(h.count), TEXT) + 16)), L = lanes.length, laneH = L ? LANE * L + 8 : 0;
        const yS = y0 + laneH, colX = (i) => left + i * (colW + gap), rowW = n * colW + (n - 1) * gap;
        // The headers, the constraint boxes and the cards.
        const titleLines = steps.map(s => wrap(s.title, colW - 2 * PAD, TITLE)), hh = Math.max(40, 2 * CELL_PAD + TITLE_LINE * Math.max(...titleLines.map(l => l.length)));
        const conLines = steps.map(s => s.constraints.map(c => wrap(constraintText(c), innerW, SMALL)));
        const conH = conLines.map(ls => ls.length ? 2 * CELL_PAD + ls.reduce((a, l) => a + SMALL_LINE * l.length, 0) + 2 * (ls.length - 1) : 0), band = Math.max(...conH);
        const cards = steps.map(s => s.work.map(w => {
            const t = cardText(w), a = wrap(t.id, textW, TEXT), b = wrap(t.item, textW, TEXT), c = wrap(t.quantity, textW, SMALL), d = wrap(t.status, textW, SMALL), e = wrap(t.date, textW, SMALL);
            return { w, a, b, c, d, e, height: 2 * CELL_PAD + LINE * (a.length + b.length) + 4 + SMALL_LINE * (c.length + d.length + e.length) };
        }));
        const cardsH = cards.map(cs => cs.reduce((a, c) => a + c.height, 0) + CARD_GAP * Math.max(0, cs.length - 1));
        const yCards = yS + hh + CARD_GAP + (band ? band + CARD_GAP : 0), colH = yCards - yS + Math.max(...cardsH) + PAD;
        steps.forEach((s, i) => {
            const x = colX(i), prims = [rounded({ x, y: yS, width: colW, height: colH }, faint, line_, 8, 1.5), rounded({ x, y: yS, width: colW, height: hh }, mid, line_, 8, 1.5)];
            titleLines[i].forEach((l, k) => prims.push(label(l, x + PAD, yS + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
            if (conH[i]) {
                const cb = { x: x + PAD, y: yS + hh + CARD_GAP, width: colW - 2 * PAD, height: conH[i] };
                prims.push(rounded(cb, white, pale, 4, 1));
                let cy = cb.y + CELL_PAD;
                conLines[i].forEach(ls => { ls.forEach((l, k) => prims.push(label(l, cb.x + CELL_PAD, cy + SMALL + SMALL_LINE * k, SMALL, ink))); cy += SMALL_LINE * ls.length + 2; });
            }
            out.push(mark(owner, view, `production-step-${i}`, { x, y: yS, width: colW, height: colH }, prims, `Step ${i + 1} of ${n}: ${s.title}` + (s.constraints.length ? '; constraints: ' + s.constraints.map(constraintText).join('; ') : '')));
        });
        steps.forEach((s, i) => {
            let y = yCards;
            cards[i].forEach((c, k) => {
                const b = { x: colX(i) + PAD, y, width: cardW, height: c.height }, status = fills[c.w.status] ?? [white, line_], prims = [rounded(b, status[0], status[1], 4, 1.5, c.w.status ? undefined : '4 3'), box({ x: b.x, y: b.y + 1, width: 6, height: b.height - 2 }, status[1], status[1], 1)];
                let ty = b.y + CELL_PAD;
                c.a.forEach(l => { prims.push(label(l, b.x + CARD_L, ty + TEXT, TEXT, ink, { 'font-weight': 700 })); ty += LINE; });
                c.b.forEach(l => { prims.push(label(l, b.x + CARD_L, ty + TEXT, TEXT, ink)); ty += LINE; });
                ty += 4;
                [...c.c, ...c.d, ...c.e].forEach(l => { prims.push(label(l, b.x + CARD_L, ty + SMALL, SMALL, ink)); ty += SMALL_LINE; });
                const t = cardText(c.w);
                out.push(mark(owner, view, `production-work-${i}-${k}`, b, prims, `Work record ${t.id} in ${s.title}: ${t.item}, ${t.quantity}, ${t.status}, ${t.date}`));
                y += c.height + CARD_GAP;
            });
        });
        // The handoffs: straight between neighbours, a bracket over the steps for the others. The count is drawn on a small white label.
        const head = (tip, dir) => polygon([tip, [tip[0] - ARROW * dir[0] - ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] + ARROW_HALF * dir[0]], [tip[0] - ARROW * dir[0] + ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] - ARROW_HALF * dir[0]]], slate, slate, 1);
        const countLabel = (cx, cy, count) => { const w = whole(String(count), TEXT), b = { x: cx - w / 2, y: cy - 9, width: w, height: 18 }; return [rounded(b, white, pale, 4, 1), label(String(count), cx, cy + 4, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' })]; };
        for (const h of adjacent) {
            const y = yS + hh / 2, x0 = colX(h.from) + colW, x1 = colX(h.to), mx = (x0 + x1) / 2;
            out.push(mark(owner, view, `production-handoff-${h.from}-${h.to}`, { x: x0, y: y - 9, width: x1 - x0, height: 18 }, [line([x0, y], [x1 - ARROW, y], slate, 1.5), head([x1, y], [1, 0]), ...countLabel(mx, y - 14, h.count)], `Handoff from ${steps[h.from].title} to ${steps[h.to].title}: ${h.count}`));
        }
        lanes.forEach(({ h }, k) => {
            const ly = yS - 19 - LANE * k, off = 10 * (k - (L - 1) / 2), sx = colX(h.from) + colW / 2 + off, ex = colX(h.to) + colW / 2 + off, mx = (sx + ex) / 2;
            out.push(mark(owner, view, `production-handoff-${h.from}-${h.to}`, { x: Math.min(sx, ex), y: ly - 9, width: Math.abs(ex - sx), height: yS - ly + 9 }, [path(`M${sx},${yS}V${ly}H${ex}V${yS - ARROW}`, 'none', slate, 1.5), head([ex, yS], [0, 1]), ...countLabel(mx, ly, h.count)], `Handoff from ${steps[h.from].title} to ${steps[h.to].title}: ${h.count}`));
        });
        // The table of counts.
        const yT = yS + colH + 24, heads = [...PRODUCTION_STATUSES.map(String), 'Total', 'WIP', 'Handed in', 'Handed out'];
        const rowsT = [...steps.map(s => ({ name: s.title, cells: [...s.counts, s.total, s.wip, s.handedIn, s.handedOut], heavy: false })), { name: 'All steps', cells: [...result.counts, result.total, result.wip, result.handoffs.reduce((a, h) => a + h.count, 0), result.handoffs.reduce((a, h) => a + h.count, 0)], heavy: true }];
        const nameW = Math.max(120, 2 * CELL_PAD + Math.max(...rowsT.map(r => widest(r.name, TEXT)), widest('Step', SMALL)));
        const nw = Math.max(56, 2 * CELL_PAD + Math.max(...heads.map(t => widest(t, SMALL)), ...rowsT.flatMap(r => r.cells.map(c => whole(String(c), TEXT))))), tw = nameW + nw * heads.length;
        const headLines = heads.map(t => wrap(t, nw - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        const title = 'Work records by status';
        out.push(mark(owner, view, 'production-table-title', { x: left, y: yT, width: whole(title, TITLE), height: HEAD }, [label(title, left, yT + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        let y = yT + HEAD + 6;
        const hp = [rounded({ x: left, y, width: nameW, height: hT }, soft, pale, 4, 1), label('Step', left + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        heads.forEach((t, c) => { const b = { x: left + nameW + nw * c, y, width: nw, height: hT }; hp.push(rounded(b, soft, pale, 4, 1)); headLines[c].forEach((l, k) => hp.push(label(l, b.x + nw / 2, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }))); });
        out.push(mark(owner, view, 'production-table-head', { x: left, y, width: tw, height: hT }, hp, 'Columns: Step, ' + heads.join(', ')));
        y += hT;
        rowsT.forEach((r, ri) => {
            const lines = wrap(r.name, nameW - 2 * CELL_PAD, TEXT), h = Math.max(28, 2 * CELL_PAD + LINE * lines.length), p = [rounded({ x: left, y, width: nameW, height: h }, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1)];
            lines.forEach((l, k) => p.push(label(l, left + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, { 'font-weight': r.heavy ? 700 : 600 })));
            r.cells.forEach((v, c) => { const b = { x: left + nameW + nw * c, y, width: nw, height: h }, strong = r.heavy || c === 4 || c === 5; p.push(rounded(b, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1), label(String(v), b.x + nw / 2, y + h / 2 + 4, TEXT, ink, { 'text-anchor': 'middle', ...(strong ? { 'font-weight': 700 } : {}) })); });
            out.push(mark(owner, view, `production-table-${ri}`, { x: left, y, width: tw, height: h }, p, `${r.name}: ` + heads.map((t, c) => `${t} ${r.cells[c]}`).join(', ')));
            y += h;
        });
        const wipText = `Work in progress: ${result.wip} (${result.counts[1]} in-progress + ${result.counts[2]} blocked)`, wl = wrap(wipText, Math.max(tw, 360) - 2 * CELL_PAD, TEXT);
        out.push(mark(owner, view, 'production-wip', { x: left, y: y + 8, width: Math.max(tw, 360), height: LINE * wl.length }, wl.map((l, k) => label(l, left, y + 8 + TEXT + LINE * k, TEXT, ink, { 'font-weight': 700 })), wipText));
        yEnd = y + 8 + LINE * wl.length;
        wide = Math.max(wide, rowW, tw);
    }
    const bandText = wide - 2 * PAD;
    let y = yEnd;
    // A section heading with its lines (notes, and what is written but not drawn).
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
    section('Notes', 'production-notes', [...result.notes]);
    section('Not drawn', 'production-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=production-flow.js.map