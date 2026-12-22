/**
 * req.board@1 (catalogue C112): the stages, the rows, the information tallies, the counts and the checks of one service request record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options req_board (the name of the record), req_stages (the stage names from first to last, separated by semicolons) and req_note, and the requests (objects
 * with x_req: kind, id, requester, owner, needs, provided, stage, evidence, note). The record only writes down what was written: it never provisions or fulfils anything, never defines a service catalogue, never decides
 * that a request is complete and never measures a service level. The only derived values are the row numbers, the tally "p of n" of each request and the caption. The rules are in standard/codex/REQ-RULES.md.
 */
import { pmList, pmSame } from './pm.js';
export const REQ_KIND = 'request';
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
export function computeReq(inputs, board, stagesText) {
    const issues = [], stages = pmList(stagesText), names = stages.map(pmSame), counts = stages.map(() => 0), seen = new Set();
    if (!clean(board))
        issues.push({ code: 'DDN-REQ-BOARD', message: 'No record name is written (req_board)', incomplete: true });
    if (!stages.length)
        issues.push({ code: 'DDN-REQ-STAGES', message: 'No stages are written (req_stages): no stage can be read', incomplete: true });
    else if (new Set(names).size < 2)
        issues.push({ code: 'DDN-REQ-STAGES', message: 'req_stages needs at least two different names', error: true });
    else if (new Set(names).size < names.length)
        issues.push({ code: 'DDN-REQ-STAGES', message: 'req_stages names a stage twice: the first one is used', error: true });
    const rows = inputs.map((s, i) => {
        const kind = clean(s.kind), stage = clean(s.stage), owner = clean(s.owner), evidence = clean(s.evidence), id = clean(s.id);
        if (kind && kind !== REQ_KIND)
            issues.push({ code: 'DDN-REQ-KIND', message: 'The kind of a request must be request', key: s.key, error: true });
        const have = new Set(pmList(s.provided).map(pmSame)), list = pmList(s.needs), wanted = new Set(list.map(pmSame));
        const needs = list.map(text => ({ text, provided: have.has(pmSame(text)) })), extras = pmList(s.provided).filter(t => !wanted.has(pmSame(t)));
        for (const t of extras)
            issues.push({ code: 'DDN-REQ-PROVIDED', message: `The provided item "${t}" matches no needs item`, key: s.key });
        const at = stage && stages.length ? names.indexOf(pmSame(stage)) : -1;
        if (!stage)
            issues.push({ code: 'DDN-REQ-STAGE', message: 'This request has no stage', key: s.key });
        else if (stages.length && at < 0)
            issues.push({ code: 'DDN-REQ-STAGE', message: `The stage "${stage}" is not one of the stages`, key: s.key, error: true });
        if (at >= 0)
            counts[at]++;
        const p = needs.filter(n => n.provided).length;
        if (stages.length && stage && pmSame(stage) === names[names.length - 1]) {
            if (p < needs.length)
                issues.push({ code: 'DDN-REQ-FULFILLED', message: 'Fulfilled with information outstanding', key: s.key });
            if (!evidence)
                issues.push({ code: 'DDN-REQ-FULFILLED', message: 'Fulfilled without evidence', key: s.key });
        }
        if (!owner)
            issues.push({ code: 'DDN-REQ-OWNER', message: 'This request has no owner', key: s.key });
        if (id) {
            const k = pmSame(id);
            if (seen.has(k))
                issues.push({ code: 'DDN-REQ-DUPLICATE', message: `The request identifier ${id} is used twice`, key: s.key });
            else
                seen.add(k);
        }
        return { key: s.key, number: i + 1, title: clean(s.title), id, requester: clean(s.requester), owner, needs, extras, provided: p, stage, stageIndex: at, evidence, note: clean(s.note) };
    });
    if (!rows.length)
        issues.push({ code: 'DDN-REQ-EMPTY', message: 'No request is written' });
    return { stages, rows, counts, issues };
}
/** "6 requests: received 1, information needed 2, in progress 2, fulfilled 1": each stage name as written in req_stages followed by its count, zero counts left out ("1 request"); a request with a missing or unknown stage is in the first number only. */
export function reqCaption(result) {
    const n = result.rows.length, parts = result.stages.map((s, i) => result.counts[i] ? `${s} ${result.counts[i]}` : '').filter(Boolean);
    return `${n} ${n === 1 ? 'request' : 'requests'}${parts.length ? ': ' + parts.join(', ') : ''}`;
}
//# sourceMappingURL=req.js.map