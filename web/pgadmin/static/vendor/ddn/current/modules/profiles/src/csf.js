/**
 * csf.profile@1 (catalogue C105): the levels, the rows, the gap words, the counts and the checks of one current and target profile, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view option csf_levels (the state names from lowest to highest, separated by semicolons) and the outcomes (objects with x_csf: kind, outcome, function,
 * category, current, target, evidence, action, note). The profile records what was written: it never certifies anything, scores or rates maturity, says that a profile is complete, or supplies or checks the
 * outcome catalogue of any framework. The only derived values are the gap word of each row and the caption "n outcomes: b below target, a at target, o above target (u unset)". The rules are in standard/codex/CSF-RULES.md.
 */
export const CSF_KIND = 'outcome';
const clean = (value) => typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : '';
/** Two texts are the same when they are equal ignoring capital letters, spaces at both ends and repeated spaces. */
export const csfSame = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
/** The level names: split at every semicolon, each trimmed, empty names dropped. */
export function csfLevels(value) { return typeof value === 'string' ? value.split(';').map(s => s.trim()).filter(Boolean) : []; }
export function computeCsf(inputs, profile, levelsText) {
    const issues = [], levels = csfLevels(levelsText), names = levels.map(csfSame);
    if (!clean(profile))
        issues.push({ code: 'DDN-CSF-PROFILE', message: 'No profile name is written', incomplete: true });
    if (!levels.length)
        issues.push({ code: 'DDN-CSF-LEVELS', message: 'No levels are written (csf_levels): no state can be read', incomplete: true });
    else if (new Set(names).size < 2)
        issues.push({ code: 'DDN-CSF-LEVELS', message: 'csf_levels needs at least two different names', error: true });
    else if (new Set(names).size < names.length)
        issues.push({ code: 'DDN-CSF-LEVELS', message: 'csf_levels names a level twice: the first one is used', error: true });
    const seen = new Map(), rows = [];
    let below = 0, at = 0, above = 0, unset = 0, last = '', first = true;
    for (const s of inputs) {
        const kind = typeof s.kind === 'string' ? s.kind.trim() : s.kind;
        if (kind !== undefined && kind !== null && kind !== '' && kind !== CSF_KIND)
            issues.push({ code: 'DDN-CSF-KIND', message: 'The kind of an outcome must be outcome', key: s.key, error: true });
        const current = clean(s.current), target = clean(s.target), at_ = (t) => levels.length && t ? names.indexOf(csfSame(t)) : -1;
        const cl = at_(current), tl = at_(target);
        for (const [word, text, level] of [['current', current, cl], ['target', target, tl]]) {
            if (!text)
                issues.push({ code: 'DDN-CSF-STATE', message: `The ${word} state is missing`, key: s.key, incomplete: true });
            else if (levels.length && level < 0)
                issues.push({ code: 'DDN-CSF-STATE', message: `The ${word} state "${text}" is not one of the levels`, key: s.key, error: true });
        }
        const gap = cl < 0 || tl < 0 ? '' : cl < tl ? 'below target' : cl > tl ? 'above target' : 'at target';
        if (gap === 'below target')
            below++;
        else if (gap === 'at target')
            at++;
        else if (gap === 'above target')
            above++;
        else
            unset++;
        const outcome = clean(s.outcome), fn = clean(s.function), evidence = clean(s.evidence), action = clean(s.action);
        if (cl > 0 && !evidence)
            issues.push({ code: 'DDN-CSF-EVIDENCE', message: 'A state is claimed without evidence', key: s.key });
        if (gap === 'below target' && !action)
            issues.push({ code: 'DDN-CSF-ACTION', message: 'This outcome is below target and has no improvement action', key: s.key });
        if (outcome) {
            const id = csfSame(outcome);
            if (seen.has(id))
                issues.push({ code: 'DDN-CSF-DUPLICATE', message: `The outcome identifier ${outcome} is used twice`, key: s.key });
            else
                seen.set(id, s.key);
        }
        const f = csfSame(fn), heading = f ? (f !== last || first ? 'function' : 'none') : last ? 'no-function' : 'none';
        last = f;
        first = false;
        rows.push({ key: s.key, title: s.title, outcome, function: fn, category: clean(s.category), note: clean(s.note), evidence, action, current, target, currentLevel: cl, targetLevel: tl, gap, heading });
    }
    if (!rows.length)
        issues.push({ code: 'DDN-CSF-EMPTY', message: 'No outcome is written' });
    return { levels, rows, below, at, above, unset, issues };
}
/** "12 outcomes: 5 below target, 4 at target, 2 above target (1 unset)": zero counts are left out ("1 outcome"). */
export function csfCaption(result) {
    const n = result.rows.length, parts = [[result.below, 'below target'], [result.at, 'at target'], [result.above, 'above target']].filter(([c]) => c).map(([c, w]) => `${c} ${w}`);
    return `${n} ${n === 1 ? 'outcome' : 'outcomes'}${parts.length ? ': ' + parts.join(', ') : ''}${result.unset ? ` (${result.unset} unset)` : ''}`;
}
//# sourceMappingURL=csf.js.map