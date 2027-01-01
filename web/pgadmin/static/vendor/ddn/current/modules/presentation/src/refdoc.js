import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, label, box, rounded } from './graph-glyphs.js';
import { computeRefdoc, refdocCaption } from '../../profiles/src/refdoc.js';
/**
 * doc.reference@1 (catalogue C125): one reference sheet. A caption strip (s sections, e entries, order) stands on top. Under it a contents table counts the entries of each section (and the ones with no definition and the repeated names),
 * then one sheet for each section in the order written: a heading band with the section title and its count, a heading row and one row for each entry with the cells Name, Type, Definition, Default, Constraint and Since, the same column
 * widths in every sheet. Under the sheets a line says how the numbers were computed, then the list of notes and the list of what is written but not drawn. The sections, the entries, the selection (the include option), the order (the order
 * option) and the checks come from computeRefdoc (the rules are in DOC-REFERENCE-RULES.md); nothing is read from a schema and nothing is judged. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can
 * compute the same picture: the arithmetic is in rendering-doc-reference.md. Notes stand to the right.
 */
export function docReference(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), sectionsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeRefdoc(sectionsIn.map(c => { const x = object(metadata(c.definition.record, 'x_refdoc')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_refdoc')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, type: x.type, definition: x.definition, default: x.default, constraint: x.constraint, since: x.since, note: x.note, members: members(n) }; }), { include: pathValue(viewProperties, 'projection.options.include'), order: pathValue(viewProperties, 'projection.options.order') });
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, ROW_MIN = 28;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc', flag = dark ? '#5b1f1f' : '#fee2e2';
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
    const owner = objects[0] ?? sectionsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, sections = result.sections, n = sections.length;
    const caption = refdocCaption(n, result.shown, result.read, result.selected, result.order), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'refdoc-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    const y0 = top + 28 + BLOCK_GAP;
    let wide = Math.max(captionW, 360), yEnd = y0 - BLOCK_GAP + 28;
    const titleOf_ = (s) => s.title || 'no title';
    if (n) {
        // The text of the cells of an entry: what is written, or the words that say what is not written.
        const cells = (e) => [e.name || 'no name', e.type || 'no type', e.definition || 'no definition', e.default, e.constraint, e.since];
        const flagged = (e) => [!e.name || e.duplicate, !e.type, !e.definition, false, false, false];
        const MARKER = 'duplicate name', HEADS = ['Name', 'Type', 'Definition', 'Default', 'Constraint', 'Since'], MINS = [110, 72, 260, 72, 140, 64];
        const shownEntries = sections.flatMap(s => s.entries);
        const widths = HEADS.map((h, c) => Math.max(MINS[c], 2 * CELL_PAD + Math.max(widest(h, SMALL), ...shownEntries.map(e => widest(cells(e)[c], TEXT)), ...(c === 0 && shownEntries.some(e => e.duplicate) ? [widest(MARKER, SMALL)] : []))));
        const tw = widths.reduce((a, b) => a + b, 0), xs = widths.map((_, c) => left + widths.slice(0, c).reduce((a, b) => a + b, 0));
        // The contents table.
        const sel = result.selected, cText = (k, t) => sel ? `${k} of ${t}` : String(k);
        const cHeads = ['Entries', 'No definition', 'Duplicate names'];
        const cRows = [...sections.map(s => ({ name: titleOf_(s), cells: [cText(s.entries.length, s.total), String(s.noDefinition), String(s.duplicates)], heavy: false })), { name: 'All sections', cells: [cText(result.shown, result.read), String(result.noDefinition), String(result.duplicates)], heavy: true }];
        const cNameW = Math.max(120, 2 * CELL_PAD + Math.max(...cRows.map(r => widest(r.name, TEXT)), widest('Section', SMALL)));
        const cw = Math.max(72, 2 * CELL_PAD + Math.max(...cHeads.map(t => widest(t, SMALL)), ...cRows.flatMap(r => r.cells.map(c => whole(c, TEXT))))), tcw = cNameW + 3 * cw;
        const cHeadLines = cHeads.map(t => wrap(t, cw - 2 * CELL_PAD, SMALL)), hC = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...cHeadLines.map(l => l.length)));
        const ctitle = 'Contents';
        out.push(mark(owner, view, 'refdoc-contents-title', { x: left, y: y0, width: whole(ctitle, TITLE), height: HEAD }, [label(ctitle, left, y0 + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], ctitle));
        let y = y0 + HEAD + 6;
        const hp = [rounded({ x: left, y, width: cNameW, height: hC }, soft, pale, 4, 1), label('Section', left + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        cHeads.forEach((t, c) => { const b = { x: left + cNameW + cw * c, y, width: cw, height: hC }; hp.push(rounded(b, soft, pale, 4, 1)); cHeadLines[c].forEach((l, k) => hp.push(label(l, b.x + cw / 2, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }))); });
        out.push(mark(owner, view, 'refdoc-contents-head', { x: left, y, width: tcw, height: hC }, hp, 'Columns: Section, ' + cHeads.join(', ')));
        y += hC;
        cRows.forEach((r, ri) => {
            const lines = wrap(r.name, cNameW - 2 * CELL_PAD, TEXT), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * lines.length), p = [rounded({ x: left, y, width: cNameW, height: h }, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1)];
            lines.forEach((l, k) => p.push(label(l, left + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, { 'font-weight': r.heavy ? 700 : 600 })));
            r.cells.forEach((v, c) => { const b = { x: left + cNameW + cw * c, y, width: cw, height: h }; p.push(rounded(b, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1), label(v, b.x + cw / 2, y + h / 2 + 4, TEXT, ink, { 'text-anchor': 'middle', ...(r.heavy ? { 'font-weight': 700 } : {}) })); });
            out.push(mark(owner, view, `refdoc-contents-${ri}`, { x: left, y, width: tcw, height: h }, p, `${r.name}: ` + cHeads.map((t, c) => `${t} ${r.cells[c]}`).join(', ')));
            y += h;
        });
        // The sheets, one for each section.
        y += 24;
        sections.forEach((s, si) => {
            if (si)
                y += BLOCK_GAP;
            const tl = wrap(titleOf_(s), tw - 2 * PAD, TITLE), bandH = 2 * CELL_PAD + TITLE_LINE * tl.length + SMALL_LINE;
            const countText = sel ? `${s.entries.length} of ${s.total} entries selected` : `${s.entries.length} ${s.entries.length === 1 ? 'entry' : 'entries'}`;
            const bp = [rounded({ x: left, y, width: tw, height: bandH }, mid, line_, 4, 1.5)];
            tl.forEach((l, k) => bp.push(label(l, left + PAD, y + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
            bp.push(label(countText, left + PAD, y + CELL_PAD + TITLE_LINE * tl.length + SMALL, SMALL, ink));
            out.push(mark(owner, view, `refdoc-sheet-${si}`, { x: left, y, width: tw, height: bandH }, bp, `Section ${si + 1} of ${n}: ${titleOf_(s)}, ${countText}`));
            y += bandH;
            const hRow = [];
            HEADS.forEach((t, c) => { hRow.push(rounded({ x: xs[c], y, width: widths[c], height: 24 }, soft, pale, 4, 1), label(t, xs[c] + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })); });
            out.push(mark(owner, view, `refdoc-sheet-head-${si}`, { x: left, y, width: tw, height: 24 }, hRow, 'Columns: ' + HEADS.join(', ')));
            y += 24;
            if (!s.entries.length) {
                const t = s.total ? 'no entry selected' : 'no entry';
                out.push(mark(owner, view, `refdoc-sheet-empty-${si}`, { x: left, y, width: tw, height: ROW_MIN }, [rounded({ x: left, y, width: tw, height: ROW_MIN }, white, pale, 4, 1), label(t, left + CELL_PAD, y + CELL_PAD + TEXT, TEXT, ink)], `${titleOf_(s)}: ${t}`));
                y += ROW_MIN;
                return;
            }
            s.entries.forEach((e, ei) => {
                const texts = cells(e), fl = flagged(e), lines = texts.map((t, c) => wrap(t, widths[c] - 2 * CELL_PAD, TEXT)), marker = e.duplicate ? wrap(MARKER, widths[0] - 2 * CELL_PAD, SMALL) : [];
                const h = Math.max(ROW_MIN, 2 * CELL_PAD + Math.max(...lines.map((l, c) => LINE * l.length + (c === 0 ? SMALL_LINE * marker.length : 0))));
                const p = [];
                texts.forEach((_, c) => {
                    p.push(rounded({ x: xs[c], y, width: widths[c], height: h }, fl[c] ? flag : white, pale, 4, 1));
                    lines[c].forEach((l, k) => p.push(label(l, xs[c] + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, c === 0 ? { 'font-weight': 700 } : {})));
                    if (c === 0)
                        marker.forEach((l, k) => p.push(label(l, xs[0] + CELL_PAD, y + CELL_PAD + LINE * lines[0].length + SMALL + SMALL_LINE * k, SMALL, ink)));
                });
                out.push(mark(owner, view, `refdoc-entry-${si}-${ei}`, { x: left, y, width: tw, height: h }, p, `Entry ${e.name || 'no name'} of ${titleOf_(s)}: ` + HEADS.map((t, c) => `${t} ${texts[c] || 'not written'}`).join(', ') + (e.duplicate ? ', duplicate name' : '')));
                y += h;
            });
        });
        yEnd = y;
        wide = Math.max(wide, tw, tcw);
    }
    const bandText = wide - 2 * PAD;
    let y = yEnd;
    const how = 'How this was computed: entries are counted as written; a name is a duplicate when an earlier entry of the same section has the same name ignoring capital letters and extra spaces. Nothing is read from a schema or a program, and nothing here says that an entry is right or complete.'
        + (result.selected ? ' Selected entries are those whose name is in the include option, ignoring capital letters and extra spaces; the others are not drawn.' : '')
        + (result.order === 'alphabetical' ? ' Alphabetical order compares the names ignoring capital letters, character by character; entries with the same name stay in the order written.' : '');
    {
        y += BLOCK_GAP;
        const hl = wrap(how, bandText, SMALL);
        out.push(mark(owner, view, 'refdoc-how', { x: left, y, width: wide, height: SMALL_LINE * hl.length }, hl.map((l, k) => label(l, left + PAD, y + SMALL + SMALL_LINE * k, SMALL, ink)), how));
        y += SMALL_LINE * hl.length;
    }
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
    section('Notes', 'refdoc-notes', [...result.notes]);
    section('Not drawn', 'refdoc-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=refdoc.js.map