/**
 * pm.record@1 (catalogue C110): the events, the factors, the actions, the numbers, the matches and the checks of one postmortem record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options pm_title, pm_incident, pm_summary, pm_impact and pm_note, and the objects with x_pm (kind, time, source, category, evidence, owner, due, status,
 * addresses, note). The record only writes down what was written: it never infers a cause, never names a root cause, never assigns blame and never says that a follow-up action will prevent a recurrence. The only
 * derived values are the factor numbers F1, F2, ..., the action numbers A1, A2, ..., the Addresses cell of each action and the caption. The rules are in standard/codex/PM-RULES.md.
 */
export const PM_KINDS = ['event', 'factor', 'action'];
export const PM_STATUSES = ['open', 'in progress', 'done', 'dropped'];
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
export const pmClean = clean;
/** Two texts are the same when they are equal ignoring capital letters and spaces at both ends. */
export const pmSame = (text) => text.trim().toLowerCase();
/** A list: split at every semicolon, each item trimmed, empty items dropped. */
export const pmList = (value) => typeof value === 'string' ? value.split(';').map(s => s.trim()).filter(Boolean) : [];
export function computePm(inputs, title) {
    const issues = [], events = [], factors = [], others = [], raw = [];
    if (!clean(title))
        issues.push({ code: 'DDN-PM-TITLE', message: 'No postmortem title is written (pm_title)', incomplete: true });
    for (const s of inputs) {
        const kind = clean(s.kind), t = clean(s.title);
        if (kind === 'event') {
            events.push({ key: s.key, title: t, time: clean(s.time), source: clean(s.source), note: clean(s.note) });
            if (!clean(s.time))
                issues.push({ code: 'DDN-PM-TIME', message: 'This event has no time', key: s.key });
        }
        else if (kind === 'factor') {
            factors.push({ key: s.key, number: factors.length + 1, title: t, category: clean(s.category), evidence: clean(s.evidence), note: clean(s.note) });
            if (!clean(s.evidence))
                issues.push({ code: 'DDN-PM-EVIDENCE', message: 'This factor has no evidence', key: s.key });
        }
        else if (kind === 'action')
            raw.push(s);
        else {
            others.push({ key: s.key, title: t, kind });
            issues.push(kind ? { code: 'DDN-PM-KIND', message: `The kind "${kind}" is not one of event, factor, action`, key: s.key, error: true } : { code: 'DDN-PM-KIND', message: 'This element has no kind: write x_pm.kind event, factor or action', key: s.key, incomplete: true });
        }
    }
    // An address matches the first factor with the same title.
    const byTitle = new Map();
    factors.forEach(f => { const k = pmSame(f.title); if (!byTitle.has(k))
        byTitle.set(k, f.number); });
    const counts = { open: 0, 'in progress': 0, done: 0, dropped: 0 }, addressed = new Set();
    const actions = raw.map((s, i) => {
        const status = clean(s.status), known = PM_STATUSES.includes(status), owner = clean(s.owner), evidence = clean(s.evidence), hit = new Set();
        if (status && !known)
            issues.push({ code: 'DDN-PM-STATUS', message: `The status "${status}" is not one of open, in progress, done, dropped`, key: s.key, error: true });
        if (known)
            counts[status]++;
        for (const a of pmList(s.addresses)) {
            const n = byTitle.get(pmSame(a));
            if (n === undefined)
                issues.push({ code: 'DDN-PM-ADDRESS', message: `The address "${a}" matches no factor`, key: s.key, error: true });
            else
                hit.add(n);
        }
        hit.forEach(n => addressed.add(n));
        if (!hit.size)
            issues.push({ code: 'DDN-PM-ACTION', message: 'This action addresses no factor', key: s.key });
        if (!owner)
            issues.push({ code: 'DDN-PM-ACTION', message: 'This action has no owner', key: s.key });
        if (status === 'done' && !evidence)
            issues.push({ code: 'DDN-PM-DONE', message: 'Done without follow-up evidence', key: s.key });
        return { key: s.key, number: i + 1, title: clean(s.title), owner, due: clean(s.due), status, known, addresses: [...hit].sort((a, b) => a - b), evidence, note: clean(s.note) };
    });
    for (const f of factors)
        if (!addressed.has(f.number))
            issues.push({ code: 'DDN-PM-UNADDRESSED', message: 'Factor with no follow-up action', key: f.key });
    for (const [list, word] of [[factors, 'factor'], [actions, 'action']]) {
        const seen = new Set();
        for (const x of list) {
            const k = pmSame(x.title);
            if (!k)
                continue;
            if (seen.has(k))
                issues.push({ code: 'DDN-PM-DUPLICATE', message: `Two ${word}s have the title "${x.title}"`, key: x.key });
            else
                seen.add(k);
        }
    }
    if (!events.length && !factors.length && !actions.length)
        issues.push({ code: 'DDN-PM-EMPTY', message: 'No event, factor or action is written' });
    return { events, factors, actions, others, counts, issues };
}
/** "8 events, 5 factors, 6 actions: 2 open, 1 in progress, 2 done, 1 dropped": the three counts are always written ("1 event"); a status count of zero is left out and the part after the colon is left out when no action has a status word. */
export function pmCaption(result) {
    const word = (n, one) => `${n} ${n === 1 ? one : one + 's'}`, parts = PM_STATUSES.filter(w => result.counts[w]).map(w => `${result.counts[w]} ${w}`);
    return `${word(result.events.length, 'event')}, ${word(result.factors.length, 'factor')}, ${word(result.actions.length, 'action')}${parts.length ? ': ' + parts.join(', ') : ''}`;
}
//# sourceMappingURL=pm.js.map