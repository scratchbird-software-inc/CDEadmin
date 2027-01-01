import { changed, endEntry, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, label, box, rounded } from './graph-glyphs.js';
import { computeExplain, explainCaption, explainKindLabel } from '../../profiles/src/explain.js';
/**
 * doc.explain@1 (catalogue C126): one explanation as a page layout of authored text. A header stands on top: the fixed words "Explanation: why, not how", the question, its optional text and a caption (s sections, e evidence items, l links).
 * Under it the concepts, rationales and alternatives stand one under the other in the order written, each a titled block with a kind label, its text and, for a rationale or an alternative with no evidence linked, the words "No evidence linked";
 * the evidence items linked to a block stand beside it as chips (the id, the statement, the source and, when written, the diagram as a dashed chip: text only, never opened). Evidence linked to no claim stands under the blocks.
 * Under them the evidence map (a table: one row for each rationale or alternative, one column for each evidence item, a last column with the number of links and a last row with the number of claims of each item), the checks, how the numbers were
 * computed, the notes and what is written but not drawn. Everything comes from computeExplain (the rules are in DOC-EXPLAIN-RULES.md); nothing is run, proved, graded or published. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-doc-explain.md.
 */
export function docExplain(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const linkEnds = edges.map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const x = (e) => object(metadata(e.definition.record, 'x_explain'));
    const result = computeExplain(objects.map(n => ({ key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x(n).kind, text: x(n).text, id: x(n).id, source: x(n).source, diagram: x(n).diagram, note: x(n).note, members: members(n) })), linkEnds.flatMap(([e, a, b]) => a && b ? [{ key: key(e), from: key(a), to: key(b), title: typeof e.definition.record.title === 'string' ? e.definition.record.title : '', kind: x(e).kind, note: x(e).note }] : []));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, QSIZE = 16, QLINE = 21, BLOCK_GAP = 16, HEAD = 15, ROW_GAP = 16, CHIP_GAP = 8, COL_GAP = 24, BLOCK_MIN = 440, CHIP_MIN = 260, TEXT_X = 18, STRIPE = 6;
    // The fills that no theme repairs (the kind colours, the heavy cells) have a light and a deep form; the theme repairs white and the two palest greys and the ink itself.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
    const kinds = dark ? { concept: ['#1e3a5f', '#3b82f6'], rationale: ['#1a3d2b', '#16a34a'], alternative: ['#4a3410', '#d97706'] } : { concept: ['#dbeafe', '#3b82f6'], rationale: ['#dcfce7', '#16a34a'], alternative: ['#fef3c7', '#d97706'] };
    const linkedFill = dark ? '#1e3a5f' : '#dbeafe';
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
    const left = frame.x + 32, top = frame.y + 64, sections = result.sections, evidence = result.evidence, caption = explainCaption(sections.length, evidence.length, result.links);
    // The text of a block and of a chip, and the widths they need.
    const bodyOf = (s) => s.text || 'text not written';
    const chipText = (e) => ({ id: e.id || 'no id', statement: e.statement || 'no statement', source: e.source ? 'Source: ' + e.source : 'source not written', diagram: e.diagram ? 'Diagram: ' + e.diagram : '' });
    const blockNeeds = sections.map(s => TEXT_X + PAD + Math.max(widest(s.title, TITLE), widest(bodyOf(s), TEXT), whole(explainKindLabel(s.kind), SMALL) + 12, widest('No evidence linked', SMALL)));
    const chipNeeds = evidence.map(e => { const t = chipText(e); return 2 * PAD + Math.max(widest(t.id, TEXT), widest(t.statement, TEXT), widest(t.source, SMALL), t.diagram ? 12 + widest(t.diagram, SMALL) : 0); });
    const blockW = Math.max(BLOCK_MIN, ...blockNeeds), chipW = Math.max(CHIP_MIN, ...chipNeeds), textW = blockW - TEXT_X - PAD;
    const hasChips = sections.some(s => s.links.length > 0), questionTitle = result.question?.title ?? 'No question written', questionText = result.question?.text ?? '';
    const pageW = Math.max(hasChips ? blockW + COL_GAP + chipW : blockW, 2 * PAD + widest(questionTitle, QSIZE), questionText ? 2 * PAD + widest(questionText, TEXT) : 0);
    // The header.
    const ql = wrap(questionTitle, pageW - 2 * PAD, QSIZE), tl = questionText ? wrap(questionText, pageW - 2 * PAD, TEXT) : [];
    const hh = 8 + LINE + 4 + QLINE * ql.length + (tl.length ? 2 + LINE * tl.length : 0) + 4 + SMALL_LINE + 8, header = { x: left, y: top, width: pageW, height: hh };
    const hp = [rounded(header, faint, line_, 6, 1), label('Explanation: why, not how', left + PAD, top + 8 + TEXT, TEXT, slate, { 'font-weight': 700 })];
    ql.forEach((l, k) => hp.push(label(l, left + PAD, top + 8 + LINE + 4 + QSIZE + QLINE * k, QSIZE, ink, { 'font-weight': result.question ? 700 : 400 })));
    const qEnd = top + 8 + LINE + 4 + QLINE * ql.length;
    tl.forEach((l, k) => hp.push(label(l, left + PAD, qEnd + 2 + TEXT + LINE * k, TEXT, ink)));
    const capY = qEnd + (tl.length ? 2 + LINE * tl.length : 0) + 4;
    hp.push(label(caption, left + PAD, capY + SMALL, SMALL, ink));
    out.push(mark(owner, view, 'explain-header', header, hp, `Explanation: why, not how. ${questionTitle}${questionText ? '. ' + questionText : ''}. ${caption}`));
    let y = top + hh;
    // One chip: the id, the statement, the source and the diagram as a dashed chip (text only).
    const chipOf = (e, cx) => {
        const t = chipText(e), a = wrap(t.id, chipW - 2 * PAD, TEXT), b = wrap(t.statement, chipW - 2 * PAD, TEXT), c = wrap(t.source, chipW - 2 * PAD, SMALL), d = t.diagram ? wrap(t.diagram, chipW - 2 * PAD - 12, SMALL) : [];
        const height = CELL_PAD + LINE * (a.length + b.length) + 2 + SMALL_LINE * c.length + (d.length ? 4 + 8 + SMALL_LINE * d.length : 0) + CELL_PAD;
        const draw = (cy) => {
            const prims = [rounded({ x: cx, y: cy, width: chipW, height }, soft, line_, 6, 1.5)];
            let ty = cy + CELL_PAD;
            a.forEach(l => { prims.push(label(l, cx + PAD, ty + TEXT, TEXT, ink, { 'font-weight': 700 })); ty += LINE; });
            b.forEach(l => { prims.push(label(l, cx + PAD, ty + TEXT, TEXT, ink)); ty += LINE; });
            ty += 2;
            c.forEach(l => { prims.push(label(l, cx + PAD, ty + SMALL, SMALL, ink)); ty += SMALL_LINE; });
            if (d.length) {
                ty += 4;
                prims.push(rounded({ x: cx + PAD, y: ty, width: chipW - 2 * PAD, height: 8 + SMALL_LINE * d.length }, white, pale, 4, 1, '4 3'));
                d.forEach((l, k) => prims.push(label(l, cx + PAD + CELL_PAD, ty + 4 + SMALL + SMALL_LINE * k, SMALL, ink)));
            }
            return prims;
        };
        return { height, draw, alt: `Evidence ${t.id}: ${t.statement}. ${t.source}${t.diagram ? '. ' + t.diagram : ''}` };
    };
    // The blocks, each with the chips of the evidence linked to it.
    sections.forEach((s, i) => {
        y += ROW_GAP;
        const colour = kinds[s.kind], words = explainKindLabel(s.kind), th = wrap(s.title, textW, TITLE), bl = wrap(bodyOf(s), textW, TEXT), flag = s.claim && !s.links.length;
        const bh = CELL_PAD + 16 + 4 + TITLE_LINE * th.length + 4 + LINE * bl.length + (flag ? 4 + SMALL_LINE : 0) + 8;
        const chips = s.links.map(e => chipOf(evidence[e], left + blockW + COL_GAP)), stack = chips.reduce((a, c) => a + c.height, 0) + CHIP_GAP * Math.max(0, chips.length - 1), rowH = Math.max(bh, stack);
        const b = { x: left, y, width: blockW, height: rowH }, prims = [rounded(b, white, pale, 6, 1.5), box({ x: left, y: y + 1, width: STRIPE, height: rowH - 2 }, colour[1], colour[1], 1)];
        const pill = { x: left + TEXT_X, y: y + CELL_PAD, width: whole(words, SMALL) + 12, height: 16 };
        prims.push(rounded(pill, colour[0], colour[1], 8, 1), label(words, pill.x + 6, pill.y + 12, SMALL, ink, { 'font-weight': 700 }));
        let ty = y + CELL_PAD + 16 + 4;
        th.forEach((l, k) => prims.push(label(l, left + TEXT_X, ty + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * th.length + 4;
        bl.forEach((l, k) => prims.push(label(l, left + TEXT_X, ty + TEXT + LINE * k, TEXT, ink)));
        ty += LINE * bl.length;
        if (flag)
            prims.push(label('No evidence linked', left + TEXT_X, ty + 4 + SMALL, SMALL, ink, { 'font-weight': 700 }));
        out.push(mark(owner, view, `explain-section-${i}`, b, prims, `${words} ${i + 1} of ${sections.length}: ${s.title}. ${bodyOf(s)}${flag ? '. No evidence linked' : ''}`));
        let cy = y;
        chips.forEach((c, k) => { out.push(mark(owner, view, `explain-chip-${i}-${k}`, { x: left + blockW + COL_GAP, y: cy, width: chipW, height: c.height }, c.draw(cy), c.alt)); cy += c.height + CHIP_GAP; });
        y += rowH;
    });
    // The evidence linked to no claim.
    if (result.unlinked.length) {
        y += BLOCK_GAP;
        const title = 'Evidence linked to no claim';
        out.push(mark(owner, view, 'explain-unlinked-title', { x: left, y, width: whole(title, TITLE), height: HEAD }, [label(title, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        result.unlinked.forEach((e, k) => { const c = chipOf(evidence[e], left); out.push(mark(owner, view, `explain-unlinked-${k}`, { x: left, y, width: chipW, height: c.height }, c.draw(y), c.alt)); y += c.height + CHIP_GAP; });
        y -= CHIP_GAP;
    }
    const claims = sections.filter(s => s.claim);
    let tw = 0;
    if (claims.length) {
        // The evidence map.
        const heads = [...evidence.map(e => e.id || 'no id'), 'Linked'], total = result.links;
        const rows = [...claims.map(s => ({ name: `${explainKindLabel(s.kind)}: ${s.title}`, cells: [...evidence.map((_, e) => s.links.includes(e) ? 'linked' : ''), String(s.links.length)], heavy: false })), { name: 'Claims', cells: [...evidence.map(e => String(e.claims)), String(total)], heavy: true }];
        const nameW = Math.max(200, 2 * CELL_PAD + Math.max(...rows.map(r => widest(r.name, TEXT)), widest('Claim', SMALL)));
        const nw = Math.max(56, 2 * CELL_PAD + Math.max(...heads.map(t => widest(t, SMALL)), whole('linked', SMALL), ...rows.flatMap(r => r.cells.map(c => whole(c, TEXT)))));
        tw = nameW + nw * heads.length;
        const headLines = heads.map(t => wrap(t, nw - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        y += 24;
        const title = 'Evidence map: claims by evidence';
        out.push(mark(owner, view, 'explain-table-title', { x: left, y, width: whole(title, TITLE), height: HEAD }, [label(title, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        const hp2 = [rounded({ x: left, y, width: nameW, height: hT }, soft, pale, 4, 1), label('Claim', left + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        heads.forEach((t, c) => { const b = { x: left + nameW + nw * c, y, width: nw, height: hT }; hp2.push(rounded(b, soft, pale, 4, 1)); headLines[c].forEach((l, k) => hp2.push(label(l, b.x + nw / 2, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }))); });
        out.push(mark(owner, view, 'explain-table-head', { x: left, y, width: tw, height: hT }, hp2, 'Columns: Claim, ' + heads.join(', ')));
        y += hT;
        rows.forEach((r, ri) => {
            const lines = wrap(r.name, nameW - 2 * CELL_PAD, TEXT), h = Math.max(28, 2 * CELL_PAD + LINE * lines.length), p = [rounded({ x: left, y, width: nameW, height: h }, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1)];
            lines.forEach((l, k) => p.push(label(l, left + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, { 'font-weight': r.heavy ? 700 : 600 })));
            r.cells.forEach((v, c) => {
                const b = { x: left + nameW + nw * c, y, width: nw, height: h }, last = c === heads.length - 1, isLinked = v === 'linked';
                p.push(rounded(b, r.heavy ? mid : isLinked ? linkedFill : white, r.heavy ? line_ : isLinked ? '#3b82f6' : pale, 4, r.heavy ? 1.5 : 1));
                if (v)
                    p.push(label(v, b.x + nw / 2, y + h / 2 + 4, isLinked ? SMALL : TEXT, ink, { 'text-anchor': 'middle', ...(r.heavy || last || isLinked ? { 'font-weight': 700 } : {}) }));
            });
            out.push(mark(owner, view, `explain-table-${ri}`, { x: left, y, width: tw, height: h }, p, `${r.name}: ` + heads.map((t, c) => `${t} ${r.cells[c] || 'not linked'}`).join(', ')));
            y += h;
        });
    }
    const wide = Math.max(pageW, tw, result.unlinked.length ? chipW : 0), bandText = wide - 2 * PAD;
    // A section heading with its lines (checks, how it was computed, notes, and what is written but not drawn).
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
    const list = (names) => names.length ? ` (${names.join('; ')})` : '';
    section('Checks', 'explain-checks', [`Claims with no evidence linked: ${result.unsupported.length}${list([...result.unsupported])}`, `Evidence linked to no claim: ${result.unlinked.length}${list(result.unlinked.map(e => evidence[e].id || 'no id'))}`, 'These checks state what is linked, not whether it is true.']);
    section('How this was computed', 'explain-computed', ['A link is an assoc written from an evidence item to the rationale or alternative it supports. The counts are counts of the sections, the evidence items and those links that are written. Nothing is run, proved, graded or published; a diagram named in an evidence item is text only and is not opened.']);
    section('Notes', 'explain-notes', [...result.notes]);
    section('Not drawn', 'explain-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=doc-explain.js.map