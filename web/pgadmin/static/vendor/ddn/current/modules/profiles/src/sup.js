/**
 * sup.record@1 (catalogue C117): the commitments, the issues, the handoffs, the numbers, the matches and the checks of one supplier collaboration record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options sup_record, sup_buyer, sup_supplier and sup_note, and the objects with x_sup (kind, id, party, due, status, evidence, agreed, raised, commitment, from,
 * to, time, note). The record only writes down what the two sides wrote: it never executes or interprets a contract, never handles payments, never qualifies or ranks a supplier, and a confirmation (agreed) is only
 * a written record that a side said it agrees. The only derived values are the numbers C1, I1, H1, the Concerns matches and the caption. The rules are in standard/codex/SUP-RULES.md.
 */
import { pmClean as clean, pmSame } from './pm.js';
export const SUP_KINDS = ['commitment', 'issue', 'handoff'];
export const SUP_STATUSES = { commitment: ['open', 'delivered', 'accepted', 'disputed'], issue: ['open', 'resolved', 'withdrawn'] };
export const SUP_AGREED = ['both', 'buyer', 'supplier', 'none'];
export function computeSup(inputs, options) {
    const problems = [], record = clean(options.record), buyer = clean(options.buyer), supplier = clean(options.supplier), lists = { commitment: [], issue: [], handoff: [], '': [] };
    if (!record)
        problems.push({ code: 'DDN-SUP-RECORD', message: 'No record name is written (sup_record)', incomplete: true });
    for (const [name, text] of [['sup_buyer', buyer], ['sup_supplier', supplier]])
        if (!text)
            problems.push({ code: 'DDN-SUP-RECORD', message: `No party name is written (${name})`, incomplete: true });
    const parties = [buyer, supplier].filter(Boolean).map(pmSame), raw = inputs.filter(s => clean(s.kind) === 'commitment').map(s => clean(s.id)), ids = raw.map(pmSame);
    const counts = {};
    let both = 0;
    for (const s of inputs) {
        const k = clean(s.kind), key = s.key, p = (code, message, extra = {}) => problems.push({ code, message, key, ...extra });
        if (!SUP_KINDS.includes(k)) {
            p('DDN-SUP-KIND', k ? `The kind "${k}" is not one of commitment, issue, handoff` : 'This element has no kind: write x_sup.kind commitment, issue or handoff', k ? { error: true } : { incomplete: true });
        }
        const status = clean(s.status), agreed = clean(s.agreed), who = (k === 'issue' ? [s.raised] : k === 'handoff' ? [s.from, s.to] : [s.party]).map(clean), text = clean(s.commitment), at = text ? ids.indexOf(pmSame(text)) : -1;
        const words = SUP_STATUSES[k];
        if (status && words && !words.includes(status))
            p('DDN-SUP-STATUS', `The status "${status}" is not one of ${words.join(', ')}`, { error: true });
        if (agreed && !SUP_AGREED.includes(agreed))
            p('DDN-SUP-AGREED', `The agreed word "${agreed}" is not one of ${SUP_AGREED.join(', ')}`, { error: true });
        for (const w of who)
            if (w && !parties.includes(pmSame(w)))
                p('DDN-SUP-PARTY', `"${w}" matches neither party`);
        if (k === 'handoff' && who[0] && pmSame(who[0]) === pmSame(who[1]))
            p('DDN-SUP-PARTY', 'A handoff goes from a party to itself');
        if ((k === 'issue' || k === 'handoff') && text && at < 0)
            p('DDN-SUP-COMMITMENT', `The commitment "${text}" matches no commitment id`);
        if (k === 'commitment' && status === 'disputed' && agreed === 'both')
            p('DDN-SUP-DISPUTED', 'Disputed but confirmed by both');
        if (k === 'commitment' && (status === 'delivered' || status === 'accepted') && !clean(s.evidence))
            p('DDN-SUP-EVIDENCE', 'Delivered or accepted with no evidence');
        const ok = SUP_AGREED.includes(agreed), list = lists[SUP_KINDS.includes(k) ? k : ''];
        if (words?.includes(status))
            counts[(k === 'issue' ? 'issue ' : '') + status] = (counts[(k === 'issue' ? 'issue ' : '') + status] ?? 0) + 1;
        if (agreed === 'both' && list !== lists[''])
            both++;
        list.push({ key, kind: k, number: list.length + 1, title: clean(s.title), id: clean(s.id), who, when: clean(k === 'handoff' ? s.time : s.due), status, known: !!words?.includes(status), concern: at >= 0 ? `C${at + 1} ${raw[at]}` : text, evidence: clean(s.evidence), agreed, ticks: [ok && (agreed === 'both' || agreed === 'buyer'), ok && (agreed === 'both' || agreed === 'supplier')], note: clean(s.note) });
    }
    for (const [k, word] of [['commitment', 'commitments'], ['issue', 'issues']]) {
        const seen = new Set();
        for (const x of lists[k]) {
            const id = pmSame(x.id);
            if (!id)
                continue;
            if (seen.has(id))
                problems.push({ code: 'DDN-SUP-DUPLICATE', message: `Two ${word} have the id "${x.id}"`, key: x.key });
            else
                seen.add(id);
        }
    }
    if (!lists.commitment.length && !lists.issue.length && !lists.handoff.length)
        problems.push({ code: 'DDN-SUP-EMPTY', message: 'No commitment, issue or handoff is written' });
    const order = [...SUP_STATUSES.commitment, ...SUP_STATUSES.issue.map(w => 'issue ' + w)];
    return { record, buyer, supplier, commitments: lists.commitment, issues: lists.issue, handoffs: lists.handoff, others: lists[''], counts: order.filter(w => counts[w]).map(w => [w, counts[w]]), both, problems };
}
/** "5 commitments, 4 issues, 4 handoffs: open 2, delivered 1, issue open 2; 2 confirmed by both": the three counts are always written ("1 commitment"); a status count of zero is left out; the part after the colon is "k confirmed by both" alone when no entry has a status word. */
export function supCaption(r) {
    const word = (n, one) => `${n} ${n === 1 ? one : one + 's'}`, list = r.counts.map(([w, n]) => `${w} ${n}`);
    return `${word(r.commitments.length, 'commitment')}, ${word(r.issues.length, 'issue')}, ${word(r.handoffs.length, 'handoff')}: ${list.length ? list.join(', ') + '; ' : ''}${r.both} confirmed by both`;
}
//# sourceMappingURL=sup.js.map