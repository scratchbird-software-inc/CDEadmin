/**
 * whys.tree@1 (catalogue C062): the levels, the checks and the figures of one why-tree, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: nodes (objects with x_whys.kind, status, owner and note) and links (assoc connectors, written from the node
 * that is explained to the node that answers it). The only derived values are the level of each why, the deepest level reached and the numbers of
 * supported and rejected whys. The rules are in standard/codex/WHYS-RULES.md. The tree records the team's reasoning: it never decides the true root cause
 * and has no fixed depth, so there is deliberately no check about the number of levels.
 */
export const WHYS_KINDS = ['problem', 'why', 'evidence', 'action'];
export const WHYS_STATUSES = ['proposed', 'supported', 'rejected'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "Deepest level: 3 · 2 supported · 1 rejected". */
export const whysCaption = (deepest, supported, rejected) => `Deepest level: ${deepest} · ${supported} supported · ${rejected} rejected`;
export function computeWhys(inputs, links) {
    const issues = [];
    const keys = new Set(inputs.map(n => n.key));
    // The links between two of the nodes, a node never being its own parent; a repeated link counts once.
    const children = new Map(inputs.map(n => [n.key, []])), parents = new Map(inputs.map(n => [n.key, []]));
    for (const link of links) {
        if (!keys.has(link.from) || !keys.has(link.to) || link.from === link.to)
            continue;
        if (!children.get(link.from).includes(link.to))
            children.get(link.from).push(link.to);
        if (!parents.get(link.to).includes(link.from))
            parents.get(link.to).push(link.from);
    }
    const kindOf = (n) => { const written = clean(n.kind); return WHYS_KINDS.includes(written) ? written : 'why'; };
    const kinds = new Map(inputs.map(n => [n.key, kindOf(n)]));
    const problems = inputs.filter(n => kinds.get(n.key) === 'problem');
    // The levels: a breadth-first walk from the problems along the links, each node reached the first time keeping the way it was reached.
    const via = new Map(), levelOf = new Map(), queue = [];
    for (const p of problems) {
        via.set(p.key, undefined);
        levelOf.set(p.key, 0);
        queue.push(p.key);
    }
    for (let i = 0; i < queue.length; i++) {
        const at = queue[i];
        for (const child of children.get(at)) {
            if (via.has(child))
                continue;
            via.set(child, at);
            levelOf.set(child, levelOf.get(at) + (kinds.get(child) === 'why' ? 1 : 0));
            queue.push(child);
        }
    }
    const nodes = inputs.map(n => {
        const kind = kinds.get(n.key), written = clean(n.status);
        return { key: n.key, title: n.title, kind, status: kind === 'why' ? (WHYS_STATUSES.includes(written) ? written : 'proposed') : '', owner: clean(n.owner), note: clean(n.note), level: kind === 'why' ? levelOf.get(n.key) ?? 0 : 0, parents: parents.get(n.key) };
    });
    const byKey = new Map(nodes.map(n => [n.key, n]));
    // One problem.
    if (problems.length > 1)
        issues.push({ code: 'DDN-WHYS-PROBLEM', message: `A why-tree has exactly one problem, and ${problems.length} nodes are kind problem`, key: problems[1].key });
    else if (!problems.length && inputs.length)
        issues.push({ code: 'DDN-WHYS-PROBLEM', message: 'A why-tree needs one node with x_whys.kind problem', key: inputs[0].key, incomplete: true });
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
        issues.push({ code: 'DDN-WHYS-CYCLE', message: `The links go round in a circle through ${inCycle.length === 1 ? 'one node' : inCycle.length + ' nodes'}: an answer cannot explain itself`, key: inCycle[0].key });
    // Parents: every node but the problem has exactly one.
    for (const n of nodes) {
        const count = n.parents.length;
        if (n.kind === 'problem') {
            if (count)
                issues.push({ code: 'DDN-WHYS-PARENT', message: 'The problem is the start of the tree and cannot have a parent', key: n.key });
        }
        else if (count > 1)
            issues.push({ code: 'DDN-WHYS-PARENT', message: `This node has ${count} parents; a node answers exactly one question`, key: n.key });
        else if (!count)
            issues.push({ code: 'DDN-WHYS-PARENT', message: 'This node has no parent: connect it to the node it answers', key: n.key, incomplete: true });
    }
    // Evidence, actions and status.
    for (const n of nodes) {
        if (n.kind === 'why' && n.status === 'supported' && !children.get(n.key).some(c => byKey.get(c).kind === 'evidence'))
            issues.push({ code: 'DDN-WHYS-EVIDENCE', message: 'This why is marked supported but has no evidence under it', key: n.key });
        if (n.kind === 'action' && n.parents.length) {
            const parent = byKey.get(n.parents[0]);
            if (!(parent.kind === 'why' && parent.status === 'supported'))
                issues.push({ code: 'DDN-WHYS-ACTION', message: 'This action is not under a supported why', key: n.key });
        }
    }
    for (const input of inputs)
        if (clean(input.status) && kinds.get(input.key) !== 'why')
            issues.push({ code: 'DDN-WHYS-STATUS', message: 'A status is read on a why only', key: input.key });
    const whys = nodes.filter(n => n.kind === 'why');
    return { nodes, deepest: Math.max(0, ...whys.map(n => n.level)), supported: whys.filter(n => n.status === 'supported').length, rejected: whys.filter(n => n.status === 'rejected').length, issues };
}
//# sourceMappingURL=whys.js.map