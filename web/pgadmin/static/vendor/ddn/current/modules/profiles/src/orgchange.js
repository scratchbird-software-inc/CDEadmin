import { attributionNumber } from './attribution.js';
/**
 * org.change@1 (catalogue C121): the groups, the impacts, the concerns, the interventions, the links between them, the outcomes and the checks of one organisation change, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: elements with a kind (group, impact, concern, intervention, outcome) and `addresses` connectors from an intervention to a concern; the change itself is the title of the view.
 * The only derived values are counts, the difference after minus before of each outcome, and the list of concerns that no intervention is linked to (stated as a fact). Nothing is scored and no success is decided.
 * The rules are in standard/codex/ORG-CHANGE-RULES.md.
 */
export const ORGCHANGE_KINDS = ['group', 'impact', 'concern', 'intervention', 'outcome'];
export const ORGCHANGE_STATUSES = ['planned', 'in-progress', 'done', 'dropped'];
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 groups, 5 impacts, 4 concerns, 5 interventions, 3 outcomes" ("1 group", "1 impact", "1 concern", "1 intervention", "1 outcome"). */
export const orgChangeCaption = (g, i, c, v, o) => `${plural(g, 'group', 'groups')}, ${plural(i, 'impact', 'impacts')}, ${plural(c, 'concern', 'concerns')}, ${plural(v, 'intervention', 'interventions')}, ${plural(o, 'outcome', 'outcomes')}`;
/** A number as the author may write it: an optional minus sign, digits and an optional decimal part. */
export const orgChangeReadNumber = (v) => /^-?\d+(\.\d+)?$/.test(v) ? Number(v) : undefined;
/** A number as written in the picture: rounded to two decimals, a half rounded up, without trailing zeros. */
export const orgChangeNumber = (n) => attributionNumber(n);
/** The difference after minus before as written: a plus sign when it is above zero, the minus sign of the number when it is below, `0` when it is zero after rounding. */
export const orgChangeDifference = (before, after) => { const s = attributionNumber(after - before); return s !== '0' && !s.startsWith('-') ? '+' + s : s; };
const fieldsText = (fields) => fields.filter(([, v]) => text(v) !== '').map(([k, v]) => `${k} ${text(v)}`).join(', ');
/** The fields each kind uses (the others are a warning and are listed). */
const USED = { group: [], impact: ['group'], concern: ['raised_by'], intervention: ['owner', 'due', 'status'], outcome: ['measure', 'unit', 'before', 'after'] };
export function computeOrgChange(nodesIn, linksIn, changeTitle) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], notes = [], missing = (v) => text(v) === '';
    const change = text(changeTitle);
    if (!change)
        add('SBN-ORGCHANGE-CHANGE', 'The change has no title (the title of the view)', undefined, false, true);
    // The nesting: an element written inside an element (an error, flagged once).
    const keys = new Set(nodesIn.map(n => n.key)), flagged = new Set();
    for (const n of nodesIn)
        for (const m of n.members ?? [])
            if (keys.has(m) && !flagged.has(m)) {
                flagged.add(m);
                add('SBN-ORGCHANGE-OUTSIDE', 'No element inside an element', m, true);
            }
    // What each element is. A group is first (the impacts name one), then the others in the order written.
    const kindOf = new Map(), tail = (n) => { const e = fieldsText([['group', n.group], ['raised_by', n.raisedBy], ['owner', n.owner], ['due', n.due], ['status', n.status], ['measure', n.measure], ['unit', n.unit], ['before', n.before], ['after', n.after], ['note', n.note]]); return e ? ` (${e})` : ''; };
    for (const n of nodesIn) {
        const kind = text(n.kind), label = text(n.title) || 'Untitled';
        if (!kind) {
            add('SBN-ORGCHANGE-KIND', 'This element needs a kind (group, impact, concern, intervention or outcome)', n.key, false, true);
            notDrawn.push(`No kind written: ${label}${tail(n)}`);
            continue;
        }
        if (!ORGCHANGE_KINDS.includes(kind)) {
            add('SBN-ORGCHANGE-KIND', `Unknown kind: ${kind}`, n.key, true);
            notDrawn.push(`${label} (kind written: ${kind}${tail(n) ? ', ' + tail(n).slice(2, -1) : ''})`);
            continue;
        }
        const k = kind;
        kindOf.set(n.key, k);
        const written = [['group', n.group], ['raised_by', n.raisedBy], ['owner', n.owner], ['due', n.due], ['status', n.status], ['measure', n.measure], ['unit', n.unit], ['before', n.before], ['after', n.after]];
        for (const [name, v] of written)
            if (!missing(v) && !USED[k].includes(name)) {
                add('SBN-ORGCHANGE-KIND', `${name} is not used by ${/^[aeiou]/.test(k) ? 'an' : 'a'} ${k} and is not drawn`, n.key);
                notDrawn.push(`${label}: ${name} ${text(v)} (not used by ${/^[aeiou]/.test(k) ? 'an' : 'a'} ${k})`);
            }
    }
    const withNote = (line, n) => text(n.note) ? `${line}: ${text(n.note)}` : line;
    // The groups: a title, and one title for each group.
    const groups = [], groupAt = new Map();
    for (const n of nodesIn) {
        if (kindOf.get(n.key) !== 'group')
            continue;
        const title = text(n.title);
        if (!title) {
            add('SBN-ORGCHANGE-GROUP', 'This group has no title', n.key, false, true);
            notDrawn.push(withNote('A group with no title', n));
            continue;
        }
        if (groupAt.has(fold(title))) {
            add('SBN-ORGCHANGE-GROUP', `Two groups have the same title: ${title}`, n.key);
            notDrawn.push(withNote(`Group left out (same title as another): ${title}`, n));
            continue;
        }
        groupAt.set(fold(title), groups.length);
        groups.push({ key: n.key, title, note: text(n.note), impacts: [] });
        if (text(n.note))
            notes.push(`${title}: ${text(n.note)}`);
    }
    // The impacts: a text and the group that is affected.
    for (const n of nodesIn) {
        if (kindOf.get(n.key) !== 'impact')
            continue;
        const title = text(n.title), g = text(n.group);
        if (!title) {
            add('SBN-ORGCHANGE-IMPACT', 'This impact has no text (the title)', n.key, false, true);
            notDrawn.push(withNote(`An impact with no text${g ? ` (group ${g})` : ''}`, n));
            continue;
        }
        if (!g) {
            add('SBN-ORGCHANGE-IMPACT', `The impact ${title} needs a group (the title of a group)`, n.key, false, true);
            notDrawn.push(withNote(`Impact under no group (group not written): ${title}`, n));
            continue;
        }
        const at = groupAt.get(fold(g));
        if (at === undefined) {
            add('SBN-ORGCHANGE-IMPACT', `The group of the impact ${title} is not a group: ${g}`, n.key, true);
            notDrawn.push(withNote(`Impact under no group (not a group: ${g}): ${title}`, n));
            continue;
        }
        groups[at].impacts.push({ key: n.key, text: title, note: text(n.note) });
        if (text(n.note))
            notes.push(`${title}: ${text(n.note)}`);
    }
    // The concerns, the interventions and the outcomes, each in the order written.
    const concerns = [], concernAt = new Map();
    const interventions = [], interventionAt = new Map();
    const outcomes = [];
    for (const n of nodesIn) {
        const kind = kindOf.get(n.key), title = text(n.title);
        if (kind === 'concern') {
            if (!title) {
                add('SBN-ORGCHANGE-CONCERN', 'This concern has no text (the title)', n.key, false, true);
                notDrawn.push(withNote('A concern with no text', n));
                continue;
            }
            if (missing(n.raisedBy))
                add('SBN-ORGCHANGE-CONCERN', `The concern ${title} needs raised_by (who raised it)`, n.key, false, true);
            concernAt.set(n.key, concerns.length);
            concerns.push({ key: n.key, title, raisedBy: text(n.raisedBy), note: text(n.note), interventions: [] });
            if (text(n.note))
                notes.push(`${title}: ${text(n.note)}`);
        }
        else if (kind === 'intervention') {
            if (!title) {
                add('SBN-ORGCHANGE-INTERVENTION', 'This intervention has no text (the title)', n.key, false, true);
                notDrawn.push(withNote('An intervention with no text', n));
                continue;
            }
            if (missing(n.owner))
                add('SBN-ORGCHANGE-INTERVENTION', `The intervention ${title} needs an owner`, n.key, false, true);
            if (missing(n.due))
                add('SBN-ORGCHANGE-INTERVENTION', `The intervention ${title} needs a due text`, n.key, false, true);
            const sw = text(n.status);
            let status = '';
            if (!sw)
                add('SBN-ORGCHANGE-INTERVENTION', `The intervention ${title} needs a status (planned, in-progress, done or dropped)`, n.key, false, true);
            else if (!ORGCHANGE_STATUSES.includes(sw))
                add('SBN-ORGCHANGE-INTERVENTION', `The intervention ${title}: unknown status word: ${sw}`, n.key, true);
            else
                status = sw;
            if (!status)
                notDrawn.push(`Not counted (status ${sw ? 'not read: ' + sw : 'not written'}): ${title}`);
            interventionAt.set(n.key, interventions.length);
            interventions.push({ key: n.key, title, owner: text(n.owner), due: text(n.due), status, statusWritten: sw, counted: status !== '', note: text(n.note), addresses: 0 });
            if (text(n.note))
                notes.push(`${title}: ${text(n.note)}`);
        }
        else if (kind === 'outcome') {
            if (!title) {
                add('SBN-ORGCHANGE-OUTCOME', 'This outcome has no title', n.key, false, true);
                notDrawn.push(withNote('An outcome with no title', n));
                continue;
            }
            if (missing(n.measure))
                add('SBN-ORGCHANGE-OUTCOME', `The outcome ${title} needs a measure`, n.key, false, true);
            if (missing(n.unit))
                add('SBN-ORGCHANGE-OUTCOME', `The outcome ${title} needs a unit`, n.key, false, true);
            const read = (name, v) => {
                if (missing(v)) {
                    add('SBN-ORGCHANGE-OUTCOME', `The outcome ${title} needs ${name}`, n.key, false, true);
                    return undefined;
                }
                const r = orgChangeReadNumber(text(v));
                if (r === undefined)
                    add('SBN-ORGCHANGE-OUTCOME', `The outcome ${title}: ${name} is not a number: ${text(v)}`, n.key, true);
                return r;
            };
            const b = read('before', n.before), a = read('after', n.after);
            outcomes.push({ key: n.key, title, measure: text(n.measure), unit: text(n.unit), before: b !== undefined ? orgChangeNumber(b) : text(n.before), beforeRead: b !== undefined, after: a !== undefined ? orgChangeNumber(a) : text(n.after), afterRead: a !== undefined, diff: b !== undefined && a !== undefined ? orgChangeDifference(b, a) : '', note: text(n.note) });
            if (text(n.note))
                notes.push(`${title}: ${text(n.note)}`);
        }
    }
    // The links: an intervention to a concern, once for each pair.
    const links = [], pairs = new Set(), linkNotes = [];
    const name = (key) => { const k = kindOf.get(key); const i = interventionAt.get(key), c = concernAt.get(key); return i !== undefined ? interventions[i].title : c !== undefined ? concerns[c].title : k ? 'an element that is not read' : 'something that is not an element read'; };
    for (const l of linksIn) {
        const kind = text(l.kind), a = interventionAt.get(l.from), z = concernAt.get(l.to), label = `${name(l.from)} to ${name(l.to)}`, tailText = text(l.note) ? `: ${text(l.note)}` : '';
        let bad = false;
        if (kind && kind !== 'addresses') {
            add('SBN-ORGCHANGE-LINK', `A link kind must be addresses, not ${kind}`, l.key, true);
            bad = true;
        }
        if (a === undefined || z === undefined) {
            add('SBN-ORGCHANGE-LINK', `A link goes from an intervention to a concern: ${label}`, l.key, true);
            bad = true;
        }
        else if (pairs.has(a + ':' + z)) {
            add('SBN-ORGCHANGE-LINK', `Two links go from the intervention ${interventions[a].title} to the concern ${concerns[z].title}`, l.key, true);
            bad = true;
        }
        if (bad || a === undefined || z === undefined) {
            notDrawn.push(`Link not drawn: ${label}${tailText}`);
            continue;
        }
        pairs.add(a + ':' + z);
        links.push({ key: l.key, intervention: a, concern: z, note: text(l.note) });
        concerns[z].interventions.push(a);
        interventions[a].addresses++;
        if (text(l.note))
            linkNotes.push(`Link from ${interventions[a].title} to ${concerns[z].title}: ${text(l.note)}`);
    }
    const counts = ORGCHANGE_STATUSES.map(w => interventions.filter(v => v.counted && v.status === w).length), total = counts.reduce((a, b) => a + b, 0);
    const impacts = groups.reduce((a, g) => a + g.impacts.length, 0);
    if (!groups.length && !impacts && !concerns.length && !interventions.length && !outcomes.length)
        add('SBN-ORGCHANGE-EMPTY', 'Nothing is written: no group, concern, intervention or outcome');
    return { change, groups, concerns, interventions, outcomes, links, impacts, counts, total, unaddressed: concerns.map((c, i) => c.interventions.length ? -1 : i).filter(i => i >= 0), notes: [...notes, ...linkNotes], notDrawn, issues };
}
//# sourceMappingURL=orgchange.js.map