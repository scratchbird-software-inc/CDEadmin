/**
 * impact.map@1 (catalogue C025): the kinds, the checks, the tree and the counts of one impact map, shared by the verifier and the renderer. Everything comes from what the author
 * wrote: nodes (objects with x_impact kind, note, owner, measure, status and evidence) and links (assoc connectors, written from the parent to the child: goal to actor, actor to
 * impact, impact to deliverable). The only derived values are the counts of the caption. Nothing here scores, ranks or prioritises anything, a deliverable is never counted as a
 * realised impact, and no evidence text is judged: it is text the author wrote and is shown as written. The rules are in standard/codex/IMPACT-RULES.md.
 */
export const IMPACT_KINDS = ['goal', 'actor', 'impact', 'deliverable'];
/** The kind a parent must have, for each kind (the goal has none). */
export const IMPACT_PARENT_KINDS = { goal: [], actor: ['goal'], impact: ['actor'], deliverable: ['impact'] };
export const IMPACT_STATUS = ['idea', 'planned', 'building', 'shipped'];
/** The words drawn in the margin, one for each row of the map. */
export const IMPACT_LEVELS = ['Goal', 'Who', 'How', 'What'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "3 actors, 4 impacts, 6 deliverables (2 shipped)" ("1 actor", "1 impact", "1 deliverable" when the number is 1). */
export const impactCaption = (a, i, d, s) => `${a} actor${a === 1 ? '' : 's'}, ${i} impact${i === 1 ? '' : 's'}, ${d} deliverable${d === 1 ? '' : 's'} (${s} shipped)`;
export const impactKindName = (kind) => kind === 'goal' ? 'Goal' : kind === 'actor' ? 'Actor' : kind === 'impact' ? 'Impact' : 'Deliverable';
export const impactOwnerText = (owner) => `Owner: ${owner}`;
export const impactMeasureText = (measure) => `Measure: ${measure}`;
export const impactStatusText = (status) => `Status: ${status}`;
export const impactEvidenceText = (evidence) => `Evidence: ${evidence}`;
export function computeImpact(inputs, links) {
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
    const written = (n) => clean(n.kind);
    const kinds = new Map(inputs.map(n => [n.key, IMPACT_KINDS.includes(written(n)) ? written(n) : '']));
    // The tree: each node hangs under its first linked node of the allowed kind, unless that link would close a circle (the parent's own chain of tree parents leads back to the node).
    const treeParent = new Map();
    const chainReaches = (from, target) => { let at = from; const seen = new Set(); while (at !== undefined && !seen.has(at)) {
        if (at === target)
            return true;
        seen.add(at);
        at = treeParent.get(at);
    } return false; };
    for (const n of inputs) {
        const kind = kinds.get(n.key);
        if (!kind)
            continue;
        const allowed = IMPACT_PARENT_KINDS[kind];
        const parent = parents.get(n.key).find(p => { const pk = kinds.get(p); return pk !== '' && allowed.includes(pk) && !chainReaches(p, n.key); });
        if (parent !== undefined)
            treeParent.set(n.key, parent);
    }
    const depthOf = (key) => { let depth = 0, at = treeParent.get(key); while (at !== undefined) {
        depth++;
        at = treeParent.get(at);
    } return depth; };
    const nodes = inputs.map(n => ({
        key: n.key, title: n.title, kind: kinds.get(n.key), owner: clean(n.owner), note: clean(n.note), measure: clean(n.measure), status: clean(n.status), evidence: clean(n.evidence),
        parent: treeParent.get(n.key), parents: parents.get(n.key), children: children.get(n.key), depth: depthOf(n.key),
    }));
    // The kind: an unknown one is always an error, a missing one is only missing.
    for (const n of inputs) {
        const w = written(n);
        if (!w)
            issues.push({ code: 'DDN-IMPACT-KIND', message: 'This node has no kind: set x_impact.kind to goal, actor, impact or deliverable (it is drawn plain)', key: n.key, incomplete: true });
        else if (!kinds.get(n.key))
            issues.push({ code: 'DDN-IMPACT-KIND', message: `"${w}" is not a kind: use goal, actor, impact or deliverable (it is drawn plain)`, key: n.key, error: true });
    }
    // Exactly one goal.
    const goals = nodes.filter(n => n.kind === 'goal');
    if (inputs.length && goals.length !== 1)
        issues.push({ code: 'DDN-IMPACT-GOAL', message: goals.length ? `This map has ${goals.length} goals; it has exactly one` : 'This map has no goal: set x_impact.kind goal on the node at the top', ...goals.length ? { key: goals[0].key } : {}, incomplete: true });
    // Parents: the goal has none; an actor hangs under the goal, an impact under an actor, a deliverable under an impact; never two.
    const wanted = { goal: 'nothing', actor: 'the goal', impact: 'an actor', deliverable: 'an impact' };
    for (const n of nodes) {
        if (!n.kind) {
            if (!n.parents.length)
                issues.push({ code: 'DDN-IMPACT-ORPHAN', message: 'This node has no parent: connect it to the node above it', key: n.key });
            continue;
        }
        const allowed = IMPACT_PARENT_KINDS[n.kind];
        if (n.kind === 'goal') {
            if (n.parents.length)
                issues.push({ code: 'DDN-IMPACT-PARENT', message: 'The goal is at the top of the map and cannot have a parent', key: n.key, error: true });
            continue;
        }
        const known = n.parents.filter(p => kinds.get(p));
        if (known.some(p => !allowed.includes(kinds.get(p))))
            issues.push({ code: 'DDN-IMPACT-PARENT', message: `${n.kind === 'impact' ? 'An' : n.kind === 'actor' ? 'An' : 'A'} ${n.kind} hangs under ${wanted[n.kind]}, and this one is linked from something else`, key: n.key, error: true });
        else if (n.parents.length > 1)
            issues.push({ code: 'DDN-IMPACT-PARENT', message: `This node has ${n.parents.length} parents; it hangs under exactly one`, key: n.key, error: true });
        else if (!n.parents.length)
            issues.push({ code: 'DDN-IMPACT-ORPHAN', message: `This ${n.kind} has no parent: connect it to ${wanted[n.kind]}`, key: n.key });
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
        issues.push({ code: 'DDN-IMPACT-CYCLE', message: `The links go round in a circle through ${inCycle.length === 1 ? 'one node' : inCycle.length + ' nodes'}: a node cannot hang under itself`, key: inCycle[0].key, error: true });
    for (const n of nodes) {
        if (n.status) {
            if (n.kind && n.kind !== 'deliverable')
                issues.push({ code: 'DDN-IMPACT-STATUS', message: `A status is written on deliverables only, and this node is ${n.kind === 'actor' || n.kind === 'impact' ? 'an' : 'a'} ${n.kind}`, key: n.key });
            else if (n.kind === 'deliverable' && !IMPACT_STATUS.includes(n.status))
                issues.push({ code: 'DDN-IMPACT-STATUS', message: `"${n.status}" is not a status word: use idea, planned, building or shipped (it is drawn as written)`, key: n.key });
        }
        if (n.kind === 'goal' && !n.measure)
            issues.push({ code: 'DDN-IMPACT-MEASURE', message: 'This goal has no measure: set x_impact.measure to say how you will know', key: n.key });
        if (n.kind === 'deliverable' && n.status === 'shipped' && !n.evidence)
            issues.push({ code: 'DDN-IMPACT-EVIDENCE', message: 'This deliverable is shipped, with no recorded evidence of the intended change; this does not claim that the impact was or was not realised: set x_impact.evidence to say what was observed', key: n.key });
        if (n.kind === 'actor' && !n.children.some(c => kinds.get(c) === 'impact'))
            issues.push({ code: 'DDN-IMPACT-EMPTY', message: 'This actor has no impact: add the change in behaviour you intend under it', key: n.key });
        if (n.kind === 'impact' && !n.children.some(c => kinds.get(c) === 'deliverable'))
            issues.push({ code: 'DDN-IMPACT-EMPTY', message: 'This impact has no deliverable: add what you plan to build to support it', key: n.key });
    }
    const count = (kind) => nodes.filter(n => n.kind === kind).length;
    return { nodes, actors: count('actor'), impacts: count('impact'), deliverables: count('deliverable'), shipped: nodes.filter(n => n.kind === 'deliverable' && n.status === 'shipped').length, issues };
}
//# sourceMappingURL=impact.js.map