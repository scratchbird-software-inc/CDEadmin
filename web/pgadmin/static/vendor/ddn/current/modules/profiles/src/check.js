/**
 * check.sheet@1 (catalogue C065): the columns, the cells, the totals and the checks of one check sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option check_columns (the column labels, comma separated, as written), and the rows (objects, optionally with x_check.kind category,
 * a group, a note and counts of the form "Label:number, Label:number"). A sheet records what was written: it is not a spreadsheet (no formulas, no cell references), it never sorts, orders
 * by size, computes a percentage or an average, and never claims that an observer or a measurement was reliable. The only derived values are the total of each row, the total of each column,
 * the grand total (plain sums) and the caption "c categories, k columns, n observations". The rules are in standard/codex/CHECK-RULES.md.
 */
export const CHECK_KIND = 'category';
const clean = (value) => typeof value === 'string' ? value.trim() : '';
export const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;
/** Parses a counts text "Label:number, Label:number": split at commas, each part split at its last colon, the label before it and the number after it. A part that is not of that form, or whose number is not a finite non-negative whole number (up to 9007199254740991), is returned in `bad` (as written) and left out. */
export function checkParseCounts(value) {
    const text = clean(value), counts = [], bad = [];
    if (text)
        for (const raw of text.split(',')) {
            const part = raw.trim(), colon = part.lastIndexOf(':'), label = part.slice(0, colon).trim(), number = part.slice(colon + 1).trim();
            if (colon > 0 && label && NUMBER.test(number) && Number.isSafeInteger(Number(number)) && Number(number) >= 0)
                counts.push({ label, value: Number(number), part });
            else
                bad.push(part);
        }
    return { counts, bad };
}
/** The labels of a check_columns text: split at the commas, trimmed, the empty parts left out, as written. */
export function checkParseColumns(value) { return clean(value).split(',').map(p => p.trim()).filter(Boolean); }
export function computeCheck(rowsIn, columnsIn) {
    const issues = [];
    const add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    for (const r of rowsIn) {
        const kind = clean(r.kind);
        if (kind && kind !== CHECK_KIND)
            add('DDN-CHECK-KIND', 'The kind of a row must be category', r.key, true);
    }
    const parsed = rowsIn.map(r => checkParseCounts(r.counts));
    // The columns: the labels of check_columns when it is written (each label once), otherwise the labels of the counts in order of first appearance.
    const written = checkParseColumns(columnsIn), columns = [], repeated = [], seen = new Set();
    if (written.length) {
        for (const label of written) {
            const n = same(label);
            if (seen.has(n)) {
                repeated.push(label);
                add('DDN-CHECK-DUPLICATE', `The column ${label} is written twice`);
            }
            else {
                seen.add(n);
                columns.push(label);
            }
        }
    }
    else {
        for (const p of parsed)
            for (const c of p.counts) {
                const n = same(c.label);
                if (!seen.has(n)) {
                    seen.add(n);
                    columns.push(c.label);
                }
            }
    }
    const index = new Map(columns.map((c, i) => [same(c), i]));
    const titles = new Set();
    const rows = rowsIn.map((r, i) => {
        const title = clean(r.title), group = clean(r.group), id = same(title) + '\0' + same(group);
        if (titles.has(id))
            add('DDN-CHECK-DUPLICATE', `Two categories have the same title and group: ${title}`, r.key);
        else
            titles.add(id);
        const sums = columns.map(() => undefined), seenHere = new Set(), offSheet = [], dup = new Set();
        if (parsed[i].bad.length)
            add('DDN-CHECK-COUNTS', 'Counts must read Label:number with a whole number that is not negative', r.key, true);
        const unmatched = new Set();
        for (const c of parsed[i].counts) {
            const n = same(c.label), at = index.get(n);
            if (at === undefined) {
                offSheet.push(c.part);
                if (!unmatched.has(n)) {
                    unmatched.add(n);
                    add('DDN-CHECK-COUNTS', `Count for a column that is not on the sheet: ${c.label}`, r.key, true);
                }
                continue;
            }
            if (seenHere.has(n) && !dup.has(n)) {
                dup.add(n);
                add('DDN-CHECK-DUPLICATE', `The column ${c.label} is counted twice in one row; the numbers are added`, r.key);
            }
            seenHere.add(n);
            sums[at] = (sums[at] ?? 0) + c.value;
        }
        const any = sums.some(s => s !== undefined);
        return { key: r.key, title, group, note: clean(r.note), cells: sums, total: any ? sums.reduce((a, s) => a + (s ?? 0), 0) : undefined, notRead: parsed[i].bad, offSheet };
    });
    const columnTotals = columns.map((_, c) => { const values = rows.map(r => r.cells[c]).filter((v) => v !== undefined); return values.length ? values.reduce((a, v) => a + v, 0) : undefined; });
    const all = rows.map(r => r.total).filter((v) => v !== undefined);
    if (!rows.length)
        add('DDN-CHECK-EMPTY', 'No category is written');
    if (!columns.length)
        add('DDN-CHECK-COLUMNS', 'No column can be determined: write check_columns or counts', undefined, false, true);
    return { columns, rows, repeated, columnTotals, grand: all.length ? all.reduce((a, v) => a + v, 0) : undefined, issues };
}
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 categories, 4 columns, 21 observations" ("1 category", "1 column", "1 observation" when the number is 1). n is the grand total (0 when nothing is counted). */
export const checkCaption = (categories, columns, observations) => `${plural(categories, 'category', 'categories')}, ${plural(columns, 'column', 'columns')}, ${plural(observations, 'observation', 'observations')}`;
/** A count as drawn: the digits of the whole number. */
export const checkNumber = (value) => String(value);
/** The tally marks of a whole number n from 1 to 20: g = floor(n / 5) full groups and r = n mod 5 further single strokes. Geometry, relative to the left end `x0` of the block and its top `y0`. */
export const TALLY_HEIGHT = 16, TALLY_STROKE_GAP = 6, TALLY_GROUP_PITCH = 30, TALLY_OVERSHOOT = 3;
export function tallyStrokes(n, x0, y0) {
    const strokes = [], groups = Math.floor(n / 5), rest = n % 5;
    for (let g = 0; g < groups; g++) {
        const ox = x0 + TALLY_GROUP_PITCH * g;
        for (let j = 0; j < 4; j++)
            strokes.push({ x1: ox + TALLY_STROKE_GAP * j, y1: y0, x2: ox + TALLY_STROKE_GAP * j, y2: y0 + TALLY_HEIGHT });
        strokes.push({ x1: ox - TALLY_OVERSHOOT, y1: y0 + TALLY_HEIGHT - 3, x2: ox + 3 * TALLY_STROKE_GAP + TALLY_OVERSHOOT, y2: y0 + 3 });
    }
    for (let j = 0; j < rest; j++) {
        const x = x0 + TALLY_GROUP_PITCH * groups + TALLY_STROKE_GAP * j;
        strokes.push({ x1: x, y1: y0, x2: x, y2: y0 + TALLY_HEIGHT });
    }
    return strokes;
}
/** The width of the ink of the tally of n (1 to 20), measured from the left end of the first stroke `x0`: the last stroke or the end of the last diagonal. The diagonal overshoots to the left of its group by TALLY_OVERSHOOT. */
export function tallyWidth(n) {
    const groups = Math.floor(n / 5), rest = n % 5;
    if (rest)
        return TALLY_GROUP_PITCH * groups + TALLY_STROKE_GAP * (rest - 1);
    return TALLY_GROUP_PITCH * (groups - 1) + 3 * TALLY_STROKE_GAP + TALLY_OVERSHOOT;
}
//# sourceMappingURL=check.js.map