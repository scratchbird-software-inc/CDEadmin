/**
 * decision.history@1 (catalogue C130): the decisions, their alternatives, rationale, evidence, changes, approvals and supersessions, and the checks of one decision history, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: decisions (containers, in the order written), the objects inside a decision (alternatives, approvals, evidence chips and changes made) and the supersession links between decisions.
 * The only derived values are counts and plain checks of the structure (no choice, no approval, no successor, status words that disagree, a supersession cycle). Nothing is run, published, graded, signed or certified: a file you can edit is a record, not legal proof.
 * The rules are in standard/codex/DECISION-HISTORY-RULES.md.
 */
export const DECISION_STATUSES = ['proposed', 'accepted', 'rejected', 'superseded'];
export const DECISION_LIMITS = { decisions: 20, alternatives: 6, approvals: 6, evidence: 8, changes: 8, links: 24 };
/** The fixed note that is always drawn, and the line that says how the numbers were made. */
export const DECISION_LEGAL = 'A file you can edit is a record, not legal proof.';
export const DECISION_LEGEND = 'An arrow runs from a decision to the older decision it supersedes.';
export const DECISION_COMPUTED = 'How this was computed: the caption and the table count what is written and drawn here, the status counts use the status words that are read, and the checks use only the structure of the decisions and the supersession arrows. Nothing is compared with a date, a clock, a signature or another file.';
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 decisions, 7 alternatives, 4 approvals, 2 supersessions" ("1 decision", "1 alternative", "1 approval", "1 supersession"). */
export const decisionCaption = (d, a, p, s) => `${plural(d, 'decision', 'decisions')}, ${plural(a, 'alternative', 'alternatives')}, ${plural(p, 'approval', 'approvals')}, ${plural(s, 'supersession', 'supersessions')}`;
const KINDS = ['alternative', 'approval', 'evidence', 'change'];
/** The other written values of an element that is not drawn, so that no authored text is lost: ". Reason: ...", ". Role: ...", ". Date: ...", ". Chosen: ...", ". Note: ...". */
const itemFields = (o, kind) => [
    kind === 'alternative' && text(o.reason) ? `Reason: ${text(o.reason)}` : '', kind === 'alternative' && text(o.chosen) ? `Chosen: ${text(o.chosen)}` : '',
    kind === 'approval' && text(o.role) ? `Role: ${text(o.role)}` : '', kind === 'approval' && text(o.date) ? `Date: ${text(o.date)}` : '',
    text(o.note) ? `Note: ${text(o.note)}` : ''
].filter(Boolean).map(x => '. ' + x).join('');
export function computeDecision(decisionsIn, objectsIn, linksIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [];
    const decisionKeys = new Set(decisionsIn.map(d => d.key)), objKeys = new Set(objectsIn.map(o => o.key));
    for (const d of decisionsIn) {
        const kind = text(d.kind);
        if (kind && kind !== 'decision')
            add('SBN-DECISION-DECISION', 'A decision kind must be decision', d.key, true);
    }
    // The nesting: a decision inside a decision, an object inside an object (errors, flagged once). The first decision that lists an object holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-DECISION-OUTSIDE', message, k, true);
    } };
    for (const d of decisionsIn)
        for (const m of d.members)
            if (decisionKeys.has(m))
                flag(m, 'No decision inside a decision');
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (decisionKeys.has(m) || objKeys.has(m))
                flag(m, 'No object inside an object');
    const holder = new Map();
    for (const d of decisionsIn)
        for (const m of d.members)
            if (objKeys.has(m) && !holder.has(m))
                holder.set(m, d.key);
    const kinds = new Map();
    for (const o of objectsIn) {
        const kind = text(o.kind), name = text(o.title) || 'no title';
        if (!holder.has(o.key)) {
            flag(o.key, 'An alternative, an approval, an evidence chip and a change must stand inside a decision');
            notDrawn.push(`Outside every decision, not read${kind ? ` as ${kind}` : ''}: ${name}${text(o.note) ? ': ' + text(o.note) : ''}`);
        }
        else if (KINDS.includes(kind))
            kinds.set(o.key, kind);
        else if (kind === '') {
            add('SBN-DECISION-KIND', 'This element needs a kind (alternative, approval, evidence or change)', o.key, false, true);
            notDrawn.push(`No kind written: ${name}`);
        }
        else {
            add('SBN-DECISION-KIND', 'An element kind inside a decision must be alternative, approval, evidence or change', o.key, true);
            notDrawn.push(`${name} (kind written: ${kind})`);
        }
    }
    const byKey = new Map(objectsIn.map(o => [o.key, o]));
    // The decisions drawn: the first DECISION_LIMITS.decisions in the order written; the others are listed.
    const drawn = [], index = new Map();
    decisionsIn.forEach((d, i) => {
        if (drawn.length >= DECISION_LIMITS.decisions) {
            if (i === DECISION_LIMITS.decisions)
                add('SBN-DECISION-LIMIT', `At most ${DECISION_LIMITS.decisions} decisions are drawn; the rest are listed`, d.key, true);
            const dn = text(d.title) || 'no title';
            notDrawn.push(`Decision beyond the limit of ${DECISION_LIMITS.decisions}: ${dn}`);
            for (const [what, v] of [['date', d.date], ['status', d.status], ['question', d.question], ['rationale', d.rationale], ['note', d.note]])
                if (text(v))
                    notDrawn.push(`In the decision left out (${dn}), ${what}: ${text(v)}`);
            for (const m of d.members) {
                const o = byKey.get(m);
                if (!o || holder.get(m) !== d.key)
                    continue;
                const k = text(o.kind);
                notDrawn.push(`In the decision left out (${dn}), ${k || 'element'}: ${text(o.title) || 'no text'}${itemFields(o, k)}`);
            }
            return;
        }
        index.set(d.key, drawn.length);
        drawn.push(d);
    });
    const records = [], titles = new Map(), notes = [], decisionNotes = [];
    let alternativesTotal = 0, approvalsTotal = 0, evidenceTotal = 0, changesTotal = 0;
    const statusCounts = DECISION_STATUSES.map(() => 0);
    drawn.forEach((d, i) => {
        const title = text(d.title), label = title || 'a decision', number = i + 1;
        if (!title)
            add('SBN-DECISION-DECISION', 'This decision has no title', d.key, false, true);
        else if (titles.has(fold(title)))
            add('SBN-DECISION-DECISION', `Two decisions have the same title: ${title}`, d.key);
        else
            titles.set(fold(title), i);
        const dw = text(d.date), sw = text(d.status), qw = text(d.question);
        if (!dw)
            add('SBN-DECISION-DECISION', `${label} needs a date`, d.key, false, true);
        if (!qw)
            add('SBN-DECISION-DECISION', `${label} needs its question`, d.key, false, true);
        let status = '';
        if (!sw)
            add('SBN-DECISION-DECISION', `${label} needs a status (proposed, accepted, rejected or superseded)`, d.key, false, true);
        else if (!DECISION_STATUSES.includes(sw))
            add('SBN-DECISION-DECISION', `${label}: unknown status word: ${sw}`, d.key, true);
        else {
            status = sw;
            statusCounts[DECISION_STATUSES.indexOf(status)]++;
        }
        if (!status)
            notDrawn.push(`Not counted by status (status ${sw ? 'not read: ' + sw : 'not written'}): ${label}`);
        const alternatives = [], approvals = [], evidence = [], changes = [], seen = { alternative: 0, approval: 0, evidence: 0, change: 0 };
        const limits = { alternative: DECISION_LIMITS.alternatives, approval: DECISION_LIMITS.approvals, evidence: DECISION_LIMITS.evidence, change: DECISION_LIMITS.changes };
        const over = (kind, name) => { const limit = limits[kind]; if (seen[kind] > limit) {
            if (seen[kind] === limit + 1)
                add('SBN-DECISION-LIMIT', `At most ${limit} ${kind === 'evidence' ? 'evidence chips' : kind === 'change' ? 'changes' : kind + 's'} are drawn in a decision; the rest are listed`, d.key, true);
            notDrawn.push(`Beyond the limit of ${limit} (${kind} of ${label}): ${name}`);
            return true;
        } return false; };
        let chosenCount = 0;
        for (const m of d.members) {
            const o = byKey.get(m);
            if (!o || holder.get(m) !== d.key)
                continue;
            const kind = kinds.get(m);
            if (!kind)
                continue;
            seen[kind] = (seen[kind] ?? 0) + 1;
            const body = text(o.title);
            if (over(kind, (body || 'no text') + itemFields(o, kind)))
                continue;
            if (kind === 'alternative') {
                const reason = text(o.reason), cw = text(o.chosen);
                if (!body)
                    add('SBN-DECISION-ALTERNATIVE', `An alternative of ${label} needs its text (the title)`, m, false, true);
                if (!reason)
                    add('SBN-DECISION-ALTERNATIVE', `${body || 'An alternative'} of ${label} needs its reason`, m, false, true);
                let chosen = false;
                if (cw === 'yes') {
                    chosen = true;
                    chosenCount++;
                }
                else if (cw && cw !== 'no') {
                    add('SBN-DECISION-ALTERNATIVE', `${body || 'An alternative'}: chosen must be yes or no: ${cw}`, m, true);
                    notDrawn.push(`Not marked chosen (chosen not read: ${cw}): ${body || 'no text'} in ${label}`);
                }
                alternatives.push({ key: m, title: body, reason, chosen, note: text(o.note) });
                if (text(o.note))
                    notes.push(`${label}, ${body || 'alternative'}: ${text(o.note)}`);
            }
            else if (kind === 'approval') {
                const role = text(o.role), date = text(o.date);
                if (!body)
                    add('SBN-DECISION-APPROVAL', `An approval of ${label} needs the name of the approver (the title)`, m, false, true);
                if (!role)
                    add('SBN-DECISION-APPROVAL', `The approval ${body || ''} of ${label} needs a role`.replace('  ', ' '), m, false, true);
                if (!date)
                    add('SBN-DECISION-APPROVAL', `The approval ${body || ''} of ${label} needs a date`.replace('  ', ' '), m, false, true);
                approvals.push({ key: m, name: body, role, date, note: text(o.note) });
                if (text(o.note))
                    notes.push(`${label}, approval ${body || 'without a name'}: ${text(o.note)}`);
            }
            else {
                if (!body) {
                    add('SBN-DECISION-TEXT', `${kind === 'evidence' ? 'An evidence chip' : 'A change'} of ${label} needs its text (the title)`, m, false, true);
                    notDrawn.push(`${kind === 'evidence' ? 'Evidence' : 'Change'} with no text, in ${label}`);
                    continue;
                }
                (kind === 'evidence' ? evidence : changes).push(body);
                if (text(o.note))
                    notes.push(`${label}, ${kind} ${body}: ${text(o.note)}`);
            }
        }
        if (chosenCount > 1)
            add('SBN-DECISION-ALTERNATIVE', `More than one alternative of ${label} is marked chosen (${chosenCount})`, d.key, true);
        alternativesTotal += alternatives.length;
        approvalsTotal += approvals.length;
        evidenceTotal += evidence.length;
        changesTotal += changes.length;
        if (text(d.note))
            decisionNotes.push(`${label}: ${text(d.note)}`);
        records.push({ key: d.key, number, title, date: dw, status, statusWritten: sw, question: qw, rationale: text(d.rationale), note: text(d.note), alternatives, approvals, evidence, changes, supersedes: [], supersededBy: [] });
    });
    // The supersession links: from the newer decision to the older; both ends are drawn decisions, two different ones, one link for each ordered pair.
    const links = [], pairs = new Set(), linkNotes = [];
    for (const l of linksIn) {
        const fi = index.get(l.from), ti = index.get(l.to), kind = text(l.kind), name = (i) => i === undefined ? '?' : records[i].title || `D${i + 1}`;
        const label = `${name(fi)} supersedes ${name(ti)}`;
        let bad = false;
        if (kind && kind !== 'supersedes') {
            add('SBN-DECISION-SUPERSEDES', `A link kind must be supersedes: ${kind}`, l.key, true);
            bad = true;
        }
        if (fi === undefined || ti === undefined) {
            add('SBN-DECISION-SUPERSEDES', 'A supersession must join two decisions', l.key, true);
            bad = true;
        }
        else if (fi === ti) {
            add('SBN-DECISION-SUPERSEDES', `A decision cannot supersede itself: ${records[fi].title || `D${fi + 1}`}`, l.key, true);
            bad = true;
        }
        if (!bad && fi !== undefined && ti !== undefined) {
            const id = fi + ':' + ti;
            if (pairs.has(id)) {
                add('SBN-DECISION-SUPERSEDES', `Two supersessions go from ${records[fi].title || `D${fi + 1}`} to ${records[ti].title || `D${ti + 1}`}`, l.key, true);
                bad = true;
            }
            else if (links.length >= DECISION_LIMITS.links) {
                if (links.length === DECISION_LIMITS.links && !pairs.has('limit')) {
                    pairs.add('limit');
                    add('SBN-DECISION-LIMIT', `At most ${DECISION_LIMITS.links} supersessions are drawn; the rest are listed`, l.key, true);
                }
                bad = true;
            }
            else
                pairs.add(id);
        }
        if (bad || fi === undefined || ti === undefined) {
            notDrawn.push(`Supersession left out: ${label}${text(l.note) ? ': ' + text(l.note) : ''}`);
            continue;
        }
        links.push({ key: l.key, from: fi, to: ti, note: text(l.note), cycle: false });
        if (text(l.note))
            linkNotes.push(`Supersession ${records[fi].title || `D${fi + 1}`} over ${records[ti].title || `D${ti + 1}`}: ${text(l.note)}`);
    }
    // A cycle: a link from newer u to older v is on a cycle when v reaches u through the links (the older supersedes the newer again, directly or through others).
    const next = records.map(() => []);
    for (const l of links)
        next[l.from].push(l.to);
    const reaches = (a, b) => { const seen = new Set(), stack = [a]; while (stack.length) {
        const x = stack.pop();
        if (x === b)
            return true;
        if (seen.has(x))
            continue;
        seen.add(x);
        stack.push(...next[x]);
    } return false; };
    const linked = links.map(l => ({ ...l, cycle: reaches(l.to, l.from) }));
    const inCycle = new Set();
    for (const l of linked) {
        if (l.cycle) {
            inCycle.add(l.from);
            inCycle.add(l.to);
            add('SBN-DECISION-SUPERSEDES', `Supersession cycle: ${records[l.from].title || `D${l.from + 1}`} supersedes ${records[l.to].title || `D${l.to + 1}`}, which supersedes it again`, l.key, true);
        }
        records[l.from].supersedes.push(l.to + 1);
        records[l.to].supersededBy.push(l.from + 1);
    }
    // The plain checks of the structure, in the order of the decisions.
    const checks = [];
    for (const r of records) {
        const label = `D${r.number} ${r.title || 'no title'}`;
        if (r.status === 'accepted') {
            if (!r.alternatives.some(a => a.chosen)) {
                checks.push({ text: `${label}: no choice`, error: false });
                add('SBN-DECISION-GAP', `${r.title || 'A decision'} is accepted and no alternative is chosen: no choice`, r.key);
            }
            if (!r.approvals.length) {
                checks.push({ text: `${label}: no approval`, error: false });
                add('SBN-DECISION-GAP', `${r.title || 'A decision'} is accepted and has no approval: no approval`, r.key);
            }
        }
        if (r.status === 'superseded' && !r.supersededBy.length) {
            checks.push({ text: `${label}: no successor`, error: false });
            add('SBN-DECISION-GAP', `${r.title || 'A decision'} is superseded and no newer decision supersedes it: no successor`, r.key);
        }
        if (r.status === 'accepted' && r.supersededBy.length) {
            checks.push({ text: `${label}: status words disagree (accepted, but superseded by ${r.supersededBy.map(n => 'D' + n).join(', ')})`, error: true });
            add('SBN-DECISION-STATUS', `The status words disagree: ${r.title || 'a decision'} is accepted but is superseded by ${r.supersededBy.map(n => 'D' + n).join(', ')}`, r.key, true);
        }
    }
    if (inCycle.size)
        checks.push({ text: `Supersession cycle: ${[...inCycle].sort((a, b) => a - b).map(i => 'D' + (i + 1)).join(', ')}`, error: true });
    if (!decisionsIn.length)
        add('SBN-DECISION-EMPTY', 'No decision is written');
    return { decisions: records, links: linked, counts: statusCounts, totals: { alternatives: alternativesTotal, approvals: approvalsTotal, evidence: evidenceTotal, changes: changesTotal }, checks, notes: [...decisionNotes, ...notes, ...linkNotes], notDrawn, issues };
}
//# sourceMappingURL=decision.js.map