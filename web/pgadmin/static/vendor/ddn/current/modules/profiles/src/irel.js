/**
 * irel.diagram@1 (catalogue C038): the counts, the checks and the circle arithmetic of one interrelationship diagram, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: issues (objects with an optional x_irel.note) and influences (sysml.trace connectors written from the issue that
 * influences to the issue that is influenced, with an optional label and x_irel.note). The only derived values are the number of influences leaving and arriving
 * at each issue and the caption. The diagram never works out causes and never ranks, colours or marks an issue; the rules are in standard/codex/IREL-RULES.md.
 */
/** More issues than this is the warning DDN-IREL-LARGE. */
export const IREL_LARGE = 12;
const clean = (value) => typeof value === 'string' ? value.trim() : '';
/** "5 issues, 7 influences" ("1 issue, 1 influence"). */
export const irelCaption = (issues, influences) => `${issues} issue${issues === 1 ? '' : 's'}, ${influences} influence${influences === 1 ? '' : 's'}`;
export function computeIrel(inputs, links) {
    const issues = [];
    const keys = new Set(inputs.map(n => n.key));
    const seen = new Set(), kept = [];
    for (const link of links) {
        if (!keys.has(link.from) || !keys.has(link.to))
            continue;
        if (link.from === link.to) {
            issues.push({ code: 'DDN-IREL-SELF', message: 'An issue cannot influence itself: this influence is not drawn and not counted', key: link.key ?? link.from });
            continue;
        }
        const id = link.from + '\u0000' + link.to;
        if (seen.has(id)) {
            issues.push({ code: 'DDN-IREL-DUPLICATE', message: 'This influence is written twice; it is drawn and counted once', key: link.key ?? link.from });
            continue;
        }
        seen.add(id);
        kept.push(link);
    }
    const out = new Map(), arriving = new Map();
    for (const link of kept) {
        out.set(link.from, (out.get(link.from) ?? 0) + 1);
        arriving.set(link.to, (arriving.get(link.to) ?? 0) + 1);
    }
    const nodes = inputs.map((n, index) => ({ key: n.key, title: n.title, note: clean(n.note), out: out.get(n.key) ?? 0, in: arriving.get(n.key) ?? 0, index }));
    const result = kept.map(l => ({ from: l.from, to: l.to, label: clean(l.label), note: clean(l.note), opposite: seen.has(l.to + '\u0000' + l.from) }));
    if (inputs.length < 2)
        issues.push({ code: 'DDN-IREL-SMALL', message: 'An interrelationship diagram needs at least two issues', ...(inputs[0] ? { key: inputs[0].key } : {}) });
    if (inputs.length > IREL_LARGE)
        issues.push({ code: 'DDN-IREL-LARGE', message: `A circle of ${inputs.length} issues is hard to read; ${IREL_LARGE} or fewer read well`, key: inputs[IREL_LARGE].key });
    if (inputs.length >= 2)
        for (const n of nodes)
            if (!n.out && !n.in)
                issues.push({ code: 'DDN-IREL-ORPHAN', message: 'This issue has no influence at all: connect it to another issue or remove it', key: n.key });
    return { nodes, links: result, issues };
}
/** The circle: the radius from the number of issues n and the largest box (w by h): 0 for one issue, otherwise the larger of 120 and the radius at which two neighbouring boxes are a diagonal plus 40 apart, rounded up. */
export const irelRadius = (n, w, h) => n < 2 ? 0 : Math.max(120, Math.ceil((Math.hypot(w, h) + 40) / (2 * Math.sin(Math.PI / n))));
/** The centre of issue i of n on a circle of radius r round (cx, cy): the first at the top, then clockwise on the screen, each coordinate rounded to two decimals. */
export function irelCentre(i, n, r, cx, cy) {
    const a = -Math.PI / 2 + 2 * Math.PI * i / n, round = (v) => Math.round(v * 100) / 100;
    return { x: round(cx + r * Math.cos(a)), y: round(cy + r * Math.sin(a)) };
}
//# sourceMappingURL=irel.js.map