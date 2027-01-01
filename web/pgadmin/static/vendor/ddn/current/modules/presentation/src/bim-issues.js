import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, refKey, titleOf } from './model.js';
import { metadata, label, box, rounded } from './graph-glyphs.js';
import { computeBcf, bcfCaption, bcfDaysText, bcfHoldText } from '../../profiles/src/bcf.js';
/** The sentences under the caption: what the picture is and is not, and how the two derived values are made. */
export const BCF_STATEMENT = 'Issue record as written; no geometry is read, no clash is detected and no package is read or written. Created to due is the number of days from the date of created to the date of due; the comments of a topic are in the order of their time.';
/**
 * bim.issues@1 (catalogue C155): one issue record in the form of a BCF issue list. A caption strip (t topics, c comments, k components, v viewpoints, a attachments) and the sentence that says what the picture is and is not stand on top.
 * Under them the topics are grouped by the status the author wrote, one band for each status in the order of first appearance (the topics with no status last), each band a heading and cards of at most three in a row (the title, the priority,
 * type, assignee, creator, created, due, the days from created to due and the counts of what the topic holds). Then four tables (the comments of each topic in the order of their time, the referenced components with the number of topics that
 * name each, the viewpoints and the attachments), the report Unsupported content (every attachment marked supported no, with its reason) and the lists of notes and of what is not drawn. The counts, the order, the days and the checks come from
 * computeBcf (the rules are in BIM-ISSUES-RULES.md); nothing is read from a package, no geometry is read and nothing is judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the arithmetic is in rendering-bim-issues.md. Notes stand to the right.
 */
export function bimIssues(entries, all, frame, _viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), topicsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeBcf(topicsIn.map(c => { const x = object(metadata(c.definition.record, 'x_bcf')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, status: x.status, priority: x.priority, topicType: x.topic_type, assignedTo: x.assigned_to, due: x.due, creator: x.creator, created: x.created, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_bcf')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, author: x.author, at: x.at, ifcGuid: x.ifc_guid, snapshot: x.snapshot, note: x.note, file: x.file, supported: x.supported, reason: x.reason, members: members(n) }; }));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, CARD_GAP = 8, CARD_MIN = 220, PER_ROW = 3, COL_MIN = 56, COL_CAP = 360, STATEMENT_WIDTH = 480;
    // Every fill, outline and text colour here is repaired by the theme (the stripe is the brand colour in both); no colour carries a meaning.
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', faint = '#f8fafc', brand = '#0077b6';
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
    const owner = objects[0] ?? topicsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, topics = result.topics;
    const caption = bcfCaption(topics.length, result.commentCount, result.componentCount, result.viewpointCount, result.attachmentCount), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'bcf-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    const statementLines = wrap(BCF_STATEMENT, STATEMENT_WIDTH - 2 * CELL_PAD, SMALL), statementB = { x: left, y: top + 34, width: STATEMENT_WIDTH, height: SMALL_LINE * statementLines.length };
    out.push(mark(owner, view, 'bcf-statement', statementB, statementLines.map((l, k) => label(l, left, statementB.y + SMALL + SMALL_LINE * k, SMALL, slate)), BCF_STATEMENT));
    let wide = Math.max(captionW, STATEMENT_WIDTH, 360), y = top + 34 + statementB.height;
    if (topics.length) {
        // The cards: the parts of each card and the one width every card has.
        const parts = (t) => ({
            head: `T${t.no} ${t.title || 'no title'}`,
            rest: [`Priority: ${t.priority || 'not written'}`, `Type: ${t.topicType || 'not written'}`, `Assigned to: ${t.assignedTo || 'not written'}`, `Creator: ${t.creator || 'not written'}`, `Created: ${t.created || 'not written'}`, `Due: ${t.due || 'not written'}`, `Created to due: ${bcfDaysText(t.days)}`,
                bcfHoldText(t.comments.length, t.components.length, t.viewpoints.length, t.attachments.length)],
        });
        const shown = topics.filter(t => t.drawn), cardWords = shown.map(t => { const p = parts(t); return Math.max(widest(p.head, TEXT), ...p.rest.map(r => widest(r, SMALL))); });
        const cardW = Math.max(CARD_MIN, ...cardWords.map(w => 18 + w)), textW = cardW - 18;
        const cards = shown.map(t => { const p = parts(t), h = wrap(p.head, textW, TEXT), r = p.rest.map(l => wrap(l, textW, SMALL)); return { t, h, r, height: 12 + LINE * h.length + 4 + SMALL_LINE * r.reduce((a, l) => a + l.length, 0) }; });
        y += BLOCK_GAP;
        result.groups.forEach((g, gi) => {
            const heading = `${g.label || 'No status written'}: ${g.topics.length} ${g.topics.length === 1 ? 'topic' : 'topics'}`;
            out.push(mark(owner, view, `bcf-group-${gi}`, { x: left, y, width: whole(heading, TITLE), height: HEAD }, [label(heading, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], heading));
            let ry = y + HEAD + 6;
            for (let s = 0; s < g.topics.length; s += PER_ROW) {
                const row = g.topics.slice(s, s + PER_ROW).map(i => cards[i]), rowH = Math.max(...row.map(c => c.height));
                row.forEach((c, k) => {
                    const b = { x: left + k * (cardW + CARD_GAP), y: ry, width: cardW, height: rowH }, p = [rounded(b, white, pale, 4, 1), box({ x: b.x, y: b.y + 1, width: 6, height: b.height - 2 }, brand, brand, 1)];
                    let ty = b.y + CELL_PAD;
                    c.h.forEach(l => { p.push(label(l, b.x + 12, ty + TEXT, TEXT, ink, { 'font-weight': 700 })); ty += LINE; });
                    ty += 4;
                    c.r.flat().forEach(l => { p.push(label(l, b.x + 12, ty + SMALL, SMALL, ink)); ty += SMALL_LINE; });
                    out.push(mark(owner, view, `bcf-card-${c.t.no}`, b, p, `Topic ${c.t.no}: ${c.t.title || 'no title'}, status ${c.t.status || 'not written'}`));
                });
                ry += rowH + CARD_GAP;
            }
            y = ry - CARD_GAP;
            wide = Math.max(wide, Math.min(PER_ROW, g.topics.length) * cardW + (Math.min(PER_ROW, g.topics.length) - 1) * CARD_GAP);
            if (gi < result.groups.length - 1)
                y += BLOCK_GAP;
        });
        // The tables.
        const table = (id, title, heads, rows) => {
            const yT = y + 24;
            out.push(mark(owner, view, `bcf-${id}-title`, { x: left, y: yT, width: whole(title, TITLE), height: HEAD }, [label(title, left, yT + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
            let ty = yT + HEAD + 6;
            if (!rows.length) {
                out.push(mark(owner, view, `bcf-${id}-none`, { x: left, y: ty, width: whole('None written', SMALL), height: SMALL_LINE }, [label('None written', left, ty + SMALL, SMALL, slate)], 'None written'));
                y = ty + SMALL_LINE;
                return;
            }
            const widths = heads.map((h, c) => { const cells = rows.map(r => r[c]); return Math.max(COL_MIN, 12 + Math.max(widest(h, SMALL), ...cells.map(v => widest(v, TEXT))), Math.min(COL_CAP, 12 + Math.max(whole(h, SMALL), ...cells.map(v => whole(v, TEXT))))); });
            const xs = widths.map((_, c) => left + widths.slice(0, c).reduce((a, b) => a + b, 0)), tw = widths.reduce((a, b) => a + b, 0);
            const headLines = heads.map((h, c) => wrap(h, widths[c] - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
            const hp = [];
            heads.forEach((h, c) => { hp.push(rounded({ x: xs[c], y: ty, width: widths[c], height: hT }, soft, pale, 4, 1)); headLines[c].forEach((l, k) => hp.push(label(l, xs[c] + CELL_PAD, ty + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))); });
            out.push(mark(owner, view, `bcf-${id}-head`, { x: left, y: ty, width: tw, height: hT }, hp, 'Columns: ' + heads.join(', ')));
            ty += hT;
            rows.forEach((r, ri) => {
                const lines = r.map((v, c) => wrap(v, widths[c] - 2 * CELL_PAD, TEXT)), h = Math.max(28, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length))), p = [];
                r.forEach((_, c) => { p.push(rounded({ x: xs[c], y: ty, width: widths[c], height: h }, white, pale, 4, 1)); lines[c].forEach((l, k) => p.push(label(l, xs[c] + CELL_PAD, ty + CELL_PAD + TEXT + LINE * k, TEXT, ink, c === 0 ? { 'font-weight': 700 } : {}))); });
                out.push(mark(owner, view, `bcf-${id}-${ri}`, { x: left, y: ty, width: tw, height: h }, p, heads.map((hd, c) => `${hd} ${r[c]}`).join(', ')));
                ty += h;
            });
            y = ty;
            wide = Math.max(wide, tw);
        };
        table('thread', 'Comments by topic and time', ['Topic', 'Time', 'Author', 'Comment'], result.thread.map(r => [`T${r.no}`, r.comment.at || 'not written', r.comment.author || 'not written', r.comment.text || 'no text']));
        table('components', 'Referenced components', ['Topic', 'IFC GUID', 'Name', 'In topics'], result.componentRows.map(r => [`T${r.no}`, r.component.guid || 'not written', r.component.name || 'no name', r.component.guid ? String(r.component.topics) : '-']));
        table('viewpoints', 'Viewpoints', ['Topic', 'Viewpoint', 'Snapshot', 'Note'], result.viewpointRows.map(r => [`T${r.no}`, r.viewpoint.title, r.viewpoint.snapshot || 'not written', r.viewpoint.note]));
        table('attachments', 'Attachments', ['Topic', 'Attachment', 'File', 'Supported', 'Reason'], result.attachmentRows.map(r => [`T${r.no}`, r.attachment.title, r.attachment.file || 'not written', r.attachment.supported || (r.attachment.supportedWritten ? r.attachment.supportedWritten + ' (not read)' : 'not written'), r.attachment.reason]));
    }
    const bandText = wide - 2 * PAD;
    // A section heading with its lines (the report of unsupported content, and what is written but not drawn).
    const section = (title, id, lines) => {
        if (!lines.length)
            return;
        y += BLOCK_GAP + 8;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let ly = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, ly + SMALL + SMALL_LINE * k, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, title + ': ' + lines.join(' ')));
        y += h;
    };
    if (topics.length) {
        const u = result.unsupported;
        section('Unsupported content', 'bcf-unsupported', [`Marked supported no: ${u.length} of ${result.attachmentCount} ${result.attachmentCount === 1 ? 'attachment' : 'attachments'}.`, ...u.map(r => `T${r.no}, ${r.attachment.file || 'no file'}: ${r.attachment.reason || 'no reason written'}`)]);
    }
    section('Not drawn', 'bcf-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=bim-issues.js.map