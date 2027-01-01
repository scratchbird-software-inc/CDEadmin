import { changed, endEntry, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, line, label, box, path, polygon, rounded } from './graph-glyphs.js';
import { computeDecision, decisionCaption, DECISION_COMPUTED, DECISION_LEGAL, DECISION_LEGEND, DECISION_STATUSES } from '../../profiles/src/decision.js';
/**
 * decision.history@1 (catalogue C130): one decision history. A caption strip (d decisions, a alternatives, p approvals, s supersessions) stands on top, then the fixed note "A file you can edit is a record, not legal proof."
 * and, when there is a supersession, a line that says what the arrows mean. Under them the decisions stand one under the other in the order written, each a card with a number badge on a thin spine at the left, a stripe and a status
 * stamp of its status colour (the status is also written as a word), its date, its question, its alternatives (the chosen one marked with the word chosen), its rationale, its evidence as chips, its changes as a numbered list and its approvals
 * as a small table. Supersessions are brackets in a gutter at the right, each an arrow from the newer decision to the older one it supersedes. Under the cards a table of the decisions with their counts, the status counts, how the numbers
 * were computed, the plain checks, the notes and what is written but not drawn. The decisions, the counts and the checks come from computeDecision (the rules are in DECISION-HISTORY-RULES.md); nothing is run, published, signed,
 * graded or certified. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-decision-history.md. Notes stand to the right.
 */
export function decisionHistory(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_decision'));
    const titleText = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const linkEnds = edges.map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const result = computeDecision(containers.map(c => ({ key: key(c), title: titleText(c), kind: x(c).kind, date: x(c).date, status: x(c).status, question: x(c).question, rationale: x(c).rationale, note: x(c).note, members: members(c) })), objects.map(n => ({ key: key(n), title: titleText(n), kind: x(n).kind, reason: x(n).reason, chosen: x(n).chosen, role: x(n).role, date: x(n).date, note: x(n).note, members: members(n) })), linkEnds.map(([e, a, b]) => ({ key: key(e), from: a ? key(a) : '', to: b ? key(b) : '', kind: x(e).kind, note: x(e).note })));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, CARD_MIN = 440, SPINE = 40, CARD_GAP = 16, LANE = 22, ARROW = 10, ARROW_HALF = 4, ALT_INDENT = 60, PILL_W = 52, END_STEP = 8;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc', red = '#dc2626';
    const fills = dark ? { proposed: ['#4a3410', '#d97706'], accepted: ['#1a3d2b', '#16a34a'], rejected: ['#5b1f1f', '#dc2626'], superseded: ['#16233a', '#94a3b8'] }
        : { proposed: ['#fef3c7', '#d97706'], accepted: ['#dcfce7', '#16a34a'], rejected: ['#fee2e2', '#dc2626'], superseded: ['#e2e8f0', '#94a3b8'] };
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
    const owner = containers[0] ?? objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, decisions = result.decisions, n = decisions.length;
    const sums = result.totals, caption = decisionCaption(n, sums.alternatives, sums.approvals, result.links.length), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'decision-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The fixed note, and the line that says what the arrows mean.
    const yA = top + 28 + 12, legalW = whole(DECISION_LEGAL, TEXT);
    out.push(mark(owner, view, 'decision-legal', { x: left, y: yA, width: legalW, height: LINE }, [label(DECISION_LEGAL, left, yA + TEXT, TEXT, ink, { 'font-weight': 700 })], DECISION_LEGAL));
    let yC = yA + LINE + 12, wide = Math.max(captionW, legalW, 360), yEnd = yC;
    if (result.links.length) {
        const w = whole(DECISION_LEGEND, SMALL);
        out.push(mark(owner, view, 'decision-legend', { x: left, y: yC, width: w, height: SMALL_LINE }, [label(DECISION_LEGEND, left, yC + SMALL, SMALL, ink)], DECISION_LEGEND));
        yC += SMALL_LINE + 12;
        wide = Math.max(wide, w);
    }
    yEnd = yC;
    if (n) {
        // The words of a card, and the width every card needs.
        const stampOf = (r) => r.status ? r.status : r.statusWritten ? r.statusWritten + ' (not read)' : 'status not written';
        const dateOf = (r) => r.date ? 'dated ' + r.date : 'no date';
        const questionOf = (r) => r.question ? 'Question: ' + r.question : 'Question not written';
        const reasonOf = (reason) => reason ? 'Reason: ' + reason : 'reason not written';
        const cell = (v) => v || 'not written';
        const need = [CARD_MIN];
        for (const r of decisions) {
            need.push(2 * PAD + widest(r.title || 'no title', TITLE), 2 * PAD + whole(stampOf(r), SMALL) + 16 + 8 + widest(dateOf(r), SMALL), 2 * PAD + widest(questionOf(r), SMALL), 2 * PAD + widest(r.rationale, SMALL));
            for (const a of r.alternatives)
                need.push(2 * PAD + ALT_INDENT + Math.max(widest(a.title || 'no text', TEXT), widest(reasonOf(a.reason), SMALL)));
            for (const t of r.evidence)
                need.push(2 * PAD + 16 + widest(t, SMALL));
            for (const t of r.changes)
                need.push(2 * PAD + 18 + widest(t, SMALL));
            for (const p of r.approvals) {
                need.push(2 * PAD + Math.ceil((widest(cell(p.name), SMALL) + 12) / 0.4), 2 * PAD + Math.ceil((widest(cell(p.role), SMALL) + 12) / 0.35), 2 * PAD + Math.ceil((widest(cell(p.date), SMALL) + 12) / 0.25));
            }
        }
        const W = Math.max(...need), inner = W - 2 * PAD, cardX = left + SPINE;
        // The supersession brackets: lanes by span (the shortest first, then the order written); the ends on a card are ranked by lane.
        const lanes = result.links.map((l, i) => ({ l, i })).sort((a, b) => Math.abs(a.l.to - a.l.from) - Math.abs(b.l.to - b.l.from) || a.i - b.i).map(o => o.l);
        const L = lanes.length, gutter = L ? LANE * L + 2 : 0, ends = decisions.map(() => 0), rank = new Map();
        lanes.forEach((l, k) => { rank.set(`${k}:from`, ends[l.from]++); rank.set(`${k}:to`, ends[l.to]++); });
        // One card: built at a given top; the same code gives its height (built at 0) and its drawing.
        const build = (r, Y) => {
            const x0 = cardX + PAD, prims = [];
            let cur = 8;
            const tl = wrap(r.title || 'no title', inner, TITLE);
            tl.forEach((l, k) => prims.push(label(l, x0, Y + cur + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
            cur += TITLE_LINE * tl.length;
            const st = fills[r.status] ?? [white, line_], stampText = stampOf(r), sw = whole(stampText, SMALL) + 16, dl = wrap(dateOf(r), inner - sw - 8, SMALL);
            prims.push(rounded({ x: x0, y: Y + cur + 2, width: sw, height: 18 }, st[0], st[1], 9, 1, r.status ? undefined : '4 3'), label(stampText, x0 + 8, Y + cur + 2 + 13, SMALL, ink, { 'font-weight': 700 }));
            dl.forEach((l, k) => prims.push(label(l, x0 + sw + 8, Y + cur + 2 + 13 + SMALL_LINE * k, SMALL, ink)));
            cur += Math.max(22, 4 + SMALL_LINE * dl.length) + 4;
            const ql = wrap(questionOf(r), inner, SMALL);
            ql.forEach((l, k) => prims.push(label(l, x0, Y + cur + SMALL + SMALL_LINE * k, SMALL, ink)));
            cur += SMALL_LINE * ql.length + 6;
            const head = (t) => { prims.push(label(t, x0, Y + cur + SMALL, SMALL, ink, { 'font-weight': 700 })); cur += 16; };
            if (r.alternatives.length) {
                head('Alternatives');
                r.alternatives.forEach((a, i) => {
                    const tw = inner - ALT_INDENT, al = wrap(a.title || 'no text', tw, TEXT), rl = wrap(reasonOf(a.reason), tw, SMALL), h = Math.max(16, LINE * al.length + SMALL_LINE * rl.length), y = Y + cur;
                    if (a.chosen) {
                        const pc = fills.accepted;
                        prims.push(rounded({ x: x0, y, width: PILL_W, height: 16 }, pc[0], pc[1], 8, 1), label('chosen', x0 + PILL_W / 2, y + 12, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' }));
                    }
                    al.forEach((l, k) => prims.push(label(l, x0 + ALT_INDENT, y + TEXT + LINE * k, TEXT, ink, a.chosen ? { 'font-weight': 700 } : {})));
                    rl.forEach((l, k) => prims.push(label(l, x0 + ALT_INDENT, y + LINE * al.length + SMALL + SMALL_LINE * k, SMALL, ink)));
                    cur += h + (i < r.alternatives.length - 1 ? 6 : 0);
                });
                cur += 6;
            }
            if (r.rationale) {
                head('Rationale');
                const rl = wrap(r.rationale, inner, SMALL);
                rl.forEach((l, k) => prims.push(label(l, x0, Y + cur + SMALL + SMALL_LINE * k, SMALL, ink)));
                cur += SMALL_LINE * rl.length + 6;
            }
            if (r.evidence.length) {
                head('Evidence');
                let cx = 0, rowH = 0, first = true, rowTop = cur;
                r.evidence.forEach(t => {
                    const single = whole(t, SMALL) + 16 <= inner, lines = single ? [t] : wrap(t, inner - 16, SMALL), cw = single ? whole(t, SMALL) + 16 : inner, ch = 8 + SMALL_LINE * lines.length;
                    if (cx > 0 && cx + cw > inner) {
                        rowTop += rowH + 6;
                        cx = 0;
                        rowH = 0;
                    }
                    prims.push(rounded({ x: x0 + cx, y: Y + rowTop, width: cw, height: ch }, soft, pale, 11, 1));
                    lines.forEach((l, k) => prims.push(label(l, x0 + cx + 8, Y + rowTop + 4 + SMALL + SMALL_LINE * k, SMALL, ink)));
                    cx += cw + 6;
                    rowH = Math.max(rowH, ch);
                    first = false;
                });
                void first;
                cur = rowTop + rowH + 6;
            }
            if (r.changes.length) {
                head('Changes made');
                r.changes.forEach((t, i) => { const cl = wrap(t, inner - 18, SMALL); prims.push(label(`${i + 1}.`, x0, Y + cur + SMALL, SMALL, ink)); cl.forEach((l, k) => prims.push(label(l, x0 + 18, Y + cur + SMALL + SMALL_LINE * k, SMALL, ink))); cur += SMALL_LINE * cl.length + (i < r.changes.length - 1 ? 2 : 0); });
                cur += 6;
            }
            if (r.approvals.length) {
                head('Approvals');
                const ca = Math.ceil(inner * 0.4), cr = Math.ceil(inner * 0.35), cd = inner - ca - cr, xs = [x0, x0 + ca, x0 + ca + cr], ws = [ca, cr, cd];
                ['Approver', 'Role', 'Date'].forEach((t, c) => prims.push(rounded({ x: xs[c], y: Y + cur, width: ws[c], height: 22 }, soft, pale, 4, 1), label(t, xs[c] + CELL_PAD, Y + cur + 15, SMALL, ink, { 'font-weight': 700 })));
                cur += 22;
                for (const p of r.approvals) {
                    const cols = [wrap(cell(p.name), ca - 12, SMALL), wrap(cell(p.role), cr - 12, SMALL), wrap(cell(p.date), cd - 12, SMALL)], h = Math.max(24, 12 + SMALL_LINE * Math.max(...cols.map(c => c.length)));
                    cols.forEach((ls, c) => { prims.push(rounded({ x: xs[c], y: Y + cur, width: ws[c], height: h }, white, pale, 4, 1)); ls.forEach((l, k) => prims.push(label(l, xs[c] + CELL_PAD, Y + cur + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink))); });
                    cur += h;
                }
                cur += 6;
            }
            return { prims, height: Math.max(cur + 2, 14 + END_STEP * Math.max(0, ends[r.number - 1] - 1) + 14) };
        };
        const heights = decisions.map(r => build(r, 0).height), tops = [];
        let cy = yC;
        heights.forEach(h => { tops.push(cy); cy += h + CARD_GAP; });
        const yBottom = cy - CARD_GAP, R = cardX + W;
        // The spine and the number badges.
        const sp = [];
        if (n > 1)
            sp.push(line([left + 14, tops[0] + 26], [left + 14, tops[n - 1] + 6], pale, 2));
        decisions.forEach((r, i) => { sp.push(rounded({ x: left, y: tops[i] + 6, width: 28, height: 20 }, soft, line_, 6, 1), label('D' + r.number, left + 14, tops[i] + 6 + 14, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' })); });
        out.push(mark(owner, view, 'decision-spine', { x: left, y: tops[0] + 6, width: 28, height: tops[n - 1] + 26 - (tops[0] + 6) }, sp, 'Decisions D1 to D' + n + ' in the order written'));
        decisions.forEach((r, i) => {
            const b = { x: cardX, y: tops[i], width: W, height: heights[i] }, st = fills[r.status] ?? [white, line_];
            out.push(mark(owner, view, `decision-card-${i}`, b, [rounded(b, faint, line_, 8, 1.5), box({ x: b.x, y: b.y + 1, width: 6, height: b.height - 2 }, st[1], st[1], 1), ...build(r, b.y).prims], `Decision D${r.number}: ${r.title || 'no title'}, ${stampOf(r)}, ${dateOf(r)}; ${questionOf(r)}`));
        });
        // The supersessions: an arrow from the newer decision to the older one.
        const head = (tip, color) => polygon([tip, [tip[0] + ARROW, tip[1] - ARROW_HALF], [tip[0] + ARROW, tip[1] + ARROW_HALF]], color, color, 1);
        lanes.forEach((l, k) => {
            const lx = R + 16 + LANE * k, yf = tops[l.from] + 14 + END_STEP * rank.get(`${k}:from`), yt = tops[l.to] + 14 + END_STEP * rank.get(`${k}:to`), color = l.cycle ? red : slate;
            out.push(mark(owner, view, `decision-link-${k}`, { x: R, y: Math.min(yf, yt) - 5, width: lx - R + 2, height: Math.abs(yt - yf) + 10 }, [path(`M${R},${yf}H${lx}V${yt}H${R + ARROW}`, 'none', color, 1.5, l.cycle ? '4 3' : undefined), head([R, yt], color)], `Supersession: D${l.from + 1} supersedes D${l.to + 1}${l.cycle ? ' (part of a cycle)' : ''}`));
        });
        // The table of the decisions.
        const yT = yBottom + 24, heads = ['No.', 'Decision', 'Status', 'Alternatives', 'Chosen', 'Approvals', 'Evidence', 'Changes', 'Supersedes', 'Superseded by'], numeric = new Set([3, 5, 6, 7]);
        const list = (a) => a.length ? a.map(v => 'D' + v).join(', ') : 'none';
        const rowsT = [...decisions.map(r => ({ cells: ['D' + r.number, r.title || 'no title', stampOf(r), String(r.alternatives.length), r.alternatives.filter(a => a.chosen).map(a => a.title || 'no text').join(', ') || 'none', String(r.approvals.length), String(r.evidence.length), String(r.changes.length), list(r.supersedes), list(r.supersededBy)], heavy: false })),
            { cells: ['', 'All decisions', '', String(sums.alternatives), '', String(sums.approvals), String(sums.evidence), String(sums.changes), '', ''], heavy: true }];
        const mins = [44, 140, 80, 56, 100, 56, 56, 56, 80, 80];
        const cw = heads.map((t, c) => Math.max(mins[c], 2 * CELL_PAD + Math.max(widest(t, SMALL), ...rowsT.map(r => widest(r.cells[c], TEXT)))));
        const tw = cw.reduce((a, b) => a + b, 0), cx = (c) => left + cw.slice(0, c).reduce((a, b) => a + b, 0);
        const headLines = heads.map((t, c) => wrap(t, cw[c] - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        const title = 'Decisions at a glance';
        out.push(mark(owner, view, 'decision-table-title', { x: left, y: yT, width: whole(title, TITLE), height: HEAD }, [label(title, left, yT + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        let y = yT + HEAD + 6;
        const hp = [];
        heads.forEach((t, c) => { hp.push(rounded({ x: cx(c), y, width: cw[c], height: hT }, soft, pale, 4, 1)); headLines[c].forEach((l, k) => hp.push(label(l, cx(c) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))); });
        out.push(mark(owner, view, 'decision-table-head', { x: left, y, width: tw, height: hT }, hp, 'Columns: ' + heads.join(', ')));
        y += hT;
        rowsT.forEach((r, ri) => {
            const cl = r.cells.map((t, c) => wrap(t, cw[c] - 2 * CELL_PAD, TEXT)), h = Math.max(28, 2 * CELL_PAD + LINE * Math.max(1, ...cl.map(l => l.length))), p = [];
            r.cells.forEach((t, c) => {
                p.push(rounded({ x: cx(c), y, width: cw[c], height: h }, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1));
                if (numeric.has(c)) {
                    if (t)
                        p.push(label(t, cx(c) + cw[c] / 2, y + h / 2 + 4, TEXT, ink, { 'text-anchor': 'middle', ...(r.heavy ? { 'font-weight': 700 } : {}) }));
                }
                else
                    cl[c].forEach((l, k) => p.push(label(l, cx(c) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, { 'font-weight': r.heavy || c === 0 ? 700 : 400 })));
            });
            out.push(mark(owner, view, `decision-table-${ri}`, { x: left, y, width: tw, height: h }, p, heads.map((t, c) => `${t} ${r.cells[c] || 'none'}`).join(', ')));
            y += h;
        });
        const statusText = 'Status: ' + DECISION_STATUSES.map((w, i) => `${result.counts[i]} ${w}`).join(', '), sl = wrap(statusText, Math.max(tw, 360) - 2 * CELL_PAD, TEXT);
        out.push(mark(owner, view, 'decision-status-counts', { x: left, y: y + 8, width: Math.max(tw, 360), height: LINE * sl.length }, sl.map((l, k) => label(l, left, y + 8 + TEXT + LINE * k, TEXT, ink, { 'font-weight': 700 })), statusText));
        yEnd = y + 8 + LINE * sl.length;
        wide = Math.max(wide, SPINE + W + gutter, tw);
    }
    const bandText = wide - 2 * PAD;
    let y = yEnd;
    // A section heading with its lines (how computed, the checks, the notes, and what is written but not drawn).
    const section = (title, id, lines) => {
        if (!lines.length)
            return;
        y += BLOCK_GAP;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), p = [];
        let ly = y;
        if (title) {
            p.push(label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 }));
            ly = y + HEAD + 6;
        }
        const h = (title ? HEAD + 6 : 0) + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0);
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + (title ? PAD : 0), ly + SMALL + SMALL_LINE * k, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, (title ? title + ': ' : '') + lines.join(' ')));
        y += h;
    };
    section(undefined, 'decision-computed', [DECISION_COMPUTED]);
    section('Checks', 'decision-checks', result.checks.map(c => c.text));
    section('Notes', 'decision-notes', [...result.notes]);
    section('Not drawn', 'decision-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=decision-history.js.map