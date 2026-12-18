/**
 * scen.board@1 (catalogue C022): the rows, the plain differences and the checks of one scenario board, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: columns (containers with x_scen kind baseline or scenario) holding entries (objects with x_scen kind assumption, measure
 * or narrative, a label, a value, an optional unit and a text). The only derived values are the difference of each scenario's supplied measure from the baseline's supplied measure
 * (scenario minus baseline, with an explicit sign, at most four decimals) and the caption counts. Nothing here assigns a probability, forecasts, ranks, scores or says that
 * a scenario is true or likely. The rules are in standard/codex/SCEN-RULES.md.
 */
export const SCEN_COLUMN_KINDS = ['baseline', 'scenario'];
export const SCEN_ENTRY_KINDS = ['assumption', 'measure', 'narrative'];
/** The heading of each row group, in the order the groups are drawn. */
export const SCEN_GROUPS = [{ id: 'assumption', heading: 'Assumptions' }, { id: 'measure', heading: 'Measures' }, { id: 'narrative', heading: 'Narratives' }, { id: 'other', heading: 'Other entries' }];
/** The row label of the one row of narratives. */
export const SCEN_NARRATIVE_ROW = 'Narrative';
/** The title of the column that holds the entries no column holds. */
export const SCEN_LOOSE_TITLE = 'No column';
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const present = (value) => value !== undefined && value !== null && value !== '';
const finite = (value) => typeof value === 'number' && Number.isFinite(value);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 scenarios, 4 assumptions, 2 measures" ("1 scenario", "1 assumption", "1 measure" when the number is 1). */
export const scenCaption = (scenarios, assumptions, measures) => `${plural(scenarios, 'scenario', 'scenarios')}, ${plural(assumptions, 'assumption', 'assumptions')}, ${plural(measures, 'measure', 'measures')}`;
/** A value as written: a number as its shortest form, text as it is. */
const asWritten = (value) => typeof value === 'number' ? String(value) : typeof value === 'string' ? value.trim() : '';
/** The difference of two supplied numbers, scenario minus baseline: an explicit sign, at most 4 decimals, trailing zeros removed, "0" when it is zero. */
export function scenDifference(scenario, baseline) {
    const d = Number((scenario - baseline).toFixed(4));
    if (!Number.isFinite(d))
        return '-';
    return d === 0 ? '0' : (d > 0 ? '+' : '-') + String(Math.abs(d));
}
function columnKind(kind) { return kind === 'baseline' || kind === 'scenario' ? kind : undefined; }
function entryGroup(kind) { return kind === 'assumption' || kind === 'measure' || kind === 'narrative' ? kind : 'other'; }
export function computeScen(columnsIn, entriesIn) {
    const issues = [];
    const entryKeys = new Set(entriesIn.map(e => e.key)), columnKeys = new Set(columnsIn.map(c => c.key));
    const holder = new Map(), held = new Map();
    for (const c of columnsIn) {
        const mine = [];
        held.set(c.key, mine);
        for (const m of c.members) {
            if (columnKeys.has(m)) {
                issues.push({ code: 'DDN-SCEN-PARENT', message: 'A column cannot be inside another column: write it at the top level', key: m, error: true });
                continue;
            }
            if (entryKeys.has(m) && !holder.has(m)) {
                holder.set(m, c.key);
                mine.push(m);
            }
        }
    }
    const byKey = new Map(entriesIn.map(e => [e.key, e]));
    // The kinds of the columns and of the entries.
    const judge = (kind, allowed, what, key, wrongPlace) => {
        const written = typeof kind === 'string' ? kind.trim() : kind;
        if (written === undefined || written === null || written === '') {
            issues.push({ code: 'DDN-SCEN-KIND', message: `This ${what} has no kind: write x_scen.kind ${allowed.join(', ')}`, key, incomplete: true });
            return;
        }
        if (typeof written === 'string' && allowed.includes(written))
            return;
        if (typeof written === 'string' && wrongPlace.includes(written))
            issues.push({ code: 'DDN-SCEN-PARENT', message: `${what === 'entry' ? 'An' : 'A'} ${what} cannot be of kind ${written}`, key, error: true });
        else
            issues.push({ code: 'DDN-SCEN-KIND', message: `The kind of this ${what} must be ${allowed.join(', ')}`, key, error: true });
    };
    for (const c of columnsIn)
        judge(c.kind, SCEN_COLUMN_KINDS, 'column', c.key, SCEN_ENTRY_KINDS);
    for (const e of entriesIn) {
        judge(e.kind, SCEN_ENTRY_KINDS, 'entry', e.key, SCEN_COLUMN_KINDS);
        if (!holder.has(e.key))
            issues.push({ code: 'DDN-SCEN-PARENT', message: 'This entry is in no column: put it inside the baseline or a scenario; it is drawn in a column marked No column', key: e.key, error: true });
    }
    const toEntry = (input) => {
        const group = entryGroup(typeof input.kind === 'string' ? input.kind.trim() : input.kind);
        const title = clean(input.title), label = clean(input.label) || title, unit = clean(input.unit);
        let text = '';
        if (group === 'narrative')
            text = clean(input.text) || title;
        else if (group === 'other')
            text = [asWritten(input.value), clean(input.text)].filter(Boolean).join(' ');
        else
            text = asWritten(input.value);
        return { key: input.key, group, label: group === 'narrative' ? '' : label, text, unit, number: group === 'measure' && finite(input.value) ? input.value : undefined, owner: clean(input.owner), note: clean(input.note) };
    };
    const columns = columnsIn.map(c => ({ key: c.key, title: clean(c.title), kind: columnKind(typeof c.kind === 'string' ? c.kind.trim() : c.kind), tag: '', owner: clean(c.owner), note: clean(c.note), loose: false, entries: (held.get(c.key) ?? []).map(k => toEntry(byKey.get(k))) }))
        .map(c => ({ ...c, tag: c.kind === 'baseline' ? 'Baseline' : c.kind === 'scenario' ? 'Scenario' : '' }));
    const loose = entriesIn.filter(e => !holder.has(e.key)).map(toEntry);
    if (loose.length)
        columns.push({ key: '\u0000loose', title: SCEN_LOOSE_TITLE, kind: undefined, tag: '', owner: '', note: '', loose: true, entries: loose });
    // The baseline: the first column of kind baseline. None, or more than one, is an incomplete board.
    const baselines = columns.filter(c => c.kind === 'baseline');
    if (baselines.length !== 1)
        issues.push({ code: 'DDN-SCEN-BASELINE', message: baselines.length ? 'There is more than one baseline: keep one; the differences are taken from the first' : 'There is no baseline column: add one column of kind baseline; no difference can be worked out without it', incomplete: true });
    const base = baselines[0];
    // The rows of each group: the labels in the order of first appearance; the same label twice in one column takes the next row of that label.
    const rowsOf = new Map();
    for (const g of SCEN_GROUPS)
        rowsOf.set(g.id, new Map());
    columns.forEach((c, ci) => {
        const seen = new Map();
        for (const e of c.entries) {
            const rows = rowsOf.get(e.group);
            const label = e.group === 'narrative' ? SCEN_NARRATIVE_ROW : e.label;
            const n = e.group === 'narrative' ? 0 : (seen.get(e.group + '\u0000' + label) ?? 0);
            seen.set(e.group + '\u0000' + label, n + 1);
            const id = label + '\u0000' + n;
            let row = rows.get(id);
            if (!row) {
                row = { label, cells: columns.map(() => []) };
                rows.set(id, row);
            }
            row.cells[ci].push(e);
            if (n > 0 && (e.group === 'assumption' || e.group === 'measure'))
                issues.push({ code: 'DDN-SCEN-DUPLICATE', message: `The label ${label} is written twice in this column: the second one is drawn on its own row`, key: e.key });
        }
    });
    const baseIndex = base ? columns.indexOf(base) : -1;
    const groups = SCEN_GROUPS.flatMap(g => {
        const rows = [...rowsOf.get(g.id).values()];
        if (!rows.length)
            return [];
        const built = rows.map(r => {
            const cells = r.cells.map((entries, ci) => {
                let difference;
                if (g.id === 'measure' && columns[ci].kind === 'scenario') {
                    const mine = entries[0], theirs = baseIndex >= 0 ? r.cells[baseIndex][0] : undefined;
                    if (mine?.number === undefined || theirs?.number === undefined)
                        difference = '-';
                    else {
                        const d = scenDifference(mine.number, theirs.number);
                        difference = d + (d !== '-' && mine.unit !== theirs.unit ? ' ?' : '');
                    }
                }
                return { entries, difference };
            });
            return { group: g.id, label: r.label, cells };
        });
        return [{ id: g.id, heading: g.heading, rows: built }];
    });
    // The numbers of the measures, and a measure whose unit differs between columns.
    for (const e of columns.flatMap(c => c.entries)) {
        if (e.group !== 'measure')
            continue;
        const source = byKey.get(e.key);
        if (!finite(source.value))
            issues.push({ code: 'DDN-SCEN-NUMBER', message: present(source.value) ? `The value of a measure is a finite number, and "${asWritten(source.value)}" is not one` : 'A measure has no value: write a number', key: e.key, error: true });
    }
    for (const row of groups.find(g => g.id === 'measure')?.rows ?? []) {
        const filled = row.cells.flatMap(c => c.entries.slice(0, 1));
        const first = filled[0];
        const other = first && filled.find(e => e.unit !== first.unit);
        if (other)
            issues.push({ code: 'DDN-SCEN-UNIT', message: `The measure ${row.label} has more than one unit across the columns, so its difference may be meaningless`, key: other.key });
    }
    for (const c of columns) {
        if (c.kind !== 'scenario')
            continue;
        if (!c.entries.some(e => e.group === 'narrative' && e.text))
            issues.push({ code: 'DDN-SCEN-NARRATIVE', message: 'This scenario has no narrative: say in words what the story is', key: c.key });
        if (base && base !== c) {
            const mineRows = new Map(), baseRows = new Map();
            const collect = (col, into) => { const seen = new Map(); for (const e of col.entries)
                if (e.group === 'assumption') {
                    const n = seen.get(e.label) ?? 0;
                    seen.set(e.label, n + 1);
                    into.set(e.label + '\u0000' + n, e.text);
                } };
            collect(c, mineRows);
            collect(base, baseRows);
            if (mineRows.size === baseRows.size && [...mineRows].every(([k, v]) => baseRows.get(k) === v))
                issues.push({ code: 'DDN-SCEN-CHANGE', message: 'Every assumption of this scenario is the same as the baseline\'s, so nothing has changed', key: c.key });
        }
    }
    return {
        columns, groups,
        scenarios: columns.filter(c => c.kind === 'scenario').length,
        assumptions: groups.find(g => g.id === 'assumption')?.rows.length ?? 0,
        measures: groups.find(g => g.id === 'measure')?.rows.length ?? 0,
        issues,
    };
}
//# sourceMappingURL=scen.js.map