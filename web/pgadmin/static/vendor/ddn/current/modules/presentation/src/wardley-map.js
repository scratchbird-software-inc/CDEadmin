import { themeInfo } from '../../defaults/src/index.js';
import { computeWardley, wardleyCaption } from '../../profiles/src/wardley.js';
import { changed, mark, memberRecords, endEntry, graphLabelBounds } from './graph-common.js';
import { metadata, label, rounded, line, polygon, oval, box } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * wardley.map@1 (catalogue C021): one Wardley map. A caption strip (n needs, c components, d dependencies, m movements) stands on top. Under it the plot: four vertical bands at quarters of the evolution axis under the
 * headings Genesis, Custom, Product and Commodity, the user needs as boxes in a strip at the top of the plot at the evolution the author wrote, and the components as small circles with their title, each at the evolution the author
 * wrote and at the height of the visibility the author wrote (without one, the height worked out from the depth of the dependencies, the rule printed under the plot). Dependencies are lines from the thing that needs to the thing
 * needed; a movement is a dashed arrow from the component to the evolution the author wrote. Under the plot: the axis words, the two rule lines, a table of the elements, the list of dependencies, the notes and what is not drawn.
 * The values, the heights and the checks come from computeWardley (the rules are in WARDLEY-MAP-RULES.md). The bands are drawn at quarters and are not read from the position; nothing is recommended and no position is said to prove maturity.
 * Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-wardley-map.md. Notes of the drawing stand to the right.
 */
export const WARDLEY_BANDS = ['Genesis', 'Custom', 'Product', 'Commodity'];
export const WARDLEY_BAND_NOTE = "Bands are drawn at quarters; the position is the author's.";
export const WARDLEY_HEIGHT_RULE = 'Height is the visibility the author wrote. Without one it is worked out from the dependencies: needs are at the top, and a component at level k of L levels (its longest chain of dependencies from a need) is at height 1 - k / (L + 1).';
export const WARDLEY_AXIS_TEXT = "Evolution (the author's number from 0 to 1)";
export const WARDLEY_COLUMNS = ['Element', 'Kind', 'Evolution', 'Height', 'Moves to'];
export const WARDLEY_PLOT_W = 840, WARDLEY_COMP_H = 440, WARDLEY_GUTTER = 72;
export function wardleyMap(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_wardley'));
    const ends = edges.map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const result = computeWardley(objects.map(n => { const m = x(n); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: m.kind, evolution: m.evolution, visibility: m.visibility, note: m.note, members: members(n) }; }), ends.map(([e, a, b]) => ({ key: key(e), from: a ? key(a) : '', to: b ? key(b) : '', kind: x(e).kind, target: x(e).target, note: x(e).note })));
    const CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, PAD = 12, HEAD_H = 28, ROW_MIN = 28;
    const GUTTER = WARDLEY_GUTTER, PLOT_W = WARDLEY_PLOT_W, COMP_H = WARDLEY_COMP_H, QUARTER = PLOT_W / 4, NEED_W = 128, NEED_PAD = 10, BOTTOM_PAD = 24, BAND_H = 24, DOT_R = 6, LABEL_W = 130, ARROW = 8;
    const ink = '#1e293b', slate = '#475569', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', faint = '#f8fafc';
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true, needFill = dark ? '#0a243c' : '#c8e0f2', lineInk = dark ? '#cbd5e1' : slate, dotInk = dark ? '#e2e8f0' : ink;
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
        return lines.length ? lines : [''];
    };
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, wide = GUTTER + PLOT_W;
    const caption = wardleyCaption(result.needs.length, result.components.length, result.dependencies.length, result.movements.length), captionW = whole(caption, TITLE) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'wardley-summary', strip, [rounded(strip, faint, '#94a3b8', 6, 1), label(caption, strip.x + 8, strip.y + 19, TITLE, ink, { 'font-weight': 600 })], caption));
    // The plot: the band headings, the four bands, the strip of needs and the area of the components.
    const plotX = left + GUTTER, bandTop = top + 28 + BLOCK_GAP, plotTop = bandTop + BAND_H;
    const needLines = result.needs.map(n => wrap(n.title, NEED_W - 2 * CELL_PAD, TEXT)), needH = needLines.map(l => Math.max(28, 2 * CELL_PAD + LINE * l.length));
    const needBand = 2 * NEED_PAD + Math.max(28, ...needH), compTop = plotTop + needBand, plotBottom = compTop + COMP_H + BOTTOM_PAD, plotH = plotBottom - plotTop;
    WARDLEY_BANDS.forEach((name, k) => {
        const b = { x: plotX + k * QUARTER, y: bandTop, width: QUARTER, height: BAND_H };
        out.push(mark(owner, view, `wardley-band-head-${k}`, b, [rounded(b, soft, pale, 4, 1), label(name, b.x + QUARTER / 2, bandTop + 16, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' })], name));
    });
    const bandPrims = WARDLEY_BANDS.map((_, k) => box({ x: plotX + k * QUARTER, y: plotTop, width: QUARTER, height: plotH }, k % 2 ? soft : faint, pale, 1));
    out.push(mark(owner, view, 'wardley-plot', { x: plotX, y: plotTop, width: PLOT_W, height: plotH }, bandPrims, 'Plot with four bands at quarters of the evolution axis: ' + WARDLEY_BANDS.join(', ')));
    // The axes: tick words under the plot, the height ticks in the gutter.
    const axisY = plotBottom, tickW = [0, 0.25, 0.5, 0.75, 1];
    const axisPrims = tickW.map((t, k) => label(String(t), plotX + k * QUARTER, axisY + 16, SMALL, ink, { 'text-anchor': 'middle' }));
    axisPrims.push(label(WARDLEY_AXIS_TEXT, plotX + PLOT_W / 2, axisY + 32, SMALL, ink, { 'text-anchor': 'middle' }));
    out.push(mark(owner, view, 'wardley-axis-x', { x: plotX - 20, y: axisY + 4, width: PLOT_W + 40, height: 34 }, axisPrims, WARDLEY_AXIS_TEXT));
    const heightPrims = [label('Height', left, bandTop + 16, SMALL, ink, { 'font-weight': 700 })];
    [['1', 0], ['0.5', COMP_H / 2], ['0', COMP_H]].forEach(([t, dy]) => heightPrims.push(label(String(t), plotX - 8, compTop + dy + 4, SMALL, ink, { 'text-anchor': 'end' })));
    out.push(mark(owner, view, 'wardley-axis-y', { x: left, y: bandTop, width: GUTTER - 4, height: compTop + COMP_H + 8 - bandTop }, heightPrims, 'Height from 1 (top) to 0 (bottom)'));
    // The rule lines under the axis.
    let y = axisY + 32 + BLOCK_GAP;
    const ruleLines = [...wrap(WARDLEY_BAND_NOTE, wide, SMALL), ...wrap(WARDLEY_HEIGHT_RULE, wide, SMALL)];
    out.push(mark(owner, view, 'wardley-rules', { x: left, y, width: wide, height: SMALL_LINE * ruleLines.length }, ruleLines.map((l, k) => label(l, left, y + SMALL + SMALL_LINE * k, SMALL, ink)), WARDLEY_BAND_NOTE + ' ' + WARDLEY_HEIGHT_RULE));
    y += SMALL_LINE * ruleLines.length + BLOCK_GAP;
    // The places: a need is a box in the strip, a component is a circle.
    const px = (t) => plotX + Math.floor((t * PLOT_W + 500) / 1000), py = (h) => compTop + Math.floor(((1000 - h) * COMP_H + 500) / 1000);
    const spots = new Map(), undrawn = [...result.notDrawn];
    const entryByKey = new Map(nodes.map(n => [key(n), n])), edgeByKey = new Map(edges.map(e => [key(e), e]));
    const compOut = [], needOut = [];
    result.needs.forEach((n, i) => {
        const entry = entryByKey.get(n.key);
        if (!entry || n.evolution === undefined)
            return;
        const w = NEED_W, h = needH[i], cx = Math.min(plotX + PLOT_W - w / 2, Math.max(plotX + w / 2, px(n.evolution))), b = { x: cx - w / 2, y: plotTop + NEED_PAD, width: w, height: h };
        const prims = [rounded(b, needFill, slate, 8, 1.5)];
        needLines[i].forEach((l, k) => prims.push(label(l, cx, b.y + CELL_PAD + TEXT + LINE * k, TEXT, ink, { 'text-anchor': 'middle', 'font-weight': 600 })));
        spots.set(n.index, { c: [cx, b.y + h / 2], anchor: [cx, b.y + h], b });
        needOut.push(changed(entry, b, prims, `Need ${n.title}, evolution ${n.evolutionText}`));
    });
    const labelOf = new Map();
    result.components.forEach(c => {
        const entry = entryByKey.get(c.key);
        if (!entry || c.evolution === undefined)
            return;
        const cx = px(c.evolution), cy = py(c.height), lines = wrap(c.title, LABEL_W, TEXT), width = Math.max(...lines.map(l => whole(l, TEXT))), onLeft = cx + 10 + width > plotX + PLOT_W;
        const tx = onLeft ? cx - 10 : cx + 10, top0 = cy - 6 - LINE * lines.length, lx = onLeft ? tx - width : tx;
        const dot = { x: cx - DOT_R, y: cy - DOT_R, width: 2 * DOT_R, height: 2 * DOT_R }, prims = [oval(dot, white, dotInk, 1.5)];
        lines.forEach((l, k) => prims.push(label(l, tx, top0 + TEXT + LINE * k - 2, TEXT, ink, { 'text-anchor': onLeft ? 'end' : 'start' })));
        const x0 = Math.min(dot.x, lx), x1 = Math.max(dot.x + dot.width, lx + width), b = { x: x0, y: Math.min(dot.y, top0), width: x1 - x0, height: Math.max(dot.y + dot.height, top0 + LINE * lines.length) - Math.min(dot.y, top0) };
        spots.set(c.index, { c: [cx, cy], anchor: [cx, cy], b });
        labelOf.set(c.index, { lines, width });
        compOut.push(changed(entry, b, prims, `Component ${c.title}, evolution ${c.evolutionText}, height ${c.heightText}`));
    });
    // The dependencies: a line from the thing that needs to the thing needed, ending at the edge of the circle.
    const unit = (a, b) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
    const linkOut = [];
    const itemTitle = (i) => result.items[i].title;
    for (const d of result.dependencies) {
        const edge = edgeByKey.get(d.key), a = spots.get(d.from), b = spots.get(d.to);
        if (!edge)
            continue;
        if (!a || !b) {
            undrawn.push(`Dependency ${itemTitle(d.from)} to ${itemTitle(d.to)}: an end has no place on the map, so it is not drawn`);
            continue;
        }
        const need = result.items[d.from].kind === 'need', start = need ? a.anchor : a.c, dir = unit(start, b.c);
        const p0 = need ? start : [round(a.c[0] + dir[0] * DOT_R), round(a.c[1] + dir[1] * DOT_R)], p1 = [round(b.c[0] - dir[0] * DOT_R), round(b.c[1] - dir[1] * DOT_R)];
        const bb = { x: Math.min(p0[0], p1[0]) - 1, y: Math.min(p0[1], p1[1]) - 1, width: Math.abs(p0[0] - p1[0]) + 2, height: Math.abs(p0[1] - p1[1]) + 2 };
        linkOut.push(changed(edge, bb, [line(p0, p1, lineInk, 1.5, d.cycle ? '4 3' : undefined)], `Dependency: ${itemTitle(d.from)} needs ${itemTitle(d.to)}`));
    }
    // The movements: a dashed arrow along the height of the component to the evolution written.
    const moveOut = [];
    for (const m of result.movements) {
        const edge = edgeByKey.get(m.key), a = spots.get(m.item), it = result.items[m.item];
        if (!edge)
            continue;
        if (!a) {
            undrawn.push(`Movement of ${it.title} to ${m.targetText}: the component has no place on the map, so it is not drawn`);
            continue;
        }
        if (m.target === it.evolution)
            continue;
        const tx = px(m.target), dir = tx > a.c[0] ? 1 : -1, cy = a.c[1], prims = [];
        if (Math.abs(tx - a.c[0]) > DOT_R)
            prims.push(line([a.c[0] + dir * DOT_R, cy], [tx - dir * 2, cy], lineInk, 1.5, '4 3'));
        prims.push(polygon([[tx, cy], [tx - dir * ARROW, cy - 4], [tx - dir * ARROW, cy + 4]], lineInk, lineInk, 1));
        const x0 = Math.min(a.c[0], tx) - 1, x1 = Math.max(a.c[0], tx) + 1;
        moveOut.push(changed(edge, { x: x0, y: cy - 5, width: x1 - x0, height: 10 }, prims, `Movement: ${it.title} from ${it.evolutionText} to ${m.targetText}`));
    }
    out.push(...linkOut, ...needOut, ...compOut, ...moveOut);
    // The table of the elements, one row for each need and component.
    const widths = [336, 96, 100, 220, 160], colX = [];
    widths.reduce((s, w) => { colX.push(s); return s + w; }, left);
    const movesTo = new Map(result.movements.map(m => [m.item, m.targetText]));
    const cellsOf = (it) => [it.title, it.kind === 'need' ? 'Need' : 'Component', it.evolutionText, it.kind === 'need' ? 'top' : it.heightFrom === 'written' ? `${it.heightText} (written)` : `${it.heightText} (level ${it.level} of ${result.levels})`, movesTo.has(it.index) ? `to ${movesTo.get(it.index)}` : ''];
    const heading = 'Elements', hb = { x: left, y, width: whole(heading, HEAD) + 4, height: 18 };
    out.push(mark(owner, view, 'wardley-heading', hb, [label(heading, left, y + 14, HEAD, ink, { 'font-weight': 700 })], heading));
    y += 26;
    if (!result.items.length) {
        out.push(mark(owner, view, 'wardley-none', { x: left, y, width: whole('no needs or components', TITLE) + 4, height: 18 }, [label('no needs or components', left, y + 14, TITLE, ink, { opacity: .75 })], 'no needs or components'));
        y += 24;
    }
    else {
        const tp = [], t0 = y, cell = (cx0, y0, w, h, fill) => rounded({ x: cx0, y: y0, width: w, height: h }, fill, pale, 4, 1);
        WARDLEY_COLUMNS.forEach((h, c) => { tp.push(cell(colX[c], y, widths[c], HEAD_H, soft), label(h, colX[c] + CELL_PAD, y + HEAD_H / 2 + SMALL / 3, SMALL, ink, { 'font-weight': 700 })); });
        y += HEAD_H;
        for (const it of result.items) {
            const cells = cellsOf(it), lines = cells.map((t, c) => wrap(t, widths[c] - 2 * CELL_PAD, TEXT)), rowH = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            cells.forEach((_, c) => { tp.push(cell(colX[c], y, widths[c], rowH, white)); lines[c].forEach((l, k) => { if (l)
                tp.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + TEXT + LINE * k - 1, TEXT, ink, c === 0 ? { 'font-weight': 600 } : {})); }); });
            y += rowH;
        }
        out.push(mark(owner, view, 'wardley-table', { x: left, y: t0, width: wide, height: y - t0 }, tp, 'Elements: ' + result.items.map(it => cellsOf(it).filter(Boolean).join(', ')).join('; ')));
    }
    y += BLOCK_GAP;
    // A section heading with its lines (dependencies, notes, and what is written but not drawn).
    const section = (title, id, lines) => {
        if (!lines.length)
            return;
        const wrapped = lines.map(l => wrap(l, wide - 2 * PAD, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let yy = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, yy + SMALL + SMALL_LINE * k, SMALL, ink))); yy += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, title + ': ' + lines.join(' ')));
        y += h + BLOCK_GAP;
    };
    section('Dependencies', 'wardley-dependencies', result.dependencies.map(d => `${itemTitle(d.from)} needs ${itemTitle(d.to)}${d.cycle ? ' (closes a loop: not used for the heights)' : ''}`));
    section('Notes', 'wardley-notes', result.notes);
    section('Not drawn', 'wardley-undrawn', undrawn);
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
//# sourceMappingURL=wardley-map.js.map