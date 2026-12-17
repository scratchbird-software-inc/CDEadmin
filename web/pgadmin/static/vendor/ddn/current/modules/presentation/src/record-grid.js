import { str, num, pathValue } from './model.js';
import { readGrid, outlineColour, layoutTable, alignedLine, ganttOnly, GANTT_ONLY } from './grid-layout.js';
const legacyAlign = (code) => ({ align: code[0] === 'r' ? 'right' : code[0] === 'c' ? 'center' : 'left', valign: code[1] === 'b' ? 'bottom' : code[1] === 'm' ? 'middle' : 'top' });
/**
 * A record table drawn as a grid (rendering-grid.md, section 10): the columns of the data, the header row, the rows, sized by the settings of `projection.options.grid`
 * (auto by default). The old column settings are read as grid settings: `percentage` is the weight of a `fill` column (and makes the table fill the width), `min_chars` and
 * `max_chars` bound an auto width, `max_lines` the lines of a cell, `alignment` the alignment of the column.
 */
export function recordTableGrid(columns, rows, x, y, available, effective, measure, raw, draw) {
    const size = num(pathValue(effective, 'style.font_size'), 16), font = str(pathValue(effective, 'style.font'), 'sans'), color = str(pathValue(effective, 'text.color'), '#1f2933'), s = size / 16;
    const read = readGrid(raw, s, { padding: { x: 8, y: 4 }, gap: 0, rowMin: 0, lineHeight: 1.3, headFont: { weight: 600 }, borderColor: '#cbd5e1', borderWidth: .6, maxLines: num(pathValue(effective, 'table.max_lines'), 6) });
    if (typeof read === 'string')
        return { primitives: [], width: 0, height: 0, error: read };
    const grid = read, padL = grid.padL, padR = grid.padR, padT = grid.padT, padB = grid.padB, showHeader = pathValue(effective, 'table.header') !== false && grid.header.visible;
    const meter = { measure: (value, fontSize = size, weight = 400) => measure(value, fontSize, font, weight) };
    const zero = meter.measure('0', size);
    const bodySize = grid.font.size ?? size, headSize = grid.header.font.size ?? size, headWeight = grid.header.font.weight ?? 600, bodyWeight = grid.font.weight ?? 400, head = showHeader ? 1 : 0;
    for (const index of grid.columns.keys())
        if (index >= columns.length)
            return { primitives: [], width: 0, height: 0, error: 'A grid column index is beyond the last column.' };
    for (const field of grid.fields.keys())
        if (!columns.some(c => c.id === field))
            return { primitives: [], width: 0, height: 0, error: 'A grid column names a field that is not a column of the table.' };
    if (ganttOnly(grid))
        return { primitives: [], width: 0, height: 0, error: GANTT_ONLY };
    const override = (i) => ({ ...grid.fields.get(columns[i].id), ...grid.columns.get(i) });
    const merges = new Map(), covered = new Set();
    for (const [place, cell] of grid.positional) {
        const [r, c] = place.split(':').map(Number), rowspan = cell.rowspan ?? 1, colspan = cell.colspan ?? 1;
        if (r >= rows.length || c >= columns.length)
            return { primitives: [], width: 0, height: 0, error: 'A grid cell is outside the grid.' };
        if (rowspan === 1 && colspan === 1)
            continue;
        if (r + rowspan > rows.length || c + colspan > columns.length)
            return { primitives: [], width: 0, height: 0, error: 'A merged cell goes beyond the grid.' };
        for (let rr = r; rr < r + rowspan; rr++)
            for (let cc = c; cc < c + colspan; cc++) {
                const key = `${rr}:${cc}`;
                if (covered.has(key))
                    return { primitives: [], width: 0, height: 0, error: 'Merged cells overlap.' };
                covered.add(key);
            }
        merges.set(place, { rowspan, colspan });
    }
    const text = (value) => value === null || value === undefined ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
    const cells = [], bodyCells = [];
    if (head)
        columns.forEach((column, ci) => cells.push({ row: 0, column: ci, rowspan: 1, colspan: 1, text: override(ci).title ?? column.label ?? column.id, size: headSize, weight: headWeight, lineHeight: headSize * (grid.lineHeight ?? 1.3), ...(override(ci).wrap !== undefined ? { wrap: override(ci).wrap } : {}) }));
    rows.forEach((row, ri) => columns.forEach((column, ci) => {
        const key = `${ri}:${ci}`, merge = merges.get(key);
        if (covered.has(key) && !merge)
            return;
        bodyCells.push({ ri, ci, rowspan: merge?.rowspan ?? 1, colspan: merge?.colspan ?? 1, index: cells.length });
        cells.push({ row: ri + head, column: ci, rowspan: merge?.rowspan ?? 1, colspan: merge?.colspan ?? 1, text: text(row[ci]), size: bodySize, weight: bodyWeight, lineHeight: bodySize * (grid.lineHeight ?? 1.3), ...(override(ci).wrap !== undefined ? { wrap: override(ci).wrap } : {}) });
    }));
    const percentages = columns.some(c => typeof c.percentage === 'number');
    const specs = columns.map((column, i) => {
        const own = override(i).width;
        if (own)
            return own;
        let spec = grid.columnWidth;
        if (typeof column.percentage === 'number' && column.percentage > 0)
            spec = { ...spec, mode: 'fill', max: Infinity, weight: column.percentage };
        if (typeof column.min_chars === 'number' && column.min_chars > 0)
            spec = { ...spec, min: Math.max(spec.min, zero * column.min_chars + (padL + padR)) };
        if (typeof column.max_chars === 'number' && column.max_chars > 0 && spec.mode === 'auto')
            spec = { ...spec, max: Math.max(spec.min, zero * column.max_chars + (padL + padR)) };
        return spec;
    });
    const rowSpec = (row) => row < head ? grid.header.height : grid.rows.get(row - head)?.height ?? grid.rowHeight;
    const target = grid.width === undefined ? (percentages ? available : undefined) : grid.width.mode === 'fixed' ? grid.width.value : available;
    const layout = layoutTable(meter, grid, { columns: columns.length, rows: rows.length + head, cells, specs, rowSpec, target, padL, padR, padT, padB, gapX: 0, gapY: 0 });
    const colX = (c) => x + layout.widths.slice(0, c).reduce((a, b) => a + b, 0), rowY = (r) => y + layout.heights.slice(0, r).reduce((a, b) => a + b, 0);
    const spanW = (c, n) => layout.widths.slice(c, c + n).reduce((a, b) => a + b, 0), spanH = (r, n) => layout.heights.slice(r, r + n).reduce((a, b) => a + b, 0);
    const primitives = [], make = (value, px, py, fontSize, style) => draw.text(value, px, py, fontSize, str(style.fill, color), Object.fromEntries(Object.entries(style).filter(([key]) => key !== 'fill')));
    const place = (box, lineList, fontSize, weight, lineHeight, align, valign, fill, ink) => {
        primitives.push(draw.rect(box, fill, outlineColour(grid), grid.borderWidth, grid.borderDash));
        const block = lineList.length * lineHeight, offset = valign === 'middle' ? (box.height - block) / 2 : valign === 'bottom' ? box.height - block - padB : padT;
        lineList.forEach((line, k) => primitives.push(...alignedLine(meter, line, box.x + padL, box.width - padL - padR, align, k === lineList.length - 1, box.y + Math.max(0, offset) + k * lineHeight + fontSize, fontSize, { fill: ink, ...(weight !== 400 ? { 'font-weight': weight } : {}) }, weight, make)));
    };
    if (head)
        columns.forEach((_c, ci) => place({ x: colX(ci), y: rowY(0), width: layout.widths[ci], height: layout.heights[0] }, layout.lines[ci], headSize, headWeight, headSize * (grid.lineHeight ?? 1.3), grid.header.align, grid.header.valign, grid.header.background ?? '#eef2f6', grid.header.font.color ?? color));
    for (const { ri, ci, rowspan, colspan, index } of bodyCells) {
        const column = override(ci), cell = grid.positional.get(`${ri}:${ci}`), row = grid.rows.get(ri), codes = legacyAlign(columns[ci].alignment ?? 'lt');
        const fill = cell?.background ?? row?.background ?? column.background ?? (ri % 2 === 0 ? grid.stripeOdd ?? '#ffffff' : grid.stripeEven ?? '#f5f7fb');
        place({ x: colX(ci), y: rowY(ri + head), width: spanW(ci, colspan), height: spanH(ri + head, rowspan) }, layout.lines[index], bodySize, bodyWeight, bodySize * (grid.lineHeight ?? 1.3), cell?.align ?? column.align ?? (grid.alignSet ? grid.align : codes.align), cell?.valign ?? column.valign ?? (grid.valignSet ? grid.valign : codes.valign), fill, cell?.color ?? grid.font.color ?? color);
    }
    return { primitives, width: layout.widths.reduce((a, b) => a + b, 0), height: layout.heights.reduce((a, b) => a + b, 0) };
}
//# sourceMappingURL=record-grid.js.map