/**
 * review.sheet@1 (catalogue C043): the columns, the counts and the checks of one sprint review sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: entries (objects with x_review kind, note, source and status), links (assoc connectors written from
 * evidence to an outcome or from feedback to a change) and the view options sprint_goal and sprint. The only derived values are the number of entries in
 * each column and the caption "n evidence, o outcomes, f feedback, c proposed changes". Nothing is computed from sprint (it is text shown as written),
 * and the sheet never decides that a review took place, that the increment is accepted or that the goal was met: it records what the team wrote down.
 * The rules are in standard/codex/REVIEW-RULES.md.
 */
export const REVIEW_KINDS = ['evidence', 'outcome', 'feedback', 'change'];
export const REVIEW_STATUSES = ['proposed', 'accepted', 'declined'];
export const REVIEW_HEADINGS = { evidence: 'Evidence', outcome: 'Outcomes', feedback: 'Feedback', change: 'Proposed backlog changes', unsorted: 'Unsorted' };
/** The two pairs of kinds a link may join, written from the first to the second. */
export const REVIEW_LINKS = [['evidence', 'outcome'], ['feedback', 'change']];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "1 entry", "3 entries". */
export const reviewCount = (n) => n === 1 ? '1 entry' : `${n} entries`;
/** "4 evidence, 2 outcomes, 3 feedback, 1 proposed change" ("1 outcome", "1 proposed change" when the number is 1; "evidence" and "feedback" never change). */
export const reviewCaption = (evidence, outcomes, feedback, changes) => `${evidence} evidence, ${outcomes} outcome${outcomes === 1 ? '' : 's'}, ${feedback} feedback, ${changes} proposed change${changes === 1 ? '' : 's'}`;
export function computeReview(inputs, links, sprintGoal, sprint) {
    const issues = [];
    const goal = clean(sprintGoal);
    if (!goal)
        issues.push({ code: 'DDN-REVIEW-GOAL', message: 'A review sheet needs a sprint goal: set the view option sprint_goal', incomplete: true });
    const entries = inputs.map(n => {
        const k = clean(n.kind), kind = REVIEW_KINDS.includes(k) ? k : '', s = clean(n.status);
        return { key: n.key, title: n.title, kind, note: clean(n.note), source: kind === 'evidence' || kind === 'feedback' ? clean(n.source) : '', status: kind === 'change' && REVIEW_STATUSES.includes(s) ? s : '' };
    });
    const byKey = new Map(entries.map(e => [e.key, e]));
    inputs.forEach((n, i) => {
        const written = clean(n.kind), e = entries[i], status = clean(n.status);
        if (!written)
            issues.push({ code: 'DDN-REVIEW-KIND', message: 'This entry has no kind: set x_review.kind to evidence, outcome, feedback or change', key: n.key, incomplete: true });
        else if (!e.kind)
            issues.push({ code: 'DDN-REVIEW-KIND', message: `kind is evidence, outcome, feedback or change, and "${written}" is none of them`, key: n.key, error: true });
        if (status) {
            if (e.kind && e.kind !== 'change')
                issues.push({ code: 'DDN-REVIEW-STATUS', message: 'A status is read on a proposed backlog change only', key: n.key });
            else if (!REVIEW_STATUSES.includes(status))
                issues.push({ code: 'DDN-REVIEW-STATUS', message: 'status is proposed, accepted or declined; any other word is not drawn', key: n.key });
        }
    });
    // A link is written from evidence to the outcome it supports, or from feedback to the change it prompted. A repeated link is checked once.
    const seen = new Set(), supported = new Set();
    for (const link of links) {
        const a = byKey.get(link.from), z = byKey.get(link.to), id = link.from + '\0' + link.to;
        if (!a || !z || seen.has(id))
            continue;
        seen.add(id);
        if (REVIEW_LINKS.some(([from, to]) => a.kind === from && z.kind === to)) {
            if (z.kind === 'outcome')
                supported.add(z.key);
            continue;
        }
        issues.push({ code: 'DDN-REVIEW-LINK', message: 'A link goes from evidence to an outcome or from feedback to a change, and this one joins another pair', key: link.from, error: true });
    }
    for (const e of entries)
        if (e.kind === 'outcome' && !supported.has(e.key))
            issues.push({ code: 'DDN-REVIEW-EVIDENCE', message: 'Outcome claimed without linked evidence: link evidence to this outcome', key: e.key });
    const columns = REVIEW_KINDS.map(kind => ({ kind, heading: REVIEW_HEADINGS[kind], entries: entries.filter(e => e.kind === kind) }));
    const unsorted = entries.filter(e => !e.kind);
    if (unsorted.length)
        columns.push({ kind: '', heading: REVIEW_HEADINGS.unsorted, entries: unsorted });
    const count = (kind) => entries.filter(e => e.kind === kind).length;
    return { sprintGoal: goal, sprint: clean(sprint), entries, columns, evidence: count('evidence'), outcomes: count('outcome'), feedback: count('feedback'), changes: count('change'), issues };
}
//# sourceMappingURL=review.js.map