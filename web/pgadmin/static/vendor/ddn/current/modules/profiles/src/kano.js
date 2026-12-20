/**
 * kano.model@1 (catalogue C068): the table, the categories, the counts and the checks of one Kano model record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option kano_table (the author's classification table, "functional/dysfunctional=category" parts separated by commas), features (containers) and
 * responses (objects with x_kano functional, dysfunctional, who, note). A record states what was written: a response is classified only by looking its pair up in the author's table; nothing infers a preference
 * from one answer, recommends what to build or applies a threshold or a coefficient. The only derived values are the category of each response, the six counts of each feature, its number of responses,
 * the most common category (only when exactly one category has the highest count) and the caption "f features, r responses". The rules are in standard/codex/KANO-RULES.md.
 */
export const KANO_ANSWERS = ['like', 'expect', 'neutral', 'tolerate', 'dislike'];
export const KANO_CATEGORIES = ['attractive', 'one-dimensional', 'must-be', 'indifferent', 'reverse', 'questionable'];
export const KANO_FEATURE_KIND = 'feature', KANO_RESPONSE_KIND = 'response';
const clean = (value) => typeof value === 'string' ? value.trim() : '';
export const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const isAnswer = (w) => KANO_ANSWERS.includes(w), isCategory = (w) => KANO_CATEGORIES.includes(w);
/** Parses a kano_table text: parts separated by commas, each split at its last equals sign into a pair and a category, the pair split at the slash. Each word must be exactly one of the fixed words once its end spaces are removed. */
export function kanoParseTable(value) {
    const text = clean(value), cells = new Map(), bad = [], repeated = [];
    for (const raw of text.split(',')) {
        const part = raw.trim();
        if (!part)
            continue;
        const eq = part.lastIndexOf('='), pair = part.slice(0, eq).split('/').map(w => w.trim()), category = part.slice(eq + 1).trim();
        if (eq <= 0 || pair.length !== 2 || !isAnswer(pair[0]) || !isAnswer(pair[1]) || !isCategory(category)) {
            bad.push(part);
            continue;
        }
        const at = pair.join('/'), had = cells.get(at);
        if (had === undefined)
            cells.set(at, category);
        else if (had !== category)
            repeated.push(part);
    }
    return { cells, bad, repeated, written: text !== '' };
}
export function computeKano(featuresIn, objectsIn, tableIn) {
    const issues = [], table = kanoParseTable(tableIn);
    const add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    if (!table.written)
        add('DDN-KANO-TABLE', 'No kano_table is written', undefined, false, true);
    if (table.bad.length)
        add('DDN-KANO-TABLE', 'A kano_table part must read functional/dysfunctional=category with the fixed answer and category words', undefined, true);
    if (table.repeated.length)
        add('DDN-KANO-TABLE', 'A kano_table cell is written twice with different categories', undefined, true);
    const featureKeys = new Set(featuresIn.map(f => f.key)), objectKeys = new Set(objectsIn.map(o => o.key)), byKey = new Map(objectsIn.map(o => [o.key, o]));
    for (const f of featuresIn) {
        const kind = clean(f.kind);
        if (kind && kind !== KANO_FEATURE_KIND)
            add('DDN-KANO-KIND', 'The kind of a feature must be feature', f.key, true);
    }
    const other = [], notResponse = new Set();
    for (const o of objectsIn) {
        const kind = clean(o.kind);
        if (kind && kind !== KANO_RESPONSE_KIND) {
            add('DDN-KANO-KIND', 'The kind of an object must be response', o.key, true);
            other.push({ title: clean(o.title), kind });
            notResponse.add(o.key);
        }
    }
    // The nesting: a feature inside a feature, an object inside an object (errors, flagged once). The first feature that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('DDN-KANO-OUTSIDE', message, k, true);
    } };
    for (const f of featuresIn)
        for (const m of f.members)
            if (featureKeys.has(m))
                flag(m, 'A feature cannot be inside a feature');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (featureKeys.has(m) || objectKeys.has(m))
                flag(m, 'Nothing can be inside a response');
    const holder = new Map();
    for (const f of featuresIn)
        for (const m of f.members)
            if (objectKeys.has(m) && !holder.has(m))
                holder.set(m, f.key);
    const response = (o) => {
        const f = clean(o.functional), d = clean(o.dysfunctional), okF = isAnswer(f), okD = isAnswer(d);
        if (!okF || !okD)
            add('DDN-KANO-ANSWER', `A response needs a functional and a dysfunctional answer, each one of ${KANO_ANSWERS.join(', ')}`, o.key, true);
        const category = okF && okD ? table.cells.get(f + '/' + d) : undefined;
        if (okF && okD && table.written && category === undefined)
            add('DDN-KANO-CELL', `The pair ${f}/${d} is not in the kano_table`, o.key, true);
        return { key: o.key, title: clean(o.title), who: clean(o.who), note: clean(o.note), functional: f, dysfunctional: d, category };
    };
    const titles = new Set();
    const features = featuresIn.map(f => {
        const title = clean(f.title), id = same(title);
        if (id) {
            if (titles.has(id))
                add('DDN-KANO-DUPLICATE', `Two features have the same title: ${title}`, f.key);
            else
                titles.add(id);
        }
        const responses = f.members.filter(m => objectKeys.has(m) && !notResponse.has(m) && holder.get(m) === f.key).map(m => response(byKey.get(m)));
        const counts = KANO_CATEGORIES.map(c => responses.filter(r => r.category === c).length), top = Math.max(...counts), winners = counts.filter(c => c === top).length;
        if (!responses.length)
            add('DDN-KANO-EMPTY', 'This feature has no response', f.key);
        const mostCommon = !responses.length ? 'no responses' : top === 0 ? 'most common: none' : winners === 1 ? 'most common: ' + KANO_CATEGORIES[counts.indexOf(top)] : 'most common: tie';
        return { key: f.key, title, note: clean(f.note), badKind: clean(f.kind) !== '' && clean(f.kind) !== KANO_FEATURE_KIND ? clean(f.kind) : '', responses, counts, mostCommon };
    });
    const outside = objectsIn.filter(o => !holder.has(o.key) && !notResponse.has(o.key)).map(o => { flag(o.key, 'A response must stand inside a feature'); return response(o); });
    if (!features.length)
        add('DDN-KANO-EMPTY', 'No feature is written');
    return { table, features, outside, other, issues };
}
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "4 features, 62 responses" ("1 feature", "1 response" when the number is 1). r counts the responses written inside features. */
export const kanoCaption = (features, responses) => `${plural(features, 'feature', 'features')}, ${plural(responses, 'response', 'responses')}`;
//# sourceMappingURL=kano.js.map