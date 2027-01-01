import { computeIds, idsCaption } from '../../profiles/src/ids.js';
import { changed, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, metadata, rounded } from './graph-glyphs.js';
import { object, refKey, titleOf } from './model.js';
/**
 * bim.requirements@1 (catalogue C156): one set of information requirements. A caption strip (s specifications, f facets, r results) stands on top. Under it each specification is a block, one under the other in the order
 * written: a header (the title, the IFC version and identifier, the description) and under it two columns of one width, the applicability facets on the left and the requirement facets on the right, each facet a card (its
 * type word and, on the requirement side, its cardinality; its parameters as label and text), and a line when the specification has no result. Under the blocks the results table (specification, result, checker, checked,
 * failed, passed = checked minus failed) with the line "Result supplied; not checked here.", then the notes and what is not drawn. The specifications, facets, results and checks come from computeIds (the rules are in
 * BIM-REQUIREMENTS-RULES.md); nothing is checked against a model. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-bim-requirements.md. Notes stand to the right.
 */
export function bimRequirements(entries, all, frame, viewProperties, view) {
    void viewProperties;
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), specsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const text = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const x = (e) => object(metadata(e.definition.record, 'x_ids'));
    const result = computeIds(specsIn.map(c => ({ key: key(c), title: text(c), x: x(c), members: members(c) })), objects.map(n => ({ key: key(n), title: text(n), x: x(n), members: members(n) })));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, CARD_L = 12, CARD_R = 6, CARD_GAP = 8, COL_HEAD = 22, COL_MIN = 260;
    const COL_MIN_T = 64, COL_MAX_T = 240, ROW_MIN = 28, HEAD_ROW = 24;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', faint = '#f8fafc';
    const stripes = { applicability: '#3b82f6', required: '#16a34a', optional: '#94a3b8', prohibited: '#dc2626', unread: '#94a3b8' };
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
    const owner = objects[0] ?? specsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, specs = result.specs;
    const caption = idsCaption(specs.length, result.facetCount, result.resultCount), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'ids-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = top + 28, blockWidth = 0;
    // The text of a specification header: the version and the identifier on one line, the description under it.
    const metaOf = (s) => ['IFC version ' + (s.version ? s.version + (s.versionRead ? '' : ' (not read)') : 'not written'), ...(s.identifier ? ['identifier ' + s.identifier] : [])].join(', ');
    // The text of a card: the head, the title when written, then one wrapped text for each parameter.
    const cardLines = (f, limit) => ({ h: wrap(f.head, limit, TEXT), t: wrap(f.title, limit, TEXT), p: f.pairs.flatMap(([l, v]) => wrap(`${l}: ${v}`, limit, SMALL)) });
    if (specs.length) {
        y += BLOCK_GAP;
        const facets = specs.flatMap(s => [...s.applicability, ...s.requirements]);
        const colW = Math.max(COL_MIN, CARD_L + CARD_R + Math.max(0, ...facets.flatMap(f => [widest(f.head, TEXT), widest(f.title, TEXT), ...f.pairs.map(([l, v]) => widest(`${l}: ${v}`, SMALL))])), 2 * CELL_PAD + Math.max(widest('Applicability', TEXT), widest('Requirements', TEXT)));
        const blockW = Math.max(3 * PAD + 2 * colW, 2 * PAD + Math.max(...specs.flatMap(s => [widest(s.title, TITLE), widest(metaOf(s), SMALL), widest(s.description, SMALL)]))), textW = colW - CARD_L - CARD_R;
        blockWidth = blockW;
        specs.forEach((s, i) => {
            const by = y, bx = left, titleLines = wrap(s.title, blockW - 2 * PAD, TITLE), metaLines = wrap(metaOf(s), blockW - 2 * PAD, SMALL), descLines = wrap(s.description, blockW - 2 * PAD, SMALL);
            const hh = 2 * CELL_PAD + TITLE_LINE * titleLines.length + 4 + SMALL_LINE * metaLines.length + (descLines.length ? 2 + SMALL_LINE * descLines.length : 0);
            const cardsOf = (list) => list.map(f => { const c = cardLines(f, textW); return { f, c, height: 2 * CELL_PAD + LINE * (c.h.length + c.t.length) + (c.p.length ? 4 + SMALL_LINE * c.p.length : 0) }; });
            const left_ = cardsOf(s.applicability), right_ = cardsOf(s.requirements);
            const bodyH = (cs) => cs.length ? cs.reduce((a, c) => a + c.height, 0) + CARD_GAP * (cs.length - 1) : SMALL_LINE;
            const body = Math.max(bodyH(left_), bodyH(right_)), yh = by + hh + PAD, yc = yh + COL_HEAD + CARD_GAP, yEnd = yc + body, bh = (s.results ? yEnd + PAD : yEnd + CARD_GAP + SMALL_LINE + PAD) - by;
            const bb = { x: bx, y: by, width: blockW, height: bh }, metaY = by + CELL_PAD + TITLE_LINE * titleLines.length + 4;
            out.push(mark(owner, view, `ids-spec-${i}`, bb, [rounded(bb, faint, line_, 8, 1.5), rounded({ x: bx, y: by, width: blockW, height: hh }, soft, line_, 8, 1.5),
                ...titleLines.map((l, k) => label(l, bx + PAD, by + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })), ...metaLines.map((l, k) => label(l, bx + PAD, metaY + SMALL + SMALL_LINE * k, SMALL, ink)),
                ...descLines.map((l, k) => label(l, bx + PAD, metaY + SMALL_LINE * metaLines.length + 2 + SMALL + SMALL_LINE * k, SMALL, ink))], `${s.title}: ${metaOf(s)}${s.description ? '. ' + s.description : ''}`));
            const columns = [{ name: 'Applicability', x: bx + PAD, cards: left_ }, { name: 'Requirements', x: bx + 2 * PAD + colW, cards: right_ }];
            columns.forEach((col, ci) => {
                const hb = { x: col.x, y: yh, width: colW, height: COL_HEAD };
                out.push(mark(owner, view, `ids-head-${i}-${ci}`, hb, [rounded(hb, soft, pale, 4, 1), label(col.name, hb.x + CELL_PAD, yh + 15, TEXT, ink, { 'font-weight': 700 })], `${s.title}: ${col.name}`));
                let cy = yc;
                if (!col.cards.length) {
                    out.push(mark(owner, view, `ids-empty-${i}-${ci}`, { x: col.x, y: cy, width: colW, height: SMALL_LINE }, [label('No facet written', col.x + CELL_PAD, cy + SMALL, SMALL, ink)], `${s.title}: ${col.name}: no facet written`));
                    return;
                }
                col.cards.forEach(({ f, c, height }, k) => {
                    const cb = { x: col.x, y: cy, width: colW, height }, stripe = stripes[f.stripe] ?? line_, tx = cb.x + CARD_L, prims = [rounded(cb, white, pale, 4, 1.5, f.stripe === 'unread' ? '4 3' : undefined), box({ x: cb.x, y: cy + 1, width: 6, height: height - 2 }, stripe, stripe, 1)];
                    c.h.forEach((l, j) => prims.push(label(l, tx, cy + CELL_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': 700 })));
                    c.t.forEach((l, j) => prims.push(label(l, tx, cy + CELL_PAD + TEXT + LINE * (c.h.length + j), TEXT, ink)));
                    const py = cy + CELL_PAD + LINE * (c.h.length + c.t.length) + 4;
                    c.p.forEach((l, j) => prims.push(label(l, tx, py + SMALL + SMALL_LINE * j, SMALL, ink)));
                    out.push(mark(owner, view, `ids-facet-${i}-${ci}-${k}`, cb, prims, `${s.title}, ${col.name}: ${f.head}${f.title ? ', ' + f.title : ''}${f.pairs.length ? ': ' + f.pairs.map(([l, v]) => `${l} ${v}`).join(', ') : ''}`));
                    cy += height + CARD_GAP;
                });
            });
            if (!s.results) {
                const nb = { x: bx + PAD, y: yEnd + CARD_GAP, width: blockW - 2 * PAD, height: SMALL_LINE };
                out.push(mark(owner, view, `ids-noresult-${i}`, nb, [label('No result written for this specification', nb.x, nb.y + SMALL, SMALL, ink, { 'font-weight': 700 })], `${s.title}: no result written`));
            }
            y = by + bh + BLOCK_GAP;
        });
        y -= BLOCK_GAP;
    }
    // The results: a heading, the statement, and a table whose columns are as wide as their widest text up to COL_MAX_T and never narrower than the widest word.
    let tableWidth = 0;
    if (specs.length || result.rows.length) {
        y += BLOCK_GAP;
        const title = 'Results', statement = 'Result supplied; not checked here. Passed is checked minus failed.';
        out.push(mark(owner, view, 'ids-results-title', { x: left, y, width: Math.max(whole(title, HEAD), 1), height: HEAD + 4 }, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        out.push(mark(owner, view, 'ids-results-statement', { x: left, y, width: whole(statement, SMALL), height: SMALL_LINE }, [label(statement, left, y + SMALL, SMALL, ink)], statement));
        y += SMALL_LINE + 6;
        if (result.rows.length) {
            const headers = ['Specification', 'Result', 'Checker', 'Checked', 'Failed', 'Passed'], rows = result.rows.map(r => [r.spec, r.label, r.checker, String(r.checked), String(r.failed), String(r.passed)]);
            const widths = headers.map((h, j) => Math.max(COL_MIN_T, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX_T, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), total = widths.reduce((a, b) => a + b, 0);
            tableWidth = total;
            const cx = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
            const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
            out.push(mark(owner, view, 'ids-results-head', { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: cx(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
                ...headLines[j].map((l, k) => label(l, cx(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
            y += headH;
            rows.forEach((r, i) => {
                const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
                out.push(mark(owner, view, `ids-results-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: cx(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                    ...lines[j].map((l, k) => label(l, cx(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
                y += h;
            });
        }
        else
            y -= 6;
    }
    const wide = Math.max(blockWidth, tableWidth, captionW, 360), bandText = wide - 2 * PAD;
    // A section heading with its lines (notes, and what is not drawn).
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
    section('Notes', 'ids-notes', result.notes);
    section('Not drawn', 'ids-undrawn', result.notDrawn);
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
//# sourceMappingURL=bim-requirements.js.map