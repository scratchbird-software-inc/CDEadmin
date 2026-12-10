// Designer plan D4: a manual data-source editor. A grid whose first row is the column names and whose
// other rows are the data; it produces an ordinary DDN dataset (columns with types, rows of values).
import { createStandardDialog } from './dialogs.js';
import { t } from '../../viewer/src/i18n.js';
import './messages-parts-en.js';
const gridStyle = `.ddn-data-grid-wrap{overflow:auto;max-height:min(50vh,420px);border:1px solid var(--ddn-ui-border);border-radius:6px}
.ddn-data-grid{border-collapse:collapse;font-size:12px}.ddn-data-grid td{padding:0;border:1px solid var(--ddn-ui-border)}
.ddn-data-grid input{box-sizing:border-box;width:9em;border:0;padding:4px 6px;background:transparent;color:var(--ddn-ui-text);font:inherit}
.ddn-data-grid tr:first-child input{font-weight:650;background:color-mix(in srgb,var(--ddn-ui-accent) 10%,transparent)}
.ddn-data-grid-actions{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.ddn-data-grid-note{font-size:12px;color:var(--ddn-ui-muted);margin:4px 0}`;
/** A column is a number column when every non-empty cell in it is a number. */
export function gridToData(name, cells) {
    const [header = [], ...body] = cells;
    const ids = header.map((h, i) => h.trim() || 'column' + (i + 1));
    if (new Set(ids).size !== ids.length)
        throw Error(t('dataGrid.error.duplicateColumns'));
    const rows = body.filter(row => row.some(cell => cell.trim()));
    const numeric = ids.map((_, c) => rows.some(row => (row[c] ?? '').trim()) && rows.every(row => { const v = (row[c] ?? '').trim(); return !v || Number.isFinite(Number(v)); }));
    return {
        name, columns: ids.map((id, c) => ({ id, type: numeric[c] ? 'number' : 'text' })),
        rows: rows.map(row => ids.map((_, c) => { const v = (row[c] ?? '').trim(); return !v ? null : numeric[c] ? Number(v) : v; })),
    };
}
export function dataToGrid(data) {
    return [data.columns.map(c => c.id), ...data.rows.map(row => row.map(v => v === null || v === undefined ? '' : String(v)))];
}
/** Opens the grid editor; `done` receives the dataset when the user applies. */
export function openDataGrid(host, options) {
    const document = host.ownerDocument;
    let cells = options.initial ? dataToGrid(options.initial) : [['label', 'value'], ['', ''], ['', '']];
    const dialog = createStandardDialog(host, { title: options.title ?? t('dataGrid.title'), async onApply() {
            const name = nameInput.value.trim();
            if (!name) {
                nameInput.focus();
                throw Error(t('dataGrid.error.name'));
            }
            read();
            await options.done(gridToData(name, cells));
            dialog.close();
        } });
    const sheet = document.createElement('style');
    sheet.textContent = gridStyle;
    dialog.body.append(sheet);
    const label = document.createElement('label'), nameInput = document.createElement('input');
    nameInput.type = 'text';
    nameInput.value = options.name ?? 'Data';
    label.append(document.createTextNode(t('dataGrid.name')), nameInput);
    dialog.body.append(label);
    const note = document.createElement('p');
    note.className = 'ddn-data-grid-note';
    note.textContent = t('dataGrid.note');
    const wrap = document.createElement('div');
    wrap.className = 'ddn-data-grid-wrap';
    const table = document.createElement('table');
    table.className = 'ddn-data-grid';
    table.setAttribute('aria-label', t('dataGrid.label'));
    wrap.append(table);
    const actions = document.createElement('div');
    actions.className = 'ddn-data-grid-actions';
    dialog.body.append(note, wrap, actions);
    const read = () => { cells = [...table.rows].map(row => [...row.cells].map(cell => cell.querySelector('input').value)); };
    const render = () => {
        table.replaceChildren();
        const width = Math.max(1, ...cells.map(r => r.length));
        cells.forEach((row, r) => {
            const tr = table.insertRow();
            for (let c = 0; c < width; c++) {
                const input = document.createElement('input');
                input.value = row[c] ?? '';
                input.setAttribute('aria-label', r === 0 ? t('dataGrid.columnName', { column: c + 1 }) : t('dataGrid.cell', { row: r, column: c + 1 }));
                tr.insertCell().append(input);
            }
        });
    };
    const action = (text, run) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.addEventListener('click', () => { read(); run(); render(); }); actions.append(b); };
    action(t('dataGrid.addRow'), () => { cells.push(cells[0].map(() => '')); });
    action(t('dataGrid.addColumn'), () => { cells = cells.map((row, r) => [...row, r === 0 ? 'column' + (row.length + 1) : '']); });
    action(t('dataGrid.removeRow'), () => { if (cells.length > 1)
        cells.pop(); });
    action(t('dataGrid.removeColumn'), () => { if (cells[0].length > 1)
        cells = cells.map(row => row.slice(0, -1)); });
    // Pasting tab-separated text (for example from a spreadsheet) fills the grid from the first cell.
    table.addEventListener('paste', event => {
        const text = event.clipboardData?.getData('text/plain') ?? '';
        if (!text.includes('\t') && !text.includes('\n'))
            return;
        event.preventDefault();
        const pasted = text.replace(/\r/g, '').split('\n').filter((line, i, all) => line || i < all.length - 1).map(line => line.split('\t'));
        cells = pasted;
        render();
    });
    render();
}
//# sourceMappingURL=data-grid.js.map