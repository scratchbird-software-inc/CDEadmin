import { changed, mark, memberRecords, endEntry, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, label, box, rounded } from './graph-glyphs.js';
import { computeOrgChange, orgChangeCaption, ORGCHANGE_STATUSES } from '../../profiles/src/orgchange.js';
/**
 * org.change@1 (catalogue C121): one organisation change. The title of the view is the change. Under it a caption strip (g groups, i impacts, c concerns, v interventions, o outcomes) and one line that says the values are the author's.
 * Then five tables of fixed widths (a column is made wider only by a word that does not fit): the groups with their impacts, the concerns with the interventions linked to them, the interventions with their status, the outcomes
 * with the difference after minus before, and the counts of the interventions by status with the concerns that no intervention is linked to (a fact, not a verdict). Under that the lists of notes and of what is written but not drawn.
 * The model, the counts and the checks come from computeOrgChange (the rules are in ORG-CHANGE-RULES.md); nothing is scored, ranked or judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each
 * program can compute the same picture: the arithmetic is in rendering-org-change.md. Notes stand to the right.
 */
export function orgChange(entries, all, frame, viewProperties, view) {
    const nodesIn = entries.filter(e => e.definition.record.category !== 'relation'), edgesIn = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodesIn.filter(n => n.definition.record.role === 'object'), notesIn = nodesIn.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_orgchange'));
    const linkEnds = edgesIn.map(e => [e, endEntry(e, 0, nodesIn, all), endEntry(e, 1, nodesIn, all)]);
    const result = computeOrgChange(objects.map(n => { const v = x(n); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: v.kind, group: v.group, raisedBy: v.raised_by, owner: v.owner, due: v.due, status: v.status, measure: v.measure, unit: v.unit, before: v.before, after: v.after, note: v.note, members: members(n) }; }), linkEnds.flatMap(([e, a, b]) => a && b ? [{ key: key(e), from: key(a), to: key(b), kind: x(e).kind, note: x(e).note }] : []), typeof view.record.title === 'string' ? view.record.title : '');
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, WIDTH = 760, BIG = 16, BIG_LINE = 21;
    // The fills that no theme repairs (the status colours and the heavy cells) have a light and a deep form; the theme repairs white and the two palest greys and the ink itself.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
    const fills = dark ? { planned: ['#16233a', '#94a3b8'], 'in-progress': ['#1e3a5f', '#3b82f6'], done: ['#1a3d2b', '#16a34a'], dropped: ['#2e1f5b', '#7c3aed'] }
        : { planned: ['#e2e8f0', '#94a3b8'], 'in-progress': ['#dbeafe', '#3b82f6'], done: ['#dcfce7', '#16a34a'], dropped: ['#ede9fe', '#7c3aed'] };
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
    const written = (v, what = 'not written') => v || what;
    const tables = [];
    if (result.groups.length) {
        tables.push({ id: 'groups', title: 'Affected groups and impacts', heads: ['Group', 'Impacts', 'Count'], base: [180, 520, 60], centred: [false, false, true], footnote: [],
            rows: [...result.groups.map(g => ({ name: g.title, heavy: false, cells: [{ texts: [g.title], bold: true }, { texts: g.impacts.length ? g.impacts.map(i => '- ' + i.text) : ['no impact written'] }, { texts: [String(g.impacts.length)] }] })),
                { name: 'All groups', heavy: true, cells: [{ texts: ['All groups'], bold: true }, { texts: [''] }, { texts: [String(result.impacts)], bold: true }] }] });
    }
    if (result.concerns.length) {
        tables.push({ id: 'concerns', title: 'Concerns and the interventions that address them', heads: ['Concern', 'Raised by', 'Interventions linked', 'Count'], base: [240, 120, 340, 60], centred: [false, false, false, true], footnote: [],
            rows: result.concerns.map(c => ({ name: c.title, heavy: false, cells: [{ texts: [c.title], bold: true }, { texts: [written(c.raisedBy)] }, { texts: c.interventions.length ? c.interventions.map(i => `${result.interventions[i].title} (${result.interventions[i].status || 'status not read'})`) : ['none linked'] }, { texts: [String(c.interventions.length)] }] })) });
    }
    if (result.interventions.length) {
        tables.push({ id: 'interventions', title: 'Interventions', heads: ['Intervention', 'Owner', 'Due', 'Status', 'Concerns addressed'], base: [250, 130, 110, 110, 160], centred: [false, false, false, true, true], footnote: [],
            rows: result.interventions.map(v => ({ name: v.title, heavy: false, cells: [{ texts: [v.title], bold: true }, { texts: [written(v.owner)] }, { texts: [written(v.due)] },
                    v.status ? { texts: [v.status], status: v.status } : { texts: [v.statusWritten ? v.statusWritten + ' (not read)' : 'not written'], unread: true }, { texts: [String(v.addresses)] }] })) });
    }
    if (result.outcomes.length) {
        const num = (v, read) => !v ? 'not written' : read ? v : v + ' (not read)';
        tables.push({ id: 'outcomes', title: 'Outcomes', heads: ['Outcome', 'Measure', 'Unit', 'Before', 'After', 'After minus before'], base: [190, 190, 80, 90, 90, 120], centred: [false, false, false, true, true, true],
            footnote: ['The difference is after minus before, in the unit written. It is a plain difference of the two numbers the author wrote, not a verdict.'],
            rows: result.outcomes.map(o => ({ name: o.title, heavy: false, cells: [{ texts: [o.title], bold: true }, { texts: [written(o.measure)] }, { texts: [written(o.unit)] }, { texts: [num(o.before, o.beforeRead)] }, { texts: [num(o.after, o.afterRead)] }, { texts: [o.diff || 'no difference'], bold: true }] })) });
    }
    const unaddressed = result.unaddressed.map(i => result.concerns[i].title);
    if (result.interventions.length || result.concerns.length) {
        tables.push({ id: 'counts', title: 'Counts', heads: ['', ...ORGCHANGE_STATUSES.map(String), 'Total'], base: [160, 120, 120, 120, 120, 120], centred: [false, true, true, true, true, true], footnote: [],
            rows: [{ name: 'Interventions', heavy: true, cells: [{ texts: ['Interventions'], bold: true }, ...result.counts.map(c => ({ texts: [String(c)], bold: false })), { texts: [String(result.total)], bold: true }] }] });
    }
    // The width of a column: its base, widened only by the widest word of what is in it. One width for every row.
    const widths = tables.map(t => t.base.map((b, c) => Math.max(b, 2 * CELL_PAD + widest(t.heads[c], SMALL), ...t.rows.flatMap(r => r.cells[c].texts.map(s => 2 * CELL_PAD + widest(s, TEXT))))));
    const tableW = widths.map(w => w.reduce((a, b) => a + b, 0));
    const caption = orgChangeCaption(result.groups.length, result.impacts, result.concerns.length, result.interventions.length, result.outcomes.length), captionW = whole(caption, TITLE) + 16;
    const wide = Math.max(WIDTH, ...tableW, captionW);
    let y = top;
    // The heading: the change.
    const head = wrap('Change: ' + (result.change || 'not written'), wide, BIG), headH = BIG_LINE * head.length;
    out.push(mark(owner, view, 'orgchange-title', { x: left, y, width: wide, height: headH }, head.map((l, k) => label(l, left, y + BIG + BIG_LINE * k, BIG, ink, { 'font-weight': 700 })), head.join(' ')));
    y += headH + 8;
    const strip = { x: left, y, width: captionW, height: 28 };
    out.push(mark(owner, view, 'orgchange-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, TITLE, ink, { 'font-weight': 600 })], caption));
    y += 28 + 6;
    const lineOf = (id, lines, at, size, step, color, weight) => {
        out.push(mark(owner, view, id, { x: left, y: at, width: wide, height: step * lines.length }, lines.map((l, k) => label(l, left, at + size + step * k, size, color, weight ? { 'font-weight': weight } : undefined)), lines.join(' ')));
        return at + step * lines.length;
    };
    y = lineOf('orgchange-author', wrap("All values are the author's. The counts and the differences are worked out from them; nothing is scored.", wide, SMALL), y, SMALL, SMALL_LINE, slate);
    tables.forEach((t, ti) => {
        const ws = widths[ti], tw = tableW[ti];
        y += BLOCK_GAP;
        out.push(mark(owner, view, `orgchange-${t.id}-title`, { x: left, y, width: whole(t.title, TITLE), height: HEAD }, [label(t.title, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], t.title));
        y += HEAD + 6;
        const headLines = t.heads.map((h, c) => wrap(h, ws[c] - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        const hp = [];
        let cx = left;
        t.heads.forEach((h, c) => {
            hp.push(rounded({ x: cx, y, width: ws[c], height: hT }, soft, pale, 4, 1));
            headLines[c].forEach((l, k) => hp.push(t.centred[c] ? label(l, cx + ws[c] / 2, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }) : label(l, cx + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 })));
            cx += ws[c];
        });
        out.push(mark(owner, view, `orgchange-${t.id}-head`, { x: left, y, width: tw, height: hT }, hp, 'Columns: ' + t.heads.filter(Boolean).join(', ')));
        y += hT;
        t.rows.forEach((r, ri) => {
            const lines = r.cells.map((cell, c) => cell.texts.flatMap(s => wrap(s, ws[c] - 2 * CELL_PAD, TEXT))), h = Math.max(28, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            const p = [];
            let x0 = left;
            r.cells.forEach((cell, c) => {
                const st = cell.status ? fills[cell.status] : undefined, b = { x: x0, y, width: ws[c], height: h };
                p.push(rounded(b, st ? st[0] : r.heavy ? mid : white, st ? st[1] : r.heavy ? line_ : cell.unread ? line_ : pale, 4, r.heavy || st ? 1.5 : 1, cell.unread ? '4 3' : undefined));
                const n = lines[c].length, bold = cell.bold || r.heavy;
                lines[c].forEach((l, k) => p.push(t.centred[c] ? label(l, x0 + ws[c] / 2, y + h / 2 + 4 + LINE * (k - (n - 1) / 2), TEXT, ink, { 'text-anchor': 'middle', ...(bold ? { 'font-weight': 700 } : {}) }) : label(l, x0 + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, bold ? { 'font-weight': cell.bold && !r.heavy ? 600 : 700 } : undefined)));
                x0 += ws[c];
            });
            out.push(mark(owner, view, `orgchange-${t.id}-${ri}`, { x: left, y, width: tw, height: h }, p, `${r.name}: ` + r.cells.map((cell, c) => `${t.heads[c] || 'row'} ${cell.texts.join('; ')}`).join(', ')));
            y += h;
        });
        if (t.footnote.length)
            y = lineOf(`orgchange-${t.id}-note`, wrap(t.footnote[0], wide, SMALL), y + 8, SMALL, SMALL_LINE, slate);
        if (t.id === 'counts') {
            const fact = `Concerns with no linked intervention: ${unaddressed.length} of ${result.concerns.length}` + (unaddressed.length ? ` (${unaddressed.join('; ')})` : '');
            y = lineOf('orgchange-unaddressed', wrap(fact, wide, TEXT), y + 8, TEXT, LINE, ink, 700);
            y = lineOf('orgchange-unaddressed-note', wrap('This is a fact about what was written, not a verdict. A concern may have none linked because it is not acted on, or because nothing is written yet.', wide, SMALL), y + 4, SMALL, SMALL_LINE, slate);
        }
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
    section('Notes', 'orgchange-notes', [...result.notes]);
    section('Not drawn', 'orgchange-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=org-change.js.map