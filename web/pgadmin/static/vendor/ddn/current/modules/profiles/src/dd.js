/**
 * dd.diamond@1 (catalogue C023): the columns, the numbers, the counts and the checks of one Double Diamond record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: phases (containers with x_dd kind phase and a phase word), records (objects with x_dd kind research, problem, concept or evidence,
 * and an optional round, source and note) held by a phase, and arrows (sysml.trace connectors written from the earlier record to the record it led to, with an optional x_dd.why).
 * The four phases are always drawn in the fixed order discover, define, develop, deliver. The only derived values are the caption counts and the arrow numbers (the order written).
 * Nothing here says that a phase is ready or finished, and no order is enforced: an arrow may go forward, skip a phase or go back (iteration). The rules are in standard/codex/DD-RULES.md.
 */
export const DD_PHASES = ['discover', 'define', 'develop', 'deliver'];
export const DD_KINDS = ['research', 'problem', 'concept', 'evidence'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "7 records, 8 arrows, 2 rounds" ("1 record", "1 arrow", "1 round" when the number is 1). */
export const ddCaption = (records, arrows, rounds) => `${plural(records, 'record', 'records')}, ${plural(arrows, 'arrow', 'arrows')}, ${plural(rounds, 'round', 'rounds')}`;
/** The phase word with a capital letter, as drawn when the author wrote no title for it. */
export const ddPhaseName = (phase) => phase.charAt(0).toUpperCase() + phase.slice(1);
/** The kind word with a capital letter, as drawn on a card. */
export const ddKindName = (kind) => kind.charAt(0).toUpperCase() + kind.slice(1);
export function computeDd(phases, inputs, links) {
    const issues = [];
    const keys = new Set(inputs.map(n => n.key));
    const fixed = new Map();
    const extras = [];
    const holder = new Map();
    const taken = new Set();
    const columns = [];
    for (const phase of phases) {
        const kind = typeof phase.kind === 'string' ? phase.kind.trim() : phase.kind;
        if (kind === undefined || kind === null || kind === '')
            issues.push({ code: 'DDN-DD-KIND', message: 'This phase has no kind: write x_dd.kind phase', key: phase.key, incomplete: true });
        else if (kind !== 'phase')
            issues.push({ code: 'DDN-DD-KIND', message: 'The kind of a phase must be phase', key: phase.key, error: true });
        const mine = [];
        for (const member of phase.members) {
            if (!keys.has(member) || taken.has(member))
                continue;
            // (A member with two owners is refused when the file is opened, so this only guards the drawing.)
            taken.add(member);
            mine.push(member);
        }
        const word = clean(phase.phase), known = DD_PHASES.includes(word) ? word : undefined;
        if (!known) {
            issues.push(word ? { code: 'DDN-DD-PHASE', message: `The phase word "${word}" is not discover, define, develop or deliver: this phase is drawn after the four`, key: phase.key, error: true } : { code: 'DDN-DD-PHASE', message: 'This phase has no x_dd.phase: write discover, define, develop or deliver; it is drawn after the four', key: phase.key, incomplete: true });
            extras.push({ input: phase, role: 'unknown', records: mine });
            continue;
        }
        if (fixed.has(known)) {
            issues.push({ code: 'DDN-DD-PHASE', message: `The phase ${known} is written twice: the second one is drawn after the four`, key: phase.key, error: true });
            extras.push({ input: phase, role: 'repeat', records: mine });
            continue;
        }
        fixed.set(known, { input: phase, records: mine });
    }
    for (const word of DD_PHASES) {
        const found = fixed.get(word);
        columns.push({ phase: word, key: found?.input.key, title: found ? found.input.title : '', note: found ? clean(found.input.note) : '', role: 'fixed', written: !!found, records: found?.records ?? [] });
    }
    for (const extra of extras)
        columns.push({ phase: undefined, key: extra.input.key, title: extra.input.title, note: clean(extra.input.note), role: extra.role, written: true, records: extra.records });
    const loose = inputs.map(n => n.key).filter(k => !taken.has(k));
    if (loose.length)
        columns.push({ phase: undefined, key: undefined, title: '', note: '', role: 'loose', written: true, records: loose });
    columns.forEach((column, index) => { for (const k of column.records)
        holder.set(k, index); });
    const records = inputs.map((n, index) => ({ key: n.key, title: n.title, kind: clean(n.kind), round: clean(n.round), source: clean(n.source), note: clean(n.note), column: holder.get(n.key) ?? columns.length - 1, index }));
    for (const n of inputs) {
        const kind = clean(n.kind);
        if (!kind)
            issues.push({ code: 'DDN-DD-KIND', message: 'This record has no kind: write x_dd.kind research, problem, concept or evidence', key: n.key, incomplete: true });
        else if (!DD_KINDS.includes(kind))
            issues.push({ code: 'DDN-DD-KIND', message: 'The kind of a record must be research, problem, concept or evidence', key: n.key, error: true });
        if (!taken.has(n.key))
            issues.push({ code: 'DDN-DD-PHASE', message: 'This record is in no phase: put it inside one; it is drawn in a column marked No phase', key: n.key, error: true });
    }
    const deliver = fixed.get('deliver');
    if (deliver && deliver.records.length && !deliver.records.some(k => clean(inputs.find(n => n.key === k)?.kind) === 'evidence'))
        issues.push({ code: 'DDN-DD-EVIDENCE', message: 'The deliver phase has records but no evidence record: add what shows it worked', key: deliver.input.key });
    const seen = new Set(), kept = [];
    for (const link of links) {
        if (!keys.has(link.from) || !keys.has(link.to))
            continue;
        if (link.from === link.to) {
            issues.push({ code: 'DDN-DD-SELF', message: 'A record cannot lead to itself: this arrow is not drawn and not counted', key: link.key ?? link.from, error: true });
            continue;
        }
        const id = link.from + '\u0000' + link.to;
        if (seen.has(id)) {
            issues.push({ code: 'DDN-DD-DUPLICATE', message: 'This arrow is written twice; it is drawn and counted once', key: link.key ?? link.from });
            continue;
        }
        seen.add(id);
        kept.push({ key: link.key ?? id, from: link.from, to: link.to, why: clean(link.why), number: kept.length + 1 });
        if (!clean(link.why))
            issues.push({ code: 'DDN-DD-WHY', message: 'This arrow has no why text: say in words what led from one record to the other', key: link.key ?? link.from, incomplete: true });
    }
    const touched = new Set();
    for (const link of kept) {
        touched.add(link.from);
        touched.add(link.to);
    }
    if (inputs.length >= 2)
        for (const n of inputs)
            if (!touched.has(n.key))
                issues.push({ code: 'DDN-DD-ORPHAN', message: 'This record has no arrow in or out: connect it to another record or remove it', key: n.key });
    return { columns, records, links: kept, rounds: new Set(records.map(r => r.round).filter(Boolean)).size, issues };
}
//# sourceMappingURL=dd.js.map