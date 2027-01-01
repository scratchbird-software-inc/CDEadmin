import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, label, box, rounded, oval } from './graph-glyphs.js';
import { computeCapability, capabilityCaption, capabilityGapText, CAPABILITY_STATUSES } from '../../profiles/src/capability.js';
/** The sentence under the caption: every level and every gap in the picture is the author's. */
export const CAPABILITY_ASSESSMENT = "Author's assessment: the levels, the current and target levels and the gaps are as written by the author; nothing is scored or certified.";
/** The sentence under the table: how the two derived numbers are made. */
export const CAPABILITY_TABLE_RULE = 'Gap is the position of the target minus the position of the current level in the scale; the action counts are of the actions whose status is read.';
/**
 * capability.plan@1 (catalogue C120): one capability development plan. A caption strip (c capabilities, e evidence items, a actions) and the sentence "Author's assessment" stand on top. Under them one panel for each capability in the order
 * written, all of one width: a header (the title), the description, a strip of the levels of the scale (the cells from the current level to the target are shaded and a marker row says where the current level and the target stand), a line
 * that writes the current level, the target and the gap (the position of the target minus the position of the current level), then two columns of cards: the evidence, and the actions with a stripe and a fill of their status colour and their
 * status also written as text. Under the panels a table gives the gap, the evidence count and the counts of actions by status for each capability and for all of them, then the notes and the list of what is written but not drawn. The scale, the gaps,
 * the counts and the checks come from computeCapability (the rules are in CAPABILITY-PLAN-RULES.md); nothing is scored, ranked, certified or judged, and a gap that is zero or negative is drawn like any other number. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-capability-plan.md. Notes stand to the right.
 */
export function capabilityPlan(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), capsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeCapability(capsIn.map(c => { const x = object(metadata(c.definition.record, 'x_capability')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, current: x.current, target: x.target, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_capability')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, source: x.source, owner: x.owner, due: x.due, status: x.status, note: x.note, members: members(n) }; }), pathValue(viewProperties, 'projection.options.levels'));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, LEVEL_MIN = 96, COL_MIN = 220, CARD_GAP = 8, CARD_L = 12, CARD_R = 6, MARK_ROW = 22, ASSESS_WIDTH = 480;
    // The fills that no theme repairs (the status colours, the headers, the shaded cells and the heavy cells) have a light and a deep form; the theme repairs white, the two palest greys and the ink of text, but not the ink of a shape, so the two markers take their own light form.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc', brand = '#0077b6', dot = dark ? '#94a3b8' : ink, shade = dark ? '#1e3a5f' : '#dbeafe';
    const fills = dark ? { planned: ['#16233a', '#94a3b8'], 'in-progress': ['#1e3a5f', '#3b82f6'], done: ['#1a3d2b', '#16a34a'], dropped: ['#2e1f5b', '#7c3aed'] }
        : { planned: ['#e2e8f0', '#94a3b8'], 'in-progress': ['#dbeafe', '#3b82f6'], done: ['#dcfce7', '#16a34a'], dropped: ['#ede9fe', '#7c3aed'] };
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
    const owner = objects[0] ?? capsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, caps = result.capabilities, n = result.levels.length;
    const caption = capabilityCaption(caps.length, result.evidenceCount, result.actionCount), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'capability-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    const assessLines = wrap(CAPABILITY_ASSESSMENT, ASSESS_WIDTH - 2 * CELL_PAD, SMALL), assessB = { x: left, y: top + 34, width: ASSESS_WIDTH, height: SMALL_LINE * assessLines.length };
    out.push(mark(owner, view, 'capability-assessment', assessB, assessLines.map((l, k) => label(l, left, assessB.y + SMALL + SMALL_LINE * k, SMALL, slate)), CAPABILITY_ASSESSMENT));
    const y0 = top + 34 + assessB.height + BLOCK_GAP;
    let wide = Math.max(captionW, ASSESS_WIDTH, 360), yEnd = y0 - BLOCK_GAP;
    if (caps.length) {
        // The texts of the cards and of the line about the levels, and the widths they need.
        const evidenceText = (e) => ({ text: e.text || 'no text', source: 'Source: ' + (e.source || 'not written') });
        const actionText = (a) => ({ text: a.text || 'no text', owner: 'Owner: ' + (a.owner || 'not written'), due: 'Due: ' + (a.due || 'not written'), status: 'Status: ' + (a.status ? a.status : a.statusWritten ? a.statusWritten + ' (not read)' : 'not written') });
        const levelLine = (c) => {
            const word = (written, index) => written ? written + (n && index < 0 ? ' (not a level of the scale)' : '') : 'not written';
            return `Current: ${word(c.current, c.currentIndex)}. Target: ${word(c.target, c.targetIndex)}. ${capabilityGapText(c.gap, c.currentIndex, c.targetIndex)}.`;
        };
        const cardWords = [];
        for (const c of caps) {
            for (const e of c.evidence) {
                const t = evidenceText(e);
                cardWords.push(Math.max(widest(t.text, TEXT), widest(t.source, SMALL)));
            }
            for (const a of c.actions) {
                const t = actionText(a);
                cardWords.push(Math.max(widest(t.text, TEXT), widest(t.owner, SMALL), widest(t.due, SMALL), widest(t.status, SMALL)));
            }
        }
        const colW = Math.max(COL_MIN, ...cardWords.map(w => CARD_L + CARD_R + w)), textW = colW - CARD_L - CARD_R;
        const levelW = n ? Math.max(LEVEL_MIN, 2 * CELL_PAD + Math.max(...result.levels.map(l => widest(l, SMALL)))) : 0;
        const panelW = Math.max(2 * PAD + n * levelW, 2 * colW + 3 * PAD, ...caps.map(c => 2 * PAD + Math.max(widest(c.title || 'no title', TITLE), widest(c.note, SMALL), widest(levelLine(c), TEXT))));
        const textLimit = panelW - 2 * PAD;
        const levelLines = result.levels.map(l => wrap(l, levelW - 2 * CELL_PAD, SMALL)), stripH = n ? Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...levelLines.map(l => l.length))) : 0;
        let py = y0;
        caps.forEach((c, i) => {
            const px = left, titleLines = wrap(c.title || 'no title', textLimit, TITLE), hh = Math.max(32, 2 * CELL_PAD + TITLE_LINE * titleLines.length);
            const noteLines = c.note ? wrap(c.note, textLimit, SMALL) : [], lvLines = wrap(levelLine(c), textLimit, TEXT);
            const evCards = c.evidence.map(e => { const t = evidenceText(e), a = wrap(t.text, textW, TEXT), s = wrap(t.source, textW, SMALL); return { e, t, a, s, height: 2 * CELL_PAD + LINE * a.length + 4 + SMALL_LINE * s.length }; });
            const acCards = c.actions.map(a => { const t = actionText(a), b = wrap(t.text, textW, TEXT), o = wrap(t.owner, textW, SMALL), d = wrap(t.due, textW, SMALL), s = wrap(t.status, textW, SMALL); return { a, t, b, o, d, s, height: 2 * CELL_PAD + LINE * b.length + 4 + SMALL_LINE * (o.length + d.length + s.length) }; });
            const stack = (hs) => hs.length ? hs.reduce((a, b) => a + b, 0) + CARD_GAP * (hs.length - 1) : SMALL_LINE;
            const prims = [];
            let y = py;
            const frameB0 = y;
            y += hh + CARD_GAP;
            const headerB = { x: px, y: frameB0, width: panelW, height: hh };
            titleLines.forEach((l, k) => prims.push(label(l, px + PAD, frameB0 + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
            if (noteLines.length) {
                noteLines.forEach((l, k) => prims.push(label(l, px + PAD, y + SMALL + SMALL_LINE * k, SMALL, ink)));
                y += SMALL_LINE * noteLines.length + CARD_GAP;
            }
            if (n) {
                const lo = Math.min(...[c.currentIndex, c.targetIndex].filter(v => v >= 0), n), hi = Math.max(...[c.currentIndex, c.targetIndex].filter(v => v >= 0), -1);
                result.levels.forEach((name, k) => {
                    const cell = { x: px + PAD + k * levelW, y, width: levelW, height: stripH };
                    prims.push(rounded(cell, k >= lo && k <= hi ? shade : white, pale, 4, 1));
                    levelLines[k].forEach((l, m) => prims.push(label(l, cell.x + levelW / 2, y + CELL_PAD + SMALL + SMALL_LINE * m, SMALL, ink, { 'text-anchor': 'middle' })));
                });
                const rowY = y + stripH;
                if (c.currentIndex >= 0) {
                    const cx = px + PAD + c.currentIndex * levelW;
                    prims.push(oval({ x: cx + 8, y: rowY + 6, width: 10, height: 10 }, dot, dot, 1), label('Current', cx + 24, rowY + 15, SMALL, ink));
                }
                if (c.targetIndex >= 0) {
                    const cx = px + PAD + c.targetIndex * levelW;
                    prims.push(oval({ x: cx + 8, y: rowY + MARK_ROW + 6, width: 10, height: 10 }, white, dot, 2), label('Target', cx + 24, rowY + MARK_ROW + 15, SMALL, ink));
                }
                y += stripH + 2 * MARK_ROW + CARD_GAP;
            }
            lvLines.forEach((l, k) => prims.push(label(l, px + PAD, y + TEXT + LINE * k, TEXT, ink, { 'font-weight': 600 })));
            y += LINE * lvLines.length + CARD_GAP;
            const xE = px + PAD, xA = px + 2 * PAD + colW;
            prims.push(label('Evidence', xE, y + TEXT, TEXT, ink, { 'font-weight': 700 }), label('Actions', xA, y + TEXT, TEXT, ink, { 'font-weight': 700 }));
            y += HEAD + 6;
            const yCards = y, panelH = (yCards - py) + Math.max(stack(evCards.map(k => k.height)), stack(acCards.map(k => k.height))) + PAD;
            const panelB = { x: px, y: py, width: panelW, height: panelH };
            if (!evCards.length)
                prims.push(label('None written', xE, yCards + SMALL, SMALL, slate));
            if (!acCards.length)
                prims.push(label('None written', xA, yCards + SMALL, SMALL, slate));
            out.push(mark(owner, view, `capability-panel-${i}`, panelB, [rounded(panelB, faint, line_, 8, 1.5), rounded(headerB, mid, line_, 8, 1.5), ...prims], `Capability ${i + 1} of ${caps.length}: ${c.title || 'no title'}. ${levelLine(c)}`));
            let ey = yCards;
            evCards.forEach((k, m) => {
                const b = { x: xE, y: ey, width: colW, height: k.height }, p = [rounded(b, white, pale, 4, 1), box({ x: b.x, y: b.y + 1, width: 6, height: b.height - 2 }, brand, brand, 1)];
                let ty = b.y + CELL_PAD;
                k.a.forEach(l => { p.push(label(l, b.x + CARD_L, ty + TEXT, TEXT, ink, { 'font-weight': 700 })); ty += LINE; });
                ty += 4;
                k.s.forEach(l => { p.push(label(l, b.x + CARD_L, ty + SMALL, SMALL, ink)); ty += SMALL_LINE; });
                out.push(mark(owner, view, `capability-evidence-${i}-${m}`, b, p, `Evidence of ${c.title || 'no title'}: ${k.t.text}, ${k.t.source}`));
                ey += k.height + CARD_GAP;
            });
            let ay = yCards;
            acCards.forEach((k, m) => {
                const b = { x: xA, y: ay, width: colW, height: k.height }, status = fills[k.a.status] ?? [white, line_], p = [rounded(b, status[0], status[1], 4, 1.5, k.a.status ? undefined : '4 3'), box({ x: b.x, y: b.y + 1, width: 6, height: b.height - 2 }, status[1], status[1], 1)];
                let ty = b.y + CELL_PAD;
                k.b.forEach(l => { p.push(label(l, b.x + CARD_L, ty + TEXT, TEXT, ink, { 'font-weight': 700 })); ty += LINE; });
                ty += 4;
                [...k.o, ...k.d, ...k.s].forEach(l => { p.push(label(l, b.x + CARD_L, ty + SMALL, SMALL, ink)); ty += SMALL_LINE; });
                out.push(mark(owner, view, `capability-action-${i}-${m}`, b, p, `Action of ${c.title || 'no title'}: ${k.t.text}, ${k.t.owner}, ${k.t.due}, ${k.t.status}`));
                ay += k.height + CARD_GAP;
            });
            py += panelH + BLOCK_GAP;
        });
        // The table of counts: the gap, the evidence and the actions by status for each capability, and a last row for all of them.
        const yT = py - BLOCK_GAP + 24, heads = ['Gap', 'Evidence', ...CAPABILITY_STATUSES.map(String), 'Actions'];
        const rowsT = [...caps.map(c => ({ name: c.title || 'no title', cells: [c.gap === undefined ? '-' : String(c.gap), String(c.evidence.length), ...c.counts.map(String), String(c.total)], heavy: false })),
            { name: 'All capabilities', cells: ['-', String(result.evidenceCount), ...result.counts.map(String), String(result.total)], heavy: true }];
        const nameW = Math.max(120, 2 * CELL_PAD + Math.max(...rowsT.map(r => widest(r.name, TEXT)), widest('Capability', SMALL)));
        const nw = Math.max(56, 2 * CELL_PAD + Math.max(...heads.map(t => widest(t, SMALL)), ...rowsT.flatMap(r => r.cells.map(c => whole(c, TEXT))))), tw = nameW + nw * heads.length;
        const headLines = heads.map(t => wrap(t, nw - 2 * CELL_PAD, SMALL)), hT = Math.max(24, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(l => l.length)));
        const title = 'Gap, evidence and actions for each capability';
        out.push(mark(owner, view, 'capability-table-title', { x: left, y: yT, width: whole(title, TITLE), height: HEAD }, [label(title, left, yT + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        let y = yT + HEAD + 6;
        const hp = [rounded({ x: left, y, width: nameW, height: hT }, soft, pale, 4, 1), label('Capability', left + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        heads.forEach((t, c) => { const b = { x: left + nameW + nw * c, y, width: nw, height: hT }; hp.push(rounded(b, soft, pale, 4, 1)); headLines[c].forEach((l, k) => hp.push(label(l, b.x + nw / 2, y + CELL_PAD + SMALL + SMALL_LINE * k, SMALL, ink, { 'text-anchor': 'middle', 'font-weight': 700 }))); });
        out.push(mark(owner, view, 'capability-table-head', { x: left, y, width: tw, height: hT }, hp, 'Columns: Capability, ' + heads.join(', ')));
        y += hT;
        rowsT.forEach((r, ri) => {
            const lines = wrap(r.name, nameW - 2 * CELL_PAD, TEXT), h = Math.max(28, 2 * CELL_PAD + LINE * lines.length), p = [rounded({ x: left, y, width: nameW, height: h }, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1)];
            lines.forEach((l, k) => p.push(label(l, left + CELL_PAD, y + CELL_PAD + TEXT + LINE * k, TEXT, ink, { 'font-weight': r.heavy ? 700 : 600 })));
            r.cells.forEach((v, c) => { const b = { x: left + nameW + nw * c, y, width: nw, height: h }, strong = r.heavy || c === 0 || c === heads.length - 1; p.push(rounded(b, r.heavy ? mid : white, r.heavy ? line_ : pale, 4, r.heavy ? 1.5 : 1), label(v, b.x + nw / 2, y + h / 2 + 4, TEXT, ink, { 'text-anchor': 'middle', ...(strong ? { 'font-weight': 700 } : {}) })); });
            out.push(mark(owner, view, `capability-table-${ri}`, { x: left, y, width: tw, height: h }, p, `${r.name}: ` + heads.map((t, c) => `${t} ${r.cells[c]}`).join(', ')));
            y += h;
        });
        const ruleLines = wrap(CAPABILITY_TABLE_RULE, Math.max(tw, 360) - 2 * CELL_PAD, SMALL);
        out.push(mark(owner, view, 'capability-table-rule', { x: left, y: y + 8, width: Math.max(tw, 360), height: SMALL_LINE * ruleLines.length }, ruleLines.map((l, k) => label(l, left, y + 8 + SMALL + SMALL_LINE * k, SMALL, slate)), CAPABILITY_TABLE_RULE));
        yEnd = y + 8 + SMALL_LINE * ruleLines.length;
        wide = Math.max(wide, panelW, tw);
    }
    const bandText = wide - 2 * PAD;
    let y = yEnd;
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
    section('Notes', 'capability-notes', [...result.notes]);
    section('Not drawn', 'capability-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=capability-plan.js.map