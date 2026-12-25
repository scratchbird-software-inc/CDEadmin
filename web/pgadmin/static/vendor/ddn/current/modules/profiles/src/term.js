/**
 * term.glossary@1 (catalogue C094): the terms of one linked glossary, the matches of their links, the numbers, the outline of broader and narrower terms, the caption and the checks, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option term_record, and the objects with x_term (kind, id, aliases, definition, scope, status, broader, narrower, related, replaced_by, source, note).
 * The glossary only writes down what the author wrote: it never decides what a word means, never judges a definition, never merges or equates terms, never translates and is not a terminology authority.
 * The only derived values are the matches, the numbers T1, T2, ..., the outline and the caption. The rules are in standard/codex/TERM-RULES.md.
 */
import { pmClean as clean, pmList, pmSame } from './pm.js';
export const TERM_STATUSES = ['draft', 'approved', 'deprecated'];
/** The four groups of links in the order drawn: the three lists of other terms, then the one replacement. */
export const TERM_GROUPS = ['broader', 'narrower', 'related', 'replaced by'];
export function computeTerm(inputs, options) {
    const problems = [], record = clean(options.record), others = [], raw = [];
    if (!record)
        problems.push({ code: 'DDN-TERM-RECORD', message: 'No glossary name is written (term_record)', incomplete: true });
    for (const s of inputs) {
        const k = clean(s.kind);
        if (k === 'term')
            raw.push(s);
        else {
            problems.push({ code: 'DDN-TERM-KIND', message: k ? `The kind "${k}" is not term` : 'This element has no kind: write x_term.kind term', key: s.key, ...(k ? { error: true } : { incomplete: true }) });
            others.push({ key: s.key, title: clean(s.title), kind: k });
        }
    }
    // A link text matches a term when it equals the preferred label or the id ignoring capital letters and spaces at both ends; the first term in the order written wins.
    const at = (text) => raw.findIndex(t => pmSame(clean(t.title)) === pmSame(text) || (clean(t.id) !== '' && pmSame(clean(t.id)) === pmSame(text)));
    const counts = Object.fromEntries(TERM_STATUSES.map(w => [w, 0])), parents = raw.map(() => new Set());
    const terms = raw.map((s, i) => {
        const p = (code, message, extra = {}) => problems.push({ code, message, key: s.key, ...extra });
        const title = clean(s.title), status = clean(s.status), known = TERM_STATUSES.includes(status), replaced = clean(s.replaced_by), aliases = pmList(s.aliases);
        if (status && !known)
            p('DDN-TERM-STATUS', `The status "${status}" is not one of ${TERM_STATUSES.join(', ')}`, { error: true });
        else if (known)
            counts[status]++;
        if (!clean(s.definition))
            p('DDN-TERM-DEFINITION', `The term "${title}" has no definition`);
        if (status === 'deprecated' && !replaced)
            p('DDN-TERM-DEPRECATED', `The deprecated term "${title}" names no replacement (replaced_by)`);
        if (status !== 'deprecated' && replaced)
            p('DDN-TERM-DEPRECATED', `The term "${title}" names a replacement but is not deprecated`);
        aliases.forEach((a, j) => { if (aliases.findIndex(o => pmSame(o) === pmSame(a)) < j)
            p('DDN-TERM-ALIAS', `The alias "${a}" is written twice in the term "${title}"`); });
        const links = [...['broader', 'narrower', 'related'].flatMap(g => pmList(s[g]).map(text => ({ group: g, text, at: at(text) }))), ...(replaced ? [{ group: 'replaced by', text: replaced, at: at(replaced) }] : [])];
        for (const l of links) {
            if (l.at < 0)
                p('DDN-TERM-LINK', `The ${l.group} link "${l.text}" matches no term`);
            else if (l.at === i)
                p('DDN-TERM-SELF', `The term "${title}" has a ${l.group} link to itself`);
            else if (l.group === 'broader')
                parents[i].add(l.at);
            else if (l.group === 'narrower')
                parents[l.at].add(i);
        }
        const both = new Set(links.filter(l => l.group === 'narrower' && l.at >= 0 && l.at !== i && links.some(o => o.group === 'broader' && o.at === l.at)).map(l => l.at));
        both.forEach(j => p('DDN-TERM-BROADER', `The term "${title}" is both broader and narrower of "${clean(raw[j].title)}"`));
        return { key: s.key, number: i + 1, title, id: clean(s.id), aliases, definition: clean(s.definition), scope: clean(s.scope), status, known, links, source: clean(s.source), note: clean(s.note) };
    });
    terms.forEach((t, i) => {
        if (!t.title)
            return;
        if (terms.findIndex(o => pmSame(o.title) === pmSame(t.title)) < i)
            problems.push({ code: 'DDN-TERM-DUPLICATE', message: `Two terms have the label "${t.title}"`, key: t.key });
        const other = terms.find((o, j) => j !== i && o.aliases.some(a => pmSame(a) === pmSame(t.title)));
        if (other)
            problems.push({ code: 'DDN-TERM-DUPLICATE', message: `The label "${t.title}" is an alias of the term "${other.title}"`, key: t.key });
    });
    // The children of a term are the terms that have it as a parent, in the order written; the outline starts at the terms with no parent.
    const kids = terms.map((_, j) => terms.map((__, i) => i).filter(i => parents[i].has(j))), outline = [], shown = new Set();
    const walk = (i, depth, path) => { shown.add(i); outline.push({ at: i, depth, repeat: false }); for (const c of kids[i])
        if (path.includes(c))
            outline.push({ at: c, depth: depth + 1, repeat: true });
        else
            walk(c, depth + 1, [...path, c]); };
    terms.forEach((_, i) => { if (!parents[i].size)
        walk(i, 0, [i]); });
    terms.forEach((_, i) => { if (!shown.has(i))
        walk(i, 0, [i]); });
    // A cycle among the broader and narrower links is reported once, on the first term (in the order written) that can be reached from itself.
    const reach = (a, goal, seen = new Set()) => kids[a].some(c => c === goal || (!seen.has(c) && (seen.add(c), reach(c, goal, seen))));
    const closing = terms.findIndex((_, i) => reach(i, i));
    if (closing >= 0)
        problems.push({ code: 'DDN-TERM-BROADER', message: `The broader and narrower links form a cycle through "${terms[closing].title}"`, key: terms[closing].key });
    if (!terms.length)
        problems.push({ code: 'DDN-TERM-EMPTY', message: 'No term is written' });
    const all = terms.flatMap(t => t.links);
    return { record, terms, others, outline, counts, links: all.length, unmatched: all.filter(l => l.at < 0).length, problems };
}
/** "10 terms: draft 3, approved 5, deprecated 2; 14 links, 2 unmatched": the singular words for one; one count for each status in the order draft, approved, deprecated (zero counts left out; no colon when none is left); the links and the unmatched count are always written. */
export function termCaption(r) {
    const n = (c, one, many) => `${c} ${c === 1 ? one : many}`, statuses = TERM_STATUSES.filter(w => r.counts[w]).map(w => `${w} ${r.counts[w]}`);
    return `${n(r.terms.length, 'term', 'terms')}${statuses.length ? ': ' + statuses.join(', ') : ''}; ${n(r.links, 'link', 'links')}, ${r.unmatched} unmatched`;
}
//# sourceMappingURL=term.js.map