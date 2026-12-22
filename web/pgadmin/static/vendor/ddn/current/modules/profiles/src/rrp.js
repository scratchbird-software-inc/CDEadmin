/**
 * rrp.plan@1 (catalogue C108): the levels, the rows, the Change words, the counts and the checks of one risk response plan record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option rrp_levels (the assessment level names from lowest to highest, separated by semicolons) and the plans (objects with x_rrp: kind, id, response, owner, trigger,
 * actions, before, after, accepted_by, evidence, status, note). The record only writes down what was written: it never accepts a residual risk for anyone, never executes or schedules a remedy, never scores a risk and never says
 * that a plan is adequate. The only derived values are the plan numbers, the Change word of each row and the caption. The rules are in standard/codex/RRP-RULES.md.
 */
export const RRP_KIND = 'plan';
export const RRP_RESPONSES = ['mitigate', 'avoid', 'transfer', 'accept', 'escalate'];
export const RRP_STATUSES = ['planned', 'active', 'closed'];
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export const rrpSame = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
/** A list: split at every semicolon, each item trimmed, empty items dropped (used for the levels and for the actions). */
export const rrpList = (value) => typeof value === 'string' ? value.split(';').map(s => s.trim()).filter(Boolean) : [];
export function computeRrp(inputs, plan, levelsText) {
    const issues = [], levels = rrpList(levelsText), names = levels.map(rrpSame);
    if (!clean(plan))
        issues.push({ code: 'DDN-RRP-PLAN', message: 'No plan name is written (rrp_plan)', incomplete: true });
    if (!levels.length)
        issues.push({ code: 'DDN-RRP-LEVELS', message: 'No levels are written (rrp_levels): no assessment can be read', incomplete: true });
    else if (new Set(names).size < 2)
        issues.push({ code: 'DDN-RRP-LEVELS', message: 'rrp_levels needs at least two different names', error: true });
    else if (new Set(names).size < names.length)
        issues.push({ code: 'DDN-RRP-LEVELS', message: 'rrp_levels names a level twice: the first one is used', error: true });
    const seen = new Set(), counts = { mitigate: 0, avoid: 0, transfer: 0, accept: 0, escalate: 0 };
    let lower = 0, same = 0, higher = 0;
    const rows = inputs.map((s, i) => {
        const kind = clean(s.kind);
        if (kind && kind !== RRP_KIND)
            issues.push({ code: 'DDN-RRP-KIND', message: 'The kind of a plan must be plan', key: s.key, error: true });
        const response = clean(s.response), known = RRP_RESPONSES.includes(response), status = clean(s.status);
        if (!response)
            issues.push({ code: 'DDN-RRP-RESPONSE', message: 'This plan has no response', key: s.key, incomplete: true });
        else if (!known)
            issues.push({ code: 'DDN-RRP-RESPONSE', message: `The response "${response}" is not one of avoid, mitigate, transfer, accept, escalate`, key: s.key, error: true });
        else
            counts[response]++;
        if (status && !RRP_STATUSES.includes(status))
            issues.push({ code: 'DDN-RRP-STATUS', message: `The status "${status}" is not one of planned, active, closed`, key: s.key, error: true });
        const before = clean(s.before), after = clean(s.after), at = (t) => levels.length && t ? names.indexOf(rrpSame(t)) : -1, bl = at(before), al = at(after);
        for (const [word, text, level] of [['before', before, bl], ['after', after, al]]) {
            if (!text)
                issues.push({ code: 'DDN-RRP-STATE', message: `The ${word} assessment is missing`, key: s.key });
            else if (levels.length && level < 0)
                issues.push({ code: 'DDN-RRP-STATE', message: `The ${word} assessment "${text}" is not one of the levels`, key: s.key, error: true });
        }
        const change = bl < 0 || al < 0 ? '' : al < bl ? 'lower' : al > bl ? 'higher' : 'same';
        if (change === 'lower')
            lower++;
        else if (change === 'same')
            same++;
        else if (change === 'higher')
            higher++;
        const actions = rrpList(s.actions), owner = clean(s.owner), trigger = clean(s.trigger), accepted = clean(s.accepted_by), evidence = clean(s.evidence), id = clean(s.id);
        if (response === 'accept' && !accepted)
            issues.push({ code: 'DDN-RRP-ACCEPT', message: 'Residual risk accepted by no named person', key: s.key });
        if (actions.length && !owner)
            issues.push({ code: 'DDN-RRP-OWNER', message: 'This plan has actions and no owner', key: s.key });
        if (!trigger)
            issues.push({ code: 'DDN-RRP-TRIGGER', message: 'This plan has no trigger', key: s.key });
        if (change === 'higher')
            issues.push({ code: 'DDN-RRP-HIGHER', message: 'Residual assessment above the starting assessment', key: s.key });
        if (status === 'closed' && !evidence)
            issues.push({ code: 'DDN-RRP-CLOSED', message: 'Closed without follow-up evidence', key: s.key });
        if (id) {
            const k = rrpSame(id);
            if (seen.has(k))
                issues.push({ code: 'DDN-RRP-DUPLICATE', message: `The plan identifier ${id} is used twice`, key: s.key });
            else
                seen.add(k);
        }
        return { key: s.key, number: i + 1, title: clean(s.title), id, response, known, owner, trigger, actions, before, after, beforeLevel: bl, afterLevel: al, change, acceptedBy: accepted, evidence, status, note: clean(s.note) };
    });
    if (!rows.length)
        issues.push({ code: 'DDN-RRP-EMPTY', message: 'No plan is written' });
    return { levels, rows, counts, lower, same, higher, issues };
}
/** "8 plans: 3 mitigate, 1 avoid, 1 transfer, 2 accept, 1 escalate; 4 lower, 2 same, 1 higher": zero counts are left out ("1 plan"); a plan with a missing or unknown response is in the first number only; the part after the semicolon is left out when no plan has a Change word. */
export function rrpCaption(result) {
    const n = result.rows.length, parts = RRP_RESPONSES.filter(w => result.counts[w]).map(w => `${result.counts[w]} ${w}`);
    const changes = [[result.lower, 'lower'], [result.same, 'same'], [result.higher, 'higher']].filter(([c]) => c).map(([c, w]) => `${c} ${w}`);
    return `${n} ${n === 1 ? 'plan' : 'plans'}${parts.length ? ': ' + parts.join(', ') : ''}${changes.length ? '; ' + changes.join(', ') : ''}`;
}
//# sourceMappingURL=rrp.js.map