/**
 * prov.record@1 (catalogue C092): the entities, activities, agents and relations of one provenance record, the matches, the numbers, the caption and the checks, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options prov_record and prov_note, and the objects with x_prov (kind, id, started, ended, type, from, to, role, time, note).
 * The record only writes down what the author wrote: it never checks that anything happened, never infers a relation, never applies a PROV constraint and never says that supplied provenance is true.
 * The only derived values are the matches, the numbers E, T, A and R, and the caption. The rules are in standard/codex/PROV-RULES.md.
 */
import { pmClean as clean, pmSame } from './pm.js';
export const PROV_KINDS = ['entity', 'activity', 'agent', 'relation'];
/** The fixed relation words with the kinds of their two ends (from, to): used activity to entity, generated entity to activity, derived entity to entity, attributed entity to agent, associated activity to agent, delegated agent to agent. */
export const PROV_TYPES = { used: ['activity', 'entity'], generated: ['entity', 'activity'], derived: ['entity', 'entity'], attributed: ['entity', 'agent'], associated: ['activity', 'agent'], delegated: ['agent', 'agent'] };
export function computeProv(inputs, options) {
    const problems = [], record = clean(options.record), others = [], rels = [], seen = { entity: 0, activity: 0, agent: 0 }, things = [];
    if (!record)
        problems.push({ code: 'DDN-PROV-RECORD', message: 'No record name is written (prov_record)', incomplete: true });
    for (const s of inputs) {
        const k = clean(s.kind);
        if (k === 'relation')
            rels.push(s);
        else if (Object.hasOwn(seen, k))
            things.push({ key: s.key, kind: k, number: ++seen[k], title: clean(s.title), id: clean(s.id), started: clean(s.started), ended: clean(s.ended), note: clean(s.note) });
        else {
            problems.push({ code: 'DDN-PROV-KIND', message: k ? `The kind "${k}" is not one of ${PROV_KINDS.join(', ')}` : `This element has no kind: write x_prov.kind ${PROV_KINDS.join(', ')}`, key: s.key, ...(k ? { error: true } : { incomplete: true }) });
            others.push({ key: s.key, title: clean(s.title), kind: k });
        }
    }
    // A text matches an element when it equals the title or the id ignoring capital letters and spaces at both ends; the first element in the order written wins.
    const at = (text) => text ? things.findIndex(t => pmSame(t.title) === pmSame(text) || (t.id !== '' && pmSame(t.id) === pmSame(text))) : -1;
    things.forEach((t, i) => { if (t.title && things.findIndex(o => pmSame(o.title) === pmSame(t.title)) < i)
        problems.push({ code: 'DDN-PROV-DUPLICATE', message: `Two elements have the title "${t.title}"`, key: t.key }); });
    const used = new Set(), counts = Object.fromEntries(Object.keys(PROV_TYPES).map(w => [w, 0])), edges = [];
    const relations = rels.map((s, i) => {
        const p = (code, message, extra = {}) => problems.push({ code, message, key: s.key, ...extra });
        const type = clean(s.type), from = clean(s.from), to = clean(s.to), fromAt = at(from), toAt = at(to), types = PROV_TYPES, known = Object.hasOwn(types, type);
        if (!type)
            p('DDN-PROV-TYPE', 'This relation has no type: write x_prov.type ' + Object.keys(PROV_TYPES).join(', '));
        else if (!known)
            p('DDN-PROV-TYPE', `The type "${type}" is not one of ${Object.keys(PROV_TYPES).join(', ')}`, { error: true });
        else
            counts[type]++;
        for (const [what, text, found] of [['from', from, fromAt], ['to', to, toAt]]) {
            if (found < 0)
                p('DDN-PROV-END', text ? `The ${what} end "${text}" matches no element` : `This relation names no ${what} end`);
            else
                used.add(found);
        }
        if (fromAt >= 0 && fromAt === toAt)
            p('DDN-PROV-SELF', `This relation goes from "${things[fromAt].title}" to itself`);
        else if (fromAt >= 0 && toAt >= 0 && known) {
            if (things[fromAt].kind !== types[type][0] || things[toAt].kind !== types[type][1])
                p('DDN-PROV-KINDS', `The type ${type} expects ${types[type][0]} then ${types[type][1]}, not ${things[fromAt].kind} then ${things[toAt].kind}`);
            if (type === 'derived')
                edges.push([fromAt, toAt, s.key]);
        }
        if (rels.findIndex((o, j) => j < i && [clean(o.type), clean(o.from), clean(o.to)].map(pmSame).join('\u0000') === [type, from, to].map(pmSame).join('\u0000')) >= 0)
            p('DDN-PROV-DUPLICATE', 'Two relations have the same type, from and to');
        return { key: s.key, number: i + 1, title: clean(s.title), type, from, to, fromAt, toAt, role: clean(s.role), time: clean(s.time), note: clean(s.note) };
    });
    // A derivation cycle among the derived relations is reported once, on the first relation that closes it.
    const reach = (a, goal, seenAt = new Set()) => a === goal || (!seenAt.has(a) && (seenAt.add(a), edges.some(([f, t]) => f === a && reach(t, goal, seenAt))));
    const closing = edges.find(([f, t]) => reach(t, f));
    if (closing)
        problems.push({ code: 'DDN-PROV-CYCLE', message: 'The derived relations form a cycle: something is derived from itself', key: closing[2] });
    things.forEach((t, i) => { if (!used.has(i))
        problems.push({ code: 'DDN-PROV-UNUSED', message: `The ${t.kind} "${t.title}" is named by no relation`, key: t.key }); });
    if (!things.length)
        problems.push({ code: 'DDN-PROV-EMPTY', message: 'No entity, activity or agent is written' });
    return { record, things, relations, others, counts, problems };
}
/** "4 entities, 3 activities, 3 agents, 10 relations: used 3, generated 2": the singular words for one; one count for each relation type in the order used, generated, derived, attributed, associated, delegated (zero counts left out; no colon when there is none). */
export function provCaption(r) {
    const n = (c, one, many) => `${c} ${c === 1 ? one : many}`, of = (k) => r.things.filter(t => t.kind === k).length, types = Object.keys(PROV_TYPES).filter(w => r.counts[w]).map(w => `${w} ${r.counts[w]}`);
    return `${n(of('entity'), 'entity', 'entities')}, ${n(of('activity'), 'activity', 'activities')}, ${n(of('agent'), 'agent', 'agents')}, ${n(r.relations.length, 'relation', 'relations')}` + (types.length ? ': ' + types.join(', ') : '');
}
//# sourceMappingURL=prov.js.map