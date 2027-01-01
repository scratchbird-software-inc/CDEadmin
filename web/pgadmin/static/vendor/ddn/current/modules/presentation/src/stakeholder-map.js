import { computeStakeholders, stakeholderCaption } from '../../profiles/src/stakeholder.js';
import { themeInfo } from '../../defaults/src/index.js';
import { changed, endEntry, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, line, metadata, oval, polygon, rounded } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * stakeholder.map@1 (catalogue C122): one stakeholder map. A caption strip (n stakeholders, r relationships) stands on top. Under it two panels side by side: on the left the grid, a square plot whose two axes are the dimensions the view names
 * (x_axis and y_axis, default interest and influence) on one scale (scale_min to scale_max, default 1 to 5), with each stakeholder as a numbered disc at the place of the two numbers the author wrote, four corner labels that only say
 * high or low on each dimension, and the words "Author's assessment; not a measurement."; on the right the relationships, the stakeholders as numbered discs on a circle in the order written with a line for each relationship (an arrowhead
 * when it is directed, a badge R1, R2...). Under the panels a table of the stakeholders and their values, a table of the relationships, and the lists of concerns, notes and what is not drawn. The tables, the lists and the checks come from
 * computeStakeholders (the rules are in STAKEHOLDER-MAP-RULES.md); nothing is inferred, scored or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-stakeholder-map.md. Notes stand to the right.
 */
export function stakeholderMap(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_stakeholder'));
    const linkEnds = edges.map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const result = computeStakeholders(objects.map(n => ({ key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x(n).kind, role: x(n).role, concerns: x(n).concerns, x: x(n).x, y: x(n).y, note: x(n).note, members: members(n) })), linkEnds.map(([e, a, b]) => ({ key: key(e), from: a ? key(a) : '', to: b ? key(b) : '', kind: x(e).kind, type: x(e).type, direction: x(e).direction, note: x(e).note })), { x_axis: pathValue(viewProperties, 'projection.options.x_axis'), y_axis: pathValue(viewProperties, 'projection.options.y_axis'), scale_min: pathValue(viewProperties, 'projection.options.scale_min'), scale_max: pathValue(viewProperties, 'projection.options.scale_max') });
    const CELL_PAD = 6, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24, PAD = 12;
    const PLOT = 320, INSET = 16, USABLE = 288, AXIS_W = 56, PANEL_A = 400, PANEL_GAP = 32, DISC = 22, R_DISC = 11, HEAD_LEN = 10, HEAD_HALF = 4, OFFSET = 8, BADGE_W = 30, BADGE_H = 16, BADGE_STEP = 34, QUAD_W = 148;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', faint = '#f8fafc', discFill = dark ? '#1e3a5f' : '#dbeafe', discLine = '#3b82f6';
    const round = (v) => Math.round(v * 100) / 100;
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
    const left = frame.x + 32, top = frame.y + 64, n = result.stakeholders.length, { min, max, xName, yName } = result;
    const caption = stakeholderCaption(n, result.relations.length), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'stakeholder-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // A block of small text, wrapped at one limit.
    const block = (id, text, top_, limit, extra = {}) => {
        const lines = wrap(text, limit, SMALL), h = SMALL_LINE * lines.length;
        out.push(mark(owner, view, id, { x: left, y: top_, width: limit, height: h }, lines.map((l, k) => label(l, left, top_ + SMALL + SMALL_LINE * k, SMALL, ink, extra)), text));
        return h;
    };
    // The left panel: the grid.
    const ay = top + 28 + BLOCK_GAP, title = `${yName} by ${xName}`;
    out.push(mark(owner, view, 'stakeholder-grid-title', { x: left, y: ay, width: Math.max(whole(title, HEAD), 1), height: HEAD + 4 }, [label(title, left, ay + HEAD, HEAD, ink, { 'font-weight': 700 })], title));
    const yCapH = block('stakeholder-grid-y', `${yName}: ${min} at the bottom, ${max} at the top`, ay + 25, AXIS_W + PLOT);
    const py = ay + 25 + yCapH + 6, px = left + AXIS_W, span = max - min;
    const tickX = (t) => round(px + INSET + (t - min) * USABLE / span), tickY = (t) => round(py + PLOT - INSET - (t - min) * USABLE / span);
    {
        const prims = [box({ x: px, y: py, width: PLOT, height: PLOT }, white, line_, 1)];
        const ticks = Array.from({ length: span + 1 }, (_, k) => min + k);
        for (const t of ticks) {
            prims.push(line([tickX(t), py], [tickX(t), py + PLOT], pale, 1));
            prims.push(line([px, tickY(t)], [px + PLOT, tickY(t)], pale, 1));
        }
        const midX = round(px + PLOT / 2), midY = round(py + PLOT / 2);
        prims.push(line([midX, py], [midX, py + PLOT], slate, 1, '6 4'), line([px, midY], [px + PLOT, midY], slate, 1, '6 4'));
        for (const t of ticks)
            prims.push(label(String(t), tickX(t), py + PLOT + 14, SMALL, ink, { 'text-anchor': 'middle' }));
        for (const t of ticks)
            prims.push(label(String(t), px - 6, round(tickY(t) + 4), SMALL, ink, { 'text-anchor': 'end' }));
        const quads = [[`low ${xName}, high ${yName}`, false, true], [`high ${xName}, high ${yName}`, true, true], [`low ${xName}, low ${yName}`, false, false], [`high ${xName}, low ${yName}`, true, false]];
        for (const [text, right, upper] of quads) {
            const lines = wrap(text, QUAD_W, SMALL), first = upper ? py + 14 : py + PLOT - 6 - SMALL_LINE * (lines.length - 1);
            lines.forEach((l, k) => prims.push(label(l, right ? px + PLOT - 6 : px + 6, first + SMALL_LINE * k, SMALL, ink, { 'text-anchor': right ? 'end' : 'start', opacity: .75 })));
        }
        out.push(mark(owner, view, 'stakeholder-grid-plot', { x: left, y: py - 8, width: PANEL_A, height: 8 + PLOT + 20 }, prims, `Grid of ${yName} against ${xName}, scale ${min} to ${max}`));
    }
    const placed = result.stakeholders.filter(s => s.x !== undefined && s.y !== undefined), byKey = new Map(objects.map(o => [key(o), o]));
    const disc = (id, c, number, description, entry) => {
        const b = { x: round(c[0] - R_DISC), y: round(c[1] - R_DISC), width: DISC, height: DISC };
        out.push(mark(entry, view, id, b, [oval(b, discFill, discLine, 1.5), label(String(number), c[0], round(c[1] + 4), SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 })], description));
    };
    for (const s of placed) {
        const cx = round(px + INSET + (s.x - min * 100) * USABLE / (span * 100) + (s.slot - (s.sharing - 1) / 2) * (DISC + 4)), cy = round(py + PLOT - INSET - (s.y - min * 100) * USABLE / (span * 100));
        disc('stakeholder-grid-' + s.number, [cx, cy], s.number, `Stakeholder ${s.number}, ${s.title}: ${xName} ${s.xText}, ${yName} ${s.yText}`, byKey.get(s.key) ?? owner);
    }
    const xCapTop = py + PLOT + 22, xCapH = block('stakeholder-grid-x', `${xName}: ${min} at the left, ${max} at the right`, xCapTop, AXIS_W + PLOT);
    const authorTop = xCapTop + xCapH + 4, authorH = block('stakeholder-grid-author', "Author's assessment; not a measurement.", authorTop, AXIS_W + PLOT, { opacity: .85 });
    const heightA = authorTop + authorH - ay;
    // The right panel: the relationships on a circle.
    const bx = left + PANEL_A + PANEL_GAP, R = Math.max(110, 10 * n);
    let heightB = 0, rowW = PANEL_A;
    if (n) {
        const rtitle = 'Relationships';
        out.push(mark(owner, view, 'stakeholder-relations-title', { x: bx, y: ay, width: whole(rtitle, HEAD), height: HEAD + 4 }, [label(rtitle, bx, ay + HEAD, HEAD, ink, { 'font-weight': 700 })], rtitle));
        const cx = bx + R_DISC + R, cy = ay + 25 + R_DISC + R;
        const spot = result.stakeholders.map((_, k) => [round(cx + R * Math.cos(-Math.PI / 2 + 2 * Math.PI * k / n)), round(cy + R * Math.sin(-Math.PI / 2 + 2 * Math.PI * k / n))]);
        const edgeByKey = new Map(linkEnds.map(([e]) => [key(e), e]));
        for (const r of result.relations) {
            const edge = edgeByKey.get(r.key);
            if (!edge || r.slot < 0)
                continue;
            const lo = Math.min(r.from, r.to), hi = Math.max(r.from, r.to), A = spot[lo], B = spot[hi], len = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1;
            const u = [(B[0] - A[0]) / len, (B[1] - A[1]) / len], nrm = [-u[1], u[0]], o = (r.slot - (r.lines - 1) / 2) * OFFSET, t0 = Math.sqrt(R_DISC * R_DISC - o * o);
            const S = [round(A[0] + nrm[0] * o + u[0] * t0), round(A[1] + nrm[1] * o + u[1] * t0)], E = [round(B[0] + nrm[0] * o - u[0] * t0), round(B[1] + nrm[1] * o - u[1] * t0)];
            const prims = [line(S, E, slate, 1.5)];
            if (r.directed) {
                const toHi = r.to === hi, tip = toHi ? E : S, d = toHi ? u : [-u[0], -u[1]], base = [tip[0] - HEAD_LEN * d[0], tip[1] - HEAD_LEN * d[1]];
                prims.push(polygon([tip, [round(base[0] - HEAD_HALF * d[1]), round(base[1] + HEAD_HALF * d[0])], [round(base[0] + HEAD_HALF * d[1]), round(base[1] - HEAD_HALF * d[0])]], slate, slate, 1));
            }
            const shift = (r.slot - (r.lines - 1) / 2) * BADGE_STEP, M = [round((S[0] + E[0]) / 2 + u[0] * shift), round((S[1] + E[1]) / 2 + u[1] * shift)], bb = { x: round(M[0] - BADGE_W / 2), y: round(M[1] - BADGE_H / 2), width: BADGE_W, height: BADGE_H };
            prims.push(rounded(bb, white, pale, 4, 1), label('R' + r.number, M[0], round(M[1] + 4), SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
            const x0 = Math.min(Math.min(S[0], E[0]) - 5, bb.x), y0 = Math.min(Math.min(S[1], E[1]) - 5, bb.y), x1 = Math.max(Math.max(S[0], E[0]) + 5, bb.x + bb.width), y1 = Math.max(Math.max(S[1], E[1]) + 5, bb.y + bb.height);
            out.push(changed(edge, { x: round(x0), y: round(y0), width: round(x1 - x0), height: round(y1 - y0) }, prims, `Relationship R${r.number} ${r.directed ? 'from' : 'between'} ${result.stakeholders[r.from].title} ${r.directed ? 'to' : 'and'} ${result.stakeholders[r.to].title}${r.type ? ', ' + r.type : ''}${r.directed ? ', directed' : ', undirected'}`));
        }
        result.stakeholders.forEach((s, k) => disc('stakeholder-node-' + s.number, spot[k], s.number, `Stakeholder ${s.number}: ${s.title}`, byKey.get(s.key) ?? owner));
        heightB = 25 + DISC + 2 * R;
        rowW = PANEL_A + PANEL_GAP + DISC + 2 * R;
    }
    let y = ay + Math.max(heightA, heightB), tableWidest = 0;
    // One table: a heading, a header row and the rows, each row an item as wide as the table (as in the returns record).
    const table = (id, heading, headers, rows) => {
        if (!rows.length)
            return;
        y += BLOCK_GAP;
        const widths = headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), total = widths.reduce((a, b) => a + b, 0);
        tableWidest = Math.max(tableWidest, total);
        out.push(mark(owner, view, `stakeholder-${id}-title`, { x: left, y, width: Math.max(whole(heading, HEAD), 1), height: HEAD + 4 }, [label(heading, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], heading));
        y += HEAD + 6;
        const colX = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `stakeholder-${id}-head`, { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            out.push(mark(owner, view, `stakeholder-${id}-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    table('values', 'Stakeholders', ['No.', 'Stakeholder', 'Role', xName, yName, 'Links'], result.stakeholders.map(s => [String(s.number), s.title, s.role, s.xText, s.yText, String(s.links)]));
    table('relations', 'Relationships', ['No.', 'From', 'To', 'Type', 'Direction'], result.relations.map(r => [`R${r.number}`, `${r.from + 1} ${result.stakeholders[r.from].title}`, `${r.to + 1} ${result.stakeholders[r.to].title}`, r.type || 'not written', r.directed ? 'directed, from to' : 'undirected']));
    const wide = Math.max(rowW, tableWidest, captionW, 360), bandText = wide - 2 * PAD;
    const section = (heading, id, lines) => {
        if (!lines.length)
            return;
        y += BLOCK_GAP;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(heading, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let ly = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, ly + SMALL + SMALL_LINE * k, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, heading + ': ' + lines.join(' ')));
        y += h;
    };
    section('Concerns', 'stakeholder-concerns', result.concerns);
    section('Notes', 'stakeholder-notes', result.notes);
    section('Not drawn', 'stakeholder-undrawn', result.notDrawn);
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
//# sourceMappingURL=stakeholder-map.js.map