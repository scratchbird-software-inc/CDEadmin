/**
 * lineage.dataset@1 (catalogue C090): the checks and the few shared figures of a dataset lineage picture, used by the verifier and the
 * renderer. Everything comes from what the author declared: datasets (with an optional version, kind and owner) and links between them
 * (with an optional transform and source, an extraction day and a confidence). Nothing is inferred from SQL or tools. The rules are in
 * standard/codex/LINEAGE-RULES.md.
 */
import { parseDay } from './flow-metrics.js';
export const LINEAGE_KINDS = ['source', 'derived', 'output'];
export const LINEAGE_CONFIDENCES = ['declared', 'observed', 'inferred'];
/** The line of an arrow by confidence: observed is solid, declared dashed, inferred dotted. A link with no confidence keeps the dash-and-dot pattern of the `derives` relation. */
export const LINEAGE_DASH = { observed: 'solid', declared: '6 4', inferred: '2 3' };
/** The kind of a dataset: `derived` when absent or not one of the three. */
export function lineageKind(value) { return typeof value === 'string' && LINEAGE_KINDS.includes(value) ? value : 'derived'; }
/** The confidence of a link, or undefined when absent or not one of the three. */
export function lineageConfidence(value) { return typeof value === 'string' && LINEAGE_CONFIDENCES.includes(value) ? value : undefined; }
/** The datasets that derive from one another: the groups of two or more that can each be reached from the others, and a dataset with a link to itself. Each is a list of keys in declaration order; the groups are in the order of their first member. */
export function lineageCycles(datasets, links) {
    const index = new Map(datasets.map((d, i) => [d.key, i])), n = datasets.length;
    const out = datasets.map(() => []), self = new Set();
    for (const l of links) {
        const a = index.get(l.from), b = index.get(l.to);
        if (a === undefined || b === undefined)
            continue;
        if (a === b)
            self.add(a);
        else if (!out[a].includes(b))
            out[a].push(b);
    }
    // Tarjan's strongly connected components, with an explicit stack (a long chain must not overflow the call stack).
    const order = new Array(n).fill(-1), low = new Array(n).fill(0), onStack = new Array(n).fill(false), stack = [], groups = [];
    let counter = 0;
    for (let root = 0; root < n; root++) {
        if (order[root] !== -1)
            continue;
        const work = [[root, 0]];
        order[root] = low[root] = counter++;
        stack.push(root);
        onStack[root] = true;
        while (work.length) {
            const frame = work[work.length - 1], v = frame[0];
            if (frame[1] < out[v].length) {
                const w = out[v][frame[1]++];
                if (order[w] === -1) {
                    order[w] = low[w] = counter++;
                    stack.push(w);
                    onStack[w] = true;
                    work.push([w, 0]);
                }
                else if (onStack[w])
                    low[v] = Math.min(low[v], order[w]);
            }
            else {
                work.pop();
                if (work.length) {
                    const parent = work[work.length - 1][0];
                    low[parent] = Math.min(low[parent], low[v]);
                }
                if (low[v] === order[v]) {
                    const group = [];
                    let w;
                    do {
                        w = stack.pop();
                        onStack[w] = false;
                        group.push(w);
                    } while (w !== v);
                    groups.push(group.sort((a, b) => a - b));
                }
            }
        }
    }
    return groups.filter(g => g.length > 1 || self.has(g[0])).sort((a, b) => a[0] - b[0]).map(g => g.map(i => datasets[i].key));
}
export function computeLineage(datasets, links) {
    const issues = [], title = new Map(datasets.map(d => [d.key, d.title || d.key]));
    for (const group of lineageCycles(datasets, links))
        issues.push({ code: 'DDN-LINEAGE-CYCLE', key: group[0], message: group.length === 1 ? `"${title.get(group[0])}" is derived from itself` : `These datasets are derived from one another: ${group.map(k => `"${title.get(k)}"`).join(', ')}` });
    for (const l of links) {
        if (l.confidence === undefined)
            issues.push({ code: 'DDN-LINEAGE-CONFIDENCE', key: l.key, incomplete: true, message: `The link from "${title.get(l.from) ?? l.from}" to "${title.get(l.to) ?? l.to}" does not say how sure it is: set confidence to declared, observed or inferred` });
        else if (lineageConfidence(l.confidence) === undefined)
            issues.push({ code: 'DDN-LINEAGE-CONFIDENCE', key: l.key, message: `The confidence of the link from "${title.get(l.from) ?? l.from}" to "${title.get(l.to) ?? l.to}" must be declared, observed or inferred` });
        if (l.extracted !== undefined && parseDay(l.extracted) === undefined)
            issues.push({ code: 'DDN-LINEAGE-DATE', key: l.key, message: `The extracted day of the link from "${title.get(l.from) ?? l.from}" to "${title.get(l.to) ?? l.to}" must be a real day written YYYY-MM-DD` });
    }
    const linked = new Set(links.flatMap(l => [l.from, l.to]));
    for (const d of datasets)
        if (!linked.has(d.key))
            issues.push({ code: 'DDN-LINEAGE-ORPHAN', key: d.key, message: `"${d.title || d.key}" has no links: nothing is derived from it and it is derived from nothing` });
    return { issues };
}
//# sourceMappingURL=lineage.js.map