import { isRecord } from './schema-core.js';
const obj = (v) => isRecord(v) ? v : {};
const arr = (v) => Array.isArray(v) ? v : [];
const num = (v) => typeof v === 'number' && Number.isFinite(v);
const str = (v) => typeof v === 'string' ? v : '';
export function gridRules(raw, shape, issue) {
    const grid = obj(raw), gridColumns = arr(grid.columns).map(obj), gridRows = arr(grid.rows).map(obj), gridCells = arr(grid.cells).map(obj);
    const badSize = (value) => { if (!value || typeof value !== 'object' || Array.isArray(value))
        return false; const z = value; return z.mode === 'fixed' && !(num(z.value) && z.value > 0) || num(z.min) && num(z.max) && z.min > z.max; };
    if ([grid.column_width, grid.row_height, obj(grid.header).height, obj(grid.row_header).width, ...gridColumns.map(c => c.width), ...gridRows.map(r => r.height)].some(badSize) || gridColumns.some(c => num(c.min_width) && num(c.max_width) && c.min_width > c.max_width))
        issue('DDN-GRID-SIZE', 'A grid size needs a positive value when fixed and a minimum that is not above its maximum');
    const hierarchy = grid.hierarchy;
    if (hierarchy !== undefined && (!isRecord(hierarchy) || typeof hierarchy.parent !== 'string' || !hierarchy.parent))
        issue('DDN-GRID-HIERARCHY', 'A grid hierarchy needs the field that names the parent');
    if (!shape.gantt && (hierarchy !== undefined || gridColumns.some(c => c.kind !== undefined)))
        issue('DDN-GRID-COLUMN', 'A column kind and a hierarchy belong to timeline.gantt@1');
    if (shape.gantt) {
        // A gantt chart shows its columns in the order written, each bound to a field; an index only addresses overrides.
        const places = gridColumns.map(c => c.index).filter(i => i !== undefined), names = gridColumns.map(c => c.field).filter(f => f !== undefined);
        if (new Set(places).size !== places.length || new Set(names).size !== names.length || gridColumns.some(c => c.index === undefined && c.field === undefined))
            issue('DDN-GRID-COLUMN', 'A grid column needs a distinct index or a distinct field');
        shape = { kind: shape.kind, ...shape.gantt ? { gantt: true } : {}, columns: Math.max(1, gridColumns.length), ...shape.rows === undefined ? {} : { rows: shape.rows } };
    }
    const byIndex = shape.gantt ? [] : gridColumns.filter(c => c.index !== undefined), byField = shape.gantt ? [] : gridColumns.filter(c => c.field !== undefined);
    if (!shape.gantt && (shape.kind !== 'table' && byField.length || gridColumns.some(c => c.index === undefined && c.field === undefined)))
        issue('DDN-GRID-COLUMN', 'The columns of a panel grid, a matrix and a timeline are named by their index, those of a table by an index or a field');
    else if (byIndex.some((c, i) => !num(c.index) || shape.columns !== undefined && c.index >= shape.columns || byIndex.findIndex(d => d.index === c.index) !== i) || byField.some((c, i) => byField.findIndex(d => d.field === c.field) !== i || shape.fields !== undefined && !shape.fields.includes(str(c.field))))
        issue('DDN-GRID-COLUMN', 'A grid column needs a distinct index inside the grid columns, or a distinct field that is a column of the table');
    if (gridRows.some((r, i) => gridRows.findIndex(d => d.index === r.index) !== i || shape.rows !== undefined && num(r.index) && r.index >= shape.rows))
        issue('DDN-GRID-ROW', 'A grid row needs a distinct index inside the rows');
    if (shape.kind === 'panels') {
        if (gridCells.some((c, i) => !(shape.ids ?? new Set()).has(str(c.id)) || c.row !== undefined || c.column !== undefined || gridCells.findIndex(d => d.id === c.id) !== i))
            issue('DDN-GRID-CELL', 'A grid cell must name one panel of the grid by its id, once');
        return;
    }
    if (shape.kind === 'timeline' && gridCells.some(c => num(c.rowspan) && c.rowspan > 1 || num(c.colspan) && c.colspan > 1))
        issue('DDN-GRID-MERGE', 'The rows of a timeline cannot be merged');
    if (gridCells.some(c => !num(c.row) || !num(c.column) || c.id !== undefined || shape.rows !== undefined && c.row >= shape.rows || shape.columns !== undefined && c.column >= shape.columns) || gridCells.some((c, i) => gridCells.findIndex(d => d.row === c.row && d.column === c.column) !== i))
        issue('DDN-GRID-CELL', 'A grid cell is named by a row and a column inside the grid, once');
    const taken = new Set();
    for (const c of gridCells) {
        if (!num(c.row) || !num(c.column))
            continue;
        const rowspan = num(c.rowspan) ? c.rowspan : 1, colspan = num(c.colspan) ? c.colspan : 1;
        if (rowspan === 1 && colspan === 1)
            continue;
        if (shape.rows !== undefined && c.row + rowspan > shape.rows || shape.columns !== undefined && c.column + colspan > shape.columns) {
            issue('DDN-GRID-MERGE', 'A merged cell goes beyond the grid');
            continue;
        }
        for (let r = c.row; r < c.row + rowspan; r++)
            for (let k = c.column; k < c.column + colspan; k++) {
                const place = r + ':' + k;
                if (taken.has(place))
                    issue('DDN-GRID-MERGE', 'Merged cells overlap');
                taken.add(place);
            }
    }
}
//# sourceMappingURL=grid-rules.js.map