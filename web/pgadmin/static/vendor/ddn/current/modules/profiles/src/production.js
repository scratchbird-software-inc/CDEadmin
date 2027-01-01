import { attributionNumber } from './attribution.js';
/**
 * production.flow@1 (catalogue C153): the steps, the constraints, the work records, the handoffs and the checks of one production or fulfilment plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: steps (containers, in the order written), constraints and work records (objects inside a step), observed handoffs between steps (objects outside every step, with a count).
 * The only derived values are the counts of work records by status for each step, the work-in-progress total, and the handoff counts. Nothing is scheduled, sequenced, optimised or controlled, and nothing is judged.
 * The rules are in standard/codex/PRODUCTION-FLOW-RULES.md.
 */
export const PRODUCTION_STATUSES = ['planned', 'in-progress', 'blocked', 'done'];
export const PRODUCTION_CONSTRAINTS = ['capacity', 'material', 'time', 'other'];
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 steps, 12 work records, 2 handoffs" ("1 step", "1 work record", "1 handoff"). */
export const productionCaption = (s, w, h) => `${plural(s, 'step', 'steps')}, ${plural(w, 'work record', 'work records')}, ${plural(h, 'handoff', 'handoffs')}`;
/** A quantity: an optional decimal number that is not negative (digits and an optional decimal part). */
const quantityOf = (v) => /^\d+(\.\d+)?$/.test(v) ? Number(v) : undefined;
/** A count: a whole number that is not negative. */
const countOf = (v) => /^\d+$/.test(v) ? Number(v) : undefined;
/** A date written as YYYY-MM-DD that is a day of the calendar. */
export function productionDate(v) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v);
    if (!m)
        return false;
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]), t = new Date(Date.UTC(y, mo - 1, d));
    return mo >= 1 && mo <= 12 && t.getUTCFullYear() === y && t.getUTCMonth() === mo - 1 && t.getUTCDate() === d;
}
export function computeProduction(stepsIn, objectsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], missing = (v) => text(v) === '';
    const stepKeys = new Set(stepsIn.map(s => s.key)), objKeys = new Set(objectsIn.map(o => o.key));
    for (const s of stepsIn) {
        const kind = text(s.kind);
        if (kind && kind !== 'step')
            add('SBN-PRODUCTION-STEP', 'A step kind must be step', s.key, true);
    }
    // The nesting: a step inside a step, an object inside an object (errors, flagged once). The first step that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-PRODUCTION-OUTSIDE', message, k, true);
    } };
    for (const s of stepsIn)
        for (const m of s.members)
            if (stepKeys.has(m))
                flag(m, 'No step inside a step');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (stepKeys.has(m) || objKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const s of stepsIn)
        for (const m of s.members)
            if (objKeys.has(m) && !holder.has(m))
                holder.set(m, s.key);
    // What each object is: a constraint or a work record (inside a step), a handoff (outside every step).
    const kinds = new Map();
    for (const o of objectsIn) {
        const kind = text(o.kind), name = text(o.title) || 'Untitled';
        if (holder.has(o.key)) {
            if (kind === 'work' || kind === 'constraint')
                kinds.set(o.key, kind);
            else if (kind === 'handoff') {
                flag(o.key, 'A handoff must not stand inside a step');
                notDrawn.push(`Inside a step, not read as a handoff: ${name}`);
            }
            else if (kind === '') {
                add('SBN-PRODUCTION-KIND', 'This element needs a kind (work or constraint)', o.key, false, true);
                notDrawn.push(`No kind written: ${name}`);
            }
            else {
                add('SBN-PRODUCTION-KIND', 'An element kind inside a step must be work or constraint', o.key, true);
                notDrawn.push(`${name} (kind written: ${kind})`);
            }
        }
        else if (kind === 'work' || kind === 'constraint') {
            flag(o.key, `A ${kind} must stand inside a step`);
            notDrawn.push(`Outside every step, not read as a ${kind}: ${name}`);
        }
        else if (kind === 'handoff')
            kinds.set(o.key, kind);
        else if (kind === '') {
            add('SBN-PRODUCTION-KIND', 'This element needs a kind (handoff)', o.key, false, true);
            notDrawn.push(`No kind written: ${name}`);
        }
        else {
            add('SBN-PRODUCTION-KIND', 'An element kind outside every step must be handoff', o.key, true);
            notDrawn.push(`${name} (kind written: ${kind})`);
        }
    }
    const byKey = new Map(objectsIn.map(o => [o.key, o]));
    // The steps, in the order written, with their constraints and work records.
    const titles = new Map(), steps = [], stepNotes = [], notes = [], seenIds = new Set();
    let workRecords = 0;
    for (const s of stepsIn) {
        const title = text(s.title);
        // A step that is left out is written, with its note and every element it holds (title and note), so no authored text is lost.
        const leftOut = (why) => { notDrawn.push(why + (text(s.note) ? `: ${text(s.note)}` : '')); for (const m of s.members) {
            const o = byKey.get(m);
            if (o && holder.get(m) === s.key)
                notDrawn.push(`In the step left out: ${text(o.title) || text(o.id) || 'no title'}${text(o.note) ? ': ' + text(o.note) : ''}`);
        } };
        if (!title) {
            add('SBN-PRODUCTION-STEP', 'This step has no title', s.key, false, true);
            leftOut('A step with no title');
            continue;
        }
        if (titles.has(fold(title))) {
            add('SBN-PRODUCTION-STEP', `Two steps have the same title: ${title}`, s.key);
            leftOut(`Step left out (same title as another): ${title}`);
            continue;
        }
        const constraints = [], work = [];
        const counts = PRODUCTION_STATUSES.map(() => 0);
        for (const m of s.members) {
            const o = byKey.get(m);
            if (!o || holder.get(m) !== s.key)
                continue;
            const kind = kinds.get(m);
            if (kind === 'constraint') {
                const type = text(o.type), body = text(o.title);
                if (!type)
                    add('SBN-PRODUCTION-CONSTRAINT', `A constraint of ${title} needs a type (capacity, material, time or other)`, m, false, true);
                else if (!PRODUCTION_CONSTRAINTS.includes(type))
                    add('SBN-PRODUCTION-CONSTRAINT', `Unknown constraint type: ${type}`, m, true);
                if (!body)
                    add('SBN-PRODUCTION-CONSTRAINT', `A constraint of ${title} needs its text (the title)`, m, false, true);
                constraints.push({ key: m, type, text: body });
                if (text(o.note))
                    notes.push(`${title}, ${body || 'constraint'}: ${text(o.note)}`);
            }
            else if (kind === 'work') {
                workRecords++;
                const id = text(o.id), item = text(o.title), qw = text(o.quantity), sw = text(o.status), dw = text(o.asOf);
                if (!id)
                    add('SBN-PRODUCTION-WORK', `A work record of ${title} needs an id`, m, false, true);
                if (!item)
                    add('SBN-PRODUCTION-WORK', `Work record ${id || 'without an id'} needs its item (the title)`, m, false, true);
                const label = id || item || 'a work record';
                let qOk = false;
                if (!qw)
                    add('SBN-PRODUCTION-WORK', `${label} needs a quantity`, m, false, true);
                else if (quantityOf(qw) === undefined)
                    add('SBN-PRODUCTION-WORK', `${label}: the quantity is not a number that is not negative: ${qw}`, m, true);
                else
                    qOk = true;
                let status = '';
                if (!sw)
                    add('SBN-PRODUCTION-WORK', `${label} needs a status (planned, in-progress, blocked or done)`, m, false, true);
                else if (!PRODUCTION_STATUSES.includes(sw))
                    add('SBN-PRODUCTION-WORK', `${label}: unknown status word: ${sw}`, m, true);
                else
                    status = sw;
                let dOk = false;
                if (!dw)
                    add('SBN-PRODUCTION-WORK', `${label} needs an as_of date`, m, false, true);
                else if (!productionDate(dw))
                    add('SBN-PRODUCTION-WORK', `${label}: as_of is not a date written YYYY-MM-DD: ${dw}`, m, true);
                else
                    dOk = true;
                let counted = status !== '';
                if (!status)
                    notDrawn.push(`Not counted (status ${sw ? 'not read: ' + sw : 'not written'}): ${label}`);
                if (id) {
                    if (seenIds.has(fold(id))) {
                        add('SBN-PRODUCTION-WORK', `Two work records have the id ${id}`, m, true);
                        if (counted)
                            notDrawn.push(`Not counted (same id as an earlier record): ${id}`);
                        counted = false;
                    }
                    else
                        seenIds.add(fold(id));
                }
                if (counted)
                    counts[PRODUCTION_STATUSES.indexOf(status)]++;
                work.push({ key: m, id, item, quantity: qOk ? attributionNumber(Number(qw)) : qw, quantityRead: qOk, status, statusWritten: sw, asOf: dw, asOfRead: dOk, counted, note: text(o.note) });
                if (text(o.note))
                    notes.push(`${title}, ${label}: ${text(o.note)}`);
            }
        }
        if (text(s.note))
            stepNotes.push(`${title}: ${text(s.note)}`);
        titles.set(fold(title), steps.length);
        const total = counts.reduce((a, b) => a + b, 0);
        steps.push({ key: s.key, title, note: text(s.note), constraints, work, counts, total, wip: counts[1] + counts[2], handedIn: 0, handedOut: 0 });
    }
    if (!stepsIn.length)
        add('SBN-PRODUCTION-EMPTY', 'No step is written');
    // The handoffs: from and to name two different steps, a count that is a whole number; one handoff for each ordered pair.
    const handoffs = [], pairs = new Set(), handoffNotes = [];
    for (const o of objectsIn) {
        if (kinds.get(o.key) !== 'handoff')
            continue;
        const from = text(o.from), to = text(o.to), cw = text(o.count), label = `${from || '?'} to ${to || '?'}`;
        let bad = false;
        if (!from) {
            add('SBN-PRODUCTION-HANDOFF', 'A handoff needs from (the title of a step)', o.key, false, true);
            bad = true;
        }
        if (!to) {
            add('SBN-PRODUCTION-HANDOFF', 'A handoff needs to (the title of a step)', o.key, false, true);
            bad = true;
        }
        const fi = from ? titles.get(fold(from)) : undefined, ti = to ? titles.get(fold(to)) : undefined;
        if (from && fi === undefined) {
            add('SBN-PRODUCTION-HANDOFF', `from is not a step: ${from}`, o.key, true);
            bad = true;
        }
        if (to && ti === undefined) {
            add('SBN-PRODUCTION-HANDOFF', `to is not a step: ${to}`, o.key, true);
            bad = true;
        }
        if (fi !== undefined && fi === ti) {
            add('SBN-PRODUCTION-HANDOFF', `A handoff must go between two different steps: ${from}`, o.key, true);
            bad = true;
        }
        let n;
        if (!cw) {
            add('SBN-PRODUCTION-HANDOFF', `The handoff ${label} needs its observed count`, o.key, false, true);
            bad = true;
        }
        else {
            n = countOf(cw);
            if (n === undefined) {
                add('SBN-PRODUCTION-HANDOFF', `The count of the handoff ${label} is not a whole number that is not negative: ${cw}`, o.key, true);
                bad = true;
            }
        }
        if (!bad && fi !== undefined && ti !== undefined) {
            const id = fi + ':' + ti;
            if (pairs.has(id)) {
                add('SBN-PRODUCTION-HANDOFF', `Two handoffs go from ${from} to ${to}`, o.key, true);
                bad = true;
            }
            else
                pairs.add(id);
        }
        if (bad || fi === undefined || ti === undefined || n === undefined) {
            notDrawn.push(`Handoff left out: ${label}${cw ? ` (count ${cw})` : ''}${text(o.note) ? ': ' + text(o.note) : ''}`);
            continue;
        }
        handoffs.push({ key: o.key, from: fi, to: ti, count: n, note: text(o.note) });
        if (text(o.note))
            handoffNotes.push(`Handoff ${steps[fi].title} to ${steps[ti].title}: ${text(o.note)}`);
    }
    for (const h of handoffs) {
        steps[h.from].handedOut += h.count;
        steps[h.to].handedIn += h.count;
    }
    const counts = PRODUCTION_STATUSES.map((_, i) => steps.reduce((a, s) => a + s.counts[i], 0)), total = counts.reduce((a, b) => a + b, 0);
    return { steps, handoffs, workRecords, counts, total, wip: counts[1] + counts[2], notes: [...stepNotes, ...notes, ...handoffNotes], notDrawn, issues };
}
//# sourceMappingURL=production.js.map