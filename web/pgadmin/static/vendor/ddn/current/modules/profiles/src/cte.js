/**
 * cte.map@1 (catalogue C107): the controls, the evidence items, the mappings, the counts and the checks of one control-to-evidence map, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option cte_map and the objects with x_cte (kind, id, version, scope, owner, review, date, source, note) and the mappings (sysml.trace connectors
 * written from a control to the evidence item that is offered for it, with an optional x_cte.coverage text). The map only writes down what was written: it never certifies compliance, never says that evidence is
 * sufficient, never treats one mapping as proof that two controls or frameworks are equivalent and never evaluates the evidence. The only derived values are the mapping numbers and the caption. The rules are in
 * standard/codex/CTE-RULES.md.
 */
export const CTE_REVIEWS = ['draft', 'in review', 'reviewed', 'rejected'];
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export const cteSame = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
/** The short name of a card in the numbered list: its id when one is written, else its title. */
export const cteName = (item) => item.id || item.title;
/** `known` holds the keys of every element of the view, so that a mapping to a note can be told from a mapping to nothing. */
export function computeCte(inputs, links, map, known = new Set()) {
    const issues = [], controls = [], evidence = [], counts = { draft: 0, 'in review': 0, reviewed: 0, rejected: 0 };
    if (!clean(map))
        issues.push({ code: 'DDN-CTE-MAP', message: 'No map name is written (cte_map)', incomplete: true });
    for (const s of inputs) {
        const kind = clean(s.kind), item = { key: s.key, title: clean(s.title), id: clean(s.id), version: clean(s.version), owner: clean(s.owner), note: clean(s.note) };
        if (kind === 'evidence') {
            evidence.push({ ...item, date: clean(s.date), source: clean(s.source) });
            continue;
        }
        if (kind && kind !== 'control')
            issues.push({ code: 'DDN-CTE-KIND', message: 'The kind of an object must be control or evidence', key: s.key, error: true });
        const review = clean(s.review), ok = CTE_REVIEWS.includes(review);
        if (review && !ok)
            issues.push({ code: 'DDN-CTE-REVIEW', message: `The review word "${review}" is not one of draft, in review, reviewed, rejected`, key: s.key, error: true });
        if (ok)
            counts[review]++;
        controls.push({ ...item, scope: clean(s.scope), review, known: ok });
    }
    for (const [list, what] of [[controls, 'controls'], [evidence, 'evidence items']]) {
        const seen = new Set();
        for (const x of list) {
            const id = cteSame(x.id);
            if (!id)
                continue;
            if (seen.has(id))
                issues.push({ code: 'DDN-CTE-DUPLICATE', message: `Two ${what} have the same id: ${x.id}`, key: x.key });
            else
                seen.add(id);
        }
    }
    const isControl = new Set(controls.map(c => c.key)), isEvidence = new Set(evidence.map(e => e.key)), seen = new Set(), kept = [];
    for (const link of links) {
        const at = link.key ?? link.from, mine = isControl.has(link.from) || isEvidence.has(link.from), yours = isControl.has(link.to) || isEvidence.has(link.to);
        if (!mine || !yours) {
            if (known.has(link.from) && known.has(link.to))
                issues.push({ code: 'DDN-CTE-LINK', message: 'A mapping must join a control to an evidence item: this mapping is not drawn and not counted', key: at, error: true });
            continue;
        }
        if (link.from === link.to) {
            issues.push({ code: 'DDN-CTE-LINK', message: 'An element cannot be mapped to itself: this mapping is not drawn and not counted', key: at, error: true });
            continue;
        }
        if (!isControl.has(link.from) || !isEvidence.has(link.to)) {
            issues.push({ code: 'DDN-CTE-LINK', message: 'A mapping must go from a control to an evidence item: this mapping is not drawn and not counted', key: at, error: true });
            continue;
        }
        const id = link.from + '\u0000' + link.to;
        if (seen.has(id)) {
            issues.push({ code: 'DDN-CTE-DUPLICATE', message: 'This mapping is written twice; it is drawn and counted once', key: at });
            continue;
        }
        seen.add(id);
        kept.push({ key: link.key ?? id, from: link.from, to: link.to, number: kept.length + 1, coverage: clean(link.coverage) });
    }
    const mapped = new Set(kept.map(l => l.from)), used = new Set(kept.map(l => l.to));
    for (const c of controls)
        if (!mapped.has(c.key)) {
            issues.push({ code: 'DDN-CTE-UNMAPPED', message: 'Control without evidence: no evidence item is mapped to this control', key: c.key });
            if (c.review === 'reviewed')
                issues.push({ code: 'DDN-CTE-REVIEWED', message: 'Reviewed without evidence: this control has the review word reviewed and no evidence item', key: c.key });
        }
    for (const e of evidence)
        if (!used.has(e.key))
            issues.push({ code: 'DDN-CTE-UNUSED', message: 'This evidence item is mapped to no control', key: e.key });
    if (!controls.length)
        issues.push({ code: 'DDN-CTE-EMPTY', message: 'No control is written' });
    return { controls, evidence, links: kept, counts, issues };
}
/** "6 controls, 7 evidence items, 9 mappings; 1 reviewed, 2 in review, 2 draft, 1 rejected": zero review counts are left out and the review part when no control has a review word; "1 control", "1 evidence item", "1 mapping". */
export function cteCaption(result) {
    const c = result.controls.length, e = result.evidence.length, m = result.links.length, parts = ['reviewed', 'in review', 'draft', 'rejected'].filter(w => result.counts[w]).map(w => `${result.counts[w]} ${w}`);
    return `${c} ${c === 1 ? 'control' : 'controls'}, ${e} ${e === 1 ? 'evidence item' : 'evidence items'}, ${m} ${m === 1 ? 'mapping' : 'mappings'}${parts.length ? '; ' + parts.join(', ') : ''}`;
}
//# sourceMappingURL=cte.js.map