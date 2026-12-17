const isObject = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
const list = (grid, key) => Array.isArray(grid[key]) ? grid[key].filter(isObject) : [];
const int = (v) => typeof v === 'number' && Number.isInteger(v) ? v : 0;
const withList = (grid, key, entries) => { const next = { ...grid }; if (entries.length)
    next[key] = entries;
else
    delete next[key]; return next; };
const spans = (entry) => ({ row: int(entry.row), column: int(entry.column), rowspan: Math.max(1, int(entry.rowspan) || 1), colspan: Math.max(1, int(entry.colspan) || 1) });
/** The merged cells now declared: the entries of `cells` that cover more than one place. */
export function merges(grid) { return list(grid, 'cells').map(spans).filter(m => m.rowspan > 1 || m.colspan > 1); }
const covers = (m, row, column) => row >= m.row && row < m.row + m.rowspan && column >= m.column && column < m.column + m.colspan;
/** Merge the rectangle whose top left cell is (row, column). The top left cell keeps its entry (and its style); the covered cells' entries stay but are not drawn. */
export function mergeCells(grid, row, column, rowspan, colspan) {
    if (![row, column].every(v => Number.isInteger(v) && v >= 0) || ![rowspan, colspan].every(v => Number.isInteger(v) && v >= 1))
        return { error: 'merge.numbers' };
    if (rowspan === 1 && colspan === 1)
        return { error: 'merge.single' };
    const wanted = { row, column, rowspan, colspan };
    for (const m of merges(grid))
        for (let r = row; r < row + rowspan; r++)
            for (let c = column; c < column + colspan; c++)
                if (covers(m, r, c))
                    return { error: 'merge.overlap' };
    const entries = list(grid, 'cells'), at = entries.findIndex(e => int(e.row) === row && int(e.column) === column);
    if (at >= 0)
        entries[at] = { ...entries[at], rowspan: wanted.rowspan, colspan: wanted.colspan };
    else
        entries.push({ row, column, rowspan: wanted.rowspan, colspan: wanted.colspan });
    return withList(grid, 'cells', entries);
}
/** Un-merge the cell that covers (row, column): its spans are removed; an entry left with no setting of its own goes away. */
export function unmergeCells(grid, row, column) {
    const entries = list(grid, 'cells'), at = entries.findIndex(e => { const m = spans(e); return (m.rowspan > 1 || m.colspan > 1) && covers(m, row, column); });
    if (at < 0)
        return { error: 'merge.none' };
    const { rowspan: _r, colspan: _c, ...rest } = entries[at], bare = Object.keys(rest).every(k => ['row', 'column', 'id'].includes(k));
    if (bare)
        entries.splice(at, 1);
    else
        entries[at] = rest;
    return withList(grid, 'cells', entries);
}
export const columns = (grid) => list(grid, 'columns');
/** Set (or with `undefined` remove) one setting of column `index` of the list. */
export function setColumn(grid, index, key, value) {
    const entries = columns(grid);
    if (index < 0 || index >= entries.length)
        return grid;
    const next = { ...entries[index] };
    if (value === undefined)
        delete next[key];
    else
        next[key] = value;
    entries[index] = next;
    return withList(grid, 'columns', entries);
}
export function addColumn(grid, column = {}) { return withList(grid, 'columns', [...columns(grid), column]); }
export function removeColumn(grid, index) { const entries = columns(grid); if (index < 0 || index >= entries.length)
    return grid; entries.splice(index, 1); return withList(grid, 'columns', entries); }
export function moveColumn(grid, index, by) {
    const entries = columns(grid), to = index + by;
    if (index < 0 || index >= entries.length || to < 0 || to >= entries.length)
        return grid;
    [entries[index], entries[to]] = [entries[to], entries[index]];
    return withList(grid, 'columns', entries);
}
/** Set (or with `undefined` remove) a setting at a path of objects, dropping objects that become empty. */
export function setPath(grid, path, value) {
    const [head, ...rest] = path;
    if (head === undefined)
        return grid;
    const next = { ...grid };
    if (rest.length === 0) {
        if (value === undefined)
            delete next[head];
        else
            next[head] = value;
        return next;
    }
    const inner = setPath(isObject(next[head]) ? next[head] : {}, rest, value);
    if (Object.keys(inner).length)
        next[head] = inner;
    else
        delete next[head];
    return next;
}
/** How a column width is written: `auto` (also when absent), `fill`, a number (`fixed`), or an object the form leaves as it is (`custom`). */
export function widthMode(width) { return width === undefined || width === 'auto' ? 'auto' : width === 'fill' ? 'fill' : typeof width === 'number' ? 'fixed' : 'custom'; }
/** The four sides of a padding (rendering-grid.md, section 1). */
export const SIDES = ['top', 'right', 'bottom', 'left'];
/** The padding of a side as the drawing reads it: the side itself, else `x` (left, right) or `y` (top, bottom), else the number the padding is. */
export function paddingSide(grid, side) {
    const padding = grid.padding;
    if (typeof padding === 'number')
        return padding;
    if (!isObject(padding))
        return undefined;
    const own = padding[side], along = padding[side === 'top' || side === 'bottom' ? 'y' : 'x'];
    return typeof own === 'number' ? own : typeof along === 'number' ? along : undefined;
}
/** Set (or with `undefined` remove) the padding of one side. A padding that is a number is first written as `{x, y}` so that the other sides keep their value. */
export function setPaddingSide(grid, side, value) {
    const padding = grid.padding, base = typeof padding === 'number' ? { x: padding, y: padding } : isObject(padding) ? { ...padding } : {};
    if (value === undefined)
        delete base[side];
    else
        base[side] = value;
    const next = { ...grid };
    if (Object.keys(base).length)
        next.padding = base;
    else
        delete next.padding;
    return next;
}
/** One of the two lengths of the dash written at `path` (`[drawn, left]`). */
export function dashPart(grid, path, index) {
    const dash = path.reduce((v, k) => isObject(v) ? v[k] : undefined, grid), part = Array.isArray(dash) ? dash[index] : undefined;
    return typeof part === 'number' ? part : undefined;
}
/** Set one length of the dash at `path`. The dash is written whole: the length not yet given is 6 (drawn) or 3 (left); clearing either length removes the dash, a half dash being nothing. */
export function setDash(grid, path, index, value) {
    if (value === undefined)
        return setPath(grid, path, undefined);
    const parts = [dashPart(grid, path, 0) ?? 6, dashPart(grid, path, 1) ?? 3];
    parts[index] = value;
    return setPath(grid, path, parts);
}
//# sourceMappingURL=grid-edit.js.map