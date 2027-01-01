/**
 * capability.plan@1 (catalogue C120): the scale of levels, the capabilities with their current and target levels, the evidence and the development actions of one capability plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the scale (the view option `levels`, 2 to 9 names written in order and separated by `;`), the capabilities (containers, in the order written) and the evidence and the actions (objects inside a capability).
 * The only derived values are the gap of a capability (the position of its target in the scale minus the position of its current level) and the counts of its actions by status, with their sums. The levels, the assessments and the gaps are the
 * author's assessment: nothing is scored, ranked, certified or compared with any standard, and there is no built-in capability name. The rules are in standard/codex/CAPABILITY-PLAN-RULES.md.
 */
export const CAPABILITY_STATUSES = ['planned', 'in-progress', 'done', 'dropped'];
export const CAPABILITY_MIN_LEVELS = 2;
export const CAPABILITY_MAX_LEVELS = 9;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 capabilities, 5 evidence items, 7 actions" ("1 capability", "1 evidence item", "1 action"). */
export const capabilityCaption = (c, e, a) => `${plural(c, 'capability', 'capabilities')}, ${plural(e, 'evidence item', 'evidence items')}, ${plural(a, 'action', 'actions')}`;
/** The line about a gap: `Gap: 2 levels (position 4 minus position 2).` for a gap that is read, a plain statement when it is not. */
export const capabilityGapText = (gap, currentIndex, targetIndex) => gap === undefined ? 'Gap: not computed (the current level and the target must both be levels of the scale)' : `Gap: ${gap} ${Math.abs(gap) === 1 ? 'level' : 'levels'} (position ${targetIndex + 1} minus position ${currentIndex + 1})`;
export function computeCapability(capsIn, objectsIn, levelsOption) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [];
    // The scale: names written in order, separated by `;`. A scale that is missing is a draft warning and a review error; one that cannot be read (an empty name, fewer than 2 or more than 9 names, a name twice) is an error and is not used.
    const levelsWritten = text(levelsOption);
    let levels = [];
    if (!levelsWritten)
        add('SBN-CAPABILITY-LEVELS', 'The view needs the option levels: the names of the scale, 2 to 9, separated by ; (for example Basic; Working; Strong; Expert)', undefined, false, true);
    else {
        const names = levelsWritten.split(';').map(n => n.trim());
        let bad = false;
        if (names.some(n => n === '')) {
            add('SBN-CAPABILITY-LEVELS', 'levels has an empty name (a ; with nothing between or after it)', undefined, true);
            bad = true;
        }
        if (names.length < CAPABILITY_MIN_LEVELS) {
            add('SBN-CAPABILITY-LEVELS', `levels must name at least ${CAPABILITY_MIN_LEVELS} levels`, undefined, true);
            bad = true;
        }
        if (names.length > CAPABILITY_MAX_LEVELS) {
            add('SBN-CAPABILITY-LEVELS', `levels must name at most ${CAPABILITY_MAX_LEVELS} levels (${names.length} are written)`, undefined, true);
            bad = true;
        }
        const seen = new Set();
        let twice = '';
        for (const n of names) {
            if (n && seen.has(fold(n)) && !twice)
                twice = n;
            seen.add(fold(n));
        }
        if (twice) {
            add('SBN-CAPABILITY-LEVELS', `A level is written twice (ignoring capital letters): ${twice}`, undefined, true);
            bad = true;
        }
        if (bad)
            notDrawn.push(`Levels not read: ${levelsWritten}`);
        else
            levels = names;
    }
    const levelsRead = levels.length > 0;
    const capKeys = new Set(capsIn.map(c => c.key)), objKeys = new Set(objectsIn.map(o => o.key));
    for (const c of capsIn) {
        const kind = text(c.kind);
        if (kind && kind !== 'capability')
            add('SBN-CAPABILITY-CAPABILITY', 'A capability kind must be capability', c.key, true);
    }
    // The nesting: a capability inside a capability, an object inside an object (errors, flagged once). The first capability that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-CAPABILITY-OUTSIDE', message, k, true);
    } };
    for (const c of capsIn)
        for (const m of c.members)
            if (capKeys.has(m))
                flag(m, 'No capability inside a capability');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (capKeys.has(m) || objKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const c of capsIn)
        for (const m of c.members)
            if (objKeys.has(m) && !holder.has(m))
                holder.set(m, c.key);
    // What each object is: evidence or an action, always inside a capability.
    const kinds = new Map();
    for (const o of objectsIn) {
        const kind = text(o.kind), name = text(o.title) || 'Untitled';
        if (!holder.has(o.key)) {
            flag(o.key, `${kind === 'evidence' || kind === 'action' ? 'An ' + kind : 'An element'} must stand inside a capability`);
            notDrawn.push(`Outside every capability, not read${kind ? ' as ' + kind : ''}: ${name}`);
        }
        else if (kind === 'evidence' || kind === 'action')
            kinds.set(o.key, kind);
        else if (kind === '') {
            add('SBN-CAPABILITY-KIND', 'This element needs a kind (evidence or action)', o.key, false, true);
            notDrawn.push(`No kind written: ${name}`);
        }
        else {
            add('SBN-CAPABILITY-KIND', 'An element kind inside a capability must be evidence or action', o.key, true);
            notDrawn.push(`${name} (kind written: ${kind})`);
        }
    }
    const byKey = new Map(objectsIn.map(o => [o.key, o]));
    const titles = new Map(), rows = [], notes = [];
    let evidenceCount = 0, actionCount = 0;
    for (const c of capsIn) {
        const title = text(c.title), shown = title || 'a capability with no title';
        if (!title)
            add('SBN-CAPABILITY-CAPABILITY', 'This capability has no title', c.key, false, true);
        else if (titles.has(fold(title)))
            add('SBN-CAPABILITY-CAPABILITY', `Two capabilities have the same title: ${title}`, c.key);
        else
            titles.set(fold(title), rows.length);
        // The assessments: a level that is not written is missing; a level that is not a name of the scale is wrong (only when the scale is read, so a missing scale is reported once).
        const level = (word, written) => {
            if (!written) {
                add('SBN-CAPABILITY-CAPABILITY', `${shown} needs ${word} (a level of the scale)`, c.key, false, true);
                return -1;
            }
            if (!levelsRead)
                return -1;
            const i = levels.findIndex(n => fold(n) === fold(written));
            if (i < 0)
                add('SBN-CAPABILITY-CAPABILITY', `${shown}: ${word} is not a level of the scale: ${written}`, c.key, true);
            return i;
        };
        const current = text(c.current), target = text(c.target), ci = level('current', current), ti = level('target', target);
        const gap = ci >= 0 && ti >= 0 ? ti - ci : undefined;
        const evidence = [], actions = [], counts = CAPABILITY_STATUSES.map(() => 0);
        for (const m of c.members) {
            const o = byKey.get(m);
            if (!o || holder.get(m) !== c.key)
                continue;
            const kind = kinds.get(m), body = text(o.title);
            if (kind === 'evidence') {
                evidenceCount++;
                if (!body)
                    add('SBN-CAPABILITY-EVIDENCE', `Evidence of ${shown} needs its text (the title)`, m, false, true);
                const source = text(o.source);
                if (!source)
                    add('SBN-CAPABILITY-EVIDENCE', `Evidence ${body ? '"' + body + '" ' : ''}of ${shown} needs a source`, m, false, true);
                evidence.push({ key: m, text: body, source, note: text(o.note) });
                if (text(o.note))
                    notes.push(`${shown}, ${body || 'evidence'}: ${text(o.note)}`);
            }
            else if (kind === 'action') {
                actionCount++;
                const label = body || 'an action';
                if (!body)
                    add('SBN-CAPABILITY-ACTION', `An action of ${shown} needs its text (the title)`, m, false, true);
                const owner = text(o.owner), due = text(o.due), sw = text(o.status);
                if (!owner)
                    add('SBN-CAPABILITY-ACTION', `${label} needs an owner`, m, false, true);
                if (!due)
                    add('SBN-CAPABILITY-ACTION', `${label} needs a due (text, drawn as written)`, m, false, true);
                let status = '';
                if (!sw)
                    add('SBN-CAPABILITY-ACTION', `${label} needs a status (planned, in-progress, done or dropped)`, m, false, true);
                else if (!CAPABILITY_STATUSES.includes(sw))
                    add('SBN-CAPABILITY-ACTION', `${label}: unknown status word: ${sw}`, m, true);
                else
                    status = sw;
                if (!status)
                    notDrawn.push(`Not counted (status ${sw ? 'not read: ' + sw : 'not written'}): ${label}`);
                else
                    counts[CAPABILITY_STATUSES.indexOf(status)]++;
                actions.push({ key: m, text: body, owner, due, status, statusWritten: sw, counted: status !== '', note: text(o.note) });
                if (text(o.note))
                    notes.push(`${shown}, ${label}: ${text(o.note)}`);
            }
        }
        if (!evidence.length && !actions.length)
            add('SBN-CAPABILITY-EMPTY', `${shown} has no evidence and no action written`, c.key);
        rows.push({ key: c.key, title, note: text(c.note), current, currentIndex: ci, target, targetIndex: ti, gap, evidence, actions, counts, total: counts.reduce((a, b) => a + b, 0) });
    }
    if (!capsIn.length)
        add('SBN-CAPABILITY-EMPTY', 'No capability is written');
    const counts = CAPABILITY_STATUSES.map((_, i) => rows.reduce((a, r) => a + r.counts[i], 0));
    return { levels, levelsWritten, capabilities: rows, evidenceCount, actionCount, counts, total: counts.reduce((a, b) => a + b, 0), notes, notDrawn, issues };
}
//# sourceMappingURL=capability.js.map