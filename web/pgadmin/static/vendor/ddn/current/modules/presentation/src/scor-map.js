import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, line, label, box, polygon, rounded } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { computeScor, scorCaption, scorCounts } from '../../profiles/src/scor.js';
/**
 * scor.map@1 (catalogue C151): one SCOR DS high-level map. A caption strip (c categories used, s sub-processes, m measures) stands on top. Under it the seven categories in a fixed arrangement: Orchestrate as a band across the
 * top, Plan as a band under it, then the chain Order, Source, Transform and Fulfill from left to right (four blocks of one width joined by arrows), then Return as a band under the chain with an arrow that runs back along it.
 * Each category is a box with its fixed label, the title the author wrote (when it is not the label again) and its counts; the sub-processes stand inside it as chips (name, owner, link text), one under the other in the chain and
 * in rows in a band. Under the map one measures table (category, measure, value, target; the unit follows the number) and then the list of notes and the list of what is written but not drawn. The categories, the counts and the
 * checks come from computeScor (the rules are in SCOR-MAP-RULES.md); the picture compares nothing and names no SCOR practice or metric. Every number is a fixed constant or the label estimate (graphLabelBounds), so each
 * program can compute the same picture: the arithmetic is in rendering-scor-map.md. Notes stand to the right.
 */
export function scorMap(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), catsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const own = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const result = computeScor(catsIn.map(c => { const x = object(metadata(c.definition.record, 'x_scor')); return { key: key(c), title: own(c), kind: x.kind, category: x.category, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_scor')); return { key: key(n), title: own(n), kind: x.kind, owner: x.owner, link: x.link, value: x.value, unit: x.unit, target: x.target, note: x.note, members: members(n) }; }));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, MIN_CHIP = 140, CHIP_MIN_H = 32, CHIP_GAP = 8, ARROW = 36, RETURN_GAP = 32, ROW_MIN = 28, MIN_COL = 96;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', slate = '#475569';
    // The chips take one fill of the theme (resolvedText keeps the ink of the theme readable on it): a light blue under a light theme, a deep blue under a dark one; the arrows are slate, or a light grey under a dark theme.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true, chipFill = dark ? '#0a243c' : '#c8e0f2', arrowInk = dark ? '#cbd5e1' : slate;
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
    const out = [], chipsOut = [];
    const owner = objects[0] ?? catsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, cats = result.categories, byId = new Map(cats.map(c => [c.id, c]));
    const caption = scorCaption(result.used, result.processes, result.measures), captionW = whole(caption, 13) + 16;
    // The chips: one width for all of them, as wide as the widest word of any line (never narrower than 140).
    const chipTexts = (p) => ({ name: p.name, owner: p.owner ? 'Owner: ' + p.owner : '', link: p.link ? 'Link: ' + p.link : '' });
    const allChips = cats.flatMap(c => c.processes);
    const chipW = Math.max(MIN_CHIP, 2 * CELL_PAD + Math.max(0, ...allChips.map(p => { const t = chipTexts(p); return Math.max(widest(t.name, TEXT), widest(t.owner, SMALL), widest(t.link, SMALL)); })));
    const blockW = chipW + 2 * PAD, chainW = 4 * blockW + 3 * ARROW;
    const geometry = (id, chain) => {
        const c = byId.get(id), boxW = chain ? blockW : chainW, innerW = boxW - 2 * PAD;
        const titleLines = c.title ? wrap(c.title, innerW, TEXT) : [], countText = c.written ? scorCounts(c.processes.length, c.measures.length) : 'not written', countLines = wrap(countText, innerW, SMALL);
        const headerH = PAD + TITLE_LINE + LINE * titleLines.length + SMALL_LINE * countLines.length;
        const chips = c.processes.map(p => { const t = chipTexts(p), n = wrap(t.name, chipW - 2 * CELL_PAD, TEXT), o = t.owner ? wrap(t.owner, chipW - 2 * CELL_PAD, SMALL) : [], l = t.link ? wrap(t.link, chipW - 2 * CELL_PAD, SMALL) : []; return { p, n, o, l, h: Math.max(CHIP_MIN_H, 2 * CELL_PAD + LINE * n.length + SMALL_LINE * (o.length + l.length)) }; });
        const per = chain ? 1 : Math.max(1, Math.floor((innerW + CHIP_GAP) / (chipW + CHIP_GAP)));
        const groups = [];
        for (let k = 0; k < chips.length; k += per)
            groups.push(chips.slice(k, k + per));
        const rowHs = groups.map(g => Math.max(...g.map(q => q.h))), chipsH = groups.length ? CHIP_GAP + rowHs.reduce((a, b) => a + b, 0) + CHIP_GAP * (groups.length - 1) : 0;
        return { c, boxW, titleLines, countLines, headerH, groups, per, rowHs, height: headerH + chipsH + PAD };
    };
    const chain = ['order', 'source', 'transform', 'fulfill'].map(id => geometry(id, true)), chainH = Math.max(...chain.map(g => g.height));
    const bands = { orchestrate: geometry('orchestrate', false), plan: geometry('plan', false), return: geometry('return', false) };
    let y = top;
    const strip = { x: left, y, width: captionW, height: 28 };
    out.push(mark(owner, view, 'scor-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    y += 28 + BLOCK_GAP;
    const drawBox = (g, x, by, height) => {
        const c = g.c, box = { x, y: by, width: g.boxW, height }, prims = [rounded(box, c.written ? soft : white, c.written ? line_ : pale, 6, c.written ? 1.5 : 1)];
        prims.push(label(c.label, x + PAD, by + PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        g.titleLines.forEach((l, k) => prims.push(label(l, x + PAD, by + PAD + TITLE_LINE + TEXT + LINE * k, TEXT, ink)));
        g.countLines.forEach((l, k) => prims.push(label(l, x + PAD, by + PAD + TITLE_LINE + LINE * g.titleLines.length + SMALL + SMALL_LINE * k, SMALL, ink, { opacity: .8 })));
        out.push(mark(owner, view, `scor-${c.id}`, box, prims, `${c.label}${c.title ? ' (' + c.title + ')' : ''}: ${c.written ? scorCounts(c.processes.length, c.measures.length) : 'not written'}`));
        let gy = by + g.headerH + CHIP_GAP;
        g.groups.forEach((grp, gi) => {
            grp.forEach((q, k) => {
                const cx = x + PAD + k * (chipW + CHIP_GAP), cb = { x: cx, y: gy, width: chipW, height: q.h };
                chipsOut.push(mark(owner, view, `scor-chip-${c.id}-${gi * g.per + k}`, cb, [rounded(cb, chipFill, pale, 6, 1),
                    ...q.n.map((l, m) => label(l, cx + CELL_PAD, gy + CELL_PAD + TEXT + LINE * m, TEXT, ink, { 'font-weight': 600 })),
                    ...[...q.o, ...q.l].map((l, m) => label(l, cx + CELL_PAD, gy + CELL_PAD + LINE * q.n.length + SMALL + SMALL_LINE * m, SMALL, ink))], `${c.label}, sub-process: ${q.p.name}${q.p.owner ? ', owner ' + q.p.owner : ''}${q.p.link ? ', link ' + q.p.link : ''}`));
            });
            gy += g.rowHs[gi] + CHIP_GAP;
        });
    };
    drawBox(bands.orchestrate, left, y, bands.orchestrate.height);
    y += bands.orchestrate.height + BLOCK_GAP;
    drawBox(bands.plan, left, y, bands.plan.height);
    y += bands.plan.height + BLOCK_GAP;
    const chainY = y, blockX = (i) => left + i * (blockW + ARROW);
    chain.forEach((g, i) => drawBox(g, blockX(i), chainY, chainH));
    // The arrows: forward between the blocks of the chain, at the middle of their height; one running back under the chain.
    const head = (z, dx) => polygon([z, [z[0] - dx * 10, z[1] - 5], [z[0] - dx * 10, z[1] + 5]], arrowInk, arrowInk, 1);
    for (let i = 0; i < 3; i++) {
        const ym = chainY + chainH / 2, a = [blockX(i) + blockW + 6, ym], z = [blockX(i + 1) - 6, ym], base = [z[0] - 10, ym];
        out.push(mark(owner, view, `scor-arrow-${i}`, { x: a[0], y: ym - 5, width: z[0] - a[0], height: 10 }, [line(a, base, arrowInk, 1.5), head(z, 1)], `${chain[i].c.label} to ${chain[i + 1].c.label}`));
    }
    y = chainY + chainH + RETURN_GAP;
    {
        const yr = chainY + chainH + RETURN_GAP / 2, a = [left + chainW - 6, yr], z = [left + 6, yr], base = [z[0] + 10, yr];
        out.push(mark(owner, view, 'scor-arrow-return', { x: z[0], y: yr - 5, width: a[0] - z[0], height: 10 }, [line(a, base, arrowInk, 1.5), head(z, -1)], 'Return runs back along the chain'));
    }
    drawBox(bands.return, left, y, bands.return.height);
    y += bands.return.height;
    // The measures table: one row for each measure in the order of the categories and then the order written.
    const measureRows = cats.flatMap(c => c.measures.map(m => ({ c, m })));
    const wide0 = Math.max(chainW, captionW, 360);
    let tableW = 0;
    if (measureRows.length) {
        y += BLOCK_GAP;
        const intro = 'Value and target are written side by side as the author wrote them. Nothing is compared.', introLines = wrap(intro, wide0 - 2 * PAD, SMALL), headH = HEAD + 6 + SMALL_LINE * introLines.length;
        out.push(mark(owner, view, 'scor-measures-heading', { x: left, y, width: wide0, height: headH }, [label('Measures', left, y + HEAD, HEAD, ink, { 'font-weight': 700 }), ...introLines.map((l, k) => label(l, left, y + HEAD + 6 + SMALL + SMALL_LINE * k, SMALL, ink, { opacity: .8 }))], 'Measures. ' + intro));
        y += headH + 6;
        const heads = ['Category', 'Measure', 'Value', 'Target'], cell = (r) => [r.c.label, r.m.name, r.m.valueText, r.m.targetText];
        const colW = heads.map((h, k) => Math.max(MIN_COL, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...measureRows.map(r => widest(cell(r)[k], TEXT)))));
        tableW = colW.reduce((a, b) => a + b, 0);
        const colX = (k) => left + colW.slice(0, k).reduce((a, b) => a + b, 0);
        const hp = [];
        heads.forEach((h, k) => hp.push(rounded({ x: colX(k), y, width: colW[k], height: ROW_MIN }, soft, pale, 4, 1), label(h, colX(k) + CELL_PAD, y + CELL_PAD + SMALL + 1, SMALL, ink, { 'font-weight': 700 })));
        out.push(mark(owner, view, 'scor-measures-head', { x: left, y, width: tableW, height: ROW_MIN }, hp, 'Columns: ' + heads.join(', ')));
        y += ROW_MIN;
        measureRows.forEach((r, i) => {
            const texts = cell(r), lines = texts.map((t, k) => wrap(t, colW[k] - 2 * CELL_PAD, TEXT)), height = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(1, ...lines.map(l => l.length))), p = [];
            texts.forEach((_, k) => { p.push(rounded({ x: colX(k), y, width: colW[k], height }, white, pale, 4, 1)); lines[k].forEach((l, m) => p.push(label(l, colX(k) + CELL_PAD, y + CELL_PAD + TEXT + LINE * m, TEXT, ink, { 'font-weight': k === 1 ? 600 : 400 }))); });
            out.push(mark(owner, view, `scor-measure-${i}`, { x: left, y, width: tableW, height }, p, `${r.c.label}, measure ${r.m.name}: value ${r.m.valueText}${r.m.targetText ? ', target ' + r.m.targetText : ''}`));
            y += height;
        });
    }
    const wide = Math.max(wide0, tableW), bandText = wide - 2 * PAD;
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
    section('Notes', 'scor-notes', [...result.notes]);
    section('Not drawn', 'scor-undrawn', [...result.notDrawn]);
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return [...out, ...chipsOut];
}
//# sourceMappingURL=scor-map.js.map