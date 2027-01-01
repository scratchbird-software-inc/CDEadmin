import { computeTopicmap, topicmapCaption, TOPICMAP_HOW } from '../../profiles/src/topicmap.js';
import { themeInfo } from '../../defaults/src/index.js';
import { changed, endEntry, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, metadata, rounded } from './graph-glyphs.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * doc.topicmap@1 (catalogue C128): one topic map as a page of authored text. A caption strip (t topics, m maps, i includes, x cross-references) stands on top. Under it the outline of the root map: a heading, the sentence that says how the
 * numbers were computed, and one row for each line of the outline (the root, the maps and the topics shown in full with their number, id, body, "also in n maps" and cross-reference chips, then the reuse, cycle and limit lines), each indented
 * 24 for each level. Under the outline the list of cycles, two tables (the order of the includes in each map, and the reuse of each topic) and the lists of what the outline does not show, the notes and what is not counted. The outline, the
 * tables, the lists and the checks come from computeTopicmap (the rules are in TOPICMAP-RULES.md); the picture only follows the includes the author wrote and counts. It publishes, converts and runs nothing. Every number is a fixed constant
 * or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-topicmap.md. Notes stand to the right.
 */
export function topicmap(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const topicsIn = nodes.filter(n => n.definition.record.role === 'object'), mapsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const x = (e) => object(metadata(e.definition.record, 'x_topicmap'));
    const title = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const linkEnds = edges.map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const result = computeTopicmap(mapsIn.map(c => ({ key: key(c), title: title(c), kind: x(c).kind, id: x(c).id, note: x(c).note, members: members(c) })), topicsIn.map(n => ({ key: key(n), title: title(n), kind: x(n).kind, id: x(n).id, body: x(n).body, note: x(n).note, members: members(n) })), linkEnds.map(([e, a, b]) => ({ key: key(e), from: a ? key(a) : '', to: b ? key(b) : '', kind: x(e).kind, order: x(e).order, link: x(e).link, note: x(e).note })), { root: pathValue(viewProperties, 'projection.options.root') });
    const CELL_PAD = 6, TITLE = 13, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24, PAD = 12;
    const INDENT = 24, ROW_PAD = 8, TITLE_LINE = 16, ROW_GAP = 4, CHIP_PAD = 6, MIN_WIDE = 720;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', faint = '#f8fafc', chipFill = dark ? '#1e3a5f' : '#dbeafe', chipLine = '#3b82f6', cycleFill = dark ? '#4a1d1d' : '#fee2e2', cycleLine = '#dc2626';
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
    const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
    const out = [];
    const owner = topicsIn[0] ?? mapsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const caption = topicmapCaption(result.topics, result.maps, result.includes, result.xrefs), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'topicmap-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The texts of a line of the outline, and the width the outline needs: a word is never split, so a line is as wide as its widest word.
    const heading = result.outline.length ? `Outline of ${result.rootTitle}` : '';
    const lineTitle = (l) => l.kind === 'reuse' ? `${l.number} ${l.title}: reused, shown at ${l.first}` : l.kind === 'cycle' ? `${l.number} ${l.title}: a cycle, this map is already above on this path and is not followed` : l.kind === 'limit' ? l.title : l.number ? `${l.number} ${l.title}` : l.title;
    const alsoText = (l) => l.alsoIn > 0 ? `also in ${plural(l.alsoIn, 'map', 'maps')}` : '';
    const chipText = (c) => `${c.link || 'link text not written'}: ${c.target} (${c.where ? 'at ' + c.where : 'not in this map'})`;
    const full = (l) => l.kind === 'root' || l.kind === 'map' || l.kind === 'topic';
    let need = Math.max(MIN_WIDE, captionW, heading ? whole(heading, HEAD) : 0, widest(TOPICMAP_HOW, SMALL));
    for (const l of result.outline) {
        const ind = INDENT * l.depth, idW = l.id ? whole(l.id, SMALL) + 8 : 0;
        need = Math.max(need, ind + 2 * ROW_PAD + widest(lineTitle(l), full(l) ? TITLE : TEXT) + (full(l) ? idW : 0), ind + 2 * ROW_PAD + widest(l.body, TEXT), ...l.chips.map(c => ind + 2 * ROW_PAD + 2 * CHIP_PAD + 16 + widest(chipText(c), SMALL)));
    }
    // One table: as wide as its columns; a column is as wide as its widest text up to COL_MAX, and never narrower than its widest word.
    const columns = (headers, rows) => headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT))))));
    const ORDER_HEADERS = ['Map', 'Order', 'Included', 'Kind'], REUSE_HEADERS = ['Topic', 'Id', 'Maps', 'Used in'];
    const tables = [{ id: 'order', title: 'Order in each map', headers: ORDER_HEADERS, rows: result.orderRows }, { id: 'reuse', title: 'Reuse of topics', headers: REUSE_HEADERS, rows: result.reuseRows }].filter(t => t.rows.length);
    const tableWidest = Math.max(0, ...tables.map(t => columns(t.headers, t.rows).reduce((a, b) => a + b, 0)));
    const lists = [['Cycles', 'topicmap-cycles', result.cycles], ['Not in this outline', 'topicmap-unreached', result.unreached], ['Notes', 'topicmap-notes', result.notes], ['Not counted', 'topicmap-undrawn', result.notDrawn]];
    const listNeed = Math.max(0, ...lists.flatMap(([title_, , items]) => items.length ? [whole(title_, HEAD), ...items.map(t => widest(t, SMALL) + 2 * PAD)] : []));
    const wide = Math.max(need, tableWidest, listNeed), bandText = wide - 2 * PAD;
    let y = top + 28;
    // The outline.
    if (result.outline.length) {
        y += BLOCK_GAP;
        out.push(mark(owner, view, 'topicmap-outline-title', { x: left, y, width: Math.max(whole(heading, HEAD), 1), height: HEAD + 4 }, [label(heading, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], heading));
        y += HEAD + 6;
        const how = wrap(TOPICMAP_HOW, wide, SMALL), howH = SMALL_LINE * how.length;
        out.push(mark(owner, view, 'topicmap-outline-how', { x: left, y, width: wide, height: howH }, how.map((l, k) => label(l, left, y + SMALL + SMALL_LINE * k, SMALL, slate)), TOPICMAP_HOW));
        y += howH + 8;
        result.outline.forEach((l, i) => {
            const ind = INDENT * l.depth, bx = left + ind, width = wide - ind, p = [];
            const text = lineTitle(l);
            let h;
            if (!full(l)) {
                const lines = wrap(text, width - 2 * ROW_PAD, TEXT);
                h = 12 + LINE * lines.length;
                p.push(rounded({ x: bx, y, width, height: h }, l.kind === 'cycle' ? cycleFill : faint, l.kind === 'cycle' ? cycleLine : line_, 6, 1, l.kind === 'cycle' ? undefined : '4 3'), ...lines.map((t, k) => label(t, bx + ROW_PAD, y + 6 + TEXT + LINE * k, TEXT, ink)));
            }
            else {
                const idW = l.id ? whole(l.id, SMALL) + 8 : 0, tl = wrap(text, width - 2 * ROW_PAD - idW, TITLE);
                let c = y + ROW_PAD + TITLE_LINE * tl.length;
                const rows = tl.map((t, k) => label(t, bx + ROW_PAD, y + ROW_PAD + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 }));
                if (l.id)
                    rows.push(label(l.id, bx + width - ROW_PAD, y + ROW_PAD + TITLE, SMALL, slate, { 'text-anchor': 'end' }));
                const body = wrap(l.body, width - 2 * ROW_PAD, TEXT);
                body.forEach((t, k) => rows.push(label(t, bx + ROW_PAD, c + 2 + TEXT + LINE * k, TEXT, ink)));
                if (body.length)
                    c += 2 + LINE * body.length;
                const also = alsoText(l);
                if (also) {
                    rows.push(label(also, bx + ROW_PAD, c + 2 + SMALL, SMALL, slate));
                    c += 2 + SMALL_LINE;
                }
                const chipRects = [];
                for (const chip of l.chips) {
                    const t = chipText(chip), avail = width - 2 * ROW_PAD - 16, cl = wrap(t, avail - 2 * CHIP_PAD, SMALL), ch = 8 + SMALL_LINE * cl.length, cw = cl.length > 1 ? avail : Math.min(avail, whole(t, SMALL) + 2 * CHIP_PAD);
                    const cx = bx + ROW_PAD + 16, cy = c + 4;
                    chipRects.push(rounded({ x: cx, y: cy, width: cw, height: ch }, chipFill, chipLine, 9, 1), ...cl.map((s, k) => label(s, cx + CHIP_PAD, cy + 4 + SMALL + SMALL_LINE * k, SMALL, ink)));
                    c = cy + ch;
                }
                h = c - y + ROW_PAD;
                p.push(rounded({ x: bx, y, width, height: h }, l.kind === 'topic' ? white : soft, pale, 6, 1), ...rows, ...chipRects);
            }
            out.push(mark(owner, view, `topicmap-line-${i}`, { x: bx, y, width, height: h }, p, [text, l.body, alsoText(l), ...l.chips.map(chipText)].filter(Boolean).join('. ')));
            y += h + ROW_GAP;
        });
        y -= ROW_GAP;
    }
    // A section heading with its lines.
    const section = (title_, id, items) => {
        if (!items.length)
            return;
        y += BLOCK_GAP;
        const wrapped = items.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title_, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let ly = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + PAD, ly + SMALL + SMALL_LINE * k, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, title_ + ': ' + items.join(' ')));
        y += h;
    };
    // One table: a heading, a header row and the rows, each row an item as wide as the table.
    const table = (id, title_, headers, rows) => {
        y += BLOCK_GAP;
        const widths = columns(headers, rows), total = widths.reduce((a, b) => a + b, 0);
        out.push(mark(owner, view, `topicmap-${id}-title`, { x: left, y, width: Math.max(whole(title_, HEAD), 1), height: HEAD + 4 }, [label(title_, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], title_));
        y += HEAD + 6;
        const colX = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((hd, j) => wrap(hd, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `topicmap-${id}-head`, { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            out.push(mark(owner, view, `topicmap-${id}-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    section(lists[0][0], lists[0][1], lists[0][2]);
    for (const t of tables)
        table(t.id, t.title, t.headers, t.rows);
    for (const [title_, id, items] of lists.slice(1))
        section(title_, id, items);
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
//# sourceMappingURL=topicmap.js.map