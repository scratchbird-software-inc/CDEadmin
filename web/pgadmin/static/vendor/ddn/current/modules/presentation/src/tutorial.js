import { computeTutorial, tutorialCaption } from '../../profiles/src/tutorial.js';
import { changed, graphLabelBounds, mark, memberRecords } from './graph-common.js';
import { box, label, line, metadata, rounded } from './graph-glyphs.js';
import { object, refKey, titleOf } from './model.js';
/**
 * doc.tutorial@1 (catalogue C123): one tutorial as a page of authored text. A header (the title, the audience line, an optional note) and a caption strip (n steps, d with a diagram, m with no outcome) stand on top.
 * Under them come the step cards in the order of their order numbers: a numbered badge, the step title, the action ("Do"), the example state, the diagram as a chip and the expected outcome ("You should see"), joined
 * by short arrows. Under the cards come a table of the steps at a glance, the order check, a line saying how the counts were computed and what is not counted. Nothing is run, graded, tracked or certified, and a
 * diagram chip is only text: it is never opened. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-tutorial.md.
 */
export function docTutorial(entries, all, frame, viewProperties, view) {
    void viewProperties;
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), tutorialsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const text = (e) => typeof e.definition.record.title === 'string' ? e.definition.record.title : '';
    const result = computeTutorial(tutorialsIn.map(c => { const x = object(metadata(c.definition.record, 'x_tutorial')); return { key: key(c), title: text(c), kind: x.kind, audience: x.audience, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_tutorial')); return { key: key(n), title: text(n), kind: x.kind, order: x.order, action: x.action, state: x.state, diagram: x.diagram, outcome: x.outcome, note: x.note, members: members(n) }; }));
    const CARD_MIN = 560, BADGE = 32, TEXT_X = 56, RIGHT_PAD = 12, GAP = 14, PAD = 12, CELL_PAD = 6, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, COL_MIN = 64, COL_MAX = 240, ROW_MIN = 28, HEAD_ROW = 24;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', slate = '#64748b';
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
    const owner = tutorialsIn[0] ?? objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    const titleText = result.title || 'Untitled tutorial', audienceText = 'For: ' + (result.audience || 'not written'), noteText = result.note ? 'Note: ' + result.note : '';
    // The width of the cards: 560, or wide enough for the longest word of any text (a word is never split); the header is as wide as a card.
    const word1 = Math.max(0, ...result.cards.flatMap(c => [widest(c.title, 14), widest(c.action, TEXT), widest(c.state, TEXT), widest(c.outcome, TEXT), widest(c.note, TEXT), widest(c.diagram, SMALL), widest(c.orderNote, TEXT)]));
    const wordHead = result.hasTutorial ? Math.max(widest(titleText, 18), widest(audienceText, TEXT), widest(noteText, SMALL)) : 0;
    const CARD_W = Math.max(CARD_MIN, TEXT_X + RIGHT_PAD + 16 + word1, wordHead + 16), TW = CARD_W - TEXT_X - RIGHT_PAD, x0 = left + TEXT_X;
    let y = top;
    if (result.hasTutorial) {
        const tl = wrap(titleText, CARD_W, 18), al = wrap(audienceText, CARD_W, TEXT), nl = noteText ? wrap(noteText, CARD_W, SMALL) : [];
        const y1 = top + 24 * tl.length + 4, y2 = y1 + LINE * al.length + 4, h = 24 * tl.length + 4 + LINE * al.length + (nl.length ? 4 + SMALL_LINE * nl.length : 0);
        const prims = [...tl.map((l, k) => label(l, left, top + 18 + 24 * k, 18, ink, { 'font-weight': 700 })), ...al.map((l, k) => label(l, left, y1 + TEXT + LINE * k, TEXT, ink)), ...nl.map((l, k) => label(l, left, y2 + SMALL + SMALL_LINE * k, SMALL, slate))];
        out.push(mark(owner, view, 'tutorial-header', { x: left, y: top, width: CARD_W, height: h }, prims, [titleText, audienceText, noteText].filter(Boolean).join('. ')));
        y = top + h + 12;
    }
    const caption = tutorialCaption(result.stepCount, result.withDiagram, result.noOutcome), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y, width: captionW, height: 28 };
    out.push(mark(owner, view, 'tutorial-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    y += 28;
    // The cards.
    result.cards.forEach((card, k) => {
        y += k === 0 ? BLOCK_GAP : GAP;
        const inner = [];
        let cy = y + 10;
        inner.push(rounded({ x: left + PAD, y: y + 10, width: BADGE, height: BADGE }, '#e0f2fe', '#0284c7', 16, 1.5), label(card.badge, left + PAD + 16, y + 10 + 21, 14, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
        const tl = wrap(card.title, TW, 14);
        tl.forEach((l, j) => inner.push(label(l, x0, cy + 14 + 18 * j, 14, ink, { 'font-weight': 700 })));
        cy += 18 * tl.length + 4;
        const block = (name, body) => {
            inner.push(label(name, x0, cy + SMALL, SMALL, slate, { 'font-weight': 700 }));
            cy += SMALL_LINE;
            const ls = wrap(body, TW, TEXT);
            ls.forEach((l, j) => inner.push(label(l, x0, cy + TEXT + LINE * j, TEXT, ink)));
            cy += LINE * ls.length + 6;
        };
        block('Do', card.action || 'not written');
        if (card.state)
            block('Example state', card.state);
        if (card.orderNote)
            block('Order', card.orderNote);
        if (card.diagram) {
            inner.push(label('Diagram', x0, cy + SMALL, SMALL, slate, { 'font-weight': 700 }));
            cy += SMALL_LINE;
            const ls = wrap(card.diagram, TW - 16, SMALL), w = Math.max(...ls.map(l => whole(l, SMALL))) + 16, h = 10 + SMALL_LINE * ls.length;
            inner.push(rounded({ x: x0, y: cy, width: w, height: h }, '#e0f2fe', '#0284c7', 10, 1, card.diagramRead ? undefined : '4 3'));
            ls.forEach((l, j) => inner.push(label(l, x0 + 8, cy + 5 + SMALL + SMALL_LINE * j, SMALL, ink)));
            cy += h + 6;
        }
        inner.push(label('You should see', x0, cy + SMALL, SMALL, slate, { 'font-weight': 700 }));
        cy += SMALL_LINE;
        if (card.outcome) {
            const ls = wrap(card.outcome, TW - 12, TEXT), h = 12 + LINE * ls.length;
            inner.push(rounded({ x: x0, y: cy, width: TW, height: h }, '#f0fdf4', '#86efac', 4, 1));
            ls.forEach((l, j) => inner.push(label(l, x0 + 6, cy + 6 + TEXT + LINE * j, TEXT, ink)));
            cy += h + 6;
        }
        else {
            const h = 12 + LINE;
            inner.push(rounded({ x: x0, y: cy, width: TW, height: h }, white, '#b45309', 4, 1, '4 3'), label('no outcome', x0 + 6, cy + 6 + TEXT, TEXT, '#b45309'));
            cy += h + 6;
        }
        if (card.note)
            block('Note', card.note);
        const height = Math.max(BADGE + 20, cy - y), b = { x: left, y, width: CARD_W, height };
        out.push(mark(owner, view, 'tutorial-card-' + k, b, [rounded(b, white, pale, 8, 1), ...inner], `${card.badge}. ${card.title}: ${card.action}${card.outcome ? '. You should see: ' + card.outcome : ''}`));
        if (k < result.cards.length - 1)
            out.push(mark(owner, view, 'tutorial-link-' + k, { x: left + PAD + 15, y: y + height, width: 2, height: GAP }, [line([left + PAD + 16, y + height], [left + PAD + 16, y + height + GAP], slate, 2)], `From step ${card.badge} to the next step`));
        y += height;
    });
    // One table: a heading, a header row and the rows, each row an item as wide as the table. A column is as wide as its widest text up to COL_MAX, and never narrower than its widest word.
    let tableWidest = 0;
    const table = (id, title, headers, rows) => {
        if (!rows.length)
            return;
        y += BLOCK_GAP;
        const widths = headers.map((h, j) => Math.max(COL_MIN, 2 * CELL_PAD + Math.max(widest(h, SMALL), ...rows.map(r => widest(r[j], TEXT))), Math.min(COL_MAX, 2 * CELL_PAD + Math.max(whole(h, SMALL), ...rows.map(r => whole(r[j], TEXT)))))), total = widths.reduce((a, b) => a + b, 0);
        tableWidest = Math.max(tableWidest, total);
        out.push(mark(owner, view, `tutorial-${id}-title`, { x: left, y, width: Math.max(whole(title, HEAD), 1), height: HEAD + 4 }, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        const colX = (j) => left + widths.slice(0, j).reduce((a, b) => a + b, 0);
        const headLines = headers.map((h, j) => wrap(h, widths[j] - 2 * CELL_PAD, SMALL)), headH = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        out.push(mark(owner, view, `tutorial-${id}-head`, { x: left, y, width: total, height: headH }, headers.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: headH }, soft, pale, 4, 1),
            ...headLines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'font-weight': 700 }))]), 'Columns: ' + headers.join(', ')));
        y += headH;
        rows.forEach((r, i) => {
            const lines = r.map((t, j) => wrap(t, widths[j] - 2 * CELL_PAD, TEXT)), h = Math.max(ROW_MIN, 2 * CELL_PAD + LINE * Math.max(...lines.map(l => l.length)));
            out.push(mark(owner, view, `tutorial-${id}-row-${i}`, { x: left, y, width: total, height: h }, r.flatMap((_, j) => [rounded({ x: colX(j), y, width: widths[j], height: h }, white, pale, 4, 1),
                ...lines[j].map((l, k) => label(l, colX(j) + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink))]), r.filter(Boolean).join(', ')));
            y += h;
        });
    };
    table('steps', 'Steps at a glance', ['Order', 'Step', 'Diagram', 'Outcome'], result.cards.map(c => [c.badge, c.title, c.diagram ? (c.diagramRead ? c.diagram : `not read: ${c.diagram}`) : 'none', c.outcome ? 'written' : 'no outcome']));
    const wide = Math.max(CARD_W, tableWidest, captionW, 360), bandText = wide - 2 * PAD;
    // A section heading with its lines.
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
    section('Order check', 'tutorial-orders', result.orderLines);
    section('How this was computed', 'tutorial-computed', result.hasTutorial ? ['Counts of what is written: the steps are the objects inside the tutorial; a step has a diagram when its diagram text is one line of at most 120 characters, and no outcome when its outcome text is not written.',
        'The cards stand in the order of their order numbers; a step with no readable number follows them, in the order written. Examples are shown, never run: nothing here is run, graded or tracked, and a diagram is only text, never opened.'] : []);
    section('Not counted', 'tutorial-undrawn', result.notDrawn);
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
//# sourceMappingURL=tutorial.js.map