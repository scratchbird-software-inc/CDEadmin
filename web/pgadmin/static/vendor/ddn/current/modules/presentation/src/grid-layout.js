import { array, object, str, num } from './model.js';
import { finite, label } from './data-common.js';
import { wrapCell } from './table.js';
const ALIGN = ['left', 'center', 'right', 'justify'], VALIGN = ['top', 'middle', 'bottom'];
const COLOR = /^(transparent|#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|#[0-9a-fA-F]{8})$/;
export const AUTO_COLUMN = { mode: 'auto', value: 0, min: 48, max: 320, weight: 1 };
export const AUTO_ROW = { mode: 'auto', value: 0, min: 0, max: Infinity, weight: 1 };
class GridError extends Error {
}
const bad = (message) => { throw new GridError(message); };
const length = (value, what, s) => finite(value) && value >= 0 ? value * s : bad(`A grid ${what} must be a number from 0.`);
/** Section 5 of rendering-grid.md: the padding of a cell is a number (all four sides) or an object of `x`, `y`, `top`, `right`, `bottom`, `left`; a side that is not given takes `x` (left, right) or `y` (top, bottom), then the default. */
function padding(raw, base, s) {
    if (typeof raw === 'number') {
        const all = length(raw, 'padding', s);
        return { l: all, r: all, t: all, b: all };
    }
    const o = object(raw), pick = (key, along) => o[key] === undefined ? along : length(o[key], 'padding', s);
    const x = o.x === undefined ? base.x * s : length(o.x, 'padding', s), y = o.y === undefined ? base.y * s : length(o.y, 'padding', s);
    return { l: pick('left', x), r: pick('right', x), t: pick('top', y), b: pick('bottom', y) };
}
/** Section 5 of rendering-grid.md: a border has a `style` (`solid`, `dashed`, `dotted`, `none`) and a `dash` (the length drawn and the length left, which replace the dash of the style). */
function stroke(raw, s) {
    const style = raw.style === undefined ? 'solid' : ['solid', 'dashed', 'dotted', 'none'].includes(raw.style) ? raw.style : bad('A grid border style must be solid, dashed, dotted or none.');
    let dash = style === 'dashed' ? `${6 * s} ${3 * s}` : style === 'dotted' ? `${1 * s} ${3 * s}` : undefined;
    if (raw.dash !== undefined) {
        const d = raw.dash;
        if (!Array.isArray(d) || d.length !== 2 || !d.every(v => finite(v) && v >= 0) || d[0] + d[1] <= 0)
            bad('A grid border dash must be two numbers from 0, the length drawn and the length left.');
        dash = `${d[0] * s} ${d[1] * s}`;
    }
    return { ...(dash === undefined || style === 'none' ? {} : { dash }), none: style === 'none' };
}
const colour = (value) => typeof value === 'string' && COLOR.test(value) ? value : bad('A grid colour must be #rgb, #rrggbb, #rrggbbaa or transparent.');
const across = (value) => ALIGN.includes(value) ? value : bad('Alignment must be left, center, right or justify.');
const down = (value) => VALIGN.includes(value) ? value : bad('Vertical alignment must be top, middle or bottom.');
/** Read a size: a number (fixed), `auto`, `fill`, or `{mode, value, min, max, weight}`; `fallback` supplies what is not written. */
function size(raw, fallback, s) {
    if (raw === undefined)
        return fallback;
    if (typeof raw === 'number')
        return finite(raw) && raw > 0 ? { ...fallback, mode: 'fixed', value: raw * s } : bad('A grid size must be a positive number, auto, fill or an object.');
    if (raw === 'auto' || raw === 'fill')
        return raw === 'fill' ? { ...fallback, mode: raw, max: Infinity } : { ...fallback, mode: raw };
    if (typeof raw !== 'object' || raw === null || Array.isArray(raw))
        return bad('A grid size must be a positive number, auto, fill or an object.');
    const o = object(raw), mode = o.mode === undefined ? fallback.mode : o.mode;
    if (mode !== 'fixed' && mode !== 'auto' && mode !== 'fill')
        return bad('A grid size mode must be fixed, auto or fill.');
    const result = {
        mode, value: o.value === undefined ? fallback.value : length(o.value, 'size', s), min: o.min === undefined ? fallback.min : length(o.min, 'size', s), max: o.max === undefined ? (mode === 'fill' ? Infinity : fallback.max) : length(o.max, 'size', s),
        weight: o.weight === undefined ? fallback.weight : finite(o.weight) && o.weight > 0 ? o.weight : bad('A grid weight must be a positive number.'),
    };
    if (result.mode === 'fixed' && !(result.value > 0))
        return bad('A fixed grid size needs a positive value.');
    if (result.min > result.max)
        return bad('A grid size has its minimum above its maximum.');
    return result;
}
function font(raw, base) {
    if (raw === undefined)
        return base;
    const o = object(raw), result = { ...base };
    if (o.size !== undefined)
        result.size = finite(o.size) && o.size > 0 ? o.size : bad('A grid font size must be a positive number.');
    if (o.weight !== undefined)
        result.weight = finite(o.weight) && o.weight >= 100 && o.weight <= 900 ? o.weight : bad('A grid font weight must be 100 to 900.');
    if (o.color !== undefined)
        result.color = colour(o.color);
    if (o.family !== undefined)
        result.family = str(o.family);
    return result;
}
export function readGrid(raw, s, defaults) {
    try {
        return parse(raw, s, defaults);
    }
    catch (error) {
        if (error instanceof GridError)
            return error.message;
        throw error;
    }
}
function head(raw, base, defaults, s) {
    const o = object(raw), border = object(o.border), line = stroke(border, s);
    const result = { font: font(o.font, base), align: o.align === undefined ? defaults.align : across(o.align), valign: o.valign === undefined ? defaults.valign : down(o.valign), borderColor: border.color === undefined ? '#cbd5e1' : colour(border.color), borderWidth: border.width === undefined ? 1.5 : length(border.width, 'border width', 1), borderNone: line.none };
    if (line.dash !== undefined)
        result.borderDash = line.dash;
    if (o.background !== undefined)
        result.background = colour(o.background);
    return result;
}
function spans(c) {
    const out = {};
    for (const key of ['rowspan', 'colspan'])
        if (c[key] !== undefined)
            out[key] = typeof c[key] === 'number' && Number.isInteger(c[key]) && c[key] >= 1 ? c[key] : bad('A grid span must be a whole number from 1.');
    return out;
}
function parse(raw, s, defaults) {
    const o = object(raw), header = object(o.header), borders = object(o.borders), stripes = object(o.stripes);
    const columnWidth = size(o.column_width, defaults.colMin === undefined ? AUTO_COLUMN : { ...AUTO_COLUMN, min: defaults.colMin * s }, s), rowHeight = size(o.row_height, { ...AUTO_ROW, min: defaults.rowMin * s }, s);
    const width = o.width === undefined || o.width === 'auto' ? undefined : size(o.width, AUTO_ROW, s);
    const gap = typeof o.gap === 'number' ? { x: o.gap, y: o.gap } : object(o.gap), baseAlign = defaults.align ?? 'left', baseValign = defaults.valign ?? 'top';
    const align = o.align === undefined ? baseAlign : across(o.align), valign = o.valign === undefined ? baseValign : down(o.valign);
    const pad = typeof defaults.padding === 'number' ? { x: defaults.padding, y: defaults.padding } : defaults.padding, sides = padding(o.padding, pad, s), line = stroke(borders, s);
    const ordered = [], columns = new Map(), fields = new Map(), rows = new Map(), cells = new Map(), positional = new Map();
    for (const item of array(o.columns)) {
        const c = object(item), index = c.index, field = c.field;
        if (index === undefined && field === undefined)
            bad('A grid column needs an index or a field.');
        if (index !== undefined && (typeof index !== 'number' || !Number.isInteger(index) || index < 0 || columns.has(index)))
            bad('A grid column needs a distinct index from 0.');
        if (field !== undefined && (typeof field !== 'string' || !field || fields.has(field)))
            bad('A grid column needs a distinct field.');
        const entry = {};
        if (c.width !== undefined || c.min_width !== undefined || c.max_width !== undefined) {
            let sized = size(c.width, columnWidth, s);
            if (c.min_width !== undefined)
                sized = { ...sized, min: length(c.min_width, 'size', s) };
            if (c.max_width !== undefined)
                sized = { ...sized, max: length(c.max_width, 'size', s) };
            if (sized.min > sized.max)
                bad('A grid size has its minimum above its maximum.');
            entry.width = sized;
        }
        if (c.align !== undefined)
            entry.align = across(c.align);
        if (c.valign !== undefined)
            entry.valign = down(c.valign);
        if (typeof c.wrap === 'boolean')
            entry.wrap = c.wrap;
        if (c.background !== undefined)
            entry.background = colour(c.background);
        if (typeof c.title === 'string')
            entry.title = c.title;
        if (c.kind !== undefined)
            entry.kind = ['text', 'hierarchy', 'progress_ring', 'percent'].includes(c.kind) ? c.kind : bad('A grid column kind must be text, hierarchy, progress_ring or percent.');
        if (typeof field === 'string')
            entry.field = field;
        ordered.push(entry);
        if (index !== undefined)
            columns.set(index, entry);
        if (field !== undefined)
            fields.set(field, entry);
    }
    for (const item of array(o.rows)) {
        const r = object(item), index = r.index;
        if (typeof index !== 'number' || !Number.isInteger(index) || index < 0 || rows.has(index))
            bad('A grid row needs a distinct index from 0.');
        const entry = {};
        if (r.height !== undefined)
            entry.height = size(r.height, rowHeight, s);
        if (r.background !== undefined)
            entry.background = colour(r.background);
        rows.set(index, entry);
    }
    for (const item of array(o.cells)) {
        const c = object(item), id = str(c.id), place = typeof c.row === 'number' && typeof c.column === 'number' ? `${c.row}:${c.column}` : '';
        if (!id && !place)
            bad('A grid cell needs an id or a row and a column.');
        if (id && cells.has(id) || place && positional.has(place))
            bad('A grid cell needs a distinct id.');
        const entry = { ...spans(c) };
        if (c.align !== undefined)
            entry.align = across(c.align);
        if (c.valign !== undefined)
            entry.valign = down(c.valign);
        if (c.background !== undefined)
            entry.background = colour(c.background);
        if (c.color !== undefined)
            entry.color = colour(c.color);
        if (id)
            cells.set(id, entry);
        if (place)
            positional.set(place, entry);
    }
    const result = {
        width, maxWidth: o.max_width === undefined ? Infinity : length(o.max_width, 'width', s), columnWidth, rowHeight, wrap: o.wrap !== false, overflow: o.overflow === 'clip' ? 'clip' : 'ellipsis', maxLines: o.max_lines === undefined ? defaults.maxLines ?? Infinity : num(o.max_lines, Infinity),
        padL: sides.l, padR: sides.r, padT: sides.t, padB: sides.b, borderNone: line.none, lineHeight: o.line_height === undefined ? defaults.lineHeight : (finite(o.line_height) && o.line_height >= 1 && o.line_height <= 5 ? o.line_height : bad('A grid line height must be from 1 to 5 times the font size.')),
        gapX: (gap.x === undefined ? defaults.gap : length(gap.x, 'gap', 1)) * s, gapY: (gap.y === undefined ? defaults.gap : length(gap.y, 'gap', 1)) * s,
        font: font(o.font, {}), align, valign, alignSet: o.align !== undefined, valignSet: o.valign !== undefined, borderColor: borders.color === undefined ? defaults.borderColor ?? '#94a3b8' : colour(borders.color), borderWidth: borders.width === undefined ? defaults.borderWidth ?? 1 : length(borders.width, 'border width', 1),
        header: { ...head(header, defaults.headFont ?? { size: 14, weight: 700 }, { align: 'left', valign: 'top' }, s), height: size(header.height, AUTO_ROW, s), visible: header.visible !== false },
        rowHeader: head(o.row_header, defaults.rowHeaderFont ?? { size: 13, weight: 600 }, { align: 'left', valign: 'middle' }, s), rowHeaderWidth: size(object(o.row_header).width, columnWidth, s),
        columns, ordered, fields, rows, cells, positional,
    };
    if (line.dash !== undefined)
        result.borderDash = line.dash;
    if (o.hierarchy !== undefined) {
        const h = object(o.hierarchy);
        if (typeof h.parent !== 'string' || !h.parent)
            bad('A grid hierarchy needs the field that names the parent.');
        result.hierarchy = { parent: h.parent, indent: h.indent === undefined ? 16 : length(h.indent, 'indent', 1), marker: h.marker === 'none' ? 'none' : 'triangle', summary: h.summary !== false, collapsed: array(h.collapsed).map(String) };
    }
    if (stripes.even !== undefined)
        result.stripeEven = colour(stripes.even);
    if (stripes.odd !== undefined)
        result.stripeOdd = colour(stripes.odd);
    return result;
}
/**
 * Section 3 of rendering-grid.md: the width of every track. `specs[i]` is the size of track i, `target` the width the grid must have (a fixed `width`, or the available width
 * for `fill`) or undefined, `maxWidth` the widest the grid may be.
 */
export function trackWidths(specs, needs, gap, target, maxWidth) {
    const n = specs.length, width = new Array(n).fill(0), floor = new Array(n).fill(0), ceiling = new Array(n).fill(Infinity);
    // With no width to fill, a `fill` track is an `auto` one.
    const flexible = (i) => specs[i].mode === 'fill' && target !== undefined;
    for (let i = 0; i < n; i++) {
        const spec = specs[i], own = needs.filter(need => need.colspan === 1 && need.column === i), natural = Math.max(0, ...own.map(need => need.natural)), word = Math.max(0, ...own.map(need => need.word));
        if (spec.mode === 'fixed') {
            width[i] = spec.value;
            floor[i] = spec.value;
            ceiling[i] = spec.value;
        }
        else {
            floor[i] = Math.max(spec.min, word);
            ceiling[i] = Math.max(spec.max, floor[i]);
            width[i] = Math.max(floor[i], Math.min(natural, spec.max));
        }
    }
    // A panel across several tracks asks for the missing width to be shared equally among the tracks that can still grow.
    for (const need of [...needs].filter(n => n.colspan > 1).sort((a, b) => a.colspan - b.colspan)) {
        const tracks = Array.from({ length: need.colspan }, (_, k) => need.column + k), room = (i) => specs[i].mode === 'fixed' ? 0 : ceiling[i] - width[i], span = () => tracks.reduce((a, i) => a + width[i], 0) + gap * (need.colspan - 1);
        let missing = Math.min(need.natural, tracks.reduce((a, i) => a + (specs[i].mode === 'fixed' ? width[i] : ceiling[i]), 0) + gap * (need.colspan - 1)) - span();
        for (let pass = 0; pass < tracks.length && missing > 1e-9; pass++) {
            const open = tracks.filter(i => room(i) > 1e-9);
            if (!open.length)
                break;
            const share = missing / open.length;
            for (const i of open) {
                const grow = Math.min(share, room(i));
                width[i] += grow;
                missing -= grow;
            }
        }
        // The hard need (a word, a child view) is met even beyond the maximum.
        const hard = need.word - span(), free = tracks.filter(i => specs[i].mode !== 'fixed');
        if (hard > 1e-9 && free.length)
            for (const i of free) {
                width[i] += hard / free.length;
                ceiling[i] = Math.max(ceiling[i], width[i]);
            }
    }
    const total = () => width.reduce((a, b) => a + b, 0) + gap * Math.max(0, n - 1);
    // `fill` tracks share what the other tracks leave, by weight, each at least its floor (never a broken word) and at most its maximum.
    const fill = [...Array(n).keys()].filter(flexible);
    if (fill.length) {
        const others = [...Array(n).keys()].filter(i => !flexible(i)).reduce((a, i) => a + width[i], 0);
        let remaining = Math.max(0, Math.min(target, maxWidth) - gap * (n - 1) - others), open = [...fill];
        for (const i of fill)
            width[i] = floor[i];
        for (let again = true; again && open.length;) {
            again = false;
            const weights = open.reduce((a, i) => a + specs[i].weight, 0);
            for (const i of open) {
                const share = remaining * specs[i].weight / weights;
                if (share < floor[i] - 1e-9) {
                    remaining -= floor[i];
                    open = open.filter(j => j !== i);
                    again = true;
                    break;
                }
                if (share > ceiling[i] + 1e-9) {
                    width[i] = ceiling[i];
                    remaining -= ceiling[i];
                    open = open.filter(j => j !== i);
                    again = true;
                    break;
                }
            }
            if (!again) {
                const weights2 = open.reduce((a, i) => a + specs[i].weight, 0);
                for (const i of open)
                    width[i] = remaining * specs[i].weight / weights2;
            }
        }
    }
    const limit = Math.min(target ?? Infinity, maxWidth);
    if (total() > limit + 1e-9) {
        const excess = total() - limit, give = width.map((w, i) => specs[i].mode === 'fixed' || flexible(i) ? 0 : Math.max(0, w - floor[i])), room = give.reduce((a, b) => a + b, 0);
        if (room > 0) {
            const take = Math.min(excess, room);
            for (let i = 0; i < n; i++)
                width[i] -= give[i] / room * take;
        }
    }
    return width;
}
/** Cut a line to `width` with a closing ellipsis (or, with `keepEnd`, make sure it ends with one). */
export function ellipsize(scene, text, width, size, keepEnd = false, weight = 400) {
    const base = keepEnd ? text.replace(/\s*…$/, '') : text;
    if (!keepEnd && scene.measure(base, size, weight) <= width)
        return base;
    let cut = base;
    while (cut && scene.measure(cut.trimEnd() + '…', size, weight) > width)
        cut = cut.slice(0, -1);
    return cut.trimEnd() + '…';
}
/** One line of text in a box `x .. x + width`: left, centred, right or justified (the words spread so that the line fills the width; not the last line of a paragraph). */
export function alignedLine(scene, text, x, width, align, last, baseline, size, style = {}, weight = 400, make = label) {
    if (!text)
        return [];
    if (align === 'justify' && !last) {
        const words = text.split(' ').filter(Boolean), natural = scene.measure(text, size, weight);
        if (words.length > 1 && natural < width) {
            const space = scene.measure(' ', size, weight), spread = (width - words.reduce((n, w) => n + scene.measure(w, size, weight), 0)) / (words.length - 1);
            let cursor = x;
            return words.map(word => { const run = make(word, cursor, baseline, size, style); cursor += scene.measure(word, size, weight) + Math.max(space, spread); return run; });
        }
    }
    if (align === 'center')
        return [make(text, x + width / 2, baseline, size, { ...style, 'text-anchor': 'middle' })];
    if (align === 'right')
        return [make(text, x + width, baseline, size, { ...style, 'text-anchor': 'end' })];
    return [make(text, x, baseline, size, style)];
}
/** The lines of a text in a cell `width` wide (rendering-grid.md, section 4): wrapped, or one line cut with an ellipsis; at most `maxLines`. A line fits when it is no wider than the cell plus a thousandth. */
export function fitLines(scene, grid, text, space, size, weight = 400) {
    const width = space + .001, measure = (value) => scene.measure(value, size, weight);
    const body = grid.wrap ? text.split(/\r?\n/).flatMap(paragraph => paragraph ? wrapCell(paragraph, Math.max(1, width), measure, 500).lines : ['']) : text.split(/\r?\n/);
    const fitted = grid.wrap || grid.overflow === 'clip' ? body : body.map(line => ellipsize(scene, line, width, size, false, weight));
    if (fitted.length > grid.maxLines) {
        const kept = fitted.slice(0, grid.maxLines);
        kept[kept.length - 1] = ellipsize(scene, kept.at(-1) + ' …', width, size, true, weight);
        return kept;
    }
    return fitted;
}
const words = (text) => text.split(/\s+/).flatMap(word => word.split(/(?<=\/)/)).filter(Boolean);
/** The widest line of a text written on one line per paragraph, and its widest word. */
export function textNeeds(scene, text, size, weight) {
    return { natural: Math.max(0, ...text.split(/\r?\n/).map(line => scene.measure(line, size, weight))), word: Math.max(0, ...words(text).map(word => scene.measure(word, size, weight))) };
}
/** The stroke of the outline of a cell, and its paint (the width and the dash): `none` is no stroke. */
export const outlineColour = (grid) => grid.borderNone ? 'none' : grid.borderColor;
export const outlinePaint = (grid) => ({ 'stroke-width': grid.borderWidth, ...grid.borderDash === undefined ? {} : { 'stroke-dasharray': grid.borderDash } });
/** The paint of the rule under a heading (`header.border`). */
export const rulePaint = (head) => ({ 'stroke-width': head.borderWidth, ...head.borderDash === undefined ? {} : { 'stroke-dasharray': head.borderDash } });
/** Sections 3 and 5 of rendering-grid.md for a grid of cells: the width of every column and the height of every row, and the lines of every cell. */
export function layoutTable(scene, grid, spec) {
    const needs = spec.cells.map(cell => { const own = textNeeds(scene, cell.text, cell.size, cell.weight), wrap = cell.wrap ?? grid.wrap; return { column: cell.column, colspan: cell.colspan, natural: own.natural + (cell.indent ?? 0) + (spec.padL + spec.padR), word: (wrap ? own.word : own.natural) + (cell.indent ?? 0) + (spec.padL + spec.padR) }; });
    const widths = trackWidths(spec.specs, needs, spec.gapX, spec.target, grid.maxWidth);
    const lines = spec.cells.map(cell => {
        const wide = widths.slice(cell.column, cell.column + cell.colspan).reduce((a, b) => a + b, 0) + spec.gapX * (cell.colspan - 1);
        return fitLines(scene, cell.wrap === undefined ? grid : { ...grid, wrap: cell.wrap }, cell.text, wide - (spec.padL + spec.padR) - (cell.indent ?? 0), cell.size, cell.weight);
    });
    const heights = Array.from({ length: spec.rows }, (_, row) => { const size = spec.rowSpec(row); return size.mode === 'fixed' ? size.value : size.min; });
    const order = spec.cells.map((_, i) => i).sort((a, b) => spec.cells[a].rowspan - spec.cells[b].rowspan || a - b);
    for (const i of order) {
        const cell = spec.cells[i], covered = Array.from({ length: cell.rowspan }, (_, k) => cell.row + k), flexible = covered.filter(row => spec.rowSpec(row).mode !== 'fixed');
        const needed = Math.max(1, lines[i].length) * cell.lineHeight + (spec.padT + spec.padB), existing = covered.reduce((a, row) => a + heights[row], 0) + spec.gapY * (cell.rowspan - 1), extra = Math.max(0, needed - existing);
        if (flexible.length)
            for (const row of flexible)
                heights[row] += extra / flexible.length;
    }
    heights.forEach((height, row) => { const size = spec.rowSpec(row); if (size.mode === 'auto' && height > size.max)
        heights[row] = size.max; });
    const total = heights.reduce((a, b) => a + b, 0) + spec.gapY * Math.max(0, spec.rows - 1), flexibleRows = heights.map((_, row) => row).filter(row => spec.rowSpec(row).mode !== 'fixed');
    if ((spec.minHeight ?? 0) > total && flexibleRows.length)
        for (const row of flexibleRows)
            heights[row] += ((spec.minHeight ?? 0) - total) / flexibleRows.length;
    return { widths, heights, lines };
}
/** What belongs to the gantt chart alone: a column kind or a hierarchy (rendering-grid.md, section 14). */
export const ganttOnly = (grid) => grid.hierarchy !== undefined || grid.ordered.some(column => column.kind !== undefined);
export const GANTT_ONLY = 'A column kind and a hierarchy belong to timeline.gantt@1.';
//# sourceMappingURL=grid-layout.js.map