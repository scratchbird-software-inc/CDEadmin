/**
 * scor.map@1 (catalogue C151): the categories, the sub-processes, the measures, the counts and the checks of one SCOR DS high-level map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: categories (containers with x_scor category, kind, note), the sub-processes written inside them (objects with x_scor owner, link, note) and the measures written
 * inside them (objects with x_scor kind measure, value, unit, target, note). The seven category names are the only fixed words. A map states what was written: the only derived values are the counts of each
 * category (sub-processes and measures) and the caption (categories used, sub-processes, measures). A measure value and its target are written side by side: nothing compares them, judges them, benchmarks them or
 * names a practice, a metric or a formula of SCOR; the map implies no SCOR certification. The rules are in standard/codex/SCOR-MAP-RULES.md.
 */
export const SCOR_CATEGORIES = ['orchestrate', 'plan', 'order', 'source', 'transform', 'fulfill', 'return'];
/** The fixed labels, one for each category. */
export const SCOR_LABELS = { orchestrate: 'Orchestrate', plan: 'Plan', order: 'Order', source: 'Source', transform: 'Transform', fulfill: 'Fulfill', return: 'Return' };
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 categories used, 7 sub-processes, 3 measures" ("1 category used", "1 sub-process", "1 measure"). */
export const scorCaption = (c, s, m) => `${plural(c, 'category', 'categories')} used, ${plural(s, 'sub-process', 'sub-processes')}, ${plural(m, 'measure', 'measures')}`;
/** The counts of one category as drawn in its header ("3 sub-processes, 1 measure"). */
export const scorCounts = (p, m) => `${plural(p, 'sub-process', 'sub-processes')}, ${plural(m, 'measure', 'measures')}`;
/** A number written as in a value: an optional minus, digits and an optional decimal part. */
const read = (v) => /^-?\d+(\.\d+)?$/.test(v) ? Number(v) : undefined;
/** A number rounded to two decimals, a half rounded up, written without trailing zeros. */
export const scorNumber = (n) => String(Math.floor(n * 100 + .5 + 1e-9) / 100);
export function computeScor(catsIn, objectsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], missing = (v) => text(v) === '';
    const catKeys = new Set(catsIn.map(c => c.key)), objKeys = new Set(objectsIn.map(o => o.key)), byKey = new Map(objectsIn.map(o => [o.key, o]));
    // The nesting: a category inside a category, an object inside an object (errors, flagged once; the inner one is not read). The first category that lists an object holds it.
    const flagged = new Set(), flag = (k, message, shown) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-SCOR-OUTSIDE', message, k, true);
        notDrawn.push(shown);
    } };
    const nameOf = (t) => t || 'Untitled';
    for (const c of catsIn)
        for (const m of c.members)
            if (catKeys.has(m))
                flag(m, 'No category inside a category', `Inside another category, not read with all it holds: ${nameOf(text(catsIn.find(x => x.key === m)?.title))}`);
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (catKeys.has(m) || objKeys.has(m))
                flag(m, 'No object inside an object', `Inside another element, not read: ${nameOf(text(byKey.get(m)?.title ?? catsIn.find(x => x.key === m)?.title))}`);
    const holder = new Map();
    for (const c of catsIn)
        for (const m of c.members)
            if (objKeys.has(m) && !holder.has(m) && !flagged.has(m))
                holder.set(m, c.key);
    for (const o of objectsIn)
        if (!holder.has(o.key) && !flagged.has(o.key)) {
            add('SBN-SCOR-OUTSIDE', 'A sub-process or a measure must stand inside a category', o.key, true);
            notDrawn.push(`Outside every category, not read: ${nameOf(text(o.title))}`);
        }
    // The categories: a kind other than category, a missing or unknown category word, or a category written twice leaves the element out with all it holds.
    const placed = new Map();
    const heldBy = (c) => c.members.filter(m => holder.get(m) === c.key);
    for (const c of catsIn) {
        if (flagged.has(c.key))
            continue;
        const kind = text(c.kind), word = fold(text(c.category)), title = text(c.title), left = (why) => notDrawn.push(`Category left out with all it holds: ${nameOf(title)} (${why})`);
        if (kind && kind !== 'category') {
            add('SBN-SCOR-KIND', `A category kind must be category, not ${kind}`, c.key, true);
            left(`kind written: ${kind}`);
            continue;
        }
        if (!word) {
            add('SBN-SCOR-CATEGORY', `${nameOf(title)} needs a category (${SCOR_CATEGORIES.join(', ')})`, c.key, false, true);
            left('no category written');
            continue;
        }
        const id = SCOR_CATEGORIES.includes(word) ? word : undefined;
        if (!id) {
            add('SBN-SCOR-CATEGORY', `Unknown category: ${text(c.category)}`, c.key, true);
            left(`category not read: ${text(c.category)}`);
            continue;
        }
        if (placed.has(id)) {
            add('SBN-SCOR-CATEGORY', `The category ${SCOR_LABELS[id]} is written twice`, c.key, true);
            left(`${SCOR_LABELS[id]} is already written above`);
            continue;
        }
        placed.set(id, c);
    }
    // What is inside each placed category: sub-processes and measures, in the order written.
    const notes = [];
    const categories = SCOR_CATEGORIES.map(id => {
        const c = placed.get(id), label = SCOR_LABELS[id];
        if (!c)
            return { id, label, written: false, title: '', note: '', processes: [], measures: [] };
        const title = text(c.title), processes = [], measures = [], seenP = new Set(), seenM = new Set();
        for (const k of heldBy(c)) {
            const o = byKey.get(k), kind = text(o.kind), name = text(o.title), extra = (names, what) => { const used = names.filter(n => !missing(o[n])); if (used.length) {
                add(what === 'a sub-process' ? 'SBN-SCOR-PROCESS' : 'SBN-SCOR-MEASURE', `${used.join(', ')} ${used.length === 1 ? 'is' : 'are'} not read on ${what} (${nameOf(name)} in ${label})`, k);
                notDrawn.push(`Not read on ${what}, so not drawn: ${used.join(', ')} (${nameOf(name)} in ${label})`);
            } };
            if (kind === '' || kind === 'process') {
                extra(['value', 'unit', 'target'], 'a sub-process');
                if (!name) {
                    add('SBN-SCOR-PROCESS', `A sub-process in ${label} needs a name`, k, false, true);
                    notDrawn.push(`A sub-process of ${label} with no name`);
                    continue;
                }
                if (seenP.has(fold(name)))
                    add('SBN-SCOR-DUPLICATE', `Two sub-processes in ${label} have the same name: ${name}`, k);
                seenP.add(fold(name));
                processes.push({ key: k, name, owner: text(o.owner), link: text(o.link), note: text(o.note) });
            }
            else if (kind === 'measure') {
                extra(['owner', 'link'], 'a measure');
                if (!name) {
                    add('SBN-SCOR-MEASURE', `A measure in ${label} needs a name`, k, false, true);
                    notDrawn.push(`A measure of ${label} with no name`);
                    continue;
                }
                if (seenM.has(fold(name)))
                    add('SBN-SCOR-DUPLICATE', `Two measures in ${label} have the same name: ${name}`, k);
                seenM.add(fold(name));
                const unit = text(o.unit), tail = unit ? ' ' + unit : '';
                let valueText;
                if (missing(o.value)) {
                    add('SBN-SCOR-MEASURE', `The measure ${name} needs a value`, k, false, true);
                    valueText = 'no value written';
                }
                else {
                    const v = read(text(o.value));
                    if (v === undefined) {
                        add('SBN-SCOR-MEASURE', `The value of ${name} is not a number: ${text(o.value)}`, k, true);
                        valueText = 'not read: ' + text(o.value);
                    }
                    else
                        valueText = scorNumber(v) + tail;
                }
                let targetText = '';
                if (!missing(o.target)) {
                    const t = read(text(o.target));
                    if (t === undefined) {
                        add('SBN-SCOR-MEASURE', `The target of ${name} is not a number: ${text(o.target)}`, k, true);
                        targetText = 'not read: ' + text(o.target);
                    }
                    else
                        targetText = scorNumber(t) + tail;
                }
                measures.push({ key: k, name, note: text(o.note), unit, valueText, targetText });
            }
            else {
                add('SBN-SCOR-KIND', `A kind inside a category must be process or measure, not ${kind}`, k, true);
                notDrawn.push(`Kind not read: ${kind} (${nameOf(name)} in ${label})`);
            }
        }
        if (!processes.length && !measures.length)
            add('SBN-SCOR-EMPTY', `The category ${label} holds no sub-process and no measure`, c.key);
        // The notes of a category in the fixed order of the categories: its own note, then its sub-processes, then its measures.
        if (text(c.note))
            notes.push(`${label}: ${text(c.note)}`);
        processes.forEach(p => { if (p.note)
            notes.push(`${label}, ${p.name}: ${p.note}`); });
        measures.forEach(m => { if (m.note)
            notes.push(`${label}, ${m.name}: ${m.note}`); });
        return { id, label, written: true, title: fold(title) === fold(label) ? '' : title, note: text(c.note), processes, measures };
    });
    if (!catsIn.length)
        add('SBN-SCOR-EMPTY', 'No category is written');
    const processes = categories.reduce((a, c) => a + c.processes.length, 0), measures = categories.reduce((a, c) => a + c.measures.length, 0), used = categories.filter(c => c.processes.length + c.measures.length > 0).length;
    return { categories, used, processes, measures, notes, notDrawn, issues };
}
//# sourceMappingURL=scor.js.map