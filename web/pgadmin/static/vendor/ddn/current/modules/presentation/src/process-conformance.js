import { changed, mark, memberRecords, endEntry, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, label, box, rounded, line, path, polygon, oval } from './graph-glyphs.js';
import { computePconformance, pconformanceCaption, PCONF_WORDS } from '../../profiles/src/pconformance.js';
/**
 * process.conformance@1 (catalogue C146): an event log replayed against a deterministic finite-state model, both written by the author. Under the heading (`Process: ` and the title of the view) stand a caption strip (states, steps, events,
 * cases and the number of cases with each result) and one line that says nothing is aligned or repaired. Then the model drawn as a small state diagram: every state a box of one size, the states of a rank in a column, the ranks from the left
 * (the rank of a state is its fewest steps from the initial state), a step as an arrow with its activity, the initial state marked by a dot and an arrow below it and a final state by a double border. Under it a table of the cases:
 * the case, its number of events, its trace (the activities in order), the result in the author's three words (conforms, first invalid event, incomplete) and the detail. The model, the replay and the checks come from computePconformance
 * (the rules are in PROCESS-CONFORMANCE-RULES.md); nothing is aligned, scored or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-process-conformance.md. Notes stand to the right.
 */
export function processConformance(entries, all, frame, viewProperties, view) {
    const nodesIn = entries.filter(e => e.definition.record.category !== 'relation'), edgesIn = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodesIn.filter(n => n.definition.record.role === 'object'), notesIn = nodesIn.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_pconformance'));
    const linkEnds = edgesIn.map(e => [e, endEntry(e, 0, nodesIn, all), endEntry(e, 1, nodesIn, all)]);
    const result = computePconformance(objects.map(n => { const v = x(n); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: v.kind, case: v.case, activity: v.activity, at: v.at, start: v.start, initial: v.initial, final: v.final, note: v.note, members: members(n) }; }), linkEnds.flatMap(([e, a, b]) => a && b ? [{ key: key(e), from: key(a), to: key(b), kind: x(e).kind, activity: x(e).activity, note: x(e).note }] : []), typeof view.record.title === 'string' ? view.record.title : '');
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, WIDTH = 760, BIG = 16, BIG_LINE = 21;
    const STATE_LIMIT = 132, STATE_MIN_W = 96, STATE_MIN_H = 40, GAP_MIN = 88, ROW_GAP = 48, LANE = 24, TRACK = 12, TRACK_STEP = 8, ARROW = 10, ARROW_HALF = 4, SIDE = 10, LABEL_H = 16, SELF_BAND = 36, DOT = 5, ENTRY = 26;
    // The fills that no theme repairs (the result colours and the heavy cells) have a light and a deep form; the theme repairs white and the two palest greys and the ink itself.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
    const fills = dark ? { conforms: ['#1a3d2b', '#16a34a'], invalid: ['#5b1f1f', '#dc2626'], incomplete: ['#4a3410', '#d97706'], 'not-replayed': ['#16233a', '#94a3b8'] }
        : { conforms: ['#dcfce7', '#16a34a'], invalid: ['#fee2e2', '#dc2626'], incomplete: ['#fef3c7', '#d97706'], 'not-replayed': ['#e2e8f0', '#94a3b8'] };
    const wrap = (t, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of t.split(/\s+/).filter(Boolean)) {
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
    const widest = (t, size) => Math.max(0, ...t.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (t, size) => Math.ceil(graphLabelBounds(t, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodesIn[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const { states, steps, cases } = result, n = states.length;
    const pairs = [];
    for (const s of steps) {
        const p = pairs.find(q => q.from === s.from && q.to === s.to);
        if (p)
            p.text += ', ' + s.activity;
        else
            pairs.push({ from: s.from, to: s.to, text: s.activity, kind: 'lane' });
    }
    // The ranks: the fewest steps from the initial state (from every state that no step enters when there is not exactly one initial state; an unreached state starts a new search at rank 0). A column lists its states in the order they were reached.
    const outgoing = states.map(() => []), entered = states.map(() => false);
    for (const s of steps)
        if (s.from !== s.to) {
            if (!outgoing[s.from].includes(s.to))
                outgoing[s.from].push(s.to);
            entered[s.to] = true;
        }
    const rank = states.map(() => -1), reached = [];
    const search = (sources) => {
        const queue = [...sources];
        for (const i of sources) {
            rank[i] = 0;
            reached.push(i);
        }
        for (let q = 0; q < queue.length; q++)
            for (const v of outgoing[queue[q]])
                if (rank[v] < 0) {
                    rank[v] = rank[queue[q]] + 1;
                    reached.push(v);
                    queue.push(v);
                }
    };
    if (n) {
        search(result.initial >= 0 ? [result.initial] : (states.map((_, i) => i).filter(i => !entered[i]).length ? states.map((_, i) => i).filter(i => !entered[i]) : [0]));
        for (let i = 0; i < n; i++)
            if (rank[i] < 0)
                search([i]);
    }
    for (const p of pairs)
        p.kind = p.from === p.to ? 'self' : rank[p.to] === rank[p.from] + 1 ? 'forward' : rank[p.to] === rank[p.from] ? 'same' : 'lane';
    const caption = pconformanceCaption(n, steps.length, result.events, cases.length, result.counts), captionW = whole(caption, TITLE) + 16;
    const heads = ['Case', 'Events', 'Trace', 'Result', 'Detail'], base = [120, 70, 300, 150, 280], centred = [false, true, false, false, false];
    const rows = cases.map(c => ({ name: c.id, cells: [{ texts: [c.id], bold: true }, { texts: [String(c.events)] }, { texts: [c.trace.join(' > ')] }, { texts: [PCONF_WORDS[c.verdict]], verdict: c.verdict }, { texts: [c.detail] }] }));
    const ws = base.map((b, c) => Math.max(b, 2 * CELL_PAD + widest(heads[c], SMALL), ...rows.flatMap(r => r.cells[c].texts.map(s => 2 * CELL_PAD + widest(s, TEXT))))), tw = ws.reduce((a, b) => a + b, 0);
    // The model drawing: the size of a state, the gap between ranks and the rows.
    const slines = states.map(s => wrap(s.title, STATE_LIMIT, TEXT)), W = Math.max(STATE_MIN_W, 16 + Math.max(0, ...slines.flatMap(l => l.map(t => whole(t, TEXT))))), H = Math.max(STATE_MIN_H, 2 * CELL_PAD + LINE * Math.max(1, ...slines.map(l => l.length)));
    const gap = Math.max(GAP_MIN, ...pairs.filter(p => p.kind === 'forward').map(p => whole(p.text, SMALL) + 24), ...pairs.filter(p => p.kind === 'same').map(p => whole(p.text, SMALL) + 44));
    const R = n ? Math.max(...rank) + 1 : 0, column = (r) => reached.filter(i => rank[i] === r), colMax = Math.max(0, ...Array.from({ length: R }, (_, r) => column(r).length));
    const modelW = R * (W + gap), modelH = colMax ? colMax * H + (colMax - 1) * ROW_GAP : 0;
    const wide = Math.max(WIDTH, tw, captionW, modelW);
    let y = top;
    const head = wrap('Process: ' + (result.title || 'not written'), wide, BIG), headH = BIG_LINE * head.length;
    out.push(mark(owner, view, 'pconformance-title', { x: left, y, width: wide, height: headH }, head.map((l, k) => label(l, left, y + BIG + BIG_LINE * k, BIG, ink, { 'font-weight': 700 })), head.join(' ')));
    y += headH + 8;
    const strip = { x: left, y, width: captionW, height: 28 };
    out.push(mark(owner, view, 'pconformance-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, TITLE, ink, { 'font-weight': 600 })], caption));
    y += 28 + 6;
    const lineOf = (id, lines, at, size, step, color, weight) => {
        out.push(mark(owner, view, id, { x: left, y: at, width: wide, height: step * lines.length }, lines.map((l, k) => label(l, left, at + size + step * k, size, color, weight ? { 'font-weight': weight } : undefined)), lines.join(' ')));
        return at + step * lines.length;
    };
    y = lineOf('pconformance-author', wrap("The model and the events are the author's. Each case is replayed from the initial state, one event after the other; nothing is aligned, repaired or scored.", wide, SMALL), y, SMALL, SMALL_LINE, slate);
    const head_ = (tip, dir) => polygon([tip, [tip[0] - ARROW * dir[0] - ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] + ARROW_HALF * dir[0]], [tip[0] - ARROW * dir[0] + ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] - ARROW_HALF * dir[0]]], slate, slate, 1);
    if (n) {
        y += BLOCK_GAP;
        const mt = 'Model';
        out.push(mark(owner, view, 'pconformance-model-title', { x: left, y, width: whole(mt, TITLE), height: HEAD }, [label(mt, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], mt));
        y += HEAD + 6;
        // The lanes: the pairs that go back, or forward past the next rank, run above the states; the shortest span is nearest. Self loops stand in a band above the states.
        const lanes = pairs.map((p, i) => ({ p, i })).filter(({ p }) => p.kind === 'lane').sort((a, b) => Math.abs(rank[a.p.to] - rank[a.p.from]) - Math.abs(rank[b.p.to] - rank[b.p.from]) || a.i - b.i).map(({ p }) => p);
        const L = lanes.length, S = pairs.some(p => p.kind === 'self') ? SELF_BAND : 0, laneH = (L ? 31 + LANE * (L - 1) : 0) + S, yB = y + laneH;
        const colX = (r) => left + r * (W + gap);
        const box_ = states.map((_, i) => { const r = rank[i], col = column(r), at = col.indexOf(i), off = (modelH - (col.length * H + (col.length - 1) * ROW_GAP)) / 2; return { x: colX(r), y: yB + off + at * (H + ROW_GAP), width: W, height: H }; });
        // The tracks: the vertical runs of a step that leaves the side of a state stand in the gap beside it, 12 from the column and 8 apart, in the order the steps are written (the start of a step before its end).
        const gapOf = new Map();
        const startGap = (p) => p.kind === 'same' ? rank[p.from] : rank[p.to] > rank[p.from] ? rank[p.from] : rank[p.from] - 1, endGap = (p) => p.kind === 'same' ? rank[p.to] : rank[p.to] > rank[p.from] ? rank[p.to] - 1 : rank[p.to];
        pairs.forEach((p, i) => { if (p.kind === 'same' || p.kind === 'lane')
            for (const [g, tag] of [[startGap(p), 's'], [endGap(p), 'e']]) {
                const list = gapOf.get(g) ?? [];
                list.push(`${i}${tag}`);
                gapOf.set(g, list);
            } });
        const trackX = (g, id) => { const list = gapOf.get(g), step = Math.min(TRACK_STEP, (gap - 2 * TRACK) / Math.max(1, list.length - 1)); return colX(g) + W + TRACK + step * list.indexOf(id); };
        // The states.
        states.forEach((s, i) => {
            const b = box_[i], prims = [rounded(b, white, slate, 8, 1.5)];
            if (s.final)
                prims.push(rounded({ x: b.x + 3, y: b.y + 3, width: b.width - 6, height: b.height - 6 }, 'none', slate, 6, 1));
            slines[i].forEach((l, k) => prims.push(label(l, b.x + b.width / 2, b.y + b.height / 2 + 4 + LINE * (k - (slines[i].length - 1) / 2), TEXT, ink, { 'text-anchor': 'middle', 'font-weight': 600 })));
            out.push(mark(owner, view, `pconformance-state-${i}`, b, prims, `State ${s.title}` + (s.initial ? ', initial' : '') + (s.final ? ', final' : '')));
        });
        // The steps. The labels are boxes of 16 high and the width of the estimate. The labels of the arrows that are not forward are placed first, in the order written, each at its fixed place; then each forward label moves
        // along its arrow to the first place that is free. The lines of all arrows are drawn first and the labels after them, so no line crosses a label.
        const placed = [], free = (r) => placed.every(q => r.x + r.width + 2 <= q.x || q.x + q.width + 2 <= r.x || r.y + r.height + 2 <= q.y || q.y + q.height + 2 <= r.y);
        const laneAt = (p) => yB - S - 12 - LANE * lanes.indexOf(p), labelAt = new Map();
        const route = pairs.map((p, i) => {
            const a = box_[p.from], z = box_[p.to], w = whole(p.text, SMALL);
            if (p.kind === 'forward') {
                const s = [a.x + W, a.y + H / 2], e = [z.x, z.y + H / 2], len = Math.hypot(e[0] - s[0], e[1] - s[1]), d = [(e[0] - s[0]) / len, (e[1] - s[1]) / len];
                return { prims: [line(s, [e[0] - ARROW * d[0], e[1] - ARROW * d[1]], slate, 1.5), head_(e, d)], points: [s, e] };
            }
            if (p.kind === 'self') {
                const cx = a.x + W / 2, ty = a.y;
                labelAt.set(i, { x: cx - w / 2, y: ty - 33, width: w, height: LABEL_H });
                return { prims: [path(`M${cx - 12},${ty}V${ty - 14}H${cx + 12}V${ty + ARROW}`, 'none', slate, 1.5), head_([cx + 12, ty], [0, 1])], points: [[cx - 12, ty - 14], [cx + 12, ty]] };
            }
            if (p.kind === 'same') {
                const tx = trackX(startGap(p), `${i}s`), sy = a.y + H / 2 + SIDE, ey = z.y + H / 2 + SIDE;
                labelAt.set(i, { x: tx + 6, y: (a.y + z.y) / 2 + H / 2 + SIDE - LABEL_H / 2, width: w, height: LABEL_H });
                return { prims: [path(`M${a.x + W},${sy}H${tx}V${ey}H${z.x + W + ARROW}`, 'none', slate, 1.5), head_([z.x + W, ey], [-1, 0])], points: [[a.x + W, sy], [tx, ey], [z.x + W, ey]] };
            }
            const fwd = rank[p.to] > rank[p.from], xs = trackX(startGap(p), `${i}s`), xt = trackX(endGap(p), `${i}e`), ly = laneAt(p), sx = fwd ? a.x + W : a.x, ex = fwd ? z.x : z.x + W, dir = fwd ? [1, 0] : [-1, 0], sy = a.y + H / 2 + SIDE, ey = z.y + H / 2 + SIDE;
            labelAt.set(i, { x: (xs + xt) / 2 - w / 2, y: ly - 19, width: w, height: LABEL_H });
            return { prims: [path(`M${sx},${sy}H${xs}V${ly}H${xt}V${ey}H${ex - ARROW * dir[0]}`, 'none', slate, 1.5), head_([ex, ey], dir)], points: [[sx, sy], [xs, ly], [xt, ey], [ex, ey]] };
        });
        for (const r of labelAt.values())
            placed.push(r);
        pairs.forEach((p, i) => {
            if (p.kind !== 'forward')
                return;
            const w = whole(p.text, SMALL), [s, e] = route[i].points;
            let r = { x: 0, y: 0, width: w, height: LABEL_H };
            for (const t of [0.5, 0.35, 0.65, 0.2, 0.8, 0.5]) {
                const cx = s[0] + t * (e[0] - s[0]), cy = s[1] + t * (e[1] - s[1]);
                r = { x: cx - w / 2, y: cy - LABEL_H / 2, width: w, height: LABEL_H };
                if (r.x >= s[0] + 4 && r.x + w <= e[0] - 4 && free(r))
                    break;
            }
            placed.push(r);
            labelAt.set(i, r);
        });
        pairs.forEach((p, i) => {
            const pts = route[i].points, x0 = Math.min(...pts.map(q => q[0])), x1 = Math.max(...pts.map(q => q[0])), y0 = Math.min(...pts.map(q => q[1])), y1 = Math.max(...pts.map(q => q[1]));
            out.push(mark(owner, view, `pconformance-step-${i}`, { x: x0, y: y0, width: x1 - x0, height: y1 - y0 }, route[i].prims, `Step from ${states[p.from].title} to ${states[p.to].title}: ${p.text}`));
        });
        pairs.forEach((p, i) => {
            const r = labelAt.get(i);
            out.push(mark(owner, view, `pconformance-label-${i}`, r, [rounded(r, white, pale, 4, 1), label(p.text, r.x + r.width / 2, r.y + 12, SMALL, ink, { 'text-anchor': 'middle' })], `Activities of the step from ${states[p.from].title} to ${states[p.to].title}: ${p.text}`));
        });
        // The initial state: a dot below it and an arrow up into it.
        if (result.initial >= 0) {
            const b = box_[result.initial], cx = b.x + W / 2, cy = b.y + H + ENTRY, bd = { x: cx - DOT, y: b.y + H, width: 2 * DOT, height: ENTRY + DOT };
            out.push(mark(owner, view, 'pconformance-initial', bd, [oval({ x: cx - DOT, y: cy - DOT, width: 2 * DOT, height: 2 * DOT }, slate, slate, 1), line([cx, cy - DOT], [cx, b.y + H + ARROW], slate, 1.5), head_([cx, b.y + H], [0, -1])], `Initial state: ${states[result.initial].title}`));
        }
        y = yB + modelH + (result.initial >= 0 ? ENTRY + DOT + 8 : 0);
        y = lineOf('pconformance-legend', wrap('A dot and an arrow mark the initial state; a double border marks a final state.', wide, SMALL), y + 8, SMALL, SMALL_LINE, slate);
    }
    if (rows.length) {
        y += BLOCK_GAP;
        const tt = 'Cases replayed against the model';
        out.push(mark(owner, view, 'pconformance-cases-title', { x: left, y, width: whole(tt, TITLE), height: HEAD }, [label(tt, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], tt));
        y += HEAD + 6;
        const headLines = heads.map((h, c) => wrap(h, ws[c] - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        const hp = [];
        let cx = left;
        heads.forEach((_, c) => {
            hp.push(rounded({ x: cx, y, width: ws[c], height: hT }, soft, pale, 4, 1));
            headLines[c].forEach((l, k) => hp.push(centred[c] ? label(l, cx + ws[c] / 2, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }) : label(l, cx + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 })));
            cx += ws[c];
        });
        out.push(mark(owner, view, 'pconformance-cases-head', { x: left, y, width: tw, height: hT }, hp, 'Columns: ' + heads.join(', ')));
        y += hT;
        rows.forEach((r, ri) => {
            const lines = r.cells.map((cell, c) => cell.texts.flatMap(s => wrap(s, ws[c] - 2 * CELL_PAD, TEXT))), h = Math.max(28, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            const p = [];
            let x0 = left;
            r.cells.forEach((cell, c) => {
                const st = cell.verdict ? fills[cell.verdict] : undefined, b = { x: x0, y, width: ws[c], height: h };
                p.push(rounded(b, st ? st[0] : white, st ? st[1] : pale, 4, st ? 1.5 : 1, cell.verdict === 'not-replayed' ? '4 3' : undefined));
                const k = lines[c].length;
                lines[c].forEach((l, j) => p.push(centred[c] ? label(l, x0 + ws[c] / 2, y + h / 2 + 4 + LINE * (j - (k - 1) / 2), TEXT, ink, { 'text-anchor': 'middle', ...(cell.bold ? { 'font-weight': 700 } : {}) }) : label(l, x0 + CELL_PAD, y + CELL_PAD + TEXT + LINE * j, TEXT, ink, cell.bold || cell.verdict ? { 'font-weight': 600 } : undefined)));
                x0 += ws[c];
            });
            out.push(mark(owner, view, `pconformance-case-${ri}`, { x: left, y, width: tw, height: h }, p, `Case ${r.name}: ` + r.cells.map((cell, c) => `${heads[c]} ${cell.texts.join('; ')}`).join(', ')));
            y += h;
        });
        y = lineOf('pconformance-cases-note', wrap('An activity must match a step from the state the case is in, letter for letter. The result says what the replay found, nothing more.', wide, SMALL), y + 8, SMALL, SMALL_LINE, slate);
    }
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
    section('Notes', 'pconformance-notes', [...result.notes]);
    section('Not drawn', 'pconformance-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=process-conformance.js.map