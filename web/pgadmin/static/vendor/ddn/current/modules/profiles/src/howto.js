/**
 * doc.howto@1 (catalogue C124): the goal, the prerequisites, the ordered steps and the alternatives of one how-to document, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a goal, prerequisites and steps (objects outside every container), and alternatives (containers) that hold their own short steps and name the step they replace.
 * The only derived values are counts (the prerequisites, the steps, the alternatives, the steps with a check, with a runbook reference and with an alternative, the alternative steps). Nothing is run, ticked, graded or published,
 * and a runbook reference is text that is never resolved. The rules are in standard/codex/DOC-HOWTO-RULES.md.
 */
export const HOWTO_ORDER_MAX = 99;
export const HOWTO_ALT_STEPS_MAX = 5;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 prerequisites, 5 steps, 1 alternative" ("1 prerequisite", "1 step", "1 alternative"). */
export const howtoCaption = (p, s, a) => `${plural(p, 'prerequisite', 'prerequisites')}, ${plural(s, 'step', 'steps')}, ${plural(a, 'alternative', 'alternatives')}`;
/** An order or a step number: a whole number from 1 to 99 written in digits without a leading zero. */
export const howtoNumber = (v) => /^[1-9]\d?$/.test(v) ? Number(v) : undefined;
export function computeHowto(altsIn, objectsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], altKeys = new Set(altsIn.map(a => a.key)), objKeys = new Set(objectsIn.map(o => o.key));
    // The nesting: an alternative inside an alternative, an object inside an object (errors, flagged once).
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-HOWTO-OUTSIDE', message, k, true);
    } };
    for (const a of altsIn)
        for (const m of a.members)
            if (altKeys.has(m))
                flag(m, 'No alternative inside an alternative');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (altKeys.has(m) || objKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const a of altsIn)
        for (const m of a.members)
            if (objKeys.has(m) && !holder.has(m))
                holder.set(m, a.key);
    const byKey = new Map(objectsIn.map(o => [o.key, o]));
    const stepLine = (o) => (text(o.title) || 'no action written') + (text(o.check) ? `; check: ${text(o.check)}` : '') + (text(o.runbook) ? `; runbook: ${text(o.runbook)}` : '') + (text(o.note) ? `; note: ${text(o.note)}` : '');
    const plain = (o) => (text(o.title) || 'no text') + (text(o.note) ? `: ${text(o.note)}` : '');
    // Which containers are read: only kind alternative.
    const readAlts = new Set();
    for (const a of altsIn) {
        const kind = text(a.kind);
        if (kind === 'alternative') {
            readAlts.add(a.key);
            continue;
        }
        if (kind === '')
            add('SBN-HOWTO-KIND', 'This container needs a kind (alternative)', a.key, false, true);
        else
            add('SBN-HOWTO-KIND', 'A container kind must be alternative', a.key, true);
        notDrawn.push(`Container not read (${kind ? 'kind written: ' + kind : 'no kind written'}): ${text(a.title) || 'no title'}${text(a.note) ? ': ' + text(a.note) : ''}`);
        for (const m of a.members) {
            const o = byKey.get(m);
            if (o && holder.get(m) === a.key)
                notDrawn.push(`In the container not read: ${stepLine(o)}`);
        }
    }
    // What each object is: a step (inside an alternative or outside), a goal or a prerequisite (outside every container).
    const kinds = new Map();
    for (const o of objectsIn) {
        const kind = text(o.kind), name = plain(o), h = holder.get(o.key);
        if (h !== undefined) {
            if (!readAlts.has(h))
                continue;
            if (kind === 'step')
                kinds.set(o.key, kind);
            else if (kind === 'goal' || kind === 'prerequisite') {
                flag(o.key, `A ${kind} must not stand inside an alternative`);
                notDrawn.push(`Inside an alternative, not read as a ${kind}: ${name}`);
            }
            else if (kind === '') {
                add('SBN-HOWTO-KIND', 'This element needs a kind (step)', o.key, false, true);
                notDrawn.push(`No kind written: ${name}`);
            }
            else {
                add('SBN-HOWTO-KIND', 'An element kind inside an alternative must be step', o.key, true);
                notDrawn.push(`${name} (kind written: ${kind})`);
            }
        }
        else if (kind === 'goal' || kind === 'prerequisite' || kind === 'step')
            kinds.set(o.key, kind);
        else if (kind === '') {
            add('SBN-HOWTO-KIND', 'This element needs a kind (goal, prerequisite or step)', o.key, false, true);
            notDrawn.push(`No kind written: ${name}`);
        }
        else {
            add('SBN-HOWTO-KIND', 'An element kind outside every alternative must be goal, prerequisite or step', o.key, true);
            notDrawn.push(`${name} (kind written: ${kind})`);
        }
    }
    // The goal: the first one with a text; a later one is left out.
    let goal, goals = 0;
    for (const o of objectsIn) {
        if (kinds.get(o.key) !== 'goal')
            continue;
        goals++;
        const t = text(o.title);
        if (!t) {
            add('SBN-HOWTO-GOAL', 'The goal needs its text (the title)', o.key, false, true);
            notDrawn.push('Goal with no text' + (text(o.note) ? `: ${text(o.note)}` : ''));
            continue;
        }
        if (goal) {
            add('SBN-HOWTO-GOAL', `There is more than one goal: ${t}`, o.key, true);
            notDrawn.push(`Goal left out (a goal is already written): ${plain(o)}`);
            continue;
        }
        goal = { key: o.key, text: t, note: text(o.note) };
    }
    // The prerequisites, in the order written.
    const prerequisites = [];
    for (const o of objectsIn) {
        if (kinds.get(o.key) !== 'prerequisite')
            continue;
        const t = text(o.title);
        if (!t) {
            add('SBN-HOWTO-PREREQ', 'A prerequisite needs its text (the title)', o.key, false, true);
            notDrawn.push('Prerequisite with no text' + (text(o.note) ? `: ${text(o.note)}` : ''));
            continue;
        }
        prerequisites.push({ key: o.key, text: t, note: text(o.note) });
    }
    // Steps: a list of step objects in the order written becomes the steps sorted by order. A step with no order, an order that is not read or an order already used in the same list is left out.
    const take = (list, where) => {
        const seen = new Set(), out = [];
        for (const o of list) {
            const action = text(o.title), ow = text(o.order), label = action || 'a step';
            if (!action)
                add('SBN-HOWTO-STEP', `A step${where} needs its action (the title)`, o.key, false, true);
            if (!ow) {
                add('SBN-HOWTO-STEP', `${label}: a step needs its order (a whole number from 1 to ${HOWTO_ORDER_MAX})`, o.key, false, true);
                notDrawn.push(`Step left out (no order written)${where}: ${stepLine(o)}`);
                continue;
            }
            const n = howtoNumber(ow);
            if (n === undefined) {
                add('SBN-HOWTO-STEP', `${label}: the order is not a whole number from 1 to ${HOWTO_ORDER_MAX}: ${ow}`, o.key, true);
                notDrawn.push(`Step left out (order not read: ${ow})${where}: ${stepLine(o)}`);
                continue;
            }
            if (seen.has(n)) {
                add('SBN-HOWTO-STEP', `Two steps${where} have the order ${n}`, o.key, true);
                notDrawn.push(`Step left out (same order as an earlier step: ${n})${where}: ${stepLine(o)}`);
                continue;
            }
            seen.add(n);
            out.push({ key: o.key, order: n, action, check: text(o.check), runbook: text(o.runbook), note: text(o.note), line: stepLine(o) });
        }
        return out.sort((a, b) => a.order - b.order);
    };
    const main = take(objectsIn.filter(o => kinds.get(o.key) === 'step' && !holder.has(o.key)), '');
    const attached = new Map(main.map(s => [s.order, []]));
    // The alternatives, in the order written: each names the step it is used instead of.
    for (const a of altsIn) {
        if (!readAlts.has(a.key))
            continue;
        const name = text(a.title), when = text(a.useWhen), sw = text(a.step), note = text(a.note), label = name || 'without a name';
        const held = a.members.map(m => byKey.get(m)).filter((o) => !!o && holder.get(o.key) === a.key && kinds.get(o.key) === 'step');
        const leftOut = (why) => {
            notDrawn.push(`Alternative left out (${why}): ${name || 'no name'}${when ? ` (use instead when: ${when})` : ''}${note ? ': ' + note : ''}`);
            for (const h of held)
                notDrawn.push(`In the alternative left out: ${stepLine(h)}`);
        };
        if (!name)
            add('SBN-HOWTO-ALT', 'An alternative needs its name (the title)', a.key, false, true);
        if (!when)
            add('SBN-HOWTO-ALT', `The alternative ${label} needs its use_when text (use instead when)`, a.key, false, true);
        if (!sw) {
            add('SBN-HOWTO-ALT', `The alternative ${label} needs the order of the step it is used instead of (step)`, a.key, false, true);
            leftOut('no step written');
            continue;
        }
        const at = howtoNumber(sw);
        if (at === undefined) {
            add('SBN-HOWTO-ALT', `The step of the alternative ${label} is not a whole number from 1 to ${HOWTO_ORDER_MAX}: ${sw}`, a.key, true);
            leftOut(`step not read: ${sw}`);
            continue;
        }
        const slot = attached.get(at);
        if (!slot) {
            add('SBN-HOWTO-ALT', `The alternative ${label} points at step ${at}, which is not a step`, a.key, true);
            leftOut(`points at no step: ${at}`);
            continue;
        }
        const steps = take(held, ` of the alternative ${label}`);
        if (steps.length > HOWTO_ALT_STEPS_MAX) {
            add('SBN-HOWTO-ALT', `The alternative ${label} has ${steps.length} steps; at most ${HOWTO_ALT_STEPS_MAX} are read`, a.key, true);
            for (const extra of steps.slice(HOWTO_ALT_STEPS_MAX))
                notDrawn.push(`Step left out (more than ${HOWTO_ALT_STEPS_MAX} in the alternative ${label}): ${extra.line}`);
        }
        else if (!steps.length)
            add('SBN-HOWTO-ALT', `The alternative ${label} has no step`, a.key);
        slot.push({ key: a.key, name, useWhen: when, note, steps: steps.slice(0, HOWTO_ALT_STEPS_MAX).map(({ line, ...s }) => s) });
    }
    if (!main.length)
        add('SBN-HOWTO-EMPTY', 'No step is written');
    if (!goal && goals === 0 && (kinds.size > 0 || altsIn.length > 0))
        add('SBN-HOWTO-GOAL', 'No goal is written', undefined, false, true);
    const steps = main.map(({ line, ...s }) => ({ ...s, alternatives: attached.get(s.order) ?? [] }));
    const notes = [];
    if (goal?.note)
        notes.push(`Goal: ${goal.note}`);
    for (const p of prerequisites)
        if (p.note)
            notes.push(`${p.text}: ${p.note}`);
    for (const s of steps)
        if (s.note)
            notes.push(`Step ${s.order}: ${s.note}`);
    for (const s of steps)
        for (const a of s.alternatives) {
            if (a.note)
                notes.push(`${a.name || 'Alternative'}: ${a.note}`);
            for (const t of a.steps)
                if (t.note)
                    notes.push(`${a.name || 'Alternative'}, step ${t.order}: ${t.note}`);
        }
    const alts = steps.flatMap(s => s.alternatives);
    return {
        goal, prerequisites, steps, alternatives: alts.length, withCheck: steps.filter(s => s.check).length, withRunbook: steps.filter(s => s.runbook).length,
        withAlternative: steps.filter(s => s.alternatives.length).length, alternativeSteps: alts.reduce((a, x) => a + x.steps.length, 0), notes, notDrawn, issues,
    };
}
//# sourceMappingURL=howto.js.map