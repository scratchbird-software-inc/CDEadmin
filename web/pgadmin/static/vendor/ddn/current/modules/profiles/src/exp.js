/**
 * exp.record@1 (catalogue C028): the kinds, the checks, the trees and the counts of one experiment record, shared by the verifier and the renderer. Everything comes from what the author
 * wrote: nodes (objects with x_exp kind, note, owner, decision, reason, status, method, date and source) and links (assoc connectors, written from the parent to the child: hypothesis to
 * experiment, experiment to criterion, experiment to observation). The only derived values are the counts of the caption. Nothing here decides a hypothesis, computes whether a criterion was
 * met, claims scientific validity or causal proof, or invents an outcome: the decision, the reason, the dates and the observations are text the author wrote and are shown as written.
 * The rules are in standard/codex/EXP-RULES.md.
 */
export const EXP_KINDS = ['hypothesis', 'experiment', 'criterion', 'observation'];
/** The kind a parent must have, for each kind (a hypothesis has none: it is the root of a tree). */
export const EXP_PARENT_KINDS = { hypothesis: [], experiment: ['hypothesis'], criterion: ['experiment'], observation: ['experiment'] };
export const EXP_DECISIONS = ['accept', 'reject', 'inconclusive'];
export const EXP_STATUS = ['planned', 'running', 'done'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "2 hypotheses, 3 experiments, 4 criteria, 5 observations" ("1 hypothesis", "1 experiment", "1 criterion", "1 observation" when the number is 1). */
export const expCaption = (h, e, c, o) => `${plural(h, 'hypothesis', 'hypotheses')}, ${plural(e, 'experiment', 'experiments')}, ${plural(c, 'criterion', 'criteria')}, ${plural(o, 'observation', 'observations')}`;
export const expKindName = (kind) => kind === 'hypothesis' ? 'Hypothesis' : kind === 'experiment' ? 'Experiment' : kind === 'criterion' ? 'Criterion' : 'Observation';
export const expOwnerText = (owner) => `Owner: ${owner}`;
export const expMethodText = (method) => `Method: ${method}`;
export const expStatusText = (status) => `Status: ${status}`;
export const expDateText = (date) => `Date: ${date}`;
export const expSourceText = (source) => `Source: ${source}`;
export const expReasonText = (reason) => `Reason: ${reason}`;
export const expDecisionText = (decision) => `Decision: ${decision}`;
export function computeExp(inputs, links) {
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
    const kinds = new Map(inputs.map(n => [n.key, EXP_KINDS.includes(written(n)) ? written(n) : '']));
    // The trees: each node hangs under its first linked node of the allowed kind, unless that link would close a circle (the parent's own chain of tree parents leads back to the node).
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
        const allowed = EXP_PARENT_KINDS[kind];
        const parent = parents.get(n.key).find(p => { const pk = kinds.get(p); return pk !== '' && allowed.includes(pk) && !chainReaches(p, n.key); });
        if (parent !== undefined)
            treeParent.set(n.key, parent);
    }
    const depthOf = (key) => { let depth = 0, at = treeParent.get(key); while (at !== undefined) {
        depth++;
        at = treeParent.get(at);
    } return depth; };
    const nodes = inputs.map(n => ({
        key: n.key, title: n.title, kind: kinds.get(n.key), owner: clean(n.owner), note: clean(n.note), decision: clean(n.decision), reason: clean(n.reason), status: clean(n.status), method: clean(n.method), date: clean(n.date), source: clean(n.source),
        parent: treeParent.get(n.key), parents: parents.get(n.key), children: children.get(n.key), depth: depthOf(n.key),
    }));
    // The kind: an unknown one is always an error, a missing one is only missing.
    for (const n of inputs) {
        const w = written(n);
        if (!w)
            issues.push({ code: 'DDN-EXP-KIND', message: 'This node has no kind: set x_exp.kind to hypothesis, experiment, criterion or observation (it is drawn plain)', key: n.key, incomplete: true });
        else if (!kinds.get(n.key))
            issues.push({ code: 'DDN-EXP-KIND', message: `"${w}" is not a kind: use hypothesis, experiment, criterion or observation (it is drawn plain)`, key: n.key, error: true });
    }
    // Parents: a hypothesis has none; an experiment hangs under a hypothesis, a criterion or an observation under an experiment; never two.
    const wanted = { hypothesis: 'nothing', experiment: 'a hypothesis', criterion: 'an experiment', observation: 'an experiment' };
    const article = (kind) => kind === 'hypothesis' || kind === 'experiment' || kind === 'observation' ? 'An' : 'A';
    for (const n of nodes) {
        if (!n.kind) {
            if (!n.parents.length)
                issues.push({ code: 'DDN-EXP-ORPHAN', message: 'This node has no parent: connect it to the node above it', key: n.key });
            continue;
        }
        const allowed = EXP_PARENT_KINDS[n.kind];
        if (n.kind === 'hypothesis') {
            if (n.parents.length)
                issues.push({ code: 'DDN-EXP-PARENT', message: 'A hypothesis is at the top of its tree and cannot have a parent', key: n.key, error: true });
            continue;
        }
        const known = n.parents.filter(p => kinds.get(p));
        if (known.some(p => !allowed.includes(kinds.get(p))))
            issues.push({ code: 'DDN-EXP-PARENT', message: `${article(n.kind)} ${n.kind} hangs under ${wanted[n.kind]}, and this one is linked from something else`, key: n.key, error: true });
        else if (n.parents.length > 1)
            issues.push({ code: 'DDN-EXP-PARENT', message: `This node has ${n.parents.length} parents; it hangs under exactly one`, key: n.key, error: true });
        else if (!n.parents.length)
            issues.push({ code: 'DDN-EXP-ORPHAN', message: `This ${n.kind} has no parent: connect it to ${wanted[n.kind]}`, key: n.key });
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
        issues.push({ code: 'DDN-EXP-CYCLE', message: `The links go round in a circle through ${inCycle.length === 1 ? 'one node' : inCycle.length + ' nodes'}: a node cannot hang under itself`, key: inCycle[0].key, error: true });
    const byKey = new Map(nodes.map(n => [n.key, n]));
    const experimentsOf = (h) => h.children.map(c => byKey.get(c)).filter(c => c.kind === 'experiment');
    for (const n of nodes) {
        if (n.decision) {
            if (n.kind && n.kind !== 'hypothesis')
                issues.push({ code: 'DDN-EXP-DECISION', message: `A decision is written on hypotheses only, and this node is ${n.kind === 'experiment' || n.kind === 'observation' ? 'an' : 'a'} ${n.kind}`, key: n.key });
            else if (n.kind === 'hypothesis' && !EXP_DECISIONS.includes(n.decision))
                issues.push({ code: 'DDN-EXP-DECISION', message: `"${n.decision}" is not a decision word: use accept, reject or inconclusive (it is drawn as written)`, key: n.key, error: true });
        }
        if (n.status) {
            if (n.kind && n.kind !== 'experiment')
                issues.push({ code: 'DDN-EXP-STATUS', message: `A status is written on experiments only, and this node is ${n.kind === 'hypothesis' || n.kind === 'observation' ? 'an' : 'a'} ${n.kind}`, key: n.key });
            else if (n.kind === 'experiment' && !EXP_STATUS.includes(n.status))
                issues.push({ code: 'DDN-EXP-STATUS', message: `"${n.status}" is not a status word: use planned, running or done (it is drawn as written)`, key: n.key });
        }
        if (n.kind === 'hypothesis') {
            const experiments = experimentsOf(n);
            if (n.decision && !experiments.some(e => e.children.some(c => byKey.get(c).kind === 'observation')))
                issues.push({ code: 'DDN-EXP-OBSERVATION', message: 'A decision is recorded without any observation under its experiments; this does not judge the decision, it only notes that no observation is written', key: n.key });
            if (n.decision && !n.reason)
                issues.push({ code: 'DDN-EXP-REASON', message: 'This decision has no reason: set x_exp.reason to say, in your own words, why', key: n.key });
            if (!experiments.length)
                issues.push({ code: 'DDN-EXP-EMPTY', message: 'This hypothesis has no experiment: add the experiment you run or plan to run under it', key: n.key });
        }
        if (n.kind === 'experiment' && !n.children.some(c => byKey.get(c).kind === 'criterion'))
            issues.push({ code: 'DDN-EXP-CRITERION', message: 'No success criterion written for this experiment: add what would count as success, in words', key: n.key });
    }
    const count = (kind) => nodes.filter(n => n.kind === kind).length;
    return { nodes, hypotheses: count('hypothesis'), experiments: count('experiment'), criteria: count('criterion'), observations: count('observation'), issues };
}
//# sourceMappingURL=exp.js.map