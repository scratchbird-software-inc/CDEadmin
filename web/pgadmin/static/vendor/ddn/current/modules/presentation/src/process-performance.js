import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, label, box, rounded } from './graph-glyphs.js';
import { computePerformance, pperfCaption } from '../../profiles/src/pperformance.js';
import { formatDuration } from '../../profiles/src/eventlog.js';
/**
 * process.performance@1 (catalogue C147): the times of an event log, drawn as tables. A caption strip (e events, c cases, v variants) stands on top, then two fixed lines that say how the numbers are made (nothing is estimated,
 * no bottleneck is named). Under them four tables: the variants (the activity sequence, the number of cases and the minimum, mean and maximum elapsed time, with a last row for all cases), the cases (variant, events, from, to, elapsed),
 * the activities (events, measured events and the minimum, mean and maximum duration, or "not measured") and the events as written (case, activity, start, finish, duration). Under the tables the notes and the list of what is
 * written but not drawn. The values come from computePerformance (the rules are in PROCESS-PERFORMANCE-RULES.md); every size is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-process-performance.md. Notes stand to the right.
 */
export function processPerformance(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computePerformance(objects.map(n => { const x = object(metadata(n.definition.record, 'x_pperformance')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, case: x.case, activity: x.activity, at: x.at, start: x.start, note: x.note, members: members(n) }; }));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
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
    const left = frame.x + 32, top = frame.y + 64;
    const fd = (ms, none = 'not measured') => ms === undefined ? none : formatDuration(ms);
    const tables = [];
    if (result.cases.length) {
        tables.push({ id: 'variants', title: 'Variants', heads: ['Variant', 'Path', 'Cases', 'Min', 'Mean', 'Max'], minW: [90, 260, 60, 120, 120, 120], heavyLast: true,
            rows: [...result.variants.map(v => [v.label, v.trace.join(' > '), String(v.cases), fd(v.min), fd(v.mean), fd(v.max)]), ['All cases', '', String(result.all.cases), fd(result.all.min), fd(result.all.mean), fd(result.all.max)]] });
        tables.push({ id: 'cases', title: 'Cases', heads: ['Case', 'Variant', 'Events', 'From', 'To', 'Elapsed'], minW: [100, 70, 60, 150, 150, 120], heavyLast: false,
            rows: result.cases.map(c => [c.id, result.variants[c.variant].label, String(c.events), c.from, c.to, fd(c.elapsed)]) });
        tables.push({ id: 'activities', title: 'Activity durations', heads: ['Activity', 'Events', 'Measured', 'Min', 'Mean', 'Max'], minW: [140, 60, 80, 120, 120, 120], heavyLast: false,
            rows: result.activities.map(a => [a.name, String(a.events), String(a.measured), fd(a.min), fd(a.mean), fd(a.max)]) });
        tables.push({ id: 'events', title: 'Events', heads: ['Case', 'Activity', 'Start', 'Finish', 'Duration'], minW: [100, 140, 150, 150, 120], heavyLast: false,
            rows: result.rows.map(r => [r.caseId, r.activity, r.start || 'not written', r.finish, fd(r.duration)]) });
    }
    const laid = tables.map(t => {
        const cw = t.heads.map((h, c) => Math.max(t.minW[c], 2 * CELL_PAD + Math.max(widest(h, SMALL), ...t.rows.map(r => widest(r[c], TEXT))))), tw = cw.reduce((a, b) => a + b, 0);
        const hl = t.heads.map((h, c) => wrap(h, cw[c] - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...hl.map(l => l.length)));
        const rl = t.rows.map(r => r.map((v, c) => wrap(v, cw[c] - 2 * CELL_PAD, TEXT))), rh = rl.map(r => Math.max(24, 2 * CELL_PAD + LINE * Math.max(1, ...r.map(l => l.length))));
        return { t, cw, tw, hl, hT, rl, rh };
    });
    const caption = pperfCaption(result.events, result.cases.length, result.variants.length), captionW = whole(caption, 13) + 16;
    const wide = Math.max(captionW, 360, ...laid.map(l => l.tw));
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'pperf-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = top + 28 + 8;
    // The two fixed lines.
    const fixed = ['Times are read as UTC. The elapsed time of a case runs from its first start or finish to its last finish; the duration of an event is its finish minus its start.',
        'An activity with no start written is not measured: nothing is estimated, no waiting or service time is inferred and no bottleneck is named.'];
    const fl = fixed.map(t => wrap(t, wide - 2 * PAD, SMALL)), fh = fl.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), fp = [];
    let fy = y;
    fl.forEach(w => { w.forEach((l, k) => fp.push(label(l, left, fy + SMALL + SMALL_LINE * k, SMALL, ink))); fy += SMALL_LINE * w.length + 2; });
    out.push(mark(owner, view, 'pperf-rule', { x: left, y, width: wide, height: fh }, fp, fixed.join(' ')));
    y += fh;
    for (const { t, cw, tw, hl, hT, rl, rh } of laid) {
        y += BLOCK_GAP;
        out.push(mark(owner, view, `pperf-${t.id}-title`, { x: left, y, width: whole(t.title, TITLE), height: HEAD }, [label(t.title, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], t.title));
        y += HEAD + 6;
        const xs = cw.map((_, c) => left + cw.slice(0, c).reduce((a, b) => a + b, 0));
        const hp = [];
        t.heads.forEach((_, c) => { hp.push(rounded({ x: xs[c], y, width: cw[c], height: hT }, soft, pale, 4, 1)); hl[c].forEach((l, k) => hp.push(label(l, xs[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))); });
        out.push(mark(owner, view, `pperf-${t.id}-head`, { x: left, y, width: tw, height: hT }, hp, `${t.title}, columns: ${t.heads.join(', ')}`));
        y += hT;
        t.rows.forEach((r, ri) => {
            const heavy = t.heavyLast && ri === t.rows.length - 1, h = rh[ri], p = [];
            r.forEach((_, c) => { p.push(rounded({ x: xs[c], y, width: cw[c], height: h }, heavy ? mid : white, heavy ? line_ : pale, 4, heavy ? 1.5 : 1)); rl[ri][c].forEach((l, k) => p.push(label(l, xs[c] + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, heavy ? { 'font-weight': 700 } : {}))); });
            out.push(mark(owner, view, `pperf-${t.id}-${ri}`, { x: left, y, width: tw, height: h }, p, t.heads.map((hd, c) => `${hd} ${r[c] || 'none'}`).join(', ')));
            y += h;
        });
    }
    const bandText = wide - 2 * PAD;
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
    section('Notes', 'pperf-notes', result.notes);
    section('Not drawn', 'pperf-undrawn', result.notDrawn);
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
//# sourceMappingURL=process-performance.js.map