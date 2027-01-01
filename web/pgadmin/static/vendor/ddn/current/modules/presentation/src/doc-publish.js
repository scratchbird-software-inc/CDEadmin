import { computePublish, publishCaption, PUBLISH_RULE } from '../../profiles/src/doc-publish.js';
import { changed, endEntry, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, metadata, rounded } from './graph-glyphs.js';
import { object, refKey, titleOf } from './model.js';
/**
 * doc.publish@1 (catalogue C129): one conditional publication plan. A caption strip (t topics, p profiles, r references) stands on top. Under it two tables: the matrix of the topics by profile (the topic, whether it is
 * required, its For and Variant words, and for each profile a cell that says in or out with the words of the rule that decided it) and the table of the profiles (audiences, variants, policy, how many topics are in, how many
 * required topics are lost, how many references are unresolved). Then the sections: how this was computed, one block for each profile (its resolved topics, its lost required topics and its reference problems), the references,
 * the notes and what is not drawn. The matrix, the lists and the checks come from computePublish (the rules are in DOC-PUBLISH-RULES.md); the picture only states what was written and what follows from the one rule.
 * Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-doc-publish.md. Notes stand to the right.
 */
export function docPublish(entries, all, frame, viewProperties, view) {
    void viewProperties;
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), profilesIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const text = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const x = (e) => object(metadata(e.definition.record, 'x_publish'));
    const result = computePublish(profilesIn.map(c => { const v = x(c); return { key: key(c), title: text(c), kind: v.kind, audiences: v.audiences, variants: v.variants, policy: v.policy, note: v.note, members: members(c) }; }), objects.map(n => { const v = x(n); return { key: key(n), title: text(n), kind: v.kind, required: v.required, for: v.for, variant: v.variant, note: v.note, members: members(n) }; }), edges.flatMap(e => { const a = endEntry(e, 0, nodes, all), b = endEntry(e, 1, nodes, all), v = x(e); return a && b ? [{ key: key(e), from: key(a), to: key(b), kind: v.kind, note: v.note }] : []; }));
    const PAD = 12, CELL_PAD = 6, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15;
    const COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9';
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
    const owner = objects[0] ?? profilesIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const caption = publishCaption(result.topicCount, result.profileCount, result.refCount), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'publish-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = top + 28;
    // One table: a heading, a header row and the rows, each row an item as wide as the table. A column is as wide as its widest text up to COL_MAX, and never narrower than its widest word.
    let tableWidest = 0;
    const table = (id, title, headers, rows) => {
        if (!rows.length)
            return;
        y += BLOCK_GAP;
        const widths = headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), total = widths.reduce((a, b) => a + b, 0);
        tableWidest = Math.max(tableWidest, total);
        out.push(mark(owner, view, `publish-${id}-title`, { x: left, y, width: Math.max(whole(title, HEAD), 1), height: HEAD + 4 }, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        const cx = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `publish-${id}-head`, { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: cx(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, cx(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            out.push(mark(owner, view, `publish-${id}-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: cx(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, cx(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    table('matrix', 'Topics by profile', result.matrixHeaders, result.matrix);
    table('profiles', 'Profiles', result.profileHeaders, result.profileRows);
    const wide = Math.max(tableWidest, captionW, 360), bandText = wide - 2 * PAD;
    // A section heading with its lines (how this was computed, one block for each profile, the references, the notes, and what is not drawn).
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
    section('How this was computed', 'publish-rule', result.topicCount || result.profileCount ? PUBLISH_RULE : []);
    result.resolved.forEach((s, i) => section(s.title, `publish-profile-${i}`, s.lines));
    section('References', 'publish-references', result.references);
    section('Notes', 'publish-notes', result.notes);
    section('Not drawn', 'publish-undrawn', result.notDrawn);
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
//# sourceMappingURL=doc-publish.js.map