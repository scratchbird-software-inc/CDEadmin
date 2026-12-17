/**
 * pdpc.chart@1 (catalogue C039): the kinds, the checks and the counts of one process decision program chart, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: nodes (objects with x_pdpc.kind, note and feasible) and links (assoc connectors, written from the parent
 * to the child: objective to step, step to failure, failure to countermeasure). The only derived values are, for each step, the number of failures listed
 * under it, and the numbers of steps, failures and countermeasures for the caption. The chart records what the author listed: it never claims the list is
 * complete and never claims a countermeasure works, so there is deliberately no check for a step with no failure and no score. The rules are in
 * standard/codex/PDPC-RULES.md.
 */
export const PDPC_KINDS = ['objective', 'step', 'failure', 'countermeasure'];
/** The kind a parent must have, for each kind that has a parent (the objective has none). */
export const PDPC_PARENT_KIND = { objective: undefined, step: 'objective', failure: 'step', countermeasure: 'failure' };
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "3 steps, 5 possible failures, 4 countermeasures" ("1 step", "1 possible failure", "1 countermeasure" when the number is 1). */
export const pdpcCaption = (steps, failures, countermeasures) => `${steps} step${steps === 1 ? '' : 's'}, ${failures} possible failure${failures === 1 ? '' : 's'}, ${countermeasures} countermeasure${countermeasures === 1 ? '' : 's'}`;
/** The count drawn on a step: "Failures listed: 2". */
export const pdpcFailureText = (failures) => `Failures listed: ${failures}`;
export function computePdpc(inputs, links) {
    const issues = [];
    const keys = new Set(inputs.map(n => n.key));
    // The links between two of the nodes; a repeated link counts once. A link from a node to itself is kept: it is a cycle.
    const children = new Map(inputs.map(n => [n.key, []])), parents = new Map(inputs.map(n => [n.key, []]));
    for (const link of links) {
        if (!keys.has(link.from) || !keys.has(link.to))
            continue;
        if (!children.get(link.from).includes(link.to))
            children.get(link.from).push(link.to);
        if (!parents.get(link.to).includes(link.from))
            parents.get(link.to).push(link.from);
    }
    const kindOf = (n) => { const written = clean(n.kind); return PDPC_KINDS.includes(written) ? written : 'step'; };
    const kinds = new Map(inputs.map(n => [n.key, kindOf(n)]));
    const nodes = inputs.map(n => {
        const kind = kinds.get(n.key), written = clean(n.feasible);
        return {
            key: n.key, title: n.title, kind, note: clean(n.note), feasible: kind === 'countermeasure' && (written === 'yes' || written === 'no') ? written : '',
            failures: kind === 'step' ? children.get(n.key).filter(c => kinds.get(c) === 'failure').length : 0, parents: parents.get(n.key), children: children.get(n.key),
        };
    });
    // One objective.
    const objectives = inputs.filter(n => kinds.get(n.key) === 'objective');
    if (objectives.length > 1)
        issues.push({ code: 'DDN-PDPC-OBJECTIVE', message: `A chart has exactly one objective, and ${objectives.length} nodes are kind objective`, key: objectives[1].key });
    else if (!objectives.length && inputs.length)
        issues.push({ code: 'DDN-PDPC-OBJECTIVE', message: 'A chart needs one node with x_pdpc.kind objective', key: inputs[0].key, incomplete: true });
    // Parents: the objective has none, a step has the objective, a failure a step and a countermeasure a failure; never two.
    for (const n of nodes) {
        const wanted = PDPC_PARENT_KIND[n.kind];
        if (!wanted) {
            if (n.parents.length)
                issues.push({ code: 'DDN-PDPC-PARENT', message: 'The objective is the top of the chart and cannot have a parent', key: n.key });
            continue;
        }
        if (n.parents.some(p => kinds.get(p) !== wanted))
            issues.push({ code: 'DDN-PDPC-PARENT', message: `A ${n.kind} hangs under a ${wanted}, and this one is linked from something else`, key: n.key });
        else if (n.parents.length > 1)
            issues.push({ code: 'DDN-PDPC-PARENT', message: `This node has ${n.parents.length} parents; a ${n.kind} hangs under exactly one ${wanted}`, key: n.key });
        else if (!n.parents.length)
            issues.push({ code: 'DDN-PDPC-ORPHAN', message: `This ${n.kind} has no parent: connect it to the ${wanted} it hangs under`, key: n.key });
    }
    // A cycle: a node that can be reached again from itself.
    const reaches = (from, target) => { const seen = new Set(), stack = [...children.get(from)]; while (stack.length) {
        const at = stack.pop();
        if (at === target)
            return true;
        if (seen.has(at))
            continue;
        seen.add(at);
        stack.push(...children.get(at));
    } return false; };
    const inCycle = inputs.filter(n => reaches(n.key, n.key));
    if (inCycle.length)
        issues.push({ code: 'DDN-PDPC-CYCLE', message: `The links go round in a circle through ${inCycle.length === 1 ? 'one node' : inCycle.length + ' nodes'}: a node cannot hang under itself`, key: inCycle[0].key });
    // A failure with no countermeasure under it; a feasible mark only on a countermeasure, as yes or no.
    for (const n of nodes)
        if (n.kind === 'failure' && !n.children.some(c => kinds.get(c) === 'countermeasure'))
            issues.push({ code: 'DDN-PDPC-UNCOVERED', message: 'This failure has no countermeasure under it', key: n.key });
    for (const input of inputs) {
        const written = clean(input.feasible);
        if (!written)
            continue;
        if (kinds.get(input.key) !== 'countermeasure')
            issues.push({ code: 'DDN-PDPC-FEASIBLE', message: 'A feasible mark is read on a countermeasure only', key: input.key });
        else if (written !== 'yes' && written !== 'no')
            issues.push({ code: 'DDN-PDPC-FEASIBLE', message: 'feasible is yes or no; any other word is not drawn', key: input.key });
    }
    return { nodes, steps: nodes.filter(n => n.kind === 'step').length, failures: nodes.filter(n => n.kind === 'failure').length, countermeasures: nodes.filter(n => n.kind === 'countermeasure').length, issues };
}
//# sourceMappingURL=pdpc.js.map