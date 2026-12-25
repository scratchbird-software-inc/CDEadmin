/**
 * val.plan@1 (catalogue C098): the stakeholders, the scenarios, the criteria tallies, the matches and the checks of one validation plan, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: the view options val_plan, val_use and val_note, and the objects with x_val (kind, id, concern, stakeholders, criteria, met, observed, result, note). The plan only
 * writes down what the author wrote: it never certifies fitness for use, never decides that a scenario passed and a result is only the author's recorded word. The only derived values are the row numbers, the tally
 * "p of n" of each scenario, the matched stakeholder titles and the caption. The rules are in standard/codex/VAL-RULES.md.
 */
import { pmClean as clean, pmList, pmSame } from './pm.js';
export const VAL_KINDS = ['stakeholder', 'scenario'];
export const VAL_RESULTS = ['not run', 'passed', 'failed', 'inconclusive'];
export function computeVal(inputs, options) {
    const problems = [], plan = clean(options.plan), use = clean(options.use), stakeholders = [], others = [], mine = [], counts = VAL_RESULTS.map(() => 0);
    if (!plan)
        problems.push({ code: 'DDN-VAL-PLAN', message: 'No plan name is written (val_plan)', incomplete: true });
    if (!use)
        problems.push({ code: 'DDN-VAL-PLAN', message: 'No intended use is written (val_use)', incomplete: true });
    for (const s of inputs) {
        const k = clean(s.kind);
        if (k === 'stakeholder')
            stakeholders.push({ key: s.key, title: clean(s.title), concern: clean(s.concern) });
        else if (k === 'scenario')
            mine.push(s);
        else {
            problems.push({ code: 'DDN-VAL-KIND', message: k ? `The kind "${k}" is not one of stakeholder, scenario` : 'This element has no kind: write x_val.kind stakeholder or scenario', key: s.key, ...(k ? { error: true } : { incomplete: true }) });
            others.push({ key: s.key, title: clean(s.title), kind: k });
        }
    }
    const names = stakeholders.map(s => pmSame(s.title)), used = new Set(), seen = new Set();
    for (const s of stakeholders) {
        const id = pmSame(s.title);
        if (!id)
            continue;
        if (seen.has('s' + id))
            problems.push({ code: 'DDN-VAL-DUPLICATE', message: `Two stakeholders have the title "${s.title}"`, key: s.key });
        else
            seen.add('s' + id);
    }
    const scenarios = mine.map((s, i) => {
        const p = (code, message, extra = {}) => problems.push({ code, message, key: s.key, ...extra }), result = clean(s.result), id = clean(s.id), observed = clean(s.observed), list = pmList(s.stakeholders);
        const have = new Set(pmList(s.met).map(pmSame)), texts = pmList(s.criteria), wanted = new Set(texts.map(pmSame)), criteria = texts.map(text => ({ text, met: have.has(pmSame(text)) })), extras = pmList(s.met).filter(t => !wanted.has(pmSame(t)));
        const known = VAL_RESULTS.includes(result);
        if (result && !known)
            p('DDN-VAL-RESULT', `The result "${result}" is not one of ${VAL_RESULTS.join(', ')}`, { error: true });
        if (known)
            counts[VAL_RESULTS.indexOf(result)]++;
        if (!list.length)
            p('DDN-VAL-STAKEHOLDER', 'This scenario names no stakeholder');
        const who = list.map(t => { const at = names.indexOf(pmSame(t)); if (at < 0) {
            p('DDN-VAL-STAKEHOLDER', `The stakeholder "${t}" is not a stakeholder of this view`, { error: true });
            return t;
        } used.add(names[at]); return stakeholders[at].title; });
        for (const t of extras)
            p('DDN-VAL-MET', `The met item "${t}" matches no criteria item`);
        if (!criteria.length)
            p('DDN-VAL-CRITERIA', 'This scenario has no criteria');
        if (result === 'passed' && criteria.some(c => !c.met))
            p('DDN-VAL-PASSED', 'Passed with criteria outstanding');
        if (result === 'passed' && !observed)
            p('DDN-VAL-PASSED', 'Passed with no observation');
        if (id) {
            const k = pmSame(id);
            if (seen.has('c' + k))
                p('DDN-VAL-DUPLICATE', `The scenario id "${id}" is used twice`);
            else
                seen.add('c' + k);
        }
        return { key: s.key, number: i + 1, id, title: clean(s.title), who, criteria, extras, met: criteria.filter(c => c.met).length, observed, result, known, note: clean(s.note) };
    });
    for (const s of stakeholders)
        if (pmSame(s.title) && !used.has(pmSame(s.title)))
            problems.push({ code: 'DDN-VAL-UNUSED', message: `The stakeholder "${s.title}" is named by no scenario`, key: s.key });
    if (!scenarios.length)
        problems.push({ code: 'DDN-VAL-EMPTY', message: 'No scenario is written' });
    return { plan, use, stakeholders, scenarios, others, counts, problems };
}
/** "8 scenarios: not run 2, passed 3, failed 2, inconclusive 1; 4 stakeholders": one count for each result in the fixed order, written `name x`, zero counts left out ("1 scenario", "1 stakeholder"); a scenario with a missing or unknown result is in the first number only. */
export function valCaption(r) {
    const n = r.scenarios.length, s = r.stakeholders.length, parts = VAL_RESULTS.map((w, i) => r.counts[i] ? `${w} ${r.counts[i]}` : '').filter(Boolean);
    return `${n} ${n === 1 ? 'scenario' : 'scenarios'}${parts.length ? ': ' + parts.join(', ') : ''}; ${s} ${s === 1 ? 'stakeholder' : 'stakeholders'}`;
}
//# sourceMappingURL=val.js.map