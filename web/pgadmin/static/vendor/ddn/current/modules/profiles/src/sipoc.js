/**
 * sipoc.table@1 (catalogue C078): the placing, the checks and the figures of a SIPOC table, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: five columns (a container each, with x_sipoc.column), the entries written inside them
 * (objects, each with an optional x_sipoc.note) and optional links between entries. Nothing is inferred. The rules are in
 * standard/codex/SIPOC-RULES.md.
 */
/** The five columns, left to right. */
export const SIPOC_COLUMNS = ['supplier', 'input', 'process', 'output', 'customer'];
/** A process is kept high level: fewer than this many steps, or more than SIPOC_MAX_STEPS, gives a warning. */
export const SIPOC_MIN_STEPS = 3;
export const SIPOC_MAX_STEPS = 8;
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const known = (value) => SIPOC_COLUMNS.includes(value);
export function computeSipoc(containers, entries, links) {
    const issues = [];
    const byKey = new Map(entries.map(e => [e.key, { key: e.key, title: e.title, note: clean(e.note) }]));
    const placedIn = new Map(), inContainer = new Set(), claimed = new Map();
    const held = new Map(SIPOC_COLUMNS.map(c => [c, []]));
    for (const container of containers) {
        const written = clean(container.column);
        let column;
        if (!written)
            issues.push({ code: 'DDN-SIPOC-COLUMN', message: 'A column needs x_sipoc.column: supplier, input, process, output or customer', key: container.key, incomplete: true });
        else if (!known(written))
            issues.push({ code: 'DDN-SIPOC-COLUMN', message: `"${written}" is not a SIPOC column: use supplier, input, process, output or customer`, key: container.key });
        else if (claimed.has(written)) {
            issues.push({ code: 'DDN-SIPOC-COLUMN', message: `Two containers are the ${written} column; their entries are drawn together in it`, key: container.key });
            column = written;
        }
        else {
            claimed.set(written, container.key);
            column = written;
        }
        for (const member of container.members) {
            const entry = byKey.get(member);
            if (!entry)
                continue;
            if (inContainer.has(member)) {
                issues.push({ code: 'DDN-SIPOC-COLUMN', message: 'An entry can be in only one column', key: container.key });
                continue;
            }
            inContainer.add(member);
            if (column) {
                held.get(column).push(entry);
                placedIn.set(member, column);
            }
        }
    }
    const unplaced = [];
    for (const entry of entries) {
        if (placedIn.has(entry.key))
            continue;
        unplaced.push(byKey.get(entry.key));
        // An entry inside a container that could not be placed is already reported through that container.
        if (!inContainer.has(entry.key))
            issues.push({ code: 'DDN-SIPOC-COLUMN', message: 'This entry is in no column; it is listed under the table', key: entry.key, incomplete: true });
    }
    const columns = SIPOC_COLUMNS.map(column => ({ column, entries: held.get(column) }));
    for (const { column, entries: list } of columns)
        if (!list.length)
            issues.push({ code: 'DDN-SIPOC-EMPTY', message: `The ${column} column has no entries`, ...(claimed.has(column) ? { key: claimed.get(column) } : {}) });
    const steps = held.get('process').length;
    if (steps > 0 && steps < SIPOC_MIN_STEPS)
        issues.push({ code: 'DDN-SIPOC-STEPS', message: `The process has ${steps} ${steps === 1 ? 'step' : 'steps'}; a SIPOC process usually has ${SIPOC_MIN_STEPS} to ${SIPOC_MAX_STEPS}`, ...(claimed.has('process') ? { key: claimed.get('process') } : {}) });
    if (steps > SIPOC_MAX_STEPS)
        issues.push({ code: 'DDN-SIPOC-STEPS', message: `The process has ${steps} steps; a SIPOC process usually has ${SIPOC_MIN_STEPS} to ${SIPOC_MAX_STEPS}, so use a flow or BPMN diagram for the detail`, ...(claimed.has('process') ? { key: claimed.get('process') } : {}) });
    const drawn = [];
    for (const link of links) {
        const a = placedIn.get(link.from), b = placedIn.get(link.to);
        if (a === undefined || b === undefined) {
            issues.push({ code: 'DDN-SIPOC-LINK', message: 'A link must join two entries that are in columns; it is not drawn', key: link.key });
            continue;
        }
        if (Math.abs(SIPOC_COLUMNS.indexOf(a) - SIPOC_COLUMNS.indexOf(b)) !== 1) {
            issues.push({ code: 'DDN-SIPOC-LINK', message: `A link must join entries in adjacent columns, not ${a} and ${b}; it is not drawn`, key: link.key });
            continue;
        }
        drawn.push({ key: link.key, from: link.from, to: link.to, fromColumn: a, toColumn: b });
    }
    return { columns, unplaced, links: drawn, issues };
}
//# sourceMappingURL=sipoc.js.map