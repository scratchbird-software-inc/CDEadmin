/**
 * okr.tree@1 (catalogue C014): the kinds, the checks, the progress of each key result and the counts of one OKR tree (objectives and key results), shared by the
 * verifier and the renderer. Everything comes from what the author wrote: nodes (objects with x_okr kind, owner, note, start, current, target, unit and status),
 * links (assoc connectors, written from the parent to the child: objective to key result, key result to initiative, and an initiative may hang directly under an
 * objective) and the view option period. The only computed value is the progress of a key result by ONE explicit formula, the linear formula
 * (current - start) / (target - start), shown as a whole-number percentage; the other derived values are the caption counts. Nothing scores the merit of an
 * objective, nothing rolls key results up into an objective, and no universal OKR scoring convention is used. The rules are in standard/codex/OKR-RULES.md.
 */
export const OKR_KINDS = ['objective', 'result', 'initiative'];
/** The kinds a parent may have, for each kind (the objective has none). An initiative may hang under a key result or directly under an objective. */
export const OKR_PARENT_KINDS = { objective: [], result: ['objective'], initiative: ['result', 'objective'] };
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const present = (value) => value !== undefined && value !== null;
const finite = (value) => typeof value === 'number' && Number.isFinite(value);
/** "2 objectives, 5 key results, 6 initiatives" ("1 objective", "1 key result", "1 initiative" when the number is 1). */
export const okrCaption = (objectives, results, initiatives) => `${objectives} objective${objectives === 1 ? '' : 's'}, ${results} key result${results === 1 ? '' : 's'}, ${initiatives} initiative${initiatives === 1 ? '' : 's'}`;
/** The band above the objectives: "Review period: 2026 Q1". */
export const okrPeriodText = (period) => `Review period: ${period}`;
export const okrOwnerText = (owner) => `Owner: ${owner}`;
export const okrStatusText = (status) => `Status: ${status}`;
export const okrProgressText = (percent) => `Progress: ${percent}%`;
/**
 * The progress of a key result by the linear formula: (current - start) / (target - start) times 100, taken to 12 significant digits (so 0.145 is not 14.499999999999998)
 * and rounded to the nearest whole number, a half rounding up (towards the larger number). Not clamped: below 0 and above 100 are returned as they come. Undefined unless
 * the three numbers are finite and the target differs from the start.
 */
export function okrProgress(start, current, target) {
    if (!finite(start) || !finite(current) || !finite(target) || target === start)
        return undefined;
    const percent = Math.round(Number(((current - start) / (target - start) * 100).toPrecision(12)));
    return percent === 0 ? 0 : percent;
}
export function computeOkr(inputs, links, period) {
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
    const writtenKind = (n) => clean(n.kind);
    const kindOf = (n) => { const written = writtenKind(n); return OKR_KINDS.includes(written) ? written : 'result'; };
    const kinds = new Map(inputs.map(n => [n.key, kindOf(n)]));
    const nodes = inputs.map(n => {
        const kind = kinds.get(n.key), isResult = kind === 'result';
        const start = isResult && finite(n.start) ? n.start : undefined, current = isResult && finite(n.current) ? n.current : undefined, target = isResult && finite(n.target) ? n.target : undefined;
        const unit = isResult ? clean(n.unit) : '';
        const parts = [start !== undefined ? `start ${start}` : '', current !== undefined ? `now ${current}` : '', target !== undefined ? `target ${target}` : ''].filter(Boolean);
        const numbers = parts.length ? parts.join(', ') + (unit ? ' ' + unit : '') : '';
        return {
            key: n.key, title: n.title, kind, owner: clean(n.owner), note: clean(n.note), status: kind === 'initiative' ? clean(n.status) : '', unit, start, current, target, numbers,
            progress: isResult ? okrProgress(n.start, n.current, n.target) : undefined, parents: parents.get(n.key), children: children.get(n.key),
        };
    });
    // The kind: an unknown one is always an error, a missing one is only missing.
    for (const n of inputs) {
        const written = writtenKind(n);
        if (!written)
            issues.push({ code: 'DDN-OKR-KIND', message: 'This node has no kind: set x_okr.kind to objective, result or initiative (it is drawn as a key result)', key: n.key, incomplete: true });
        else if (!OKR_KINDS.includes(written))
            issues.push({ code: 'DDN-OKR-KIND', message: `"${written}" is not a kind: use objective, result or initiative (it is drawn as a key result)`, key: n.key, error: true });
    }
    // Parents: the objective has none; a key result hangs under an objective; an initiative under a key result or directly under an objective; never two.
    for (const n of nodes) {
        const allowed = OKR_PARENT_KINDS[n.kind];
        if (!allowed.length) {
            if (n.parents.length)
                issues.push({ code: 'DDN-OKR-PARENT', message: 'An objective is at the top of the tree and cannot have a parent', key: n.key, error: true });
            continue;
        }
        const wanted = allowed.length === 1 ? 'an objective' : 'a key result or an objective';
        if (n.parents.some(p => !allowed.includes(kinds.get(p))))
            issues.push({ code: 'DDN-OKR-PARENT', message: `A ${n.kind === 'result' ? 'key result' : n.kind} hangs under ${wanted}, and this one is linked from something else`, key: n.key, error: true });
        else if (n.parents.length > 1)
            issues.push({ code: 'DDN-OKR-PARENT', message: `This node has ${n.parents.length} parents; it hangs under exactly one`, key: n.key, error: true });
        else if (!n.parents.length)
            issues.push({ code: 'DDN-OKR-ORPHAN', message: `This ${n.kind === 'result' ? 'key result' : n.kind} has no parent: connect it to ${wanted}`, key: n.key });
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
        issues.push({ code: 'DDN-OKR-CYCLE', message: `The links go round in a circle through ${inCycle.length === 1 ? 'one node' : inCycle.length + ' nodes'}: a node cannot hang under itself`, key: inCycle[0].key, error: true });
    // The numbers of a key result; the formula divides by (target - start); a key result with no target cannot be measured as written.
    for (const n of inputs) {
        if (kinds.get(n.key) !== 'result')
            continue;
        for (const [name, value] of [['start', n.start], ['current', n.current], ['target', n.target]])
            if (present(value) && !finite(value))
                issues.push({ code: 'DDN-OKR-NUMBER', message: `${name} is a finite number, and ${typeof value === 'number' ? String(value) : '"' + String(value) + '"'} is not one`, key: n.key, error: true });
        if (finite(n.start) && finite(n.target) && n.start === n.target)
            issues.push({ code: 'DDN-OKR-TARGET', message: 'target equals start, so the progress formula would divide by zero: give the target a different number', key: n.key, error: true });
        if (writtenKind(n) === 'result' && !present(n.target))
            issues.push({ code: 'DDN-OKR-MEASURE', message: 'This key result is not measurable as written: set a target', key: n.key });
    }
    for (const n of inputs)
        if (writtenKind(n) === 'objective' && !clean(n.owner))
            issues.push({ code: 'DDN-OKR-OWNER', message: 'This objective has no owner: set x_okr.owner', key: n.key });
    const text = clean(period);
    if (!text && inputs.length)
        issues.push({ code: 'DDN-OKR-PERIOD', message: 'This view has no review period: set the view option period, for example "2026 Q1"', incomplete: true });
    return { period: text, nodes, objectives: nodes.filter(n => n.kind === 'objective').length, results: nodes.filter(n => n.kind === 'result').length, initiatives: nodes.filter(n => n.kind === 'initiative').length, issues };
}
//# sourceMappingURL=okr.js.map