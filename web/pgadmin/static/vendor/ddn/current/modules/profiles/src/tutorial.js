/**
 * doc.tutorial@1 (catalogue C123): the cards, the counts and the order check of one tutorial, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: one tutorial (a container with x_tutorial kind, audience and note) and its learning steps (objects written inside it with x_tutorial order, action, state, diagram, outcome and note).
 * A tutorial is a DOCUMENT STRUCTURE: nothing is run, graded, tracked or certified. The only derived values are counts (steps, steps with a diagram, steps with no outcome) and the check of the written order numbers
 * (a number written twice is an error, a gap between two written numbers is a warning). A diagram is authored text drawn as a chip: it is never resolved or opened. The rules are in standard/codex/TUTORIAL-RULES.md.
 */
export const TUTORIAL_KIND = 'tutorial', TUTORIAL_STEP_KIND = 'step';
/** The most steps one tutorial may have, the highest order number, the longest text of an authored part and the longest diagram reference. */
export const TUTORIAL_MAX_STEPS = 40, TUTORIAL_MAX_ORDER = 999, TUTORIAL_MAX_TEXT = 600, TUTORIAL_MAX_DIAGRAM = 120;
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const written = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const missing = (v) => written(v) === '';
/** An order number: a whole number from 1 to 999, written as a number or as a text of digits with no sign and no leading zero; undefined otherwise. */
export const tutorialOrder = (v) => {
    const text = typeof v === 'number' ? (Number.isInteger(v) ? String(v) : '') : typeof v === 'string' ? v.trim() : '';
    return /^[1-9]\d{0,2}$/.test(text) ? Number(text) : undefined;
};
/** A diagram reference is read when it is a text of 1 to 120 characters on one line (a view id or a file name; it is never opened). */
export const tutorialDiagramRead = (text) => text.length >= 1 && text.length <= TUTORIAL_MAX_DIAGRAM && !/[\u0000-\u001f\u007f\u2028\u2029]/.test(text);
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 steps, 4 with a diagram, 1 with no outcome" ("1 step"). */
export const tutorialCaption = (steps, withDiagram, noOutcome) => `${plural(steps, 'step', 'steps')}, ${withDiagram} with a diagram, ${noOutcome} with no outcome`;
/** "order 3 twice", "order 3 3 times". */
const times = (n) => n === 2 ? 'twice' : `${n} times`;
export function computeTutorial(tutorialsIn, stepsIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const tutorialKeys = new Set(tutorialsIn.map(c => c.key)), stepKeys = new Set(stepsIn.map(o => o.key));
    const notDrawn = [], notStep = new Set();
    for (const c of tutorialsIn) {
        const kind = clean(c.kind);
        if (kind && kind !== TUTORIAL_KIND)
            add('SBN-TUTORIAL-KIND', 'A tutorial kind must be tutorial', c.key, true);
    }
    for (const o of stepsIn) {
        const kind = clean(o.kind);
        if (kind && kind !== TUTORIAL_STEP_KIND) {
            add('SBN-TUTORIAL-KIND', 'A step kind must be step', o.key, true);
            notStep.add(o.key);
            notDrawn.push(`${clean(o.title) || 'Untitled'}, kind ${kind}: not a step, not counted`);
        }
    }
    // The nesting: a tutorial inside a tutorial, an object inside a step (errors, flagged once).
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-TUTORIAL-OUTSIDE', message, k, true);
    } };
    for (const c of tutorialsIn)
        for (const m of c.members)
            if (tutorialKeys.has(m))
                flag(m, 'No tutorial inside a tutorial');
    for (const o of stepsIn)
        for (const m of o.members ?? [])
            if (tutorialKeys.has(m) || stepKeys.has(m))
                flag(m, 'No object inside a step');
    // The tutorial that is drawn: the first one that is not inside another tutorial (else the first written). Every other tutorial is not drawn.
    const inner = new Set();
    for (const c of tutorialsIn)
        for (const m of c.members)
            if (tutorialKeys.has(m))
                inner.add(m);
    const main = tutorialsIn.find(c => !inner.has(c.key)) ?? tutorialsIn[0];
    const holder = new Map();
    for (const c of tutorialsIn)
        for (const m of c.members)
            if (stepKeys.has(m) && !holder.has(m))
                holder.set(m, c.key);
    const detail = (o) => [clean(o.title) || 'Untitled', ...[['order', o.order], ['action', o.action], ['state', o.state], ['diagram', o.diagram], ['outcome', o.outcome], ['note', o.note]].filter(([, v]) => !missing(v)).map(([k, v]) => `${k} ${written(v)}`)].join(', ');
    for (const c of tutorialsIn)
        if (c !== main) {
            if (!inner.has(c.key))
                add('SBN-TUTORIAL-OUTSIDE', 'Only one tutorial is drawn in a view: this one is not drawn', c.key, true);
            notDrawn.push(`${clean(c.title) || 'Untitled'}${clean(c.audience) ? ', audience ' + clean(c.audience) : ''}${clean(c.note) ? ', note ' + clean(c.note) : ''}: a second tutorial, not drawn`);
        }
    const title = main ? clean(main.title) : '', audience = main ? clean(main.audience) : '', note = main ? clean(main.note) : '';
    if (main) {
        if (!title)
            add('SBN-TUTORIAL-TUTORIAL', 'This tutorial has no title', main.key, false, true);
        if (!audience)
            add('SBN-TUTORIAL-TUTORIAL', 'This tutorial has no audience line', main.key, false, true);
        for (const [name, text] of [['audience', audience], ['note', note]])
            if (text.length > TUTORIAL_MAX_TEXT)
                add('SBN-TUTORIAL-LIMIT', `The ${name} text of a tutorial has at most ${TUTORIAL_MAX_TEXT} characters, not ${text.length}`, main.key, true);
    }
    const byKey = new Map(stepsIn.map(o => [o.key, o])), counted = [], titles = new Set();
    let number = 0;
    for (const m of main?.members ?? []) {
        const o = byKey.get(m);
        if (!o || notStep.has(m) || holder.get(m) !== main.key)
            continue;
        number++;
        const raw = clean(o.title), id = same(raw);
        if (!raw)
            add('SBN-TUTORIAL-STEP', 'This step has no title', o.key, false, true);
        else if (titles.has(id))
            add('SBN-TUTORIAL-DUPLICATE', `Two steps have the same title: ${raw}`, o.key);
        else
            titles.add(id);
        if (missing(o.action))
            add('SBN-TUTORIAL-STEP', 'This step has no action text', o.key, false, true);
        if (missing(o.outcome))
            add('SBN-TUTORIAL-OUTCOME', 'This step has no expected outcome', o.key, false, true);
        let order;
        if (missing(o.order))
            add('SBN-TUTORIAL-ORDER', 'This step has no order number', o.key, false, true);
        else {
            order = tutorialOrder(o.order);
            if (order === undefined)
                add('SBN-TUTORIAL-ORDER', `The order must be a whole number from 1 to ${TUTORIAL_MAX_ORDER}, not ${written(o.order)}`, o.key, true);
        }
        const diagram = clean(o.diagram), diagramRead = diagram !== '' && tutorialDiagramRead(diagram);
        if (!missing(o.diagram) && !diagramRead)
            add('SBN-TUTORIAL-DIAGRAM', `A diagram reference is one line of 1 to ${TUTORIAL_MAX_DIAGRAM} characters`, o.key, true);
        for (const [name, text] of [['action', clean(o.action)], ['state', clean(o.state)], ['outcome', clean(o.outcome)], ['note', clean(o.note)]])
            if (text.length > TUTORIAL_MAX_TEXT)
                add('SBN-TUTORIAL-LIMIT', `The ${name} text of a step has at most ${TUTORIAL_MAX_TEXT} characters, not ${text.length}`, o.key, true);
        counted.push({ o, title: raw || `Step ${number}`, n: number, order, diagramRead });
    }
    for (const o of stepsIn)
        if (!counted.some(c => c.o === o) && !notStep.has(o.key)) {
            if (!holder.has(o.key))
                flag(o.key, 'A step must be inside the tutorial');
            notDrawn.push(`${detail(o)}: ${holder.has(o.key) ? 'in a tutorial that is not drawn' : 'not inside a tutorial'}, not counted`);
        }
    if (!tutorialsIn.length)
        add('SBN-TUTORIAL-EMPTY', 'No tutorial is written');
    else if (main && !counted.length)
        add('SBN-TUTORIAL-EMPTY', 'No step in this tutorial', main.key);
    if (counted.length > TUTORIAL_MAX_STEPS)
        add('SBN-TUTORIAL-LIMIT', `A tutorial has at most ${TUTORIAL_MAX_STEPS} steps, not ${counted.length}`, main?.key, true);
    // The order check over the written order numbers: a number written twice is an error, a gap between two written numbers is a warning.
    const orders = counted.map(c => c.order).filter((n) => n !== undefined).sort((a, b) => a - b);
    const distinct = [...new Set(orders)], orderLines = [`Orders written: ${orders.length ? orders.join(', ') : 'none'}`];
    for (const d of distinct) {
        const n = orders.filter(v => v === d).length;
        if (n > 1) {
            orderLines.push(`order ${d} ${times(n)}`);
            for (const c of counted)
                if (c.order === d)
                    add('SBN-TUTORIAL-ORDER', `The order ${d} is written ${times(n)}`, c.o.key, true);
        }
    }
    for (let i = 0; i + 1 < distinct.length; i++)
        if (distinct[i + 1] > distinct[i] + 1) {
            orderLines.push(`gap after ${distinct[i]}`);
            add('SBN-TUTORIAL-ORDER', `gap after ${distinct[i]}`, main?.key);
        }
    if (orderLines.length === 1 && orders.length)
        orderLines.push('No order repeated, no gap');
    // The cards: numbered steps by their order (equal numbers in the order written), then the steps with no readable order in the order written.
    const sorted = [...counted.filter(c => c.order !== undefined).sort((a, b) => a.order - b.order || a.n - b.n), ...counted.filter(c => c.order === undefined)];
    const cards = sorted.map(c => ({
        title: c.title, badge: c.order === undefined ? '?' : String(c.order), orderNote: !missing(c.o.order) && c.order === undefined ? `order not read: ${written(c.o.order)}` : '',
        action: clean(c.o.action), state: clean(c.o.state), diagram: clean(c.o.diagram), diagramRead: c.diagramRead, outcome: clean(c.o.outcome), note: clean(c.o.note),
    }));
    return { title, audience, note, hasTutorial: !!main, cards, stepCount: counted.length, withDiagram: counted.filter(c => c.diagramRead).length, noOutcome: counted.filter(c => missing(c.o.outcome)).length, orderLines: main ? orderLines : [], notDrawn, issues };
}
//# sourceMappingURL=tutorial.js.map