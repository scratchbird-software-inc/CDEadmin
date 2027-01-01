import { changed, mark, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, line, label, box, path, polygon, rounded } from './graph-glyphs.js';
import { computeDiscovery, pdiscoveryCaption, pdiscoveryPercent, PDISCOVERY_READING, PDISCOVERY_STATEMENT } from '../../profiles/src/pdiscovery.js';
/**
 * process.discovery@1 (catalogue C145): the directly-follows graph of one event log. A caption strip (c cases, e events, a activities, v variants) stands on top, then the sentence "Observed in this log; not a model of the process".
 * Under the heading of the graph and one line on how to read it, every activity is a box (its name, the number of its events and, when it began or ended a case, how many) in a row of the graph; the rows run from top to bottom
 * and are worked out by pdiscoveryLayout. An arrow joins an activity to the one that came directly after it in a case; it carries its count and is as thick as the count is large against the largest count; an arrow that goes
 * back to the activity itself or to one above it is dashed. Under the graph three tables: the activities (events, cases begun and ended, with their share of the cases), the observed variants (the sequence, the number of cases
 * and the share) and the cases (the events, the variant, the first and the last finish time as written). Then the list of notes and the list of what is written but not drawn. The reading of the events is profiles/src/eventlog.ts,
 * the counts and the checks are computeDiscovery (the rules are in PROCESS-DISCOVERY-RULES.md). Nothing is mined into a model, no BPMN is made and nothing is judged. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-process-discovery.md. Notes of the drawing stand to the right.
 */
export function processDiscovery(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edgesIn = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref);
    const result = computeDiscovery(objects.map(n => { const x = object(metadata(n.definition.record, 'x_pdiscovery')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, case: x.case, activity: x.activity, at: x.at, start: x.start, note: x.note }; }), [...nodes.filter(n => n.definition.record.role === 'container').map(n => ({ key: key(n), title: titleOf(n.definition.record), what: 'container' })), ...edgesIn.map(e => ({ key: key(e), title: titleOf(e.definition.record), what: 'relation' }))]);
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, ARROW = 10, ARROW_HALF = 4;
    const NODE_MIN = 130, GAP_X = 72, ROW_GAP = 64, CHANNEL = 48, LANE_STEP = 14, WIDE_MIN = 720, READ_W = WIDE_MIN - 2 * PAD;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const r2 = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, acts = result.activities, n = acts.length, total = result.cases.length;
    const caption = pdiscoveryCaption(total, result.eventsRead, n, result.variants.length), captionW = whole(caption, TITLE) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'pdiscovery-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, TITLE, ink, { 'font-weight': 600 })], caption));
    const yState = top + 28 + 8, stateB = { x: left, y: yState, width: whole(PDISCOVERY_STATEMENT, TEXT), height: LINE };
    out.push(mark(owner, view, 'pdiscovery-statement', stateB, [label(PDISCOVERY_STATEMENT, left, yState + TEXT, TEXT, ink, { 'font-weight': 600 })], PDISCOVERY_STATEMENT));
    let wide = Math.max(WIDE_MIN, captionW), y = yState + LINE;
    const tables = [];
    if (n) {
        // The graph: the heading, the line on how to read it, the boxes of the activities in their rows, the arrows with their counts.
        const yG = y + BLOCK_GAP, gTitle = 'Directly-follows graph';
        out.push(mark(owner, view, 'pdiscovery-graph-title', { x: left, y: yG, width: whole(gTitle, TITLE), height: HEAD }, [label(gTitle, left, yG + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], gTitle));
        const readLines = wrap(PDISCOVERY_READING, READ_W, SMALL), yR = yG + HEAD + 6;
        out.push(mark(owner, view, 'pdiscovery-graph-reading', { x: left, y: yR, width: WIDE_MIN, height: SMALL_LINE * readLines.length }, readLines.map((l, k) => label(l, left, yR + SMALL + SMALL_LINE * k, SMALL, ink)), PDISCOVERY_READING));
        const gTop = yR + SMALL_LINE * readLines.length + 12, lay = result.layout, edges = result.edges;
        const self = edges.map((e, i) => e.from === e.to ? i : -1).filter(i => i >= 0), backs = edges.map((e, i) => lay.back[i] && e.from !== e.to ? i : -1).filter(i => i >= 0);
        const forward = edges.map((e, i) => lay.back[i] ? -1 : i).filter(i => i >= 0), adjacent = forward.filter(i => lay.rank[edges[i].to] === lay.rank[edges[i].from] + 1), skips = forward.filter(i => lay.rank[edges[i].to] > lay.rank[edges[i].from] + 1);
        const B = backs.length, S = skips.length, R = lay.rows.length;
        const byBack = [...backs].sort((a, b) => (lay.rank[edges[a].from] - lay.rank[edges[a].to]) - (lay.rank[edges[b].from] - lay.rank[edges[b].to]) || a - b);
        const bySkip = [...skips].sort((a, b) => (lay.rank[edges[a].to] - lay.rank[edges[a].from]) - (lay.rank[edges[b].to] - lay.rank[edges[b].from]) || a - b);
        // The text of an activity (its name, then up to three small lines) and the size of every box.
        const smallLines = acts.map(a => [`Events ${a.events}`, ...(a.starts ? [`Starts ${a.starts}`] : []), ...(a.ends ? [`Ends ${a.ends}`] : [])]);
        const nodeW = Math.max(NODE_MIN, ...acts.map((a, i) => Math.max(2 * PAD + widest(a.name, TITLE), 2 * PAD + Math.max(...smallLines[i].map(t => whole(t, SMALL))))));
        const nameLines = acts.map(a => wrap(a.name, nodeW - 2 * PAD, TITLE)), nodeH = 2 * CELL_PAD + TITLE_LINE * Math.max(...nameLines.map(l => l.length)) + 2 + SMALL_LINE * Math.max(...smallLines.map(l => l.length));
        const gapX = GAP_X, padY = B ? CHANNEL : 0, laneL = B ? 40 + LANE_STEP * B : 0;
        const widthOf = (cnt) => cnt * nodeW + (cnt - 1) * gapX, rowsW = Math.max(...lay.rows.map(r => widthOf(r.length)));
        const rightReserve = Math.max(self.length ? 56 : 0, S ? 60 + LANE_STEP * S : 0), graphW = laneL + rowsW + rightReserve;
        const areaLeft = left + laneL, areaRight = areaLeft + rowsW, rowTop = (r) => gTop + padY + r * (nodeH + ROW_GAP);
        const pos = acts.map(() => ({ x: 0, y: 0 }));
        lay.rows.forEach((row, r) => row.forEach((a, k) => { pos[a] = { x: areaLeft + (rowsW - widthOf(row.length)) / 2 + k * (nodeW + gapX), y: rowTop(r) }; }));
        const graphBottom = gTop + 2 * padY + R * nodeH + (R - 1) * ROW_GAP;
        acts.forEach((a, i) => {
            const b = { x: pos[i].x, y: pos[i].y, width: nodeW, height: nodeH }, prims = [rounded(b, mid, line_, 8, 1.5)];
            nameLines[i].forEach((l, k) => prims.push(label(l, b.x + PAD, b.y + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
            const sy = b.y + CELL_PAD + TITLE_LINE * nameLines[i].length + 2;
            smallLines[i].forEach((l, k) => prims.push(label(l, b.x + PAD, sy + SMALL + SMALL_LINE * k, SMALL, ink)));
            out.push(mark(owner, view, `pdiscovery-node-${i}`, b, prims, `Activity ${a.name}: ${smallLines[i].join(', ')}`));
        });
        // The ports: leaving an activity at the bottom, entering at the top, spread evenly in the order of the activity at the other end.
        const portOut = new Map(), portIn = new Map();
        acts.forEach((_, a) => {
            const outs = edges.map((e, i) => e.from === a && e.to !== a ? i : -1).filter(i => i >= 0).sort((p, q) => lay.rank[edges[p].to] - lay.rank[edges[q].to] || edges[p].to - edges[q].to || p - q);
            outs.forEach((i, j) => portOut.set(i, pos[a].x + nodeW * (j + 1) / (outs.length + 1)));
            const ins = edges.map((e, i) => e.to === a && e.from !== a ? i : -1).filter(i => i >= 0).sort((p, q) => lay.rank[edges[p].from] - lay.rank[edges[q].from] || edges[p].from - edges[q].from || p - q);
            ins.forEach((i, j) => portIn.set(i, pos[a].x + nodeW * (j + 1) / (ins.length + 1)));
        });
        const maxCount = Math.max(...edges.map(e => e.count)), width = (i) => r2(1 + 3 * edges[i].count / maxCount);
        const head = (tip, dir) => polygon([tip, [tip[0] - ARROW * dir[0] - ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] + ARROW_HALF * dir[0]], [tip[0] - ARROW * dir[0] + ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] - ARROW_HALF * dir[0]]], slate, slate, 1);
        const countLabel = (cx, cy, count) => { const w = whole(String(count), TEXT), b = { x: cx - w / 2, y: cy - 9, width: w, height: 18 }; return [rounded(b, white, pale, 4, 1), label(String(count), cx, cy + 4, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' })]; };
        const span = (pts, extra) => { const xs = [...pts.map(p => p[0]), extra.x, extra.x + extra.width], ys = [...pts.map(p => p[1]), extra.y, extra.y + extra.height]; return { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) }; };
        const nameOf = (i) => `${acts[edges[i].from].name} to ${acts[edges[i].to].name}: ${edges[i].count}`;
        edges.forEach((e, i) => {
            const w = width(i), dash = lay.back[i] ? '6 3' : undefined, count = e.count, lb = (c) => countLabel(c[0], c[1], count);
            if (e.from === e.to) {
                const xr = pos[e.from].x + nodeW, yA = pos[e.from].y + 0.3 * nodeH, yB = pos[e.from].y + 0.7 * nodeH, lw = whole(String(count), TEXT), cx = xr + 30 + lw / 2, cy = (yA + yB) / 2;
                out.push(mark(owner, view, `pdiscovery-edge-${i}`, span([[xr, yA], [xr + 34, yA], [xr + 34, yB], [xr, yB]], { x: cx - lw / 2, y: cy - 9, width: lw, height: 18 }), [path(`M${xr},${yA}C${xr + 34},${yA},${xr + 34},${yB},${xr + 10},${yB}`, 'none', slate, w, dash), head([xr, yB], [-1, 0]), ...lb([cx, cy])], nameOf(i)));
                return;
            }
            const sx = portOut.get(i), tx = portIn.get(i), sy = pos[e.from].y + nodeH, ty = pos[e.to].y;
            if (adjacent.includes(i)) {
                const j = adjacent.filter(k => lay.rank[edges[k].from] === lay.rank[e.from]).indexOf(i), t = (1 + j % 3) / 4, dx = tx - sx, dy = ty - sy, len = Math.hypot(dx, dy), dir = [dx / len, dy / len];
                const c = [sx + t * dx, sy + t * dy];
                out.push(mark(owner, view, `pdiscovery-edge-${i}`, span([[sx, sy], [tx, ty]], { x: c[0] - 20, y: c[1] - 9, width: 40, height: 18 }), [line([sx, sy], [tx - ARROW * dir[0], ty - ARROW * dir[1]], slate, w), head([tx, ty], dir), ...lb(c)], nameOf(i)));
                return;
            }
            const down = !lay.back[i], k = (down ? bySkip : byBack).indexOf(i), count_ = down ? S : B, laneX = down ? areaRight + 48 + LANE_STEP * k : areaLeft - 20 - LANE_STEP * k;
            const c1 = sy + 10 + 4 * (k % 8), c2 = ty - 10 - 4 * (k % 8), ly = c1 + (c2 - c1) * (k + 1) / (count_ + 1);
            out.push(mark(owner, view, `pdiscovery-edge-${i}`, span([[sx, sy], [laneX, c1], [laneX, c2], [tx, ty]], { x: laneX - 20, y: ly - 9, width: 40, height: 18 }), [path(`M${sx},${sy}V${c1}H${laneX}V${c2}H${tx}V${ty - ARROW}`, 'none', slate, w, dash), head([tx, ty], [0, 1]), ...lb([laneX, ly])], nameOf(i)));
        });
        y = graphBottom;
        wide = Math.max(wide, graphW);
        // The three tables (laid out below, after the widths are known).
        const pct = (c) => `${c} (${pdiscoveryPercent(c, total)})`;
        tables.push({ title: 'Activities', id: 'activities', heads: ['Activity', 'Events', 'Starts', 'Ends'], kinds: ['t', 'n', 'n', 'n'], mins: [120, 72, 72, 72], aligns: ['l', 'c', 'c', 'c'],
            rows: [...acts.map(a => [a.name, String(a.events), pct(a.starts), pct(a.ends)]), ['All activities', String(acts.reduce((s, a) => s + a.events, 0)), pct(total), pct(total)]], heavy: true });
        tables.push({ title: 'Variants', id: 'variants', heads: ['Variant', 'Sequence', 'Cases', 'Share'], kinds: ['n', 't', 'n', 'n'], mins: [72, 240, 72, 72], aligns: ['c', 'l', 'c', 'c'],
            rows: result.variants.map(v => [v.id, v.trace.join(' > '), String(v.count), v.share]) });
        tables.push({ title: 'Cases', id: 'cases', heads: ['Case', 'Variant', 'Events', 'First event', 'Last event'], kinds: ['t', 'n', 'n', 'n', 'n'], mins: [120, 72, 72, 72, 72], aligns: ['l', 'c', 'c', 'c', 'c'],
            rows: result.cases.map(c => [c.id, c.variant, String(c.events), c.first, c.last]) });
    }
    // The tables: one width for each column from its heading and its cells, the Sequence column filling what is left of the common width.
    const colWidths = tables.map(t => t.heads.map((h, c) => Math.max(t.mins[c], 2 * CELL_PAD + Math.max(widest(h, SMALL), ...t.rows.map(r => t.kinds[c] === 'n' ? whole(r[c], TEXT) : widest(r[c], TEXT))))));
    tables.forEach((t, k) => { if (t.id === 'variants') {
        const others = colWidths[k].reduce((s, w, c) => c === 1 ? s : s + w, 0);
        colWidths[k][1] = Math.max(colWidths[k][1], wide - others);
    } });
    for (const w of colWidths)
        wide = Math.max(wide, w.reduce((s, v) => s + v, 0));
    tables.forEach((t, k) => {
        const ws = colWidths[k], tw = ws.reduce((s, v) => s + v, 0), yT = y + 24;
        out.push(mark(owner, view, `pdiscovery-${t.id}-title`, { x: left, y: yT, width: whole(t.title, TITLE), height: HEAD }, [label(t.title, left, yT + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], t.title));
        const headLines = t.heads.map((h, c) => wrap(h, ws[c] - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        let yy = yT + HEAD + 6, x = left;
        const hp = [];
        t.heads.forEach((h, c) => {
            hp.push(rounded({ x, y: yy, width: ws[c], height: hT }, soft, pale, 4, 1));
            headLines[c].forEach((l, j) => hp.push(t.aligns[c] === 'l' ? label(l, x + CELL_PAD, yy + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 }) : label(l, x + ws[c] / 2, yy + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 })));
            x += ws[c];
        });
        out.push(mark(owner, view, `pdiscovery-${t.id}-head`, { x: left, y: yy, width: tw, height: hT }, hp, 'Columns: ' + t.heads.join(', ')));
        yy += hT;
        t.rows.forEach((r, ri) => {
            const cells = r.map((v, c) => wrap(v, ws[c] - 2 * CELL_PAD, TEXT)), h = Math.max(28, 2 * CELL_PAD + LINE * Math.max(...cells.map(l => l.length))), heavy = t.heavy === true && ri === t.rows.length - 1, p = [];
            x = left;
            cells.forEach((ls, c) => {
                p.push(rounded({ x, y: yy, width: ws[c], height: h }, heavy ? mid : white, heavy ? line_ : pale, 4, heavy ? 1.5 : 1));
                ls.forEach((l, j) => p.push(t.aligns[c] === 'l' ? label(l, x + CELL_PAD, yy + CELL_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': c === 0 ? (heavy ? 700 : 600) : 400 }) : label(l, x + ws[c] / 2, yy + CELL_PAD + TEXT + LINE * j, TEXT, ink, { 'text-anchor': 'middle', ...(heavy ? { 'font-weight': 700 } : {}) })));
                x += ws[c];
            });
            out.push(mark(owner, view, `pdiscovery-${t.id}-${ri}`, { x: left, y: yy, width: tw, height: h }, p, t.heads.map((hd, c) => `${hd} ${r[c]}`).join(', ')));
            yy += h;
        });
        y = yy;
    });
    const bandText = wide - 2 * PAD;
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
    section('Notes', 'pdiscovery-notes', [...result.notes]);
    section('Not drawn', 'pdiscovery-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=process-discovery.js.map