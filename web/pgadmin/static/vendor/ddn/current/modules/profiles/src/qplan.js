/**
 * qplan.sheet@1 (catalogue C071): the steps, the controls, the links and the checks of one quality plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option plan (the name and revision), steps (objects with x_qplan: kind, number, owner, note and the four lists characteristics, methods, criteria and
 * evidence, each a text of items separated by semicolons and aligned by position) and links (sysml.trace connectors written from the earlier step to the later step it feeds). The plan records what was
 * written: it never certifies anything, runs or schedules inspection, or says that a criterion was met. The only derived values are the two counts of the caption and the automatic step numbers.
 * The rules are in standard/codex/QPLAN-RULES.md.
 */
export const QPLAN_KIND = 'step';
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
/** A list text split at every semicolon, each item trimmed; empty items at the end are dropped, empty items in the middle are kept. */
export function qplanItems(value) {
    const items = typeof value === 'string' ? value.split(';').map(s => s.trim()) : [];
    while (items.length && !items[items.length - 1])
        items.pop();
    return items;
}
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
export function computeQplan(inputs, links, plan, known = new Set()) {
    const issues = [];
    const steps = inputs.map((s, index) => {
        const kind = typeof s.kind === 'string' ? s.kind.trim() : s.kind;
        if (kind !== undefined && kind !== null && kind !== '' && kind !== QPLAN_KIND)
            issues.push({ code: 'DDN-QPLAN-KIND', message: 'The kind of a step must be step', key: s.key, error: true });
        const lists = [s.characteristics, s.methods, s.criteria, s.evidence].map(qplanItems), [c, m, k, e] = lists;
        const longer = [['methods', m], ['criteria', k], ['evidence', e]].filter(([, l]) => l.length > c.length).map(([n]) => n);
        if (longer.length)
            issues.push({ code: 'DDN-QPLAN-LISTS', message: `${longer.join(', ')} ${longer.length > 1 ? 'have' : 'has'} more items than characteristics (${c.length}): the extra items are drawn with an empty characteristic`, key: s.key, error: true });
        const rows = Array.from({ length: Math.max(...lists.map(l => l.length)) }, (_, i) => ({ characteristic: c[i] ?? '', method: m[i] ?? '', criterion: k[i] ?? '', evidence: e[i] ?? '' }));
        rows.forEach((r, i) => {
            if (!r.characteristic)
                return;
            if (!r.criterion)
                issues.push({ code: 'DDN-QPLAN-CRITERION', message: `Characteristic without an acceptance criterion (item ${i + 1}: ${r.characteristic})`, key: s.key });
            if (!r.method)
                issues.push({ code: 'DDN-QPLAN-METHOD', message: `Characteristic without a method (item ${i + 1}: ${r.characteristic})`, key: s.key });
        });
        const controls = c.filter(Boolean).length, owner = clean(s.owner);
        if (controls && !owner)
            issues.push({ code: 'DDN-QPLAN-OWNER', message: 'This step has controls but no owner', key: s.key });
        return { key: s.key, title: s.title, number: clean(s.number) || String(index + 1), owner, note: clean(s.note), rows, controls };
    });
    const seenNumber = new Map();
    for (const s of steps) {
        const n = same(s.number);
        if (seenNumber.has(n))
            issues.push({ code: 'DDN-QPLAN-DUPLICATE', message: `The step number ${s.number} is used twice`, key: s.key });
        else
            seenNumber.set(n, s.key);
    }
    const order = new Map(steps.map((s, i) => [s.key, i])), seen = new Set(), kept = [];
    for (const link of links) {
        const at = link.key ?? link.from;
        if (!order.has(link.from) || !order.has(link.to)) {
            if (known.has(link.from) && known.has(link.to))
                issues.push({ code: 'DDN-QPLAN-LINK', message: 'A link must join two steps: this link is not drawn and not counted', key: at, error: true });
            continue;
        }
        if (link.from === link.to) {
            issues.push({ code: 'DDN-QPLAN-LINK', message: 'A step cannot feed itself: this link is not drawn and not counted', key: at, error: true });
            continue;
        }
        if (order.get(link.to) < order.get(link.from)) {
            issues.push({ code: 'DDN-QPLAN-LINK', message: 'A link must go to a later step in the order written: this link is not drawn and not counted', key: at, error: true });
            continue;
        }
        const id = link.from + '\u0000' + link.to;
        if (seen.has(id)) {
            issues.push({ code: 'DDN-QPLAN-DUPLICATE', message: 'This link is written twice; it is drawn and counted once', key: at });
            continue;
        }
        seen.add(id);
        kept.push({ key: link.key ?? id, from: link.from, to: link.to, number: kept.length + 1 });
    }
    if (!steps.length)
        issues.push({ code: 'DDN-QPLAN-EMPTY', message: 'No step is written' });
    if (!clean(plan))
        issues.push({ code: 'DDN-QPLAN-PLAN', message: 'No plan name is written', incomplete: true });
    return { steps, links: kept, controls: steps.reduce((a, s) => a + s.controls, 0), issues };
}
/** "5 steps, 9 controls" ("1 step", "1 control"). */
export const qplanCaption = (result) => `${result.steps.length} ${result.steps.length === 1 ? 'step' : 'steps'}, ${result.controls} ${result.controls === 1 ? 'control' : 'controls'}`;
//# sourceMappingURL=qplan.js.map