/**
 * adr.log@1 (catalogue C087): the records, the supersession links and the checks of one architecture decision log, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option adr_log (the name of the log), records (objects with x_adr: number, status, date, context, decision, alternatives, rationale, consequences) and links
 * (sysml.trace connectors written from the NEWER record to the OLDER record it replaces). The log records what was written: it never decides, never edits a historical record and never judges a decision.
 * The only derived values are the caption counts and the link numbers. The rules are in standard/codex/ADR-RULES.md.
 */
export const ADR_STATUSES = ['proposed', 'accepted', 'rejected', 'deprecated', 'superseded'];
/** The order of the caption. */
export const ADR_CAPTION_ORDER = ['accepted', 'proposed', 'rejected', 'deprecated', 'superseded'];
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
/** The alternatives: split at every semicolon, each item trimmed, empty items dropped. */
export const adrItems = (value) => typeof value === 'string' ? value.split(';').map(s => s.trim()).filter(Boolean) : [];
export function computeAdr(inputs, links, log, known = new Set()) {
    const issues = [];
    const records = inputs.map(s => {
        const number = clean(s.number), status = clean(s.status), r = { key: s.key, title: s.title, number, status, date: clean(s.date), context: clean(s.context), decision: clean(s.decision), alternatives: adrItems(s.alternatives), rationale: clean(s.rationale), consequences: clean(s.consequences), name: number || s.title };
        if (!status)
            issues.push({ code: 'DDN-ADR-STATUS', message: 'This record has no status', key: s.key, incomplete: true });
        else if (!ADR_STATUSES.includes(status))
            issues.push({ code: 'DDN-ADR-STATUS', message: `The status "${status}" is not one of proposed, accepted, rejected, deprecated, superseded`, key: s.key, error: true });
        if (['accepted', 'rejected', 'deprecated', 'superseded'].includes(status) && !r.decision)
            issues.push({ code: 'DDN-ADR-FIELD', message: `A ${status} record with no decision text`, key: s.key });
        if (!r.context)
            issues.push({ code: 'DDN-ADR-FIELD', message: 'A record with no context', key: s.key });
        return r;
    });
    const seen = new Map();
    for (const r of records)
        if (r.number) {
            const n = same(r.number);
            if (seen.has(n))
                issues.push({ code: 'DDN-ADR-DUPLICATE', message: `The record number ${r.number} is used twice`, key: r.key });
            else
                seen.set(n, r.key);
        }
    const ids = new Set(records.map(r => r.key)), pairs = new Set(), next = new Map(), kept = [];
    const reaches = (a, b) => { const todo = [a], visited = new Set(); while (todo.length) {
        const x = todo.pop();
        if (x === b)
            return true;
        if (visited.has(x))
            continue;
        visited.add(x);
        todo.push(...(next.get(x) ?? []));
    } return false; };
    for (const link of links) {
        const at = link.key ?? link.from, bad = (message) => issues.push({ code: 'DDN-ADR-SUPERSEDE', message: message + ': this link is not drawn and not counted', key: at, error: true });
        if (!ids.has(link.from) || !ids.has(link.to)) {
            if (known.has(link.from) && known.has(link.to))
                bad('A supersession link must join two records');
            continue;
        }
        if (link.from === link.to) {
            bad('A record cannot supersede itself');
            continue;
        }
        const id = link.from + '\u0000' + link.to;
        if (pairs.has(id)) {
            issues.push({ code: 'DDN-ADR-DUPLICATE', message: 'This link is written twice; it is drawn and counted once', key: at });
            continue;
        }
        if (reaches(link.to, link.from)) {
            bad('This link closes a cycle of supersessions');
            continue;
        }
        pairs.add(id);
        next.set(link.from, [...(next.get(link.from) ?? []), link.to]);
        kept.push({ key: link.key ?? id, from: link.from, to: link.to, number: kept.length + 1 });
    }
    const old = new Set(kept.map(l => l.to));
    for (const r of records) {
        if (old.has(r.key) && r.status && r.status !== 'superseded')
            issues.push({ code: 'DDN-ADR-SUPERSEDE', message: `This record is superseded by a link but its status is ${r.status}, not superseded`, key: r.key });
        if (r.status === 'superseded' && !old.has(r.key))
            issues.push({ code: 'DDN-ADR-SUPERSEDE', message: 'The status is superseded but no link supersedes this record', key: r.key });
    }
    if (!records.length)
        issues.push({ code: 'DDN-ADR-EMPTY', message: 'No record is written' });
    if (!clean(log))
        issues.push({ code: 'DDN-ADR-LOG', message: 'No log name is written', incomplete: true });
    return { records, links: kept, issues };
}
/** "6 records: 3 accepted, 1 proposed" ("1 record"); a count of zero is left out and a record with another or no status is in the first number only. */
export function adrCaption(result) {
    const n = result.records.length, parts = ADR_CAPTION_ORDER.map(s => [s, result.records.filter(r => r.status === s).length]).filter(([, c]) => c).map(([s, c]) => `${c} ${s}`);
    return `${n} ${n === 1 ? 'record' : 'records'}${parts.length ? ': ' + parts.join(', ') : ''}`;
}
//# sourceMappingURL=adr.js.map