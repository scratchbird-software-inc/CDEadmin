import { changed, mark, memberRecords, graphLabelBounds } from './graph-common.js';
import { object, pathValue, refKey, titleOf } from './model.js';
import { themeInfo } from '../../defaults/src/index.js';
import { metadata, line, label, box, path, polygon, rounded, oval } from './graph-glyphs.js';
import { computeHowto, howtoCaption } from '../../profiles/src/howto.js';
/**
 * doc.howto@1 (catalogue C124): one how-to document. A caption strip (p prerequisites, s steps, a alternatives) stands on top. Under it a goal banner, the prerequisite checklist (empty boxes: nothing is interactive), then the procedure:
 * numbered steps one under the other, joined by a spine of arrows, each a card with the action, an optional check line and an optional runbook chip (text that is never resolved). The alternatives of a step stand as side branches in a
 * second column to the right of the step they are used instead of, joined by a dashed arrow, each with its own short steps. Under the procedure a list of counts with its "how this was counted" line, the notes and what is written but not drawn.
 * The goal, the steps, the counts and the checks come from computeHowto (the rules are in DOC-HOWTO-RULES.md); nothing is run, ticked, graded or published. Every number is a fixed constant or the label estimate (graphLabelBounds),
 * so each program can compute the same picture: the arithmetic is in rendering-doc-howto.md. Notes stand to the right.
 */
export function docHowto(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), altsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeHowto(altsIn.map(c => { const x = object(metadata(c.definition.record, 'x_howto')); return { key: key(c), title: typeof c.definition.record.title === 'string' ? c.definition.record.title : '', kind: x.kind, step: x.step, useWhen: x.use_when, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_howto')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, order: x.order, check: x.check, runbook: x.runbook, note: x.note, members: members(n) }; }));
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, ROW_GAP = 24, CIRCLE = 28, NUM = 40, ALT_GAP = 48, STACK_GAP = 8, CHIP_H = 20, CHIP_PAD = 6, COL_MIN = 300, ALT_MIN = 240, ARROW = 10, ARROW_HALF = 4, BOX = 12;
    // The fills that no theme repairs (the goal banner, the number circles) have a light and a deep form; the theme repairs white and the two palest greys and the ink itself.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', slate = dark ? '#93a8c1' : '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', mid = dark ? '#16233a' : '#e2e8f0', faint = '#f8fafc';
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
    const owner = objects[0] ?? altsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, steps = result.steps, n = steps.length, goal = result.goal, prereqs = result.prerequisites;
    const caption = howtoCaption(prereqs.length, n, result.alternatives), captionW = whole(caption, 13) + 16;
    const strip = { x: left, y: top, width: captionW, height: 28 };
    out.push(mark(owner, view, 'howto-summary', strip, [rounded(strip, faint, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The texts of a step: the action, the check line and the runbook chip.
    const actionOf = (s) => s.action || 'no action written', checkOf = (s) => s.check ? 'Check: ' + s.check : '', chipOf = (s) => s.runbook ? 'Runbook: ' + s.runbook : '';
    const chipW = (t) => whole(t, SMALL) + 2 * CHIP_PAD;
    const goalText = goal?.text ?? 'no goal written';
    const drawGoal = !!goal || n > 0 || prereqs.length > 0;
    // One width for the main column: the widest of the goal, a prerequisite, a step.
    const need = [];
    if (drawGoal)
        need.push(2 * PAD + widest(goalText, TITLE));
    for (const p of prereqs)
        need.push(2 * PAD + 20 + widest(p.text, TEXT));
    for (const s of steps)
        need.push(NUM + 2 * PAD + Math.max(widest(actionOf(s), TEXT), widest(checkOf(s), SMALL), s.runbook ? chipW(chipOf(s)) : 0));
    const colW = Math.max(COL_MIN, ...need), cardW = colW - NUM, textW = cardW - 2 * PAD;
    const allAlts = steps.flatMap(s => s.alternatives);
    const altNeed = [];
    for (const a of allAlts) {
        altNeed.push(2 * PAD + widest(a.name || 'no name written', TEXT), 2 * PAD + widest('Use instead when: ' + (a.useWhen || 'not written'), SMALL), 2 * PAD + widest('no steps written', SMALL));
        for (const t of a.steps)
            altNeed.push(2 * PAD + Math.max(widest(`${t.order}. ${actionOf(t)}`, SMALL), widest(checkOf(t), SMALL), t.runbook ? chipW(chipOf(t)) : 0));
    }
    const altW = Math.max(ALT_MIN, ...altNeed), altTextW = altW - 2 * PAD, altX = left + colW + ALT_GAP;
    let y = top + 28 + BLOCK_GAP, yEnd = top + 28;
    const wide = Math.max(captionW, 360, allAlts.length ? colW + ALT_GAP + altW : colW);
    if (drawGoal) {
        const gl = wrap(goalText, colW - 2 * PAD, TITLE), h = 2 * CELL_PAD + SMALL_LINE + 4 + TITLE_LINE * gl.length, b = { x: left, y, width: colW, height: h };
        const prims = [rounded(b, mid, line_, 8, 1.5, goal ? undefined : '4 3'), label('Goal', left + PAD, y + CELL_PAD + SMALL, SMALL, slate, { 'font-weight': 700 })];
        gl.forEach((l, k) => prims.push(label(l, left + PAD, y + CELL_PAD + SMALL_LINE + 4 + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
        out.push(mark(owner, view, 'howto-goal', b, prims, 'Goal: ' + goalText));
        y += h;
        yEnd = y;
    }
    if (prereqs.length) {
        y += BLOCK_GAP;
        const title = 'Prerequisites';
        out.push(mark(owner, view, 'howto-prereq-title', { x: left, y, width: whole(title, TITLE), height: HEAD }, [label(title, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        prereqs.forEach((p, k) => {
            const ls = wrap(p.text, colW - 2 * PAD - 20, TEXT), h = 2 * 3 + LINE * ls.length, b = { x: left, y, width: colW, height: h };
            out.push(mark(owner, view, `howto-prereq-${k}`, b, [box({ x: left + PAD, y: y + 3, width: BOX, height: BOX }, white, slate, 1.5), ...ls.map((l, i) => label(l, left + PAD + 20, y + 3 + TEXT + LINE * i, TEXT, ink))], `Prerequisite ${k + 1}: ${p.text}`));
            y += h;
        });
        yEnd = y;
    }
    if (n) {
        y += BLOCK_GAP;
        const title = 'Procedure';
        out.push(mark(owner, view, 'howto-steps-title', { x: left, y, width: whole(title, TITLE), height: HEAD }, [label(title, left, y + HEAD - 2, TITLE, ink, { 'font-weight': 700 })], title));
        y += HEAD + 6;
        // The sizes of every step card and every alternative card, then the rows.
        const head = (tip, dir) => polygon([tip, [tip[0] - ARROW * dir[0] - ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] + ARROW_HALF * dir[0]], [tip[0] - ARROW * dir[0] + ARROW_HALF * dir[1], tip[1] - ARROW * dir[1] - ARROW_HALF * dir[0]]], slate, slate, 1);
        const cards = steps.map(s => { const a = wrap(actionOf(s), textW, TEXT), c = s.check ? wrap(checkOf(s), textW, SMALL) : [], chip = s.runbook ? chipOf(s) : ''; return { s, a, c, chip, height: Math.max(CIRCLE, 2 * CELL_PAD + LINE * a.length + (c.length ? 4 + SMALL_LINE * c.length : 0) + (chip ? 6 + CHIP_H : 0)) }; });
        const alts = steps.map(s => s.alternatives.map(a => {
            const nm = wrap(a.name || 'no name written', altTextW, TEXT), wh = wrap('Use instead when: ' + (a.useWhen || 'not written'), altTextW, SMALL);
            const ts = a.steps.map(t => { const sa = wrap(`${t.order}. ${actionOf(t)}`, altTextW, SMALL), sc = t.check ? wrap(checkOf(t), altTextW, SMALL) : [], chip = t.runbook ? chipOf(t) : ''; return { t, sa, sc, chip, height: SMALL_LINE * (sa.length + sc.length) + (chip ? 4 + CHIP_H : 0) }; });
            const body = ts.length ? ts.reduce((acc, k) => acc + k.height, 0) + 4 * (ts.length - 1) : SMALL_LINE;
            return { a, nm, wh, ts, height: 2 * CELL_PAD + LINE * nm.length + 2 + SMALL_LINE * wh.length + 4 + body };
        }));
        const stack = alts.map(as => as.length ? as.reduce((acc, k) => acc + k.height, 0) + STACK_GAP * (as.length - 1) : 0);
        const rowH = cards.map((c, i) => Math.max(c.height, stack[i])), rowTop = [];
        let ry = y;
        rowH.forEach((h, i) => { rowTop.push(ry); ry += h + ROW_GAP; });
        const cardX = left + NUM, cardRight = left + colW;
        steps.forEach((s, i) => {
            const t = rowTop[i], c = cards[i], b = { x: cardX, y: t, width: cardW, height: c.height }, prims = [rounded(b, white, pale, 6, 1.5)];
            let ty = t + CELL_PAD;
            c.a.forEach((l, k) => prims.push(label(l, cardX + PAD, ty + TEXT + LINE * k, TEXT, ink, { 'font-weight': 600 })));
            ty += LINE * c.a.length;
            if (c.c.length) {
                ty += 4;
                c.c.forEach((l, k) => prims.push(label(l, cardX + PAD, ty + SMALL + SMALL_LINE * k, SMALL, ink)));
                ty += SMALL_LINE * c.c.length;
            }
            if (c.chip) {
                ty += 6;
                const cb = { x: cardX + PAD, y: ty, width: chipW(c.chip), height: CHIP_H };
                prims.push(rounded(cb, soft, pale, 10, 1), label(c.chip, cb.x + CHIP_PAD, ty + SMALL + 3, SMALL, ink));
            }
            const circle = { x: left, y: t, width: CIRCLE, height: CIRCLE };
            out.push(mark(owner, view, `howto-number-${i}`, circle, [oval(circle, mid, line_, 1.5), label(String(s.order), left + CIRCLE / 2, t + CIRCLE / 2 + 4, TEXT, ink, { 'font-weight': 700, 'text-anchor': 'middle' })], `Step ${s.order}`));
            out.push(mark(owner, view, `howto-step-${i}`, b, prims, `Step ${s.order}: ${actionOf(s)}` + (s.check ? `; ${checkOf(s)}` : '') + (s.runbook ? `; ${chipOf(s)}` : '')));
        });
        steps.forEach((s, i) => {
            if (i === n - 1)
                return;
            const ya = rowTop[i] + CIRCLE, tip = rowTop[i + 1], cx = left + CIRCLE / 2;
            out.push(mark(owner, view, `howto-spine-${i}`, { x: cx - ARROW_HALF, y: ya, width: 2 * ARROW_HALF, height: tip - ya }, [line([cx, ya], [cx, tip - ARROW], slate, 1.5), head([cx, tip], [0, 1])], `From step ${s.order} to step ${steps[i + 1].order}`));
        });
        steps.forEach((s, i) => {
            let ay = rowTop[i];
            alts[i].forEach((k, j) => {
                const b = { x: altX, y: ay, width: altW, height: k.height }, prims = [rounded(b, faint, line_, 6, 1.5)];
                let ty = ay + CELL_PAD;
                k.nm.forEach((l, q) => prims.push(label(l, altX + PAD, ty + TEXT + LINE * q, TEXT, ink, { 'font-weight': 700 })));
                ty += LINE * k.nm.length + 2;
                k.wh.forEach((l, q) => prims.push(label(l, altX + PAD, ty + SMALL + SMALL_LINE * q, SMALL, ink)));
                ty += SMALL_LINE * k.wh.length + 4;
                if (!k.ts.length)
                    prims.push(label('no steps written', altX + PAD, ty + SMALL, SMALL, slate));
                k.ts.forEach(q => {
                    q.sa.forEach((l, r) => prims.push(label(l, altX + PAD, ty + SMALL + SMALL_LINE * r, SMALL, ink)));
                    ty += SMALL_LINE * q.sa.length;
                    q.sc.forEach((l, r) => prims.push(label(l, altX + PAD, ty + SMALL + SMALL_LINE * r, SMALL, ink)));
                    ty += SMALL_LINE * q.sc.length;
                    if (q.chip) {
                        ty += 4;
                        const cb = { x: altX + PAD, y: ty, width: chipW(q.chip), height: CHIP_H };
                        prims.push(rounded(cb, soft, pale, 10, 1), label(q.chip, cb.x + CHIP_PAD, ty + SMALL + 3, SMALL, ink));
                        ty += CHIP_H;
                    }
                    ty += 4;
                });
                out.push(mark(owner, view, `howto-alt-${i}-${j}`, b, prims, `Alternative to step ${s.order}: ${k.a.name || 'no name written'}; Use instead when: ${k.a.useWhen || 'not written'}` + (k.ts.length ? '; steps: ' + k.ts.map(q => `${q.t.order}. ${actionOf(q.t)}`).join('; ') : '')));
                const sy = rowTop[i] + CIRCLE / 2, ey = ay + CIRCLE / 2, mx = cardRight + ALT_GAP / 2;
                out.push(mark(owner, view, `howto-branch-${i}-${j}`, { x: cardRight, y: Math.min(sy, ey) - 5, width: ALT_GAP, height: Math.abs(ey - sy) + 10 }, [path(`M${cardRight},${sy}H${mx}V${ey}H${altX - ARROW}`, 'none', slate, 1.5, '4 3'), head([altX, ey], [1, 0])], `Alternative to step ${s.order}: ${k.a.name || 'no name written'}`));
                ay += k.height + STACK_GAP;
            });
        });
        y = rowTop[n - 1] + rowH[n - 1];
        yEnd = y;
    }
    const bandText = wide - 2 * PAD;
    y = yEnd;
    // A section heading with its lines (counts, notes, and what is written but not drawn).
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
    if (n)
        section('Counts', 'howto-counts', [`Steps with a check: ${result.withCheck} of ${n}`, `Steps with a runbook reference: ${result.withRunbook} of ${n}`, `Steps with an alternative: ${result.withAlternative} of ${n}`, `Alternative steps: ${result.alternativeSteps}`,
            'How this was counted: each number counts what is written here; a step has an alternative when an alternative names its number. Nothing is run, ticked or graded.']);
    section('Notes', 'howto-notes', [...result.notes]);
    section('Not drawn', 'howto-undrawn', [...result.notDrawn]);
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
//# sourceMappingURL=howto.js.map