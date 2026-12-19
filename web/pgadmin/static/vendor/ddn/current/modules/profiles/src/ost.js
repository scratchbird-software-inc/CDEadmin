/**
 * ost.tree@1 (catalogue C024): the kinds, the checks, the tree and the counts of one opportunity solution tree, shared by the verifier and the renderer. Everything comes from what
 * the author wrote: nodes (objects with x_ost kind, note, owner, source, evidence, status and result) and links (assoc connectors, written from the parent to the child: outcome to
 * opportunity, opportunity to opportunity, opportunity to solution, solution to assumption, assumption to test). The only derived values are the counts of the caption. Nothing
 * here scores, ranks or prioritises an opportunity, nothing treats an opportunity as a validated customer fact merely because it is drawn, and no test result is judged: a
 * result is text the author wrote and is shown as written. The rules are in standard/codex/OST-RULES.md.
 */
export const OST_KINDS = ['outcome', 'opportunity', 'solution', 'assumption', 'test'];
/** The kinds a parent may have, for each kind (the outcome has none). An opportunity may hang under the outcome or under another opportunity (a sub-opportunity). */
export const OST_PARENT_KINDS = { outcome: [], opportunity: ['outcome', 'opportunity'], solution: ['opportunity'], assumption: ['solution'], test: ['assumption'] };
export const OST_EVIDENCE = ['customer', 'inferred'];
export const OST_STATUS = ['planned', 'running', 'done'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "3 opportunities, 4 solutions, 4 assumptions, 5 tests (2 done)" ("1 opportunity", "1 solution", "1 assumption", "1 test" when the number is 1). */
export const ostCaption = (o, s, a, t, d) => `${o} ${o === 1 ? 'opportunity' : 'opportunities'}, ${s} solution${s === 1 ? '' : 's'}, ${a} assumption${a === 1 ? '' : 's'}, ${t} test${t === 1 ? '' : 's'} (${d} done)`;
export const ostKindName = (kind) => kind === 'outcome' ? 'Outcome' : kind === 'opportunity' ? 'Opportunity' : kind === 'solution' ? 'Solution' : kind === 'assumption' ? 'Assumption' : 'Test';
export const ostOwnerText = (owner) => `Owner: ${owner}`;
export const ostSourceText = (source) => `Source: ${source}`;
export const ostEvidenceText = (evidence) => `Evidence: ${evidence}`;
export const ostStatusText = (status) => `Status: ${status}`;
export const ostResultText = (result) => `Result: ${result}`;
export function computeOst(inputs, links) {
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
    const kinds = new Map(inputs.map(n => [n.key, OST_KINDS.includes(written(n)) ? written(n) : '']));
    // The tree: each node hangs under its first linked node of an allowed kind, unless that link would close a circle (the parent's own chain of tree parents leads back to the node).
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
        const allowed = OST_PARENT_KINDS[kind];
        const parent = parents.get(n.key).find(p => { const pk = kinds.get(p); return pk !== '' && allowed.includes(pk) && !chainReaches(p, n.key); });
        if (parent !== undefined)
            treeParent.set(n.key, parent);
    }
    const depthOf = (key) => { let depth = 0, at = treeParent.get(key); while (at !== undefined) {
        depth++;
        at = treeParent.get(at);
    } return depth; };
    const nodes = inputs.map(n => {
        const kind = kinds.get(n.key), evidence = clean(n.evidence);
        return {
            key: n.key, title: n.title, kind, owner: clean(n.owner), note: clean(n.note), source: clean(n.source), evidence, mark: kind === 'opportunity' && OST_EVIDENCE.includes(evidence) ? evidence : '',
            status: clean(n.status), result: clean(n.result), parent: treeParent.get(n.key), parents: parents.get(n.key), children: children.get(n.key), depth: depthOf(n.key),
        };
    });
    // The kind: an unknown one is always an error, a missing one is only missing.
    for (const n of inputs) {
        const w = written(n);
        if (!w)
            issues.push({ code: 'DDN-OST-KIND', message: 'This node has no kind: set x_ost.kind to outcome, opportunity, solution, assumption or test (it is drawn plain)', key: n.key, incomplete: true });
        else if (!kinds.get(n.key))
            issues.push({ code: 'DDN-OST-KIND', message: `"${w}" is not a kind: use outcome, opportunity, solution, assumption or test (it is drawn plain)`, key: n.key, error: true });
    }
    // Exactly one outcome.
    const outcomes = nodes.filter(n => n.kind === 'outcome');
    if (inputs.length && outcomes.length !== 1)
        issues.push({ code: 'DDN-OST-OUTCOME', message: outcomes.length ? `This tree has ${outcomes.length} outcomes; it has exactly one` : 'This tree has no outcome: set x_ost.kind outcome on the node at the top', ...outcomes.length ? { key: outcomes[0].key } : {}, incomplete: true });
    // Parents: the outcome has none; an opportunity hangs under the outcome or an opportunity, a solution under an opportunity, an assumption under a solution, a test under an assumption; never two.
    const wanted = { outcome: 'nothing', opportunity: 'the outcome or an opportunity', solution: 'an opportunity', assumption: 'a solution', test: 'an assumption' };
    for (const n of nodes) {
        if (!n.kind) {
            if (!n.parents.length)
                issues.push({ code: 'DDN-OST-ORPHAN', message: 'This node has no parent: connect it to the node above it', key: n.key });
            continue;
        }
        const allowed = OST_PARENT_KINDS[n.kind];
        if (n.kind === 'outcome') {
            if (n.parents.length)
                issues.push({ code: 'DDN-OST-PARENT', message: 'The outcome is at the top of the tree and cannot have a parent', key: n.key, error: true });
            continue;
        }
        const known = n.parents.filter(p => kinds.get(p));
        if (known.some(p => !allowed.includes(kinds.get(p))))
            issues.push({ code: 'DDN-OST-PARENT', message: `A ${n.kind} hangs under ${wanted[n.kind]}, and this one is linked from something else`, key: n.key, error: true });
        else if (n.parents.length > 1)
            issues.push({ code: 'DDN-OST-PARENT', message: `This node has ${n.parents.length} parents; it hangs under exactly one`, key: n.key, error: true });
        else if (!n.parents.length)
            issues.push({ code: 'DDN-OST-ORPHAN', message: `This ${n.kind} has no parent: connect it to ${wanted[n.kind]}`, key: n.key });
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
        issues.push({ code: 'DDN-OST-CYCLE', message: `The links go round in a circle through ${inCycle.length === 1 ? 'one node' : inCycle.length + ' nodes'}: a node cannot hang under itself`, key: inCycle[0].key, error: true });
    // Evidence, source and status are only for some kinds, with fixed words.
    for (const n of nodes) {
        if (n.evidence) {
            if (n.kind && n.kind !== 'opportunity')
                issues.push({ code: 'DDN-OST-EVIDENCE', message: `Evidence is written on opportunities only, and this node is ${n.kind === 'assumption' ? 'an' : 'a'} ${n.kind}`, key: n.key });
            else if (n.kind === 'opportunity' && !OST_EVIDENCE.includes(n.evidence))
                issues.push({ code: 'DDN-OST-EVIDENCE', message: `"${n.evidence}" is not an evidence word: use customer (observed from customers directly) or inferred (inferred or machine suggested), or leave evidence out`, key: n.key });
        }
        if (n.kind === 'opportunity' && n.evidence === 'customer' && !n.source)
            issues.push({ code: 'DDN-OST-SOURCE', message: 'This opportunity claims customer evidence but records no source: set x_ost.source, for example "interview 4"', key: n.key });
        if (n.status) {
            if (n.kind && n.kind !== 'test')
                issues.push({ code: 'DDN-OST-STATUS', message: `A status is written on tests only, and this node is ${n.kind === 'assumption' ? 'an' : 'a'} ${n.kind}`, key: n.key });
            else if (n.kind === 'test' && !OST_STATUS.includes(n.status))
                issues.push({ code: 'DDN-OST-STATUS', message: `"${n.status}" is not a status: use planned, running or done`, key: n.key });
        }
        if (n.kind === 'assumption' && !n.children.some(c => kinds.get(c) === 'test'))
            issues.push({ code: 'DDN-OST-UNTESTED', message: 'This assumption has no test: add a test under it', key: n.key });
    }
    const count = (kind) => nodes.filter(n => n.kind === kind).length;
    return { nodes, opportunities: count('opportunity'), solutions: count('solution'), assumptions: count('assumption'), tests: count('test'), done: nodes.filter(n => n.kind === 'test' && n.status === 'done').length, issues };
}
//# sourceMappingURL=ost.js.map