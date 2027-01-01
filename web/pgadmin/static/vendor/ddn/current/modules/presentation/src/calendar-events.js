import { CAL_LINES, CAL_WEEKDAY_NAMES, calCivil, calCount, calIso, computeCalendar } from '../../profiles/src/calevents.js';
import { themeInfo } from '../../defaults/src/index.js';
import { changed, graphLabelBounds, mark } from './graph-common.js';
import { box, label, metadata, oval, path, rounded } from './graph-glyphs.js';
import { monthLabel } from './month-names.js';
import { object, pathValue, refKey, titleOf } from './model.js';
/**
 * calendar.events@1 (catalogue C141): one month of a calendar that names things. A title (the month), a row of weekday names, a grid of week rows of seven day cells each 120 wide and 86 high with the day number; each entry is a chip (one day)
 * or a bar (several days, split at the end of each week row with a small chevron where it continues), coloured by kind (the palette of rendering-chart-common.md, section 5, in order of first appearance), with a mark for its status
 * (done a check, cancelled a struck title and a muted colour, active a filled dot, planned a hollow dot); four lines to a cell, the rest are "+k more"; a legend of the kinds and the marks used; a note line of the entries that are in
 * other months; and the lists of the entries (with every title in full) and of what is not drawn. The days, the pieces, the lanes and the checks come from computeCalendar (the rules are in CALENDAR-EVENTS-RULES.md). Every size is a fixed
 * constant or the label estimate (graphLabelBounds): the arithmetic is in rendering-calendar-events.md. Notes stand to the right. The id and the link of an entry are data: the link is written in the list of entries and the id is never drawn.
 */
export function calendarEvents(entries, all, frame, viewProperties, view) {
    void all;
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref);
    const x = (e) => object(metadata(e.definition.record, 'x_calevent'));
    const opt = (name) => pathValue(viewProperties, 'projection.options.' + name);
    const result = computeCalendar(objects.map(n => ({ key: key(n), title: x(n).title, elementTitle: n.definition.record.title, id: x(n).id, start: x(n).start, end: x(n).end, kind: x(n).kind, status: x(n).status, link: x(n).link })), { month: opt('month'), week_start: opt('week_start'), language: opt('language'), today: opt('today') });
    const CELL_W = 120, ROW_H = 86, HEAD_H = 24, DAY_TOP = 20, LINE_STEP = 16, CHIP_H = 14, GRID_W = 7 * CELL_W, TEXT = 11, LINE = 14;
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true;
    const ink = '#1e293b', pale = '#cbd5e1', white = '#ffffff', soft = '#f1f5f9', muted = dark ? '#16233a' : '#e5e7eb', mutedLine = '#94a3b8', slate = dark ? '#93a8c1' : '#475569', ring = dark ? '#80b3ff' : '#0077b6';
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
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    /** The colour of a kind lightened towards white: each channel is c + (255 - c) x 0.8, rounded; under a dark theme darkened instead, each channel c x 0.4, rounded. */
    const tint = (hex) => '#' + [1, 3, 5].map(i => { const c = parseInt(hex.slice(i, i + 2), 16); return Math.round(dark ? c * 0.4 : c + (255 - c) * 0.8).toString(16).padStart(2, '0'); }).join('');
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    let y = top;
    /** The longest start of a text that fits with three dots after it; the whole text when it fits; nothing when not even one character fits. */
    const cut = (text, avail) => {
        if (whole(text, TEXT) <= avail)
            return text;
        const chars = [...text];
        for (let k = chars.length - 1; k >= 1; k--) {
            const s = chars.slice(0, k).join('').trimEnd() + '...';
            if (whole(s, TEXT) <= avail)
                return s;
        }
        return '';
    };
    const month = result.month, monthText = month ? monthLabel(result.language, month.month, month.year) : '';
    if (!month) {
        const text = 'Nothing to show: no month is written and no entry has a date.';
        out.push(mark(owner, view, 'calendar-title', { x: left, y, width: whole(text, 14), height: 20 }, [label(text, left, y + 15, 14, ink, { 'font-weight': 600 })], text));
        y += 20;
    }
    else {
        out.push(mark(owner, view, 'calendar-title', { x: left, y, width: whole(monthText, 18), height: 24 }, [label(monthText, left, y + 18, 18, ink, { 'font-weight': 700 })], monthText));
        y += 36;
        // The weekday names.
        const headPrims = [];
        for (let c = 0; c < 7; c++) {
            const name = CAL_WEEKDAY_NAMES[(result.weekStart + c) % 7];
            headPrims.push(rounded({ x: left + c * CELL_W, y, width: CELL_W, height: HEAD_H }, soft, pale, 4, 1), label(name, left + c * CELL_W + 6, y + 16, 12, ink, { 'font-weight': 700 }));
        }
        out.push(mark(owner, view, 'calendar-weekdays', { x: left, y, width: GRID_W, height: HEAD_H }, headPrims, 'Weekdays: ' + CAL_WEEKDAY_NAMES.map((_, c) => CAL_WEEKDAY_NAMES[(result.weekStart + c) % 7]).join(', ')));
        y += HEAD_H;
        const kindOf = (e) => result.kinds[e.kind];
        const glyph = (m, gx, gy, size, colour, line = ink) => m === 'done' ? [path(`M${gx},${gy + size / 2}L${gx + size * .375},${gy + size * .875}L${gx + size},${gy + size * .125}`, 'none', colour, 1.5)]
            : m === 'active' ? [oval({ x: gx, y: gy, width: size, height: size }, colour, colour, 1)] : m === 'planned' ? [oval({ x: gx, y: gy, width: size, height: size }, white, colour, 1.5)]
                : m === 'other' ? [box({ x: gx, y: gy, width: size, height: size }, white, line, 1)] : [];
        result.rows.forEach((row, r) => {
            const rowTop = y, prims = [];
            for (let c = 0; c < 7; c++) {
                const day = row.first + c, inMonth = day >= result.first && day < result.first + result.days, cx = left + c * CELL_W;
                prims.push(box({ x: cx, y: rowTop, width: CELL_W, height: ROW_H }, inMonth ? white : soft, pale, 1));
                if (result.today === day && inMonth)
                    prims.push(oval({ x: cx + 3, y: rowTop + 2, width: 22, height: 18 }, 'none', ring, 1.5));
                prims.push(label(String(calCivil(day)[2]), cx + 7, rowTop + 15, 12, ink, inMonth ? {} : { opacity: .45 }));
            }
            out.push(mark(owner, view, `calendar-week-${r}`, { x: left, y: rowTop, width: GRID_W, height: ROW_H }, prims, 'Week of ' + calIso(row.first)));
            row.pieces.forEach((p, i) => {
                const e = result.entries[p.entry], k = kindOf(e), cancelled = e.mark === 'cancelled', colour = cancelled ? mutedLine : k.colour;
                const b = { x: left + p.c0 * CELL_W + 3, y: rowTop + DAY_TOP + LINE_STEP * p.lane, width: (p.c1 - p.c0 + 1) * CELL_W - 6, height: CHIP_H };
                const hasMark = e.mark !== '' && e.mark !== 'cancelled', textX = b.x + 7 + (hasMark ? 12 : 0), avail = b.width - (textX - b.x) - 4 - (p.contR ? 6 : 0), text = cut(e.title, avail);
                const ps = [rounded(b, cancelled ? muted : tint(k.colour), colour, 3, 1)];
                if (p.contL)
                    ps.push(path(`M${b.x + 4},${b.y + 3}L${b.x + 1},${b.y + 7}L${b.x + 4},${b.y + 11}`, 'none', colour, 1.5));
                if (p.contR)
                    ps.push(path(`M${b.x + b.width - 4},${b.y + 3}L${b.x + b.width - 1},${b.y + 7}L${b.x + b.width - 4},${b.y + 11}`, 'none', colour, 1.5));
                if (hasMark)
                    ps.push(...glyph(e.mark, b.x + 7, b.y + 3, 8, colour));
                if (text) {
                    ps.push(label(text, textX, b.y + 11, TEXT, ink, cancelled ? { opacity: .6 } : {}));
                    if (cancelled)
                        ps.push({ kind: 'path', d: `M${textX},${b.y + 7.5}L${textX + whole(text, TEXT) - 8},${b.y + 7.5}`, paint: { fill: 'none', stroke: slate, 'stroke-width': 1 } });
                }
                out.push(mark(owner, view, `calendar-piece-${r}-${i}`, b, ps, `${e.title}: ${e.startText} to ${e.lastText}`));
            });
            row.more.forEach((n, c) => {
                if (!n)
                    return;
                const text = `+${n} more`, b = { x: left + c * CELL_W + 3, y: rowTop + DAY_TOP + LINE_STEP * (CAL_LINES - 1), width: whole(text, TEXT), height: CHIP_H };
                out.push(mark(owner, view, `calendar-more-${r}-${c}`, b, [label(text, b.x + 4, b.y + 11, TEXT, ink, { opacity: .75 })], text));
            });
            y += ROW_H;
        });
        // The legend: the kinds and then the marks, wrapped at the width of the grid.
        if (result.kinds.length || result.marks.length) {
            y += 16;
            let lx = left, ly = y, lines = 1;
            const item = (id, name, prims) => {
                const w = 16 + whole(name, TEXT);
                if (lx > left && lx + w > left + GRID_W) {
                    lx = left;
                    ly += 20;
                    lines++;
                }
                out.push(mark(owner, view, id, { x: lx, y: ly, width: w, height: 12 }, [...prims(lx, ly), label(name, lx + 16, ly + 9, TEXT, ink)], name));
                lx += w + 16;
            };
            result.kinds.forEach((k, i) => item(`calendar-legend-kind-${i}`, k.name, (gx, gy) => [box({ x: gx, y: gy, width: 10, height: 10 }, k.colour, k.colour, 1)]));
            result.marks.forEach((m, i) => item(`calendar-legend-mark-${i}`, m.name, (gx, gy) => m.mark === 'cancelled' ? [box({ x: gx, y: gy, width: 10, height: 10 }, muted, mutedLine, 1), { kind: 'path', d: `M${gx},${gy + 5}L${gx + 10},${gy + 5}`, paint: { fill: 'none', stroke: slate, 'stroke-width': 1 } }] : glyph(m.mark, gx, gy, 10, slate, slate)));
            y = ly + 12;
        }
        if (result.outside) {
            y += 12;
            const text = `${calCount(result.outside)} outside ${monthText}`;
            out.push(mark(owner, view, 'calendar-outside', { x: left, y, width: whole(text, TEXT), height: LINE }, [label(text, left, y + 11, TEXT, ink)], text));
            y += LINE;
        }
    }
    const section = (id, title, lines) => {
        if (!lines.length)
            return;
        y += 16;
        const wrapped = lines.map(l => wrap(l, GRID_W - 24, TEXT)), h = 15 + 6 + wrapped.reduce((a, w) => a + LINE * w.length + 2, 0), p = [label(title, left, y + 15, 15, ink, { 'font-weight': 700 })];
        let ly = y + 15 + 6;
        wrapped.forEach(w => { w.forEach((l, k) => p.push(label(l, left + 12, ly + TEXT + LINE * k, TEXT, ink))); ly += LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: GRID_W, height: h }, p, title + ': ' + lines.join(' ')));
        y += h;
    };
    section('calendar-entries', 'Entries', result.entries.map(e => `${e.startText}${e.lastText === e.startText ? '' : ' to ' + e.lastText}: ${e.title}${e.kindName ? ', kind ' + e.kindName : ''}${e.statusName ? ', ' + e.statusName : ''}${e.link ? ', from ' + e.link : ''}`));
    section('calendar-notdrawn', 'Not drawn', result.notDrawn);
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + GRID_W + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
//# sourceMappingURL=calendar-events.js.map