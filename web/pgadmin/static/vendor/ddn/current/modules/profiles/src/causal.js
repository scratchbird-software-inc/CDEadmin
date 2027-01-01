/** At most this many variables take part in the loop search and at most this many loops are listed. */
export const CAUSAL_MAX_VARIABLES = 40, CAUSAL_MAX_LOOPS = 64;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 variables, 7 links, 3 loops (2 reinforcing, 1 balancing)"; when the limit is reached "loops listed". */
export const causalCaption = (v, l, loops, more) => {
    const r = loops.filter(x => x.kind === 'reinforcing').length;
    return `${plural(v, 'variable', 'variables')}, ${plural(l, 'link', 'links')}, ${loops.length} ${more ? 'loops listed' : loops.length === 1 ? 'loop' : 'loops'} (${r} reinforcing, ${loops.length - r} balancing)`;
};
/** The sign of a polarity as written: positive or + is 1, negative or - is -1, anything else 0. */
export const causalSign = (v) => { const t = fold(text(v)); return t === 'positive' || t === '+' ? 1 : t === 'negative' || t === '-' ? -1 : 0; };
/**
 * The simple directed loops of the readable links over the first variables (at most CAUSAL_MAX_VARIABLES, in the order written), each as the written indexes of its variables starting
 * at the lowest one, in this order: by the first index, then by the sequence of indexes (a sequence that is the start of a longer one comes first). Found by a depth-first search with an
 * explicit stack that steps only to a variable from which the start can still be reached, so every step leads to a loop and the search stops after the loop that follows the limit.
 * Returns the loops found (at most limit + 1).
 */
export function causalLoops(count, edges, limit) {
    const next = Array.from({ length: count }, () => []);
    for (const [a, b] of edges)
        if (a < count && b < count && !next[a].includes(b))
            next[a].push(b);
    for (const list of next)
        list.sort((x, y) => x - y);
    const found = [];
    for (let s = 0; s < count && found.length <= limit; s++) {
        // Can `from` reach s through variables above s that are not on the path?
        const reaches = (from, blocked) => {
            const seen = new Set([from]), queue = [from];
            for (let i = 0; i < queue.length; i++)
                for (const w of next[queue[i]]) {
                    if (w === s)
                        return true;
                    if (w > s && !blocked.has(w) && !seen.has(w)) {
                        seen.add(w);
                        queue.push(w);
                    }
                }
            return false;
        };
        const path = [s], onPath = new Set([s]), cursor = [0];
        if (next[s].includes(s))
            found.push([s]);
        while (path.length && found.length <= limit) {
            const u = path[path.length - 1], list = next[u];
            let i = cursor[cursor.length - 1];
            while (i < list.length && !(list[i] > s && !onPath.has(list[i]) && reaches(list[i], onPath)))
                i++;
            if (i >= list.length) {
                path.pop();
                cursor.pop();
                onPath.delete(u);
                continue;
            }
            cursor[cursor.length - 1] = i + 1;
            const w = list[i];
            path.push(w);
            onPath.add(w);
            cursor.push(0);
            if (next[w].includes(s))
                found.push([...path]);
        }
    }
    return found;
}
export function computeCausal(variablesIn, linksIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], index = new Map(variablesIn.map((v, i) => [v.key, i])), name = (i) => variablesIn[i].title || '(no name)';
    // Variables: the kind, the nesting, the title, repeated titles.
    const flagged = new Set();
    for (const v of variablesIn) {
        const kind = text(v.kind);
        if (kind === 'link')
            add('SBN-CAUSAL-OUTSIDE', 'A variable cannot have the kind link', v.key, true);
        else if (kind && kind !== 'variable')
            add('SBN-CAUSAL-KIND', 'A variable kind must be variable', v.key, true);
        if (!v.title)
            add('SBN-CAUSAL-VARIABLE', 'A variable has no name', v.key, false, true);
        for (const m of v.members ?? [])
            if (index.has(m) && !flagged.has(m)) {
                flagged.add(m);
                add('SBN-CAUSAL-OUTSIDE', 'No variable inside a variable', m, true);
            }
    }
    const firstOf = new Map();
    variablesIn.forEach((v, i) => { const f = fold(v.title); if (!f)
        return; if (firstOf.has(f))
        add('SBN-CAUSAL-VARIABLE', `Two variables are called ${v.title}: a path in the list of loops cannot tell them apart`, v.key);
    else
        firstOf.set(f, i); });
    // Links: the kind, the ends, repeats, the polarity and the delay.
    const links = [], seen = new Set(), degree = new Array(variablesIn.length).fill(0);
    for (const l of linksIn) {
        const kind = text(l.kind);
        if (kind === 'variable')
            add('SBN-CAUSAL-OUTSIDE', 'A link cannot have the kind variable', l.key, true);
        else if (kind && kind !== 'link')
            add('SBN-CAUSAL-KIND', 'A link kind must be link', l.key, true);
        const a = index.get(l.from), b = index.get(l.to), written = text(l.polarity), sign = causalSign(written);
        if (a === undefined || b === undefined) {
            add('SBN-CAUSAL-LINK', 'Both ends of a link must be variables: the link is not drawn', l.key, true);
            notDrawn.push(`Link not drawn, an end is not a variable${written ? ', polarity ' + written : ''}${text(l.note) ? ': ' + text(l.note) : ''}`);
            continue;
        }
        const id = a + '/' + b;
        if (seen.has(id)) {
            add('SBN-CAUSAL-LINK', 'The same link is written twice; the first one written is drawn and used', l.key);
            notDrawn.push(`Link written twice, not drawn: ${name(a)} to ${name(b)}${written ? ', polarity ' + written : ''}${text(l.delay) ? ', delay ' + text(l.delay) : ''}${text(l.note) ? ': ' + text(l.note) : ''}`);
            continue;
        }
        seen.add(id);
        degree[a]++;
        degree[b]++;
        if (!written)
            add('SBN-CAUSAL-POLARITY', 'A link needs a polarity (positive, negative, + or -): it is drawn with a question mark and is in no loop', l.key, false, true);
        else if (!sign)
            add('SBN-CAUSAL-POLARITY', `The polarity ${written} is not positive, negative, + or -: the link is drawn with a question mark and is in no loop`, l.key, true);
        links.push({ key: l.key, from: a, to: b, sign, written, delay: text(l.delay), note: text(l.note) });
    }
    variablesIn.forEach((v, i) => { if (!degree[i])
        add('SBN-CAUSAL-VARIABLE', 'This variable has no link', v.key); });
    if (!variablesIn.length)
        add('SBN-CAUSAL-EMPTY', 'A causal-loop diagram needs at least one variable');
    // Loops: only the links with a polarity, only the first variables.
    const signOf = new Map(links.map(l => [l.from + '/' + l.to, l.sign]));
    const covered = Math.min(variablesIn.length, CAUSAL_MAX_VARIABLES);
    const raw = causalLoops(covered, links.filter(l => l.sign).map(l => [l.from, l.to]), CAUSAL_MAX_LOOPS), more = raw.length > CAUSAL_MAX_LOOPS;
    const loops = [];
    let r = 0, bal = 0;
    for (const path of raw.slice(0, CAUSAL_MAX_LOOPS)) {
        const negatives = path.filter((v, i) => signOf.get(v + '/' + path[(i + 1) % path.length]) === -1).length, kind = negatives % 2 ? 'balancing' : 'reinforcing';
        loops.push({ name: (kind === 'balancing' ? 'B' : 'R') + (kind === 'balancing' ? ++bal : ++r), path, negatives, kind });
    }
    if (more)
        add('SBN-CAUSAL-LIMIT', `More loops exist than are listed (limit ${CAUSAL_MAX_LOOPS})`);
    if (variablesIn.length > CAUSAL_MAX_VARIABLES)
        add('SBN-CAUSAL-LIMIT', `Only the first ${CAUSAL_MAX_VARIABLES} variables are searched for loops; the others are drawn but are in no loop`, variablesIn[CAUSAL_MAX_VARIABLES].key);
    return { variables: variablesIn.map(v => ({ key: v.key, title: v.title, note: text(v.note) })), links, loops, more, notDrawn, issues };
}
//# sourceMappingURL=causal.js.map