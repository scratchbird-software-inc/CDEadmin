import { monthLabel } from './month-names.js';
import { array, object, num, str, pathValue, resolveRecord, refKey, titleOf } from './model.js';
import { DataScene, box, label, path, ellipse, pointsPath, finite, valueAt, sum, unique, numericDate, colors, errorText } from './data-common.js';
import { matrixEncoding } from './data-encoding.js';
import { wrapCell } from './table.js';
import { readGrid, outlineColour, outlinePaint, rulePaint, trackWidths, fitLines, alignedLine, layoutTable, ganttOnly, GANTT_ONLY, textNeeds } from './grid-layout.js';
import { analyzeProfile } from '../../profiles/src/analysis-profile.js';
function lookup(scene, reference) { return typeof reference === 'string' ? scene.all.find(r => r.file === scene.view.file && (r.record.name === reference || r.ref.id === reference)) : resolveRecord(scene.all, reference, scene.view.file); }
/** Layout dimensions are measured from content; explicitly supplied projection sizes remain minima. */
function fontScale(scene) { return num(pathValue(scene.effective, 'style.font_size'), 16) / 16; }
function lines(scene, text, width, size, weight = 400) {
    return text.split(/\r?\n/).flatMap(paragraph => paragraph ? wrapCell(paragraph, Math.max(1, width), value => scene.measure(value, size, weight), 500).lines : ['']);
}
function block(text, x, baseline, size, lineHeight, paint = {}) {
    return text.map((value, index) => label(value, x, baseline + index * lineHeight, size, paint));
}
function surfaceBounds(scene, width, height) {
    const bounds = { x: scene.bounds.x, y: scene.bounds.y, width: Math.max(width, num(scene.settings.width)), height: Math.max(height, num(scene.settings.height)) };
    scene.result.bounds = bounds;
    return bounds;
}
function contrast(fill) {
    const normalized = /^#[0-9a-f]{3}$/i.test(fill) ? '#' + [...fill.slice(1)].map(value => value + value).join('') : fill;
    const hex = /^#([0-9a-f]{6})$/i.exec(normalized), rgb = /^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/.exec(fill);
    const channels = hex ? [0, 2, 4].map(i => parseInt(hex[1].slice(i, i + 2), 16)) : rgb ? rgb.slice(1).map(Number) : [];
    return channels.length && channels[0] * .299 + channels[1] * .587 + channels[2] * .114 < 145 ? '#ffffff' : '#243449';
}
function thresholdIndex(encoding, value, values) {
    const boundaries = array(encoding.boundaries).filter(finite), range = object(encoding.range), numeric = values.filter(finite);
    if (boundaries.length)
        return value === boundaries.at(-1) ? boundaries.length - 2 : boundaries.findIndex((boundary, i) => i < boundaries.length - 1 && value >= boundary && value < boundaries[i + 1]);
    return value < num(range.min, num(object(encoding.domain).min, Math.min(...numeric, 0))) ? 0 : value < num(range.max, num(object(encoding.domain).max, Math.max(...numeric, 1))) ? 1 : 2;
}
const matrixHeadings = { 'matrix.raci@1': 'ACTIVITY / RESPONSIBILITY', 'matrix.crud@1': 'PROCESS / DATA ACCESS', 'matrix.relations@1': 'RELATIONSHIP MATRIX', 'matrix.heatmap@1': 'DECLARED CELL ENCODING', 'matrix.bcg@1': 'GROWTH / SHARE MATRIX', 'matrix.ansoff@1': 'PRODUCT / MARKET MATRIX', 'matrix.tows@1': 'TOWS STRATEGY MATRIX', 'matrix.storymap@1': 'RELEASE / BACKBONE STORY MAP' };
const matrixCaptions = {
    'matrix.raci@1': 'R responsible · A accountable · C consulted · I informed. One A and at least one R per row.',
    'matrix.crud@1': 'C create · R read · U update · D delete. Cells are shared relationship records.',
    'matrix.bcg@1': 'Rows: market growth (high/low) · Columns: relative share (high/low) · Cells are declared items, not computed positions.',
    'matrix.ansoff@1': 'Rows: markets · Columns: products (existing/new) · Cells are declared strategy items.',
    'matrix.tows@1': 'Rows: internal strengths/weaknesses · Columns: external opportunities/threats · Cells are declared strategy notes.',
    'matrix.storymap@1': 'Rows are releases (top ships first) · columns are backbone activities · cells are declared analysis.task stories.',
    'matrix.relations@1': 'Cells derive from declared relationships; an empty cell is not an invented relation.',
    'matrix.heatmap@1': 'Colours encode declared values; a missing cell is no record, not zero.'
};
export function drawMatrix(scene) {
    const settings = scene.settings, profile = str(scene.view.record.profile), rowRefs = array(settings.rows), colRefs = array(settings.columns), rows = rowRefs.map(ref => lookup(scene, ref)), columns = colRefs.map(ref => lookup(scene, ref));
    if (rows.some(r => !r) || columns.some(c => !c) || !rows.length || !columns.length) {
        scene.issue('Matrix requires ordered, resolved row and column references.');
        return;
    }
    if (columns.length > 40 || rows.length * columns.length > 5000) {
        scene.issue('Matrix exceeds 40 columns or 5,000 cells.');
        return;
    }
    if (unique(rows.map(r => refKey(r.ref))).length !== rows.length || unique(columns.map(r => refKey(r.ref))).length !== columns.length) {
        scene.issue('Matrix axes cannot repeat references.');
        return;
    }
    const relationRole = str(settings.relation);
    if (!relationRole) {
        scene.issue('Choose the matrix relation role.');
        return;
    }
    const relations = scene.all.filter(r => r.owner === 'definition' && r.record.category === 'relation' && r.record.role === relationRole), map = new Map();
    for (const relation of relations) {
        const ends = array(relation.record.endpoints).map(e => resolveRecord(scene.all, object(e).definition, relation.file));
        if (ends.length < 2 || !ends[0] || !ends[1])
            continue;
        const row = rows.findIndex(r => refKey(r.ref) === refKey(ends[0].ref)), column = columns.findIndex(r => refKey(r.ref) === refKey(ends[1].ref));
        if (row < 0 || column < 0) {
            const inside = (end) => rows.some(r => refKey(r.ref) === refKey(end.ref)) || columns.some(r => refKey(r.ref) === refKey(end.ref));
            if (inside(ends[0]) || inside(ends[1]))
                scene.issue(`Relation ${titleOf(relation.record)} is ignored: its first endpoint must be a row and its second a column.`, 'SBN-MATRIX-RELATION', 'warning', relation.ref);
            continue;
        }
        const key = `${row}:${column}`;
        map.set(key, [...map.get(key) ?? [], relation]);
    }
    const strategy = ['matrix.bcg@1', 'matrix.ansoff@1', 'matrix.tows@1'].includes(profile), duplicateMode = str(settings.duplicates, strategy || profile === 'matrix.storymap@1' ? 'join' : 'error');
    if (['matrix.raci@1', 'matrix.crud@1'].includes(profile) && duplicateMode !== 'error') {
        scene.issue('Responsibility and CRUD cells cannot merge duplicate assignments.');
        return;
    }
    if (strategy && (rows.length !== 2 || columns.length !== 2)) {
        scene.issue('Strategy matrices require exactly two rows and two columns.');
        return;
    }
    const rawValue = (relation) => valueAt({ ...relation.record, ...object(pathValue(relation.record, 'metadata.x_record')) }, str(settings.value, 'value'));
    const values = [...map.values()].flatMap(rs => rs.map(rawValue)), encoding = object(settings.encoding), usedStories = new Set(), heatmap = profile === 'matrix.heatmap@1';
    let heatColor = () => '#f1f5f9';
    if (heatmap) {
        try {
            if ([...map.values()].some(contributions => contributions.length > 1))
                throw new Error('Encoded heatmap cells require exactly one contribution.');
            heatColor = matrixEncoding(encoding, values);
        }
        catch (error) {
            scene.issue(errorText(error));
            return;
        }
    }
    const failed = new Set();
    const texts = rows.map((row, ri) => {
        let accountable = 0, responsible = 0;
        const cells = columns.map((_column, ci) => {
            const contributors = map.get(`${ri}:${ci}`) ?? [];
            const fail = () => { failed.add(`${ri}:${ci}`); };
            if (contributors.length > 1 && duplicateMode === 'error') {
                fail();
                scene.issue('Duplicate matrix assignments are not permitted.', 'SBN-MATRIX-DUPLICATE', 'error', contributors[1].ref);
            }
            let result = contributors.map(relation => {
                const metadata = object(relation.record.metadata), raw = ['matrix.raci@1', 'matrix.crud@1'].includes(profile) ? pathValue(metadata, 'x_assignment.code') : rawValue(relation);
                if (profile === 'matrix.raci@1') {
                    if (!['R', 'A', 'C', 'I'].includes(str(raw))) {
                        fail();
                        scene.issue('RACI assignment must be R, A, C or I.');
                    }
                    if (raw === 'A')
                        accountable++;
                    if (raw === 'R')
                        responsible++;
                }
                if (profile === 'matrix.crud@1' && (typeof raw !== 'string' || !/^[CRUD]+$/.test(raw) || new Set(raw).size !== raw.length)) {
                    fail();
                    scene.issue('CRUD assignment contains invalid or repeated letters.');
                }
                if (profile === 'matrix.storymap@1') {
                    const story = resolveRecord(scene.all, pathValue(metadata, 'x_story.task'), relation.file);
                    if (!story || story.record.role !== 'analysis.task') {
                        fail();
                        scene.issue('Story cells must reference an analysis.task.');
                        return '';
                    }
                    const id = refKey(story.ref);
                    if (usedStories.has(id)) {
                        fail();
                        scene.issue('A story appears in more than one cell or release.');
                    }
                    usedStories.add(id);
                    return titleOf(story.record);
                }
                if (heatmap && encoding.mode === 'threshold' && finite(raw)) {
                    const band = array(encoding.labels)[thresholdIndex(encoding, raw, values)];
                    if (typeof band === 'string')
                        return `${band} · ${raw}`;
                }
                return raw == null ? titleOf(relation.record) : typeof raw === 'object' ? JSON.stringify(raw) : String(raw);
            });
            if (duplicateMode === 'first')
                result = result.slice(0, 1);
            else if (duplicateMode === 'last')
                result = result.slice(-1);
            else if (duplicateMode === 'sum' && contributors.length) {
                const raw = contributors.map(rawValue);
                if (raw.some(value => !finite(value))) {
                    fail();
                    scene.issue('Summed matrix cells require finite numbers without string coercion.');
                    result = ['—'];
                }
                else
                    result = [String(sum(raw.filter(finite)))];
            }
            return result.join(' / ') || (heatmap ? '— no record' : '—');
        });
        if (profile === 'matrix.raci@1' && (accountable !== 1 || responsible < 1))
            scene.issue(`RACI row ${titleOf(row.record)} needs exactly one A and at least one R.`, 'SBN-RACI-COMPLETE', 'warning', row.ref);
        return cells;
    });
    const s = fontScale(scene), cellSize = profile === 'matrix.relations@1' || heatmap ? 13 : 17;
    const read = readGrid(settings.grid, s, { padding: { x: 12, y: 12 }, gap: 0, rowMin: 0, colMin: 80, align: 'center', valign: 'middle', lineHeight: 1.4, headFont: { size: 13, weight: 600 }, rowHeaderFont: { size: 13, weight: 600 }, borderColor: '#cbd5e1' });
    if (typeof read === 'string') {
        scene.issue(read);
        return;
    }
    const grid = read, padL = grid.padL, padR = grid.padR, padT = grid.padT, padB = grid.padB, bodySize = grid.font.size ?? cellSize, bodyWeight = grid.font.weight ?? 600, bodyLine = bodySize * (grid.lineHeight ?? 1.4);
    const headFont = grid.header.font, headSize = headFont.size ?? 13, headWeight = headFont.weight ?? 600, rowFont = grid.rowHeader.font, rowSize = rowFont.size ?? 13, rowWeight = rowFont.weight ?? 600, cornerSize = Math.max(8, headSize - 2);
    for (const index of grid.columns.keys())
        if (index >= columns.length) {
            scene.issue('A grid column index is beyond the last column.');
            return;
        }
    if (grid.fields.size) {
        scene.issue('The columns of a matrix are named by their index.');
        return;
    }
    if (ganttOnly(grid)) {
        scene.issue(GANTT_ONLY);
        return;
    }
    // Merged cells: a declared span of body cells; the cell shows the text of its top left cell.
    const merges = new Map(), covered = new Set();
    for (const [place, cell] of grid.positional) {
        const [r, c] = place.split(':').map(Number), rowspan = cell.rowspan ?? 1, colspan = cell.colspan ?? 1;
        if (r >= rows.length || c >= columns.length) {
            scene.issue('A grid cell is outside the grid.');
            return;
        }
        if (rowspan === 1 && colspan === 1)
            continue;
        if (r + rowspan > rows.length || c + colspan > columns.length) {
            scene.issue('A merged cell goes beyond the grid.');
            return;
        }
        for (let rr = r; rr < r + rowspan; rr++)
            for (let cc = c; cc < c + colspan; cc++) {
                const key = `${rr}:${cc}`;
                if (covered.has(key)) {
                    scene.issue('Merged cells overlap.');
                    return;
                }
                covered.add(key);
            }
        merges.set(place, { rowspan, colspan });
    }
    const head = grid.header.visible ? 1 : 0, heading = matrixHeadings[profile] ?? 'MATRIX', tableCells = [];
    const cellList = [];
    if (head) {
        tableCells.push({ row: 0, column: 0, rowspan: 1, colspan: 1, text: heading, size: cornerSize, weight: 600, lineHeight: cornerSize + 6 });
        columns.forEach((column, ci) => tableCells.push({ row: 0, column: ci + 1, rowspan: 1, colspan: 1, text: grid.columns.get(ci)?.title ?? titleOf(column.record), size: headSize, weight: headWeight, lineHeight: headSize + 6 }));
    }
    rows.forEach((row, ri) => tableCells.push({ row: ri + head, column: 0, rowspan: 1, colspan: 1, text: titleOf(row.record), size: rowSize, weight: rowWeight, lineHeight: rowSize + 6 }));
    rows.forEach((_row, ri) => columns.forEach((_column, ci) => {
        const key = `${ri}:${ci}`, merge = merges.get(key);
        if (covered.has(key) && !merge)
            return;
        cellList.push({ ri, ci, rowspan: merge?.rowspan ?? 1, colspan: merge?.colspan ?? 1, index: tableCells.length });
        tableCells.push({ row: ri + head, column: ci + 1, rowspan: merge?.rowspan ?? 1, colspan: merge?.colspan ?? 1, text: texts[ri][ci], size: bodySize, weight: bodyWeight, lineHeight: bodyLine, ...(grid.columns.get(ci)?.wrap !== undefined ? { wrap: grid.columns.get(ci).wrap } : {}) });
    }));
    const available = num(settings.width, scene.bounds.width), rowHeaderSpec = grid.rowHeaderWidth;
    const specs = [rowHeaderSpec, ...columns.map((_c, i) => grid.columns.get(i)?.width ?? grid.columnWidth)];
    const rowSpec = (row) => row < head ? grid.header.height : grid.rows.get(row - head)?.height ?? grid.rowHeight;
    const target = grid.width === undefined ? undefined : grid.width.mode === 'fixed' ? grid.width.value : available;
    const layout = layoutTable(scene, grid, { columns: columns.length + 1, rows: rows.length + head, cells: tableCells, specs, rowSpec, target, padL, padR, padT, padB, gapX: grid.gapX, gapY: grid.gapY, minHeight: num(settings.height) });
    const colX = (c) => scene.bounds.x + layout.widths.slice(0, c).reduce((a, b) => a + b, 0) + grid.gapX * c, rowY = (r) => scene.bounds.y + layout.heights.slice(0, r).reduce((a, b) => a + b, 0) + grid.gapY * r;
    const spanWidth = (c, n) => layout.widths.slice(c, c + n).reduce((a, b) => a + b, 0) + grid.gapX * (n - 1), spanHeight = (r, n) => layout.heights.slice(r, r + n).reduce((a, b) => a + b, 0) + grid.gapY * (n - 1);
    const width = spanWidth(0, columns.length + 1);
    const captionText = matrixCaptions[profile] ?? '', captionWidth = Math.max(width, Math.min(320 * s, Math.max(0, ...captionText.split(/\r?\n/).map(line => scene.measure(line, 11, 400)))) + 24 * s), caption = lines(scene, captionText, captionWidth - 24 * s, 11);
    const gridBottom = scene.bounds.y + layout.heights.reduce((a, b) => a + b, 0) + grid.gapY * Math.max(0, rows.length + head - 1);
    surfaceBounds(scene, Math.max(width, captionWidth), gridBottom - scene.bounds.y + (caption.length * 16 + 24) * s);
    // The lines of a cell in its box: aligned across and down, the baseline a third of a size below the middle of its line.
    const textOf = (box, lineList, size, weight, lineHeight, align, valign, style) => {
        const block = lineList.length * lineHeight, offset = valign === 'middle' ? (box.height - block) / 2 : valign === 'bottom' ? box.height - block - padB : padT;
        return lineList.flatMap((line, k) => alignedLine(scene, line, box.x + padL, box.width - (padL + padR), align, k === lineList.length - 1, box.y + Math.max(0, offset) + k * lineHeight + lineHeight / 2 + size * .35, size, style, weight));
    };
    const outline = outlinePaint(grid);
    const stripe = (ri) => ri % 2 === 0 ? grid.stripeOdd ?? '#ffffff' : grid.stripeEven ?? '#f5f7fb';
    if (head) {
        const b = { x: colX(0), y: rowY(0), width: layout.widths[0], height: layout.heights[0] };
        scene.add('Matrix heading', b, [box(b, grid.header.background ?? '#f5f7fb', outlineColour(grid), outline), ...textOf(b, layout.lines[0], cornerSize, 600, cornerSize + 6, grid.header.align, grid.header.valign, { ...(headFont.color ? { fill: headFont.color } : {}), 'font-weight': 600 })]);
        columns.forEach((column, ci) => {
            const cb = { x: colX(ci + 1), y: rowY(0), width: layout.widths[ci + 1], height: layout.heights[0] };
            scene.add(grid.columns.get(ci)?.title ?? titleOf(column.record), cb, [box(cb, grid.header.background ?? '#f5f7fb', outlineColour(grid), outline), ...textOf(cb, layout.lines[ci + 1], headSize, headWeight, headSize + 6, grid.header.align, grid.header.valign, { 'font-weight': headWeight, ...(headFont.color ? { fill: headFont.color } : {}) })], column);
        });
    }
    rows.forEach((row, ri) => {
        const rb = { x: colX(0), y: rowY(ri + head), width: layout.widths[0], height: layout.heights[ri + head] }, indexOfRow = tableCells.findIndex(c => c.row === ri + head && c.column === 0);
        const rowFill = grid.rows.get(ri)?.background ?? grid.rowHeader.background ?? stripe(ri);
        scene.add(titleOf(row.record), rb, [box(rb, rowFill, outlineColour(grid), outline), ...textOf(rb, layout.lines[indexOfRow], rowSize, rowWeight, rowSize + 6, grid.rowHeader.align, grid.rowHeader.valign, { 'font-weight': rowWeight, ...(rowFont.color ? { fill: rowFont.color } : {}) })], row);
    });
    for (const { ri, ci, rowspan, colspan, index } of cellList) {
        const contributors = [...Array(rowspan).keys()].flatMap(dr => [...Array(colspan).keys()].flatMap(dc => map.get(`${ri + dr}:${ci + dc}`) ?? [])), anchor = map.get(`${ri}:${ci}`) ?? [];
        const b = { x: colX(ci + 1), y: rowY(ri + head), width: spanWidth(ci + 1, colspan), height: spanHeight(ri + head, rowspan) };
        const place = grid.positional.get(`${ri}:${ci}`), column = grid.columns.get(ci), rowOverride = grid.rows.get(ri);
        let background = place?.background ?? rowOverride?.background ?? column?.background ?? stripe(ri);
        if (heatmap && anchor.length) {
            try {
                background = heatColor(rawValue(anchor[0]));
            }
            catch (error) {
                failed.add(`${ri}:${ci}`);
                scene.issue(errorText(error));
            }
        }
        const align = place?.align ?? column?.align ?? grid.align, valign = place?.valign ?? column?.valign ?? grid.valign, fill = heatmap && anchor.length ? contrast(background) : place?.color ?? grid.font.color ?? '#243449';
        const failedCell = failed.has(`${ri}:${ci}`);
        scene.add(`${titleOf(rows[ri].record)} / ${titleOf(columns[ci].record)}: ${texts[ri][ci]}`, b, [box(b, background, outlineColour(grid), outline), ...textOf(b, layout.lines[index], bodySize, bodyWeight, bodyLine, align, valign, { fill, 'font-weight': bodyWeight }), ...failedCell ? [box({ x: b.x + 1, y: b.y + 1, width: b.width - 2, height: b.height - 2 }, 'none', '#dc2626', { 'stroke-width': 2 })] : []], anchor[0] ?? rows[ri], [rows[ri].ref, columns[ci].ref, ...contributors.map(r => r.ref)], 'Row-to-column assignment; a missing cell is not zero or an implied relation.');
    }
    const legendHeight = heatmap ? drawMatrixLegend(scene, encoding, values, heatColor, colX(1), gridBottom + 18 * s, width - layout.widths[0]) + 30 * s : 0;
    const footer = { x: scene.bounds.x, y: gridBottom + legendHeight, width: Math.max(width, captionWidth), height: (caption.length * 16 + 24) * s };
    scene.add('Matrix interpretation', footer, block(caption, scene.bounds.x + 12 * s, footer.y + 20 * s, 11, 16 * s));
}
function drawMatrixLegend(scene, encoding, values, color, x, y, width) {
    const s = fontScale(scene), mode = str(encoding.mode, 'numeric'), numeric = values.filter(finite), domain = object(encoding.domain), min = num(domain.min, Math.min(...numeric, 0)), max = num(domain.max, Math.max(...numeric, 1));
    const primitives = [];
    let height = 44 * s;
    if (mode === 'numeric') {
        const w = Math.min(width - 12 * s, 360 * s);
        for (let i = 0; i < 64; i++)
            primitives.push(box({ x: x + i * w / 64, y, width: w / 64 + .1, height: 12 * s }, color(min + (max - min) * i / 63), 'none'));
        for (let i = 0; i <= 4; i++) {
            const value = min + (max - min) * i / 4, tx = x + w * i / 4;
            primitives.push(path(`M${tx},${y + 12 * s}v${5 * s}`), label(String(Number(value.toPrecision(5))), tx, y + 31 * s, 11, { 'text-anchor': i === 0 ? 'start' : i === 4 ? 'end' : 'middle' }));
        }
    }
    else {
        const boundaries = array(encoding.boundaries).filter(finite), range = object(encoding.range), numeric = values.filter(finite);
        const entries = mode === 'categorical' ? (Array.isArray(encoding.labels) ? array(encoding.labels) : unique(values)).map(value => ({ value, text: String(value) })) : boundaries.length ? boundaries.slice(0, -1).map((value, i) => ({ value: (value + boundaries[i + 1]) / 2, text: typeof array(encoding.labels)[i] === 'string' ? `${array(encoding.labels)[i]} [${value}, ${boundaries[i + 1]}${i === boundaries.length - 2 ? ']' : ')'}` : `${value}–${boundaries[i + 1]}${i === boundaries.length - 2 ? ' inclusive' : ''}` })) : [{ value: num(range.min, min) - 1, text: `Below ${num(range.min, min)}` }, { value: (num(range.min, min) + num(range.max, max)) / 2, text: `${num(range.min, min)}–${num(range.max, max)}` }, { value: num(range.max, max), text: `${num(range.max, max)} and above` }];
        let tx = x, ty = y, rowHeight = 22 * s;
        for (const entry of entries) {
            const wrapped = lines(scene, entry.text, width - 30 * s, 11), itemWidth = Math.min(width, scene.measure(entry.text, 11) + 30 * s);
            if (tx > x && tx + itemWidth > x + width) {
                tx = x;
                ty += rowHeight;
                rowHeight = 22 * s;
            }
            rowHeight = Math.max(rowHeight, wrapped.length * 16 * s + 6 * s);
            height = Math.max(height, ty - y + rowHeight);
            let fill = '#f1f5f9';
            try {
                fill = color(entry.value);
            }
            catch { /* Invalid samples are already reported by the cell renderer. */ }
            primitives.push(box({ x: tx, y: ty, width: 12 * s, height: 12 * s }, fill, 'none'), ...block(wrapped, tx + 18 * s, ty + 11 * s, 11, 16 * s));
            tx += itemWidth;
        }
    }
    scene.add('Heatmap scale', { x, y, width, height }, primitives);
    return height;
}
const templates = {
    'canvas.bmc@1': [10, [['kp', 'Key partners', 0, 0, 2, 2], ['ka', 'Key activities', 0, 2, 2, 1], ['kr', 'Key resources', 1, 2, 2, 1], ['vp', 'Value proposition', 0, 4, 2, 2], ['cr', 'Customer relationships', 0, 6, 2, 1], ['ch', 'Channels', 1, 6, 2, 1], ['cs', 'Customer segments', 0, 8, 2, 2], ['cost', 'Cost structure', 2, 0, 5, 1], ['rev', 'Revenue streams', 2, 5, 5, 1]]],
    'canvas.lean@1': [10, [['problem', 'Problem', 0, 0, 2, 2], ['solution', 'Solution', 0, 2, 2, 1], ['keymetrics', 'Key metrics', 1, 2, 2, 1], ['uvp', 'Unique value proposition', 0, 4, 2, 2], ['unfair', 'Unfair advantage', 0, 6, 2, 1], ['channels', 'Channels', 1, 6, 2, 1], ['segments', 'Customer segments', 0, 8, 2, 2], ['cost', 'Cost structure', 2, 0, 5, 1], ['revenue', 'Revenue streams', 2, 5, 5, 1]]],
    'canvas.pest@1': [4, ['political', 'economic', 'social', 'technological'].map((id, i) => [id, id, 0, i, 1, 1])],
    'canvas.pestle@1': [3, ['political', 'economic', 'social', 'technological', 'legal', 'environmental'].map((id, i) => [id, id, Math.floor(i / 3), i % 3, 1, 1])],
    'canvas.porter5@1': [3, [['entrants', 'New entrants', 0, 1, 1, 1], ['supplier', 'Supplier power', 1, 0, 1, 1], ['rivalry', 'Competitive rivalry', 1, 1, 1, 1], ['buyer', 'Buyer power', 1, 2, 1, 1], ['substitutes', 'Substitutes', 2, 1, 1, 1]]],
    'canvas.empathy@1': [3, [['says', 'Says', 0, 0, 1, 1], ['thinks', 'Thinks', 0, 2, 1, 1], ['persona', 'Persona', 0, 1, 1, 2], ['does', 'Does', 1, 0, 1, 1], ['feels', 'Feels', 1, 2, 1, 1]]],
    'canvas.scorecard@1': [1, ['financial', 'customer', 'internal', 'learning'].map((id, i) => [id, id, i, 0, 1, 1])]
};
export function drawPanels(scene) {
    const profile = str(scene.view.record.profile), template = templates[profile], settings = scene.settings, columns = num(settings.columns, template?.[0] ?? 1), panels = [];
    if (!Number.isInteger(columns) || columns < 1 || columns > 12) {
        scene.issue('Panels require 1..12 grid columns.');
        return;
    }
    for (const [index, raw] of array(settings.panels).entries()) {
        const inclusion = object(raw);
        if (inclusion.condition === false)
            continue;
        if (inclusion.condition !== undefined && inclusion.condition !== true) {
            scene.issue('Conditional panel inclusion needs supplied evaluation evidence.');
            continue;
        }
        const source = resolveRecord(scene.all, inclusion.target, scene.view.file);
        if (!source) {
            scene.issue('Panel target does not resolve.');
            continue;
        }
        const metadata = object(pathValue(source.record, 'metadata.x_record')), defaults = template?.[1].find(p => p[0] === metadata.id || p[0] === source.record.name || p[0] === source.ref.id), id = inclusion.kind === 'view' ? refKey(scene.view.ref) + ':panel:' + index : str(metadata.id, str(source.record.name, source.ref.id)), itemRefs = array(metadata.items), items = itemRefs.map(ref => resolveRecord(scene.all, ref, source.file)).filter((r) => !!r);
        if (items.length !== itemRefs.length)
            scene.issue('Panel content reference does not resolve.');
        const placement = { ...metadata, ...object(inclusion.layout) };
        const panel = { id, title: str(inclusion.title, titleOf(source.record)), source, row: num(placement.row, defaults?.[2] ?? Math.floor(index / columns)), column: num(placement.column, defaults?.[3] ?? index % columns), colspan: num(placement.colspan, defaults?.[4] ?? 1), rowspan: num(placement.rowspan, defaults?.[5] ?? 1), items };
        if (source.owner === 'view' && inclusion.kind === 'view')
            panel.child = source;
        if (panel.child && items.length)
            scene.issue('A composed panel contains item references or a child view, never both.');
        panels.push(panel);
    }
    if (!panels.length && template)
        for (const [id, title, row, column, colspan, rowspan] of template[1])
            panels.push({ id, title, row, column, colspan, rowspan, source: scene.view, items: [] });
    if (panels.length > 80 || panels.some(p => ![p.row, p.column, p.colspan, p.rowspan].every(Number.isInteger) || p.row < 0 || p.row > 100 || p.column < 0 || p.colspan < 1 || p.rowspan < 1 || p.row + p.rowspan > 101 || p.column + p.colspan > columns)) {
        scene.issue('Panel bounds or spans are outside the declared grid.');
        return;
    }
    const occupied = new Set();
    for (const panel of panels)
        for (let y = panel.row; y < panel.row + panel.rowspan; y++)
            for (let x = panel.column; x < panel.column + panel.colspan; x++) {
                const key = `${x}:${y}`;
                if (occupied.has(key))
                    scene.issue('Panel grid cells overlap.');
                occupied.add(key);
            }
    if (template && template[1].some(p => !panels.some(panel => panel.id === p[0])))
        scene.issue('Required canvas panels are missing.');
    if (scene.result.unavailable.length)
        return;
    if (profile === 'panels.venn@1') {
        drawVenn(scene, panels);
        return;
    }
    if (profile === 'panels.pyramid@1') {
        panels.sort((a, b) => a.row - b.row);
        if (panels.length < 3 || panels.length > 5 || columns !== 1 || panels.some((panel, index) => panel.row !== index || panel.column !== 0 || panel.colspan !== 1 || panel.rowspan !== 1)) {
            scene.issue('Pyramid requires three to five contiguous one-column bands.');
            return;
        }
        drawPyramid(scene, panels);
        return;
    }
    const s = fontScale(scene), read = readGrid(settings.grid, s, { padding: 18, gap: 22, rowMin: profile.startsWith('canvas.') ? 120 : 0 });
    if (typeof read === 'string') {
        scene.issue(read);
        return;
    }
    const grid = read, padL = grid.padL, padR = grid.padR, padT = grid.padT, padB = grid.padB, gapX = grid.gapX, gapY = grid.gapY, rowCount = Math.max(1, ...panels.map(p => p.row + p.rowspan));
    for (const index of [...grid.columns.keys()])
        if (index >= columns) {
            scene.issue('A grid column index is beyond the last column.');
            return;
        }
    for (const id of grid.cells.keys())
        if (!panels.some(p => p.id === id)) {
            scene.issue('A grid cell names a panel that is not in the grid.');
            return;
        }
    if (grid.fields.size) {
        scene.issue('The columns of a panel grid are named by their index.');
        return;
    }
    if (grid.positional.size) {
        scene.issue('A grid cell of a panel grid names its panel by its id.');
        return;
    }
    if (ganttOnly(grid)) {
        scene.issue(GANTT_ONLY);
        return;
    }
    const childSizes = new Map();
    for (const panel of panels.filter(p => p.child)) {
        if (profile !== 'panels.composed@1' || panel.child.record.profile === 'panels.composed@1' || refKey(panel.child.ref) === refKey(scene.view.ref)) {
            scene.issue('Only one child-view level is permitted in composed panels.');
            continue;
        }
        if (!scene.options.projectChild) {
            scene.issue('Child-view projection adapter is unavailable.');
            continue;
        }
        // Ask the same new-IR adapter for natural child geometry before allocating its panel.
        const child = scene.options.projectChild(panel.child, { x: scene.bounds.x, y: scene.bounds.y, width: 1050 * s, height: 650 * s });
        childSizes.set(panel, child.bounds);
    }
    const headSize = grid.header.font.size ?? 14, headWeight = grid.header.font.weight ?? 700, bodySize = grid.font.size ?? 12, titleSize = bodySize + 2, bodyLine = bodySize * 1.5, titleLine = titleSize + 6, headLine = headSize + 6;
    const wrapped = (text, space, size, weight = 400) => fitLines(scene, grid, text, space, size, weight);
    // The one-line and the widest-word widths of a panel's text, for sizing the tracks (section 3 of rendering-grid.md).
    const words = (text) => text.split(/[\s]+/).flatMap(word => word.split(/(?<=\/)/)).filter(Boolean);
    const measured = (panel) => {
        const pieces = [[panel.title, headSize, headWeight], ...panel.items.flatMap((item) => [[titleOf(item.record), titleSize, 600], [str(pathValue(item.record, 'content.text')), bodySize, 400]])].filter(([text]) => text);
        const child = childSizes.get(panel)?.width;
        const natural = child !== undefined ? child : Math.max(0, ...pieces.map(([text, size, weight]) => Math.max(0, ...text.split(/\r?\n/).map(line => scene.measure(line, size, weight))))), word = child !== undefined ? child : grid.wrap ? Math.max(0, ...pieces.map(([text, size, weight]) => Math.max(0, ...words(text).map(w => scene.measure(w, size, weight))))) : natural;
        return { natural: natural + padL + padR, word: word + padL + padR };
    };
    const specs = Array.from({ length: columns }, (_, i) => grid.columns.get(i)?.width ?? grid.columnWidth);
    const available = num(settings.width, scene.bounds.width);
    const target = grid.width === undefined ? undefined : grid.width.mode === 'fixed' ? grid.width.value : available;
    const tracks = trackWidths(specs, panels.map(panel => ({ column: panel.column, colspan: panel.colspan, ...measured(panel) })), gapX, target, grid.maxWidth);
    const width = sum(tracks) + gapX * (columns - 1), trackLeft = (column) => sum(tracks.slice(0, column)) + gapX * column;
    const panelWidth = (panel) => sum(tracks.slice(panel.column, panel.column + panel.colspan)) + gapX * (panel.colspan - 1);
    const alignOf = (panel) => grid.cells.get(panel.id)?.align ?? grid.columns.get(panel.column)?.align ?? grid.align;
    const valignOf = (panel) => grid.cells.get(panel.id)?.valign ?? grid.columns.get(panel.column)?.valign ?? grid.valign;
    const headings = new Map(panels.map(panel => [panel, wrapped(panel.title, panelWidth(panel) - padL - padR, headSize, headWeight)]));
    const headerSpec = grid.header.height, headerHeight = (panel) => headerSpec.mode === 'fixed' ? headerSpec.value : Math.max(headerSpec.min, headings.get(panel).length * headLine + 24 * s);
    const content = new Map(panels.map(panel => [panel, panel.items.map(item => ({ item, title: wrapped(titleOf(item.record), panelWidth(panel) - padL - padR, titleSize, 600), body: wrapped(str(pathValue(item.record, 'content.text')), panelWidth(panel) - padL - padR, bodySize) }))]));
    const itemHeight = (item) => item.title.length * titleLine + (item.body.some(Boolean) ? item.body.length * bodyLine : 0) + 25 * s;
    const rowSpec = (row) => grid.rows.get(row)?.height ?? grid.rowHeight;
    const rowHeights = Array.from({ length: rowCount }, (_, row) => { const spec = rowSpec(row); return spec.mode === 'fixed' ? spec.value : spec.min; });
    for (const panel of [...panels].sort((a, b) => a.rowspan - b.rowspan)) {
        const emotion = profile === 'panels.journey@1' && panel.id === 'emotions';
        const childHeight = childSizes.get(panel)?.height;
        const needed = headerHeight(panel) + (emotion ? 220 * s : childHeight !== undefined ? childHeight + padT + padB : 20 * s + sum(content.get(panel).map(itemHeight)));
        const rowsOf = Array.from({ length: panel.rowspan }, (_, k) => panel.row + k), flexible = rowsOf.filter(row => rowSpec(row).mode !== 'fixed');
        const existing = sum(rowsOf.map(row => rowHeights[row])) + gapY * (panel.rowspan - 1), extra = Math.max(0, needed - existing);
        if (flexible.length)
            for (const row of flexible)
                rowHeights[row] += extra / flexible.length;
    }
    rowHeights.forEach((height, row) => { const spec = rowSpec(row); if (spec.mode === 'auto' && height > spec.max)
        rowHeights[row] = spec.max; });
    const minimum = num(settings.height), current = sum(rowHeights) + gapY * (rowCount - 1), flexibleRows = rowHeights.map((_, row) => row).filter(row => rowSpec(row).mode !== 'fixed');
    if (minimum > current && flexibleRows.length)
        for (const row of flexibleRows)
            rowHeights[row] += (minimum - current) / flexibleRows.length;
    const rowTop = (row) => scene.bounds.y + sum(rowHeights.slice(0, row)) + row * gapY;
    surfaceBounds(scene, width, sum(rowHeights) + gapY * (rowCount - 1) + 24 * s);
    const frames = new Map();
    for (const panel of panels) {
        const cell = grid.cells.get(panel.id), column = grid.columns.get(panel.column), row = grid.rows.get(panel.row), parity = panel.row % 2 === 0 ? grid.stripeOdd : grid.stripeEven;
        const fill = cell?.background ?? row?.background ?? column?.background ?? parity ?? '#ffffff';
        const b = { x: scene.bounds.x + trackLeft(panel.column), y: rowTop(panel.row), width: panelWidth(panel), height: sum(rowHeights.slice(panel.row, panel.row + panel.rowspan)) + gapY * (panel.rowspan - 1) }, header = headerHeight(panel);
        frames.set(panel, b);
        const head = headings.get(panel), headAlign = grid.header.align, textColor = cell?.color;
        const headerFill = grid.header.background ? [box({ x: b.x, y: b.y, width: b.width, height: header }, grid.header.background, 'none')] : [];
        const headerStyle = { 'font-weight': headWeight, ...(grid.header.font.color ? { fill: grid.header.font.color } : {}) };
        const block = head.length * headLine, topOffset = grid.header.valign === 'middle' ? (header - block) / 2 : grid.header.valign === 'bottom' ? header - block - 10 * s : 14 * s;
        const headerText = head.flatMap((line, k) => alignedLine(scene, line, b.x + padL, b.width - padL - padR, headAlign, k === head.length - 1, b.y + Math.max(0, topOffset) + headSize + k * headLine, headSize, headerStyle, headWeight));
        scene.add(panel.title, b, [box(b, fill, outlineColour(grid), outlinePaint(grid)), ...headerFill, ...headerText, ...grid.header.borderNone ? [] : [path(`M${b.x},${b.y + header}h${b.width}`, grid.header.borderColor, 'none', rulePaint(grid.header))]], panel.source, [panel.source.ref], '', true);
        const headingEntry = scene.result.entries.at(-1);
        scene.result.entries[scene.result.entries.length - 1] = { ...headingEntry, item: { ...headingEntry.item, clip: { x: b.x - 1, y: b.y - 1, width: b.width + 2, height: b.height + 2 } } };
        if (panel.child && childSizes.has(panel) && scene.options.projectChild) {
            const natural = childSizes.get(panel);
            const childBounds = { x: b.x + padL + Math.max(0, b.width - padL - padR - natural.width) / 2, y: b.y + header + padT, width: natural.width, height: natural.height };
            const child = scene.options.projectChild(panel.child, childBounds);
            scene.result.entries.push(...child.entries.map(entry => ({ ...entry, item: { ...entry.item, occurrence: `panel:${panel.id}:${entry.item.occurrence}`, view: scene.view.ref, clip: entry.item.clip ? intersectClip(entry.item.clip, b) : b } })));
            scene.result.diagnostics.push(...child.diagnostics);
            scene.result.unavailable.push(...child.unavailable);
        }
        // Emotion records are measurements on the curve, not duplicate note cards.
        if (profile === 'panels.journey@1' && panel.id === 'emotions')
            continue;
        const list = content.get(panel), extent = sum(list.map(itemHeight)) - 12 * s, free = Math.max(0, b.height - header - 20 * s - extent), valign = valignOf(panel);
        const shift = valign === 'middle' ? free / 2 : valign === 'bottom' ? free : 0, align = alignOf(panel);
        let y = b.y + header + 26 * s + shift;
        for (const item of list) {
            const body = item.body.some(Boolean) ? item.body : [], h = itemHeight({ title: item.title, body }), contentBounds = { x: b.x + padL, y: y - 16 * s, width: b.width - padL - padR, height: h - 12 * s };
            const colour = textColor ? { fill: textColor } : grid.font.color ? { fill: grid.font.color } : {};
            const titleRuns = item.title.flatMap((line, k) => alignedLine(scene, line, contentBounds.x, contentBounds.width, align, k === item.title.length - 1, y + k * titleLine, titleSize, { 'font-weight': 600, ...colour }, 600));
            const bodyRuns = body.flatMap((line, k) => alignedLine(scene, line, contentBounds.x, contentBounds.width, align, k === body.length - 1, y + item.title.length * titleLine + k * bodyLine, bodySize, colour));
            scene.add([titleOf(item.item.record), str(pathValue(item.item.record, 'content.text'))].filter(Boolean).join(': '), contentBounds, [box(contentBounds, 'none', 'none'), ...titleRuns, ...bodyRuns], item.item, [item.item.ref], '', true);
            y += h;
        }
    }
    if (profile === 'panels.journey@1') {
        const phases = panels.filter(p => p.id.startsWith('phase-')).sort((a, b) => a.column - b.column), emotions = panels.find(p => p.id === 'emotions');
        if (phases.length < 2 || phases.length > 8 || !emotions) {
            scene.issue('Journey requires 2..8 phases and an emotions panel.');
            return;
        }
        const b = frames.get(emotions), top = b.y + headerHeight(emotions) + 34 * s, bottom = b.y + b.height - 30 * s, points = [], contributors = [], primitives = [];
        for (let value = 1; value <= 5; value++) {
            const y = bottom - (value - 1) / 4 * (bottom - top);
            primitives.push(path(`M${b.x + 34 * s},${y}H${b.x + b.width - 18 * s}`, '#dbe3ed'), label(String(value), b.x + 20 * s, y + 4 * s, 11, { 'text-anchor': 'middle' }));
        }
        for (const phase of phases) {
            const slug = phase.id.slice(6), matches = emotions.items.filter(item => pathValue(item.record, 'metadata.x_record.phase') === slug), item = matches[0], value = pathValue(item?.record, 'metadata.x_record.value');
            if (matches.length !== 1 || !item || !finite(value) || value < 1 || value > 5) {
                scene.issue('Journey emotions require one supplied 1..5 value for each phase.');
                continue;
            }
            const frame = frames.get(phase), point = [frame.x + frame.width / 2, bottom - (value - 1) / 4 * (bottom - top)];
            points.push(point);
            contributors.push(item.ref);
            primitives.push(ellipse(point[0], point[1], 5 * s, colors[0]), label(String(value), point[0], point[1] - 12 * s, 12, { 'font-weight': 700, 'text-anchor': 'middle' }));
        }
        if (points.length === phases.length) {
            primitives.unshift(path(pointsPath(points), colors[0], 'none', { 'stroke-width': 2.5 }));
            scene.add('Declared journey emotions', b, primitives, emotions.source, contributors, 'Scale 1–5. Straight segments connect supplied phase-ordered values.');
        }
    }
}
function drawPyramid(scene, panels) {
    const s = fontScale(scene), width = Math.max(num(scene.settings.width, scene.bounds.width), 560 * s), cx = scene.bounds.x + width / 2, noteWidth = 240 * s, gap = 10 * s;
    const content = panels.map(panel => panel.items.flatMap(item => lines(scene, titleOf(item.record) + (pathValue(item.record, 'content.text') ? ': ' + str(pathValue(item.record, 'content.text')) : ''), noteWidth, 11)));
    const bandHeight = Math.max(150 * s, ...content.map(text => (text.length * 17 + 48) * s)), height = panels.length * (bandHeight + gap) + 24 * s;
    surfaceBounds(scene, width + noteWidth + 36 * s, height);
    panels.forEach((panel, index) => {
        const topWidth = width * (index + 1) / (panels.length + 1), bottomWidth = width * (index + 2) / (panels.length + 1), y = scene.bounds.y + index * (bandHeight + gap), color = colors[index % colors.length], b = { x: cx - bottomWidth / 2, y, width: bottomWidth, height: bandHeight };
        const heading = lines(scene, panel.title, (topWidth + bottomWidth) / 2 - 32 * s, 14);
        scene.add(panel.title, b, [path(pointsPath([[cx - topWidth / 2, y], [cx + topWidth / 2, y], [cx + bottomWidth / 2, y + bandHeight], [cx - bottomWidth / 2, y + bandHeight]], true), color, color, { 'fill-opacity': .18, 'stroke-width': 1.6 }), ...block(heading, cx, y + bandHeight / 2 - (heading.length - 1) * 20 * s / 2 + 5 * s, 14, 20 * s, { 'text-anchor': 'middle', 'font-weight': 700 })], panel.source);
        let noteY = y + 26 * s;
        for (const item of panel.items) {
            const text = titleOf(item.record) + (pathValue(item.record, 'content.text') ? ': ' + str(pathValue(item.record, 'content.text')) : ''), wrapped = lines(scene, text, noteWidth, 11), x = cx + bottomWidth / 2 + 18 * s;
            scene.add(text, { x, y: noteY - 12 * s, width: noteWidth, height: wrapped.length * 17 * s }, block(wrapped, x, noteY, 11, 17 * s), item);
            noteY += wrapped.length * 17 * s + 8 * s;
        }
    });
}
function drawVenn(scene, panels) {
    if (panels.length < 2 || panels.length > 3) {
        scene.issue('Venn requires two or three set panels.');
        return;
    }
    const s = fontScale(scene), width = Math.max(640 * s, num(scene.settings.width, scene.bounds.width)), height = Math.max(440 * s, num(scene.settings.height, 600 * s));
    surfaceBounds(scene, width, height);
    const radius = Math.min(width, height) * .3, cx = scene.bounds.x + width / 2, cy = scene.bounds.y + height / 2 + 10 * s, distance = radius * .6;
    const centers = panels.length === 2 ? [[cx - radius * .5, cy], [cx + radius * .5, cy]] : [[cx - .866 * distance, cy - distance * .5], [cx + .866 * distance, cy - distance * .5], [cx, cy + distance]];
    panels.forEach((panel, i) => {
        const p = centers[i], dx = p[0] - cx, dy = p[1] - cy, d = Math.hypot(dx, dy), x = p[0] + dx / d * (radius + 18 * s), y = p[1] + dy / d * (radius + 18 * s), anchor = Math.abs(dx) < .1 ? 'middle' : dx < 0 ? 'end' : 'start';
        scene.add(panel.title, { x: p[0] - radius, y: p[1] - radius, width: radius * 2, height: radius * 2 }, [ellipse(p[0], p[1], radius, colors[i], { 'fill-opacity': .16, stroke: colors[i], 'stroke-width': 1.8 }), label(panel.title, x, y + 4 * s, 14, { 'text-anchor': anchor, 'font-weight': 600 })], panel.source);
    });
    const members = new Map();
    panels.forEach(panel => panel.items.forEach(item => members.set(refKey(item.ref), item)));
    const groups = new Map();
    for (const item of members.values()) {
        const ids = array(pathValue(item.record, 'metadata.x_sets')).map(String), mask = panels.reduce((mask, p, i) => ids.includes(p.id) ? mask | (1 << i) : mask, 0);
        if (!mask || ids.some(id => !panels.some(p => p.id === id))) {
            scene.issue('Venn member declares an unknown set.');
            continue;
        }
        const appearances = panels.filter(p => p.items.some(i => refKey(i.ref) === refKey(item.ref))).map(p => p.id);
        if (ids.length !== appearances.length || ids.some(id => !appearances.includes(id)))
            scene.issue('Venn membership does not match declared panel appearances.');
        groups.set(mask, [...groups.get(mask) ?? [], item]);
    }
    const locations = panels.length === 2 ? { 1: [cx - radius * .9, cy], 2: [cx + radius * .9, cy], 3: [cx, cy] } : { 1: [cx - radius * .9, cy - radius * .45], 2: [cx + radius * .9, cy - radius * .45], 3: [cx, cy - radius * .65], 4: [cx, cy + radius * 1.1], 5: [cx - radius * .5, cy + radius * .45], 6: [cx + radius * .5, cy + radius * .45], 7: [cx, cy + radius * .05] };
    for (let mask = 1; mask < (1 << panels.length); mask++) {
        const p = locations[mask], items = groups.get(mask) ?? [];
        scene.add(`Declared membership ${mask}: ${items.length}`, { x: p[0] - 10, y: p[1] - 10, width: 20, height: 20 }, [label(String(items.length), p[0], p[1] + 4, 14, { 'text-anchor': 'middle', 'font-weight': 700 })], items[0] ?? scene.view, items.map(i => i.ref), 'Schematic areas do not encode cardinality.');
    }
}
export function intersectClip(a, b) {
    const x = Math.max(a.x, b.x), y = Math.max(a.y, b.y);
    return { x, y, width: Math.max(0, Math.min(a.x + a.width, b.x + b.width) - x), height: Math.max(0, Math.min(a.y + a.height, b.y + b.height) - y) };
}
/** Civil milliseconds encode selected-zone calendar fields on a UTC-shaped axis. */
const civilFormatters = new Map();
export function civilTime(instant, zone) {
    let formatter = civilFormatters.get(zone);
    if (!formatter) {
        if (civilFormatters.size >= 64)
            civilFormatters.clear();
        formatter = new Intl.DateTimeFormat('en-CA', { timeZone: zone, calendar: 'iso8601', numberingSystem: 'latn', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });
        civilFormatters.set(zone, formatter);
    }
    const parts = formatter.formatToParts(instant);
    const get = (type) => Number(parts.find(part => part.type === type)?.value);
    const result = new Date(0);
    result.setUTCFullYear(get('year'), get('month') - 1, get('day'));
    result.setUTCHours(get('hour'), get('minute'), get('second'), ((instant % 1000) + 1000) % 1000);
    return result.getTime();
}
export function timelineMoment(value, zone) {
    const parsed = numericDate(value);
    if (parsed === undefined)
        throw new Error('Timeline dates must be ISO dates or zoned timestamps.');
    const dateOnly = typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value);
    if (!dateOnly)
        return { instant: parsed, civil: civilTime(parsed, zone), dateOnly };
    let instant = parsed;
    for (let i = 0; i < 6; i++) {
        const delta = parsed - civilTime(instant, zone);
        if (delta === 0)
            return { instant, civil: parsed, dateOnly };
        instant += delta;
    }
    throw new Error('The date has no unambiguous midnight in the selected timezone.');
}
export function businessDays(start, end, weekdays, holidays = []) {
    const day = 86400000;
    if (!finite(start) || !finite(end) || end < start)
        throw new Error('End precedes start or the calendar boundary is not finite.');
    if (Math.ceil(end / day) - Math.floor(start / day) > 366000)
        throw new Error('Calendar span exceeds 366000 days.');
    if (weekdays.some(value => !Number.isInteger(value) || value < 1 || value > 7) || new Set(weekdays).size !== weekdays.length)
        throw new Error('Weekdays must be distinct ISO weekday numbers 1..7.');
    if (new Set(holidays).size !== holidays.length || holidays.some(value => !/^\d{4}-\d{2}-\d{2}$/.test(value) || numericDate(value) === undefined))
        throw new Error('Holidays must be distinct valid date-only values.');
    const excluded = new Set(holidays);
    let result = 0;
    for (let cursor = start; cursor < end;) {
        const next = Math.min(end, (Math.floor(cursor / day) + 1) * day), date = new Date(cursor);
        if (weekdays.includes((date.getUTCDay() + 6) % 7 + 1) && !excluded.has(date.toISOString().slice(0, 10)))
            result += (next - cursor) / day;
        cursor = next;
    }
    return result;
}
export function businessCalendarPosition(start, end, weekdays, holidays = []) {
    businessDays(start, start, weekdays, holidays);
    const day = 86400000, first = Math.floor(start / day), last = Math.ceil(end / day), length = last - first;
    if (length < 0 || length > 366000)
        throw new Error('Calendar span exceeds 366000 days or end precedes start.');
    const prefix = new Float64Array(length + 1), active = new Uint8Array(length), excluded = new Set(holidays);
    for (let i = 0; i < length; i++) {
        const date = new Date((first + i) * day);
        active[i] = weekdays.includes((date.getUTCDay() + 6) % 7 + 1) && !excluded.has(date.toISOString().slice(0, 10)) ? 1 : 0;
        prefix[i + 1] = prefix[i] + active[i];
    }
    const coordinate = (time) => {
        const relative = time - first * day, index = Math.floor(relative / day);
        if (index === length && relative === length * day)
            return prefix[length];
        if (index < 0 || index >= length)
            throw new Error('Calendar position lies outside its planned interval.');
        return prefix[index] + (relative - index * day) / day * active[index];
    };
    const base = coordinate(start);
    return time => coordinate(time) - base;
}
export function drawTimeline(scene) {
    const settings = scene.settings, data = scene.data(), startKey = str(settings.start, 'start'), endKey = str(settings.end, 'end'), labelKey = str(settings.label, 'label'), zone = str(settings.timezone, 'UTC'), calendar = str(settings.calendar, 'gregorian');
    if (!['gregorian', 'fiscal', 'business'].includes(calendar)) {
        scene.issue('Timeline calendar must be gregorian, fiscal or business.');
        return;
    }
    let formatter, items;
    try {
        formatter = new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' });
        // A group of a gantt chart may be written without dates: it takes those of its leaves (rendering-grid.md, 14.14); until then it holds a placeholder.
        const parentField = scene.view.record.profile === 'timeline.gantt@1' && object(settings.grid).hierarchy !== undefined ? str(object(object(settings.grid).hierarchy).parent) : '', summaryOn = object(object(settings.grid).hierarchy).summary !== false;
        const referenced = new Set(parentField && summaryOn ? data.map(datum => valueAt(datum.values, parentField)).filter(v => v !== undefined && v !== null && v !== '').map(String) : []);
        const isParent = (datum) => [datum.source.ref.id, valueAt(datum.values, 'id')].some(id => id !== undefined && id !== null && id !== '' && referenced.has(String(id)));
        items = data.map(datum => { const own = valueAt(datum.values, startKey), undated = (own === undefined || own === null || own === '') && isParent(datum), rawStart = undated ? '1970-01-01' : own, rawEnd = undated ? undefined : valueAt(datum.values, endKey); return { datum, start: timelineMoment(rawStart, zone), end: timelineMoment(rawEnd == null ? rawStart : rawEnd, zone) }; });
    }
    catch (error) {
        scene.issue(`Timezone/date ${zone}: ${errorText(error)}`);
        return;
    }
    if (items.some(item => item.end.instant < item.start.instant)) {
        scene.issue('Timeline end cannot precede start.');
        return;
    }
    if (!items.length)
        return;
    // Windows (gantt only): records whose `window` field lists the rows they apply to; they are not rows, they shade the rows named behind the bars.
    const windowKey = str(scene.view.record.profile) === 'timeline.gantt@1' ? str(settings.window) : '', windows = [];
    if (windowKey) {
        items = items.filter(item => { if (!Array.isArray(valueAt(item.datum.values, windowKey)))
            return true; windows.push(item); return false; });
        if (!items.length) {
            scene.issue('A timeline has only windows and no row.');
            return;
        }
    }
    const calendarSettings = { ...object(scene.effective.calendar), ...object(scene.view.record.calendar) }, weekdays = Array.isArray(calendarSettings.weekdays) ? array(calendarSettings.weekdays).filter(finite) : [1, 2, 3, 4, 5], holidays = array(calendarSettings.holidays).map(String), fiscal = num(settings.fiscal_year_start, num(calendarSettings.fiscal_start_month, 1));
    if (!Number.isInteger(fiscal) || fiscal < 1 || fiscal > 12) {
        scene.issue('Fiscal year start must be in 1..12.');
        return;
    }
    const coordinate = (moment) => calendar === 'business' ? moment.civil : moment.instant;
    const gantt = str(scene.view.record.profile) === 'timeline.gantt@1', hierarchyRaw = object(object(settings.grid).hierarchy), parentKey = gantt && typeof hierarchyRaw.parent === 'string' ? hierarchyRaw.parent : '';
    const nodes = new Map(), idsOf = (item) => [item.datum.source.ref.id, valueAt(item.datum.values, 'id')].filter(id => id !== undefined && id !== null && id !== '').map(String);
    if (parentKey) {
        const byId = new Map(), roots = [], ordered = [];
        for (const item of items) {
            nodes.set(item, { item, level: 0, children: [] });
            for (const id of idsOf(item))
                byId.set(id, item);
        }
        for (const item of items) {
            const raw = valueAt(item.datum.values, parentKey), node = nodes.get(item);
            if (raw === undefined || raw === null || raw === '') {
                roots.push(node);
                continue;
            }
            const parent = byId.get(String(raw));
            if (!parent || parent === item) {
                scene.issue('A timeline parent is not one of the records.');
                return;
            }
            node.parent = nodes.get(parent);
            node.parent.children.push(node);
        }
        const visit = (node, level) => { node.level = level; ordered.push(node.item); node.children.forEach(child => visit(child, level + 1)); };
        roots.forEach(root => visit(root, 0));
        if (ordered.length !== items.length) {
            scene.issue('Timeline parents form a cycle.');
            return;
        }
        items = ordered;
        const summarise = (node) => {
            if (!node.children.length)
                return;
            node.children.forEach(summarise);
            const kids = node.children.map(child => child.item);
            node.item.start = kids.reduce((a, b) => coordinate(a.start) <= coordinate(b.start) ? a : b).start;
            node.item.end = kids.reduce((a, b) => coordinate(a.end) >= coordinate(b.end) ? a : b).end;
        };
        roots.forEach(summarise);
    }
    const minimum = Math.min(...[...items, ...windows].map(item => coordinate(item.start))), maximum = Math.max(...[...items, ...windows].map(item => coordinate(item.end))), position = (moment) => calendar === 'business' ? businessPosition(moment.civil) : moment.instant - minimum;
    let businessPosition = time => time - minimum;
    let span;
    try {
        businessDays(minimum, minimum, weekdays, holidays);
        if (calendar === 'business')
            businessPosition = businessCalendarPosition(minimum, maximum, weekdays, holidays);
        span = (calendar === 'business' ? businessPosition(maximum) : maximum - minimum) || 1;
    }
    catch (error) {
        scene.issue(errorText(error));
        return;
    }
    // The groups shown closed: those the file declares, then the session's own choices (a viewer's open and close, never written to the file).
    const session = object(settings.session), s = fontScale(scene), declaredIds = new Set(array(hierarchyRaw.collapsed).map(String)), closedIds = new Set(array(session.closed).map(String)), openedIds = new Set(array(session.open).map(String));
    // A group is shown closed when the file declares it so or the session closed it, unless the session opened it (the person's own choice wins).
    const isClosed = (item) => { const ids = idsOf(item); return ids.some(id => openedIds.has(id)) ? false : ids.some(id => closedIds.has(id) || declaredIds.has(id)); };
    const hidden = (item) => { for (let node = nodes.get(item)?.parent; node; node = node.parent)
        if (isClosed(node.item))
            return true; return false; };
    const rows = items.filter(item => !hidden(item)), names = rows.map(item => String(valueAt(item.datum.values, labelKey) ?? titleOf(item.datum.source.record)));
    const progressKey = str(settings.progress, 'progress'), barSettings = object(settings.bar);
    // The label columns are a grid (rendering-grid.md, sections 13 and 14): auto width from the widest text, rows as tall as their lines and the bar, stripes, alignment and overrides.
    const read = readGrid(settings.grid, s, { padding: { x: 12, y: gantt ? 6 : 9 }, gap: 0, rowMin: gantt ? 32 : 40, align: 'left', valign: 'middle', lineHeight: 1.5, borderColor: '#e2e8f0', headFont: { size: 12, weight: 600 } });
    if (typeof read === 'string') {
        scene.issue(read);
        return;
    }
    const grid = read, padL = grid.padL, padR = grid.padR, padT = grid.padT, padB = grid.padB, textSize = grid.font.size ?? 12, textWeight = grid.font.weight ?? 400, textLine = textSize * (grid.lineHeight ?? 1.5), headWanted = object(object(settings.grid).header).visible, showHead = gantt ? headWanted !== false : headWanted === true;
    if (!gantt && grid.fields.size) {
        scene.issue('The columns of a timeline are named by their index.');
        return;
    }
    if (!gantt && ganttOnly(grid)) {
        scene.issue(GANTT_ONLY);
        return;
    }
    if (!gantt && [...grid.columns.keys()].some(index => index > 0)) {
        scene.issue('A grid column index is beyond the last column.');
        return;
    }
    if (grid.cells.size) {
        scene.issue('A grid cell of a timeline names its row by its place.');
        return;
    }
    const colList = gantt ? (grid.ordered.length ? grid.ordered : [{ field: labelKey }]) : [grid.columns.get(0) ?? {}], nCols = colList.length;
    for (const [place, cell] of grid.positional) {
        const [r, c] = place.split(':').map(Number);
        if (r >= rows.length || c >= nCols) {
            scene.issue('A grid cell is outside the grid.');
            return;
        }
        if ((cell.rowspan ?? 1) > 1 || (cell.colspan ?? 1) > 1) {
            scene.issue('The rows of a timeline cannot be merged.');
            return;
        }
    }
    // The share done of every record: a leaf's own field, a group's mean of the leaves under it weighted by their length (rendering-grid.md, section 14).
    const clampShare = (value) => typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
    const progress = new Map();
    const share = (item) => {
        const node = nodes.get(item);
        if (!node || !node.children.length) {
            const own = clampShare(valueAt(item.datum.values, progressKey));
            progress.set(item, own);
            return own;
        }
        const leaves = [], collect = (n) => n.children.length ? n.children.forEach(collect) : leaves.push(n.item);
        collect(node);
        const weights = leaves.map(leaf => Math.max(0, position(leaf.end) - position(leaf.start))), total = sum(weights), values = leaves.map(leaf => clampShare(valueAt(leaf.datum.values, progressKey)));
        const mean = total > 0 ? sum(values.map((v, k) => v * weights[k])) / total : sum(values) / values.length;
        progress.set(item, mean);
        return mean;
    };
    if (gantt)
        items.forEach(share);
    const kindOf = (c) => colList[c]?.kind ?? (gantt && c === 0 && grid.hierarchy ? 'hierarchy' : 'text');
    const markerSlot = (grid.hierarchy?.marker ?? 'none') === 'triangle' ? 14 * s : 0, levelOf = (item) => nodes.get(item)?.level ?? 0, isGroup = (item) => (grid.hierarchy?.summary ?? true) && (nodes.get(item)?.children.length ?? 0) > 0;
    const cellText = (item, row, c) => {
        const kind = kindOf(c), field = colList[c]?.field ?? (c === 0 ? labelKey : '');
        if (kind === 'progress_ring' || kind === 'percent')
            return `${Math.round(field === progressKey || !field ? progress.get(item) ?? 0 : clampShare(valueAt(item.datum.values, field)))}%`;
        const value = field === labelKey || !field ? names[row] : valueAt(item.datum.values, field);
        return value === undefined || value === null ? '' : String(value);
    };
    const indentOf = (item, c) => kindOf(c) === 'hierarchy' ? levelOf(item) * (grid.hierarchy?.indent ?? 16) * s + markerSlot : kindOf(c) === 'progress_ring' ? 22 * s : 0;
    const tableCells = rows.flatMap((item, row) => colList.map((column, c) => ({ row, column: c, rowspan: 1, colspan: 1, text: cellText(item, row, c), size: textSize, weight: isGroup(item) && kindOf(c) === 'hierarchy' ? 600 : textWeight, lineHeight: textLine, indent: indentOf(item, c), ...(column.wrap !== undefined ? { wrap: column.wrap } : {}) })));
    const layout = layoutTable(scene, grid, { columns: nCols, rows: rows.length, cells: tableCells, specs: colList.map((column, c) => { const spec = column.width ?? (c === 0 && object(settings.grid).column_width === undefined ? { ...grid.columnWidth, min: Math.max(grid.columnWidth.min, 120 * s) } : grid.columnWidth), title = column.title ?? ''; if (!showHead || !title || spec.mode !== 'auto')
            return spec; const need = textNeeds(scene, title, grid.header.font.size ?? 12, grid.header.font.weight ?? 600).natural + (padL + padR); return { ...spec, min: Math.max(spec.min, Math.min(spec.max, need)) }; }), rowSpec: row => grid.rows.get(row)?.height ?? grid.rowHeight, target: undefined, padL, padR, padT, padB, gapX: 0, gapY: 0 });
    const first = [...items, ...windows].reduce((a, b) => coordinate(a.start) < coordinate(b.start) ? a : b).start, last = [...items, ...windows].reduce((a, b) => coordinate(a.end) > coordinate(b.end) ? a : b).end;
    // The weekly scale (gantt only): a tick at every first day of a week (Monday unless `week_start` says otherwise) strictly inside the axis; fewer than two of them, and the chart keeps the automatic scale.
    const weekStart = Math.max(0, ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'].indexOf(str(settings.week_start, 'monday')));
    const scaleName = gantt ? str(settings.scale, 'week') : 'auto', weekTicks = [];
    if (scaleName === 'week')
        for (let day = Math.floor(first.civil / 86400000); day * 86400000 <= last.civil; day++) {
            if ((day + 3) % 7 !== weekStart)
                continue;
            const tick = timelineMoment(new Date(day * 86400000).toISOString().slice(0, 10), zone);
            if (coordinate(tick) > minimum && coordinate(tick) < maximum && (!weekTicks.length || position(tick) > position(weekTicks[weekTicks.length - 1])))
                weekTicks.push(tick);
        }
    const weekly = weekTicks.length >= 2;
    const colLeft = (c) => scene.bounds.x + sum(layout.widths.slice(0, c)), labelWidth = sum(layout.widths), width = Math.max(360 * s, num(settings.width, scene.bounds.width) - labelWidth - 16 * s), left = scene.bounds.x + labelWidth, axis = scene.bounds.y + (calendar === 'fiscal' || weekly ? 52 : 36) * s;
    const nameLines = layout.lines, rowHeights = layout.heights, bodyHeight = sum(rowHeights);
    // A gantt chart keeps 8 s clear at each end of its axis, so a diamond on the first or the last day is whole (rendering-grid.md, 14.13); the other timelines map the axis edge to edge.
    const inset = gantt ? 8 * s : 0, plotLeft = left + inset, plotWidth = width - 2 * inset;
    // The window of a row: the windows that name it (by id or by label), checked before anything is drawn.
    const windowsOf = new Map();
    for (const window of windows) {
        const wanted = array(valueAt(window.datum.values, windowKey)).map(String), missing = wanted.filter(name => !items.some(item => idsOf(item).includes(name) || String(valueAt(item.datum.values, labelKey) ?? titleOf(item.datum.source.record)) === name));
        if (missing.length) {
            scene.issue(`A window names a row that does not exist: ${missing[0]}.`);
            return;
        }
        for (const item of items)
            if (wanted.some(name => idsOf(item).includes(name) || String(valueAt(item.datum.values, labelKey) ?? titleOf(item.datum.source.record)) === name))
                windowsOf.set(item, [...windowsOf.get(item) ?? [], window]);
    }
    // The critical path (gantt only, option `critical_path`): along the dependencies, a task is critical when it cannot move later without moving the end (latest finish = the earliest of its successors' latest starts, the last task's own end for the last ones).
    const critical = new Set(), criticalLinks = new Set();
    if (gantt && settings.critical_path === true) {
        const byKey = new Map(items.map(item => [refKey(item.datum.source.ref), item])), edges = [], successors = new Map();
        for (const ref of array(settings.dependencies)) {
            const relation = resolveRecord(scene.all, ref, scene.view.file), ends = relation ? array(relation.record.endpoints).map(end => resolveRecord(scene.all, object(end).definition, relation.file)) : [];
            const from = ends[0] ? byKey.get(refKey(ends[0].ref)) : undefined, to = ends[1] ? byKey.get(refKey(ends[1].ref)) : undefined;
            if (!from || !to || isGroup(from) || isGroup(to))
                continue;
            edges.push([from, to, refKey(relation.ref)]);
            successors.set(from, [...successors.get(from) ?? [], to]);
        }
        const projectEnd = Math.max(...items.filter(item => !isGroup(item)).map(item => position(item.end))), latest = new Map(), walking = new Set();
        let cyclic = false;
        const latestFinish = (item) => {
            if (latest.has(item))
                return latest.get(item);
            if (walking.has(item)) {
                cyclic = true;
                return projectEnd;
            }
            walking.add(item);
            const next = successors.get(item) ?? [], value = next.length ? Math.min(...next.map(n => latestFinish(n) - (position(n.end) - position(n.start)))) : projectEnd;
            walking.delete(item);
            latest.set(item, value);
            return value;
        };
        const linked = new Set(edges.flatMap(([a, b]) => [a, b]));
        for (const item of linked)
            if (latestFinish(item) - position(item.end) <= 1e-9)
                critical.add(item);
        if (cyclic) {
            scene.issue('Timeline dependencies form a cycle.');
            return;
        }
        for (const [a, b, key] of edges)
            if (critical.has(a) && critical.has(b) && Math.abs(position(b.start) - position(a.end)) <= 1e-9)
                criticalLinks.add(key);
    }
    const caption = lines(scene, `${calendar[0].toUpperCase() + calendar.slice(1)} calendar · ${zone} · Intervals are end-exclusive; diamonds are milestones.` + (calendar === 'business' ? ' Non-working weekdays and holidays are excluded.' : '') + (critical.size ? ' Red outlines mark the critical path.' : '') + (windows.length ? ` Shaded bands are windows: ${windows.map(w => String(valueAt(w.datum.values, labelKey) ?? titleOf(w.datum.source.record))).join(', ')}.` : ''), labelWidth + width, 11);
    // A legend of the colours when the bars are coloured by a field (gantt only): a swatch and the value, in the order the values first appear, wrapped to the width of the chart (rendering-grid.md, 14.15).
    const legendField = gantt ? str(barSettings.color) : '', legendKeys = legendField && legendField !== 'parent' ? [...new Set(rows.map(row => valueAt(row.datum.values, legendField)))] : [];
    const legendText = (key) => key === undefined || key === null || key === '' ? '(no value)' : String(key), legendPlace = [];
    let legendRows = 0;
    if (legendKeys.length) {
        let lx = 0;
        legendRows = 1;
        for (const key of legendKeys) {
            const need = (10 + 6) * s + scene.measure(legendText(key), 11) + 16 * s;
            if (lx > 0 && lx + need > labelWidth + width) {
                legendRows++;
                lx = 0;
            }
            legendPlace.push({ x: lx, y: legendRows - 1, key });
            lx += need;
        }
    }
    const legendHeight = legendRows ? (legendRows * 18 + 8) * s : 0;
    surfaceBounds(scene, labelWidth + width + 16 * s, axis - scene.bounds.y + bodyHeight + (caption.length * 16 + 30) * s + legendHeight);
    const format = (moment) => {
        const date = new Date(moment.civil), base = moment.dateOnly ? date.toISOString().slice(0, 10) : formatter.format(moment.instant);
        const month = date.getUTCMonth() + 1, fiscalYear = date.getUTCFullYear() + (fiscal > 1 && month >= fiscal ? 1 : 0), quarter = Math.floor((month - fiscal + 12) % 12 / 3) + 1;
        return base + (calendar === 'fiscal' ? ` · FY${fiscalYear} Q${quarter}` : '');
    };
    const ticks = [first], tickCount = Math.max(2, Math.min(7, Math.floor(width / ((calendar === 'fiscal' ? 200 : 110) * s)))), days = (last.civil - first.civil) / 86400000;
    if (days >= 1) {
        const step = Math.max(1, Math.ceil(days / tickCount));
        for (let civil = (Math.floor(first.civil / 86400000) + step) * 86400000; civil < last.civil; civil += step * 86400000) {
            const tick = timelineMoment(new Date(civil).toISOString().slice(0, 10), zone);
            if (coordinate(tick) > minimum && coordinate(tick) < maximum)
                ticks.push(tick);
        }
    }
    else if (maximum > minimum) {
        for (let i = 1; i < tickCount; i++) {
            const instant = first.instant + (last.instant - first.instant) * i / tickCount;
            ticks.push({ instant, civil: civilTime(instant, zone), dateOnly: false });
        }
    }
    if (last.instant !== first.instant)
        ticks.push(last);
    const tickText = (moment) => days < 1 && !moment.dateOnly ? new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(moment.instant) : format(moment);
    const axisPrimitives = [path(`M${left},${axis}h${width}`)];
    let previous = -Infinity;
    if (weekly) {
        // Every k-th Monday, k the least whole number that leaves 40 units between two of them; the band above names the months.
        const spacing = (position(weekTicks[1]) - position(weekTicks[0])) / span * plotWidth, every = Math.max(1, Math.ceil(40 * s / Math.max(spacing, 1e-6)));
        weekTicks.forEach((tick, i) => {
            if (i % every !== 0)
                return;
            const x = plotLeft + position(tick) / span * plotWidth, text = String(new Date(tick.civil).getUTCDate()).padStart(2, '0');
            axisPrimitives.push(path(`M${x},${axis - 26 * s}v${bodyHeight + 26 * s}`, '#dbe3ed'), label(text, x + 3 * s, axis - 10 * s, 10));
        });
        const spans = [first];
        for (let cursor = Date.UTC(new Date(first.civil).getUTCFullYear(), new Date(first.civil).getUTCMonth() + 1, 1); cursor < last.civil; cursor = Date.UTC(new Date(cursor).getUTCFullYear(), new Date(cursor).getUTCMonth() + 1, 1)) {
            const at = timelineMoment(new Date(cursor).toISOString().slice(0, 10), zone);
            if (coordinate(at) > minimum && coordinate(at) < maximum)
                spans.push(at);
        }
        spans.forEach((moment, i) => {
            const x = plotLeft + position(moment) / span * plotWidth, next = i + 1 < spans.length ? plotLeft + position(spans[i + 1]) / span * plotWidth : plotLeft + plotWidth, date = new Date(moment.civil), text = monthLabel(str(settings.language, 'en'), date.getUTCMonth(), date.getUTCFullYear());
            if (i > 0)
                axisPrimitives.push(path(`M${x},${axis - 52 * s}v${26 * s}`, '#dbe3ed'));
            if (next - x >= scene.measure(text, 10) + 6 * s)
                axisPrimitives.push(label(text, x + 3 * s, axis - 34 * s, 10, { 'font-weight': 600 }));
        });
    }
    else
        ticks.forEach((tick, i) => {
            const x = plotLeft + position(tick) / span * plotWidth, text = tickText(tick), anchor = i === 0 ? 'start' : i === ticks.length - 1 ? 'end' : 'middle', textWidth = scene.measure(text, 10), textLeft = x - (anchor === 'middle' ? textWidth / 2 : anchor === 'end' ? textWidth : 0);
            axisPrimitives.push(path(`M${x},${axis}v${bodyHeight}`, '#dbe3ed'));
            // Always retain both endpoints; omit an intermediate label when it would collide.
            if (i !== 0 && i !== ticks.length - 1 && (textLeft < previous + 10 * s || x + textWidth / 2 > left + width - scene.measure(tickText(last), 10) - 12 * s))
                return;
            axisPrimitives.push(label(text, x, axis - 10 * s, 10, { 'text-anchor': anchor }));
            previous = textLeft + textWidth;
        });
    scene.add('Timeline axis', { x: left, y: scene.bounds.y, width, height: axis - scene.bounds.y + bodyHeight }, axisPrimitives);
    const stripe = (index) => index % 2 === 0 ? grid.stripeOdd : grid.stripeEven;
    const rowBackground = (index, top, height) => {
        const whole = grid.rows.get(index)?.background ?? stripe(index);
        return [...whole ? [box({ x: scene.bounds.x, y: top, width: labelWidth + width, height }, whole, 'none')] : [], ...colList.flatMap((column, c) => { const label = grid.positional.get(`${index}:${c}`)?.background ?? column.background; return label ? [box({ x: colLeft(c), y: top, width: layout.widths[c], height }, label, 'none')] : []; })];
    };
    // The text of a cell, and for a ring the ring: aligned across and down in the cell, the indent of a tree before the text.
    const labelText = (index, top, height) => rowCells(index, top, height);
    const toggles = new Map();
    const rowCells = (index, top, height) => colList.flatMap((column, c) => {
        const place = grid.positional.get(`${index}:${c}`), item = rows[index], align = place?.align ?? column.align ?? (kindOf(c) === 'percent' ? 'right' : grid.align), valign = place?.valign ?? column.valign ?? grid.valign, lineList = nameLines[index * nCols + c];
        const used = lineList.length * textLine, offset = valign === 'middle' ? (height - used) / 2 : valign === 'bottom' ? height - used - padB : padT, colour = place?.color ?? grid.font.color, weight = isGroup(item) && kindOf(c) === 'hierarchy' ? 600 : textWeight;
        const x0 = colLeft(c) + padL + indentOf(item, c), room = layout.widths[c] - (padL + padR) - indentOf(item, c), first = top + Math.max(0, offset) + textLine / 2 + textSize * .35;
        const style = { ...colour ? { fill: colour } : {}, ...weight === 400 ? {} : { 'font-weight': weight } };
        const text = lineList.flatMap((line, k) => alignedLine(scene, line, x0, room, align, k === lineList.length - 1, first + k * textLine, textSize, style, weight));
        const decoration = [];
        if (kindOf(c) === 'hierarchy' && markerSlot && isGroup(item)) {
            // A triangle, pointing down when the group is open and right when it is collapsed (drawn, so it does not depend on a font).
            const closed = isClosed(item), mx = colLeft(c) + padL + levelOf(item) * (grid.hierarchy?.indent ?? 16) * s + 1 * s, my = top + height / 2;
            if (hierarchyRaw.marker !== 'none')
                toggles.set(item, { group: idsOf(item).at(-1) ?? '', closed, bounds: { x: mx - 4 * s, y: top, width: 16 * s, height } });
            decoration.push(path(closed ? `M${mx},${my - 4 * s}L${mx + 6 * s},${my}L${mx},${my + 4 * s}Z` : `M${mx - 1 * s},${my - 3 * s}L${mx + 7 * s},${my - 3 * s}L${mx + 3 * s},${my + 4 * s}Z`, '#64748b', '#64748b'));
        }
        if (kindOf(c) === 'progress_ring') {
            const cx = colLeft(c) + padL + 8 * s, cy = top + height / 2, share100 = progress.get(item) ?? clampShare(valueAt(item.datum.values, colList[c]?.field ?? progressKey)), r = 8 * s;
            decoration.push(path(`M${cx - r},${cy}a${r},${r} 0 1,0 ${2 * r},0a${r},${r} 0 1,0 ${-2 * r},0`, '#e5e7eb', 'none', { 'stroke-width': 2 * s }));
            if (share100 >= 99.5)
                decoration.push(path(`M${cx - r},${cy}a${r},${r} 0 1,0 ${2 * r},0a${r},${r} 0 1,0 ${-2 * r},0`, rowColor(item), 'none', { 'stroke-width': 2 * s }));
            else if (share100 > 0) {
                const angle = share100 / 100 * 2 * Math.PI, ex = cx + r * Math.sin(angle), ey = cy - r * Math.cos(angle);
                decoration.push(path(`M${cx},${cy - r}A${r},${r} 0 ${share100 > 50 ? 1 : 0},1 ${ex},${ey}`, rowColor(item), 'none', { 'stroke-width': 2 * s }));
            }
        }
        return [...decoration, ...text];
    });
    // The colour of a row: one for each group (the top record of its branch) or for each value of a field; a plain timeline colours by row.
    const colourKey = str(barSettings.color), groupOrder = new Map();
    const rowColor = (item) => {
        if (!gantt)
            return colors[rows.indexOf(item) % colors.length];
        let key = item;
        if (colourKey && colourKey !== 'parent')
            key = valueAt(item.datum.values, colourKey);
        else {
            let node = nodes.get(item);
            while (node?.parent)
                node = node.parent;
            key = node?.item ?? item;
        }
        if (!groupOrder.has(key))
            groupOrder.set(key, groupOrder.size);
        return colors[groupOrder.get(key) % colors.length];
    };
    const mix = (hex, amount) => { const n = parseInt(hex.slice(1), 16), c = [n >> 16 & 255, n >> 8 & 255, n & 255].map(v => Math.round(v + (255 - v) * amount)); return '#' + c.map(v => v.toString(16).padStart(2, '0')).join(''); };
    if (showHead)
        colList.forEach((column, c) => {
            if (!column.title && !grid.header.background)
                return; // nothing to draw: no title and no band
            const hb = { x: colLeft(c), y: scene.bounds.y, width: layout.widths[c], height: axis - scene.bounds.y }, headSize = grid.header.font.size ?? 12, headWeight = grid.header.font.weight ?? 600, title = column.title ?? '';
            const headLines = title ? fitLines(scene, grid, title, hb.width - (padL + padR), headSize, headWeight) : [], used = headLines.length * (headSize + 6), offset = grid.header.valign === 'middle' ? (hb.height - used) / 2 : grid.header.valign === 'bottom' ? hb.height - used - padB : padT;
            scene.add(title || 'Timeline heading', hb, [...grid.header.background ? [box(hb, grid.header.background, 'none')] : [], ...headLines.flatMap((line, k) => alignedLine(scene, line, hb.x + padL, hb.width - (padL + padR), grid.header.align, k === headLines.length - 1, hb.y + Math.max(0, offset) + k * (headSize + 6) + (headSize + 6) / 2 + headSize * .35, headSize, { 'font-weight': headWeight, ...grid.header.font.color ? { fill: grid.header.font.color } : {} }, headWeight))]);
        });
    const byRef = new Map(), rowSpan = new Map();
    let rowTop = axis;
    const barHeight = (gantt ? num(barSettings.height, 18) : 22) * s, radius = (gantt ? num(barSettings.radius, 4) : 0) * s, fillMode = str(barSettings.progress, 'darker');
    rows.forEach((item, index) => {
        const x = plotLeft + position(item.start) / span * plotWidth, end = plotLeft + position(item.end) / span * plotWidth, height = rowHeights[index], group = gantt && isGroup(item), thick = group ? 10 * s : barHeight, y = rowTop + (height - thick) / 2, b = { x, y, width: Math.max(4 * s, end - x), height: thick }, title = names[index], color = rowColor(item), milestone = item.start.instant === item.end.instant;
        const share100 = progress.get(item) ?? 0, bar = [];
        if (milestone)
            bar.push(path(pointsPath([[x, y], [x + 7 * s, y + thick / 2], [x, y + thick], [x - 7 * s, y + thick / 2]], true), color, color));
        else if (!gantt)
            bar.push(box(b, color, 'none'));
        else if (group) {
            // A summary bar: a flat bar from the first start to the last end, its progress darker, and a diamond at its end.
            const base = fillMode === 'none' ? color : fillMode === 'lighter' ? color : mix(color, .55), over = fillMode === 'lighter' ? mix(color, .5) : color;
            bar.push(box(b, base, 'none', { rx: 2 * s, ry: 2 * s }));
            if (fillMode !== 'none' && share100 > 0)
                bar.push(box({ ...b, width: b.width * share100 / 100 }, over, 'none', { rx: 2 * s, ry: 2 * s }));
            bar.push(path(pointsPath([[b.x + b.width, y - 2 * s], [b.x + b.width + 5 * s, y + thick / 2], [b.x + b.width, y + thick + 2 * s], [b.x + b.width - 5 * s, y + thick / 2]], true), color, color));
        }
        else {
            const base = fillMode === 'none' ? color : fillMode === 'lighter' ? color : mix(color, .55), over = fillMode === 'lighter' ? mix(color, .5) : color;
            bar.push(box(b, base, 'none', { rx: radius, ry: radius }));
            if (fillMode !== 'none' && share100 > 0)
                bar.push(box({ ...b, width: Math.max(Math.min(b.width, 2 * radius), b.width * share100 / 100) }, over, 'none', { rx: radius, ry: radius }));
        }
        if (critical.has(item))
            bar.push(milestone ? path(pointsPath([[x, y], [x + 7 * s, y + thick / 2], [x, y + thick], [x - 7 * s, y + thick / 2]], true), '#dc2626', 'none', { 'stroke-width': 2 }) : box(b, 'none', '#dc2626', { rx: radius, ry: radius, 'stroke-width': 2 }));
        const primitives = [...rowBackground(index, rowTop, height), ...(windowsOf.get(item) ?? []).map(w => box({ x: plotLeft + position(w.start) / span * plotWidth, y: rowTop, width: Math.max(2 * s, (position(w.end) - position(w.start)) / span * plotWidth), height }, '#fef3c7', 'none')), ...grid.borderNone ? [] : [path(`M${scene.bounds.x},${rowTop + height}H${left + width}`, grid.borderColor, 'none', { ...object(object(settings.grid).borders).width === undefined ? {} : { 'stroke-width': grid.borderWidth }, ...grid.borderDash === undefined ? {} : { 'stroke-dasharray': grid.borderDash } })], ...labelText(index, rowTop, height), ...bar];
        const elapsed = (item.end.instant - item.start.instant) / 3600000, wall = (item.end.civil - item.start.civil) / 3600000;
        scene.add(`${title}: ${format(item.start)}–${format(item.end)}`, b, primitives, item.datum.source, item.datum.contributors, `${elapsed} elapsed hours; ${wall} wall hours in ${zone}.` + (calendar === 'business' ? ' Business days are end-exclusive; local weekdays and holidays are excluded.' : '') + (gantt ? ` ${group ? 'Group; progress' : 'Progress'} ${Math.round(share100)}%.` : ''), false, toggles.get(item));
        byRef.set(refKey(item.datum.source.ref), [...byRef.get(refKey(item.datum.source.ref)) ?? [], b]);
        rowSpan.set(b, { top: rowTop, height });
        rowTop += height;
    });
    // A record hidden by a collapsed group is reached through the summary bar of the nearest visible group above it.
    for (const item of items) {
        if (!hidden(item))
            continue;
        let node = nodes.get(item)?.parent;
        while (node && hidden(node.item))
            node = node.parent;
        const target = node ? byRef.get(refKey(node.item.datum.source.ref)) : undefined;
        if (target)
            byRef.set(refKey(item.datum.source.ref), target);
    }
    scene.add('Timeline calendar', { x: scene.bounds.x, y: rowTop + 10 * s, width: labelWidth + width, height: (caption.length * 16 + 20) * s }, block(caption, scene.bounds.x, rowTop + 28 * s, 11, 16 * s));
    if (legendPlace.length) {
        const top = rowTop + (caption.length * 16 + 26) * s;
        scene.add('Timeline legend', { x: scene.bounds.x, y: top, width: labelWidth + width, height: legendHeight }, legendPlace.flatMap(({ x, y, key }) => [box({ x: scene.bounds.x + x, y: top + y * 18 * s + 2 * s, width: 10 * s, height: 10 * s }, colors[(groupOrder.get(key) ?? 0) % colors.length], 'none', { rx: 2 * s, ry: 2 * s }), label(legendText(key), scene.bounds.x + x + 16 * s, top + y * 18 * s + 11 * s, 11)]));
    }
    if (gantt && settings.today !== undefined) {
        // The day to mark is declared, never read from a clock, so the same file always draws the same picture. Outside the axis: no line.
        let moment;
        try {
            moment = timelineMoment(settings.today, zone);
        }
        catch {
            scene.issue('The today date must be an ISO date or a zoned timestamp.');
        }
        if (moment && coordinate(moment) >= minimum && coordinate(moment) <= maximum) {
            const x = plotLeft + position(moment) / span * plotWidth;
            scene.add('Today', { x: x - 1, y: axis, width: 2, height: bodyHeight }, [path(`M${x},${axis}v${bodyHeight}`, '#2563eb', 'none', { 'stroke-width': 1.5 * s }), path(`M${x - 4 * s},${axis}h${8 * s}l${-4 * s},${6 * s}Z`, '#2563eb', '#2563eb')]);
        }
    }
    for (const ref of array(settings.dependencies)) {
        const relation = resolveRecord(scene.all, ref, scene.view.file);
        if (!relation) {
            scene.issue('Timeline dependency does not resolve.');
            continue;
        }
        const ends = array(relation.record.endpoints).map(end => resolveRecord(scene.all, object(end).definition, relation.file)), aa = ends[0] ? byRef.get(refKey(ends[0].ref)) : undefined, bb = ends[1] ? byRef.get(refKey(ends[1].ref)) : undefined, a = aa?.length === 1 ? aa[0] : undefined, b = bb?.length === 1 ? bb[0] : undefined;
        if (!a || !b) {
            scene.issue('Timeline dependency endpoints must identify one unambiguous displayed record each.');
            continue;
        }
        const x = a.x + a.width, y = a.y + a.height / 2, x2 = b.x, y2 = b.y + b.height / 2;
        let route = `M${x},${y}h8V${y2}H${x2}`, box = { x: Math.min(x, x2), y: Math.min(y, y2), width: Math.max(1, Math.abs(x - x2)), height: Math.max(1, Math.abs(y - y2)) };
        if (gantt) {
            // An elbow: right 8, down (or up) to the target's row, right into it; when the target starts too close to the source's end, go round by a lane inside the source's row (halfway between the bar and the row's edge).
            const gap = 8 * s, home = rowSpan.get(a), lane = y2 >= y ? (a.y + a.height + home.top + home.height) / 2 : (home.top + a.y) / 2;
            if (x2 >= x + gap + 6 * s)
                route = `M${x},${y}H${x + gap}V${y2}H${x2}`;
            else {
                route = `M${x},${y}H${x + gap}V${lane}H${x2 - gap}V${y2}H${x2}`;
                const left0 = Math.min(x2 - gap, x), right0 = Math.max(x + gap, x2), top0 = Math.min(y, y2, lane), bottom0 = Math.max(y, y2, lane);
                box = { x: left0, y: top0, width: Math.max(1, right0 - left0), height: Math.max(1, bottom0 - top0) };
            }
        }
        scene.add(titleOf(relation.record), box, [...criticalLinks.has(refKey(relation.ref)) ? [path(route, '#dc2626', 'none', { 'stroke-width': 2 })] : [path(route)], path(`M${x2 - 6 * s},${y2 - 4 * s}L${x2},${y2}L${x2 - 6 * s},${y2 + 4 * s}Z`, criticalLinks.has(refKey(relation.ref)) ? '#dc2626' : '#64748b', criticalLinks.has(refKey(relation.ref)) ? '#dc2626' : '#64748b')], relation);
    }
}
function scalar(value) { return typeof value === 'string' ? JSON.stringify(value) : value === undefined ? 'missing' : JSON.stringify(value); }
function predicateText(value) {
    if (value === undefined)
        return 'any';
    if (value === null || typeof value !== 'object')
        return '= ' + scalar(value);
    const predicate = object(value), op = str(predicate.op), signs = { eq: '=', ne: '≠', lt: '<', lte: '≤', gt: '>', gte: '≥' };
    if (signs[op])
        return signs[op] + ' ' + scalar(predicate.value);
    if (op === 'interval')
        return `${predicate.include_min === false ? '(' : '['}${predicate.min === undefined ? '−∞' : scalar(predicate.min)}, ${predicate.max === undefined ? '∞' : scalar(predicate.max)}${predicate.include_max === false ? ')' : ']'}`;
    if (op === 'in')
        return 'in ' + array(predicate.values ?? predicate.value).map(scalar).join(', ');
    if (op === 'null' || op === 'missing')
        return op;
    if (op === 'exists')
        return predicate.value === false ? 'missing' : 'present';
    return scalar(value);
}
export function drawDecision(scene) {
    const settings = scene.settings, data = scene.data(), key = (ref) => typeof ref === 'string' ? ref : (() => { const record = lookup(scene, ref); return record ? str(record.record.name, record.ref.id) : ''; })(), inputRefs = array(settings.inputs), outputRefs = array(settings.outputs), inputs = inputRefs.map(key), outputs = outputRefs.map(key);
    if (!inputs.length || inputs.length > 8 || !outputs.length || outputs.length > 20 || inputs.some(k => !k) || outputs.some(k => !k)) {
        scene.issue('Decision table needs 1..8 resolved inputs and 1..20 outputs.');
        return;
    }
    const human = (ref) => { const record = lookup(scene, ref); return record ? titleOf(record.record) : key(ref); };
    const columns = ['Rule', ...inputRefs.map(ref => `If ${human(ref)}`), ...outputRefs.map(ref => `Then ${human(ref)}`)], policy = str(settings.hit_policy, 'unique'), s = fontScale(scene);
    const rules = data.map((datum, index) => {
        const rule = datum.source.owner === 'data' || datum.row !== undefined ? datum.values : object(pathValue(datum.source.record, 'metadata.x_rule')), conditions = object(rule.inputs), conclusions = object(rule.outputs);
        if (outputs.some(k => !Object.hasOwn(conclusions, k)))
            scene.issue('Each decision rule must supply every output.', 'SBN-DECISION-OUTPUT', 'error', datum.source.ref);
        const title = datum.source.owner === 'data' || datum.row !== undefined ? str(rule.title, str(rule.label, str(rule.name, `Rule ${index + 1}`))) : titleOf(datum.source.record);
        return { datum, cells: [title, ...inputs.map(k => predicateText(conditions[k])), ...outputs.map(k => Object.hasOwn(conclusions, k) ? scalar(conclusions[k]) : 'missing')], evidence: ['', ...inputs.map(k => JSON.stringify(conditions[k]) ?? 'any'), ...outputs.map(k => JSON.stringify(conclusions[k]) ?? 'missing')] };
    });
    const widths = columns.map((title, ci) => Math.max(130 * s, Math.min(330 * s, Math.max(scene.measure(title, 13), ...rules.map(row => scene.measure(row.cells[ci], 13))) + 28 * s)));
    const remaining = Math.max(0, num(settings.width, scene.bounds.width) - sum(widths));
    widths.forEach((_value, i) => widths[i] += remaining / widths.length);
    const width = sum(widths), heads = columns.map((title, i) => lines(scene, title, widths[i] - 24 * s, 13)), headHeight = Math.max(44 * s, ...heads.map(text => (text.length * 19 + 24) * s)), rows = rules.map(row => row.cells.map((value, i) => lines(scene, value, widths[i] - 24 * s, 13))), rowHeights = rows.map(row => Math.max(42 * s, (Math.max(...row.map(text => text.length)) * 19 + 24) * s));
    const analysis = object(analyzeProfile(scene.snapshot.normalized, scene.view.ref)), tested = num(analysis.tested), uncovered = array(analysis.uncovered), overlaps = array(analysis.overlaps), errors = array(analysis.errors), complete = tested > 0 && !uncovered.length && !errors.length && analysis.outcome !== 'budget_exceeded';
    const coverage = complete ? 'Coverage complete' : analysis.outcome === 'budget_exceeded' ? 'Coverage not proven: analysis budget exceeded' : errors.length ? 'Coverage unavailable: invalid contract' : tested ? `Coverage incomplete: ${uncovered.length} uncovered partition${uncovered.length === 1 ? '' : 's'}` : 'Coverage not checked';
    const firstHit = object(analysis.firstHit), shadowed = policy === 'first' ? firstHit.outcome === 'complete' && Array.isArray(firstHit.shadowed) ? `Shadowed first-hit rules: ${firstHit.shadowed.length}.` : 'Shadowed first-hit rules: unknown (analysis incomplete).' : '';
    const explanation = [shadowed, tested ? `Partition analysis tested ${tested} boundary/interior combinations.` : '', complete ? 'No uncovered atom in the declared input domains.' : '', overlaps.length ? `${overlaps.length} overlapping rule combination${overlaps.length === 1 ? '' : 's'}.` : tested ? analysis.outcome === 'budget_exceeded' ? 'No overlaps found among tested partitions.' : 'No overlapping rules.' : '', policy === 'first' ? 'First-match precedence follows the displayed rule order.' : policy === 'unique' ? 'Unique policy permits at most one matching rule.' : `Hit policy: ${policy}; rules retain their declared order.`].filter(Boolean).join(' ');
    const footerLines = lines(scene, explanation, width - 24 * s, 11), topLines = lines(scene, `Hit policy: ${policy} · ${coverage}`, width - 80 * s, 13), topHeight = (topLines.length * 20 + 16) * s;
    surfaceBounds(scene, width, topHeight + headHeight + sum(rowHeights) + (footerLines.length * 17 + 30) * s);
    scene.add(`Decision hit policy: ${policy}. ${coverage}`, { x: scene.bounds.x, y: scene.bounds.y, width, height: topHeight }, block(topLines, scene.bounds.x + 12 * s, scene.bounds.y + 22 * s, 13, 20 * s, { 'font-weight': 600 }));
    const badge = { x: scene.bounds.x + width - 44 * s, y: scene.bounds.y + 5 * s, width: 36 * s, height: 26 * s };
    scene.add(coverage, badge, [box(badge, complete ? '#e5f2ec' : '#fff4df', 'none'), label(complete ? 'C+' : tested && analysis.outcome !== 'budget_exceeded' ? 'C−' : '?', badge.x + badge.width / 2, badge.y + 18 * s, 12, { 'text-anchor': 'middle', 'font-weight': 700 })], scene.view, [scene.view.ref], 'Coverage badge reports the bounded partition analysis, independently of the hit policy.');
    let x = scene.bounds.x, y = scene.bounds.y + topHeight;
    columns.forEach((name, ci) => { const b = { x, y, width: widths[ci], height: headHeight }; scene.add(name, b, [box(b, '#eef2f6'), ...block(heads[ci], x + 12 * s, y + 26 * s, 13, 19 * s, { 'font-weight': 700 })]); x += widths[ci]; });
    y += headHeight;
    rules.forEach((rule, ri) => {
        x = scene.bounds.x;
        rule.cells.forEach((text, ci) => { const b = { x, y, width: widths[ci], height: rowHeights[ri] }; scene.add(`${columns[ci]}: ${text}${rule.evidence[ci] ? ` (${rule.evidence[ci]})` : ''}`, b, [box(b, ri % 2 ? '#f5f7fb' : '#ffffff'), ...block(rows[ri][ci], x + 12 * s, y + 26 * s, 13, 19 * s, ci === 0 ? { 'font-weight': 600 } : {})], rule.datum.source, rule.datum.contributors); x += widths[ci]; });
        y += rowHeights[ri];
    });
    scene.add('Decision coverage evidence', { x: scene.bounds.x, y, width, height: (footerLines.length * 17 + 30) * s }, block(footerLines, scene.bounds.x + 12 * s, y + 24 * s, 11, 17 * s), scene.view, [scene.view.ref, ...data.flatMap(datum => datum.contributors)], 'Read-only bounded analysis of the declared input domains and typed predicates.');
}
//# sourceMappingURL=data-surfaces.js.map