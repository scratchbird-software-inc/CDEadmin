/**
 * pdca.cycle@1 (catalogue C059): the placing, the checks and the figures of one turn of a PDCA or PDSA cycle, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: four stages (a container each, with x_pdca.stage), the entries written inside them (objects, each with
 * an optional x_pdca.note, and in the Check stage a measure, a target, an observed value and a direction, in the Act stage a decision). The only derived
 * value is met or not met for a Check entry that has both numbers. The rules are in standard/codex/PDCA-RULES.md.
 */
/** The four stages, in the order of the loop: Plan, Do, Check (Study), Act. */
export const PDCA_STAGES = ['plan', 'do', 'check', 'act'];
export const PDCA_DECISIONS = ['adopt', 'adapt', 'abandon'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const known = (value) => PDCA_STAGES.includes(value);
const given = (value) => value !== undefined && value !== null && !(typeof value === 'string' && value.trim() === '');
/** A number as written by the author: a finite number (a text such as "80" is not one). */
export const pdcaNumber = (value) => typeof value === 'number' && Number.isFinite(value) ? value : undefined;
/** The stage titles: the third is Check, or Study in a PDSA cycle. */
export function pdcaStageTitle(stage, variant) { return stage === 'plan' ? 'Plan' : stage === 'do' ? 'Do' : stage === 'check' ? (variant === 'pdsa' ? 'Study' : 'Check') : 'Act'; }
/** The mark of a Check entry: observed against target in the direction that is better. */
export function pdcaVerdict(target, observed, direction) { return (direction === 'lower' ? observed <= target : observed >= target) ? 'met' : 'not met'; }
/** A number as the drawing writes it: the shortest decimal that reads back as the same number, no thousands separators. */
export const pdcaFigure = (value) => String(value);
export function computePdca(containers, entries) {
    const issues = [];
    const built = new Map();
    const placedIn = new Map(), inContainer = new Set(), claimed = new Map();
    const held = new Map(PDCA_STAGES.map(s => [s, []]));
    for (const container of containers) {
        const written = clean(container.stage);
        let stage;
        if (!written)
            issues.push({ code: 'DDN-PDCA-STAGE', message: 'A stage needs x_pdca.stage: plan, do, check or act', key: container.key, incomplete: true });
        else if (!known(written))
            issues.push({ code: 'DDN-PDCA-STAGE', message: `"${written}" is not a PDCA stage: use plan, do, check or act`, key: container.key });
        else if (claimed.has(written)) {
            issues.push({ code: 'DDN-PDCA-STAGE', message: `Two containers are the ${written} stage; their entries are drawn together in it`, key: container.key });
            stage = written;
        }
        else {
            claimed.set(written, container.key);
            stage = written;
        }
        for (const member of container.members) {
            const input = entries.find(e => e.key === member);
            if (!input)
                continue;
            if (inContainer.has(member)) {
                issues.push({ code: 'DDN-PDCA-STAGE', message: 'An entry can be in only one stage', key: container.key });
                continue;
            }
            inContainer.add(member);
            const entry = buildEntry(input, stage, issues);
            built.set(member, entry);
            if (stage) {
                held.get(stage).push(entry);
                placedIn.set(member, stage);
            }
        }
    }
    const unplaced = [];
    for (const input of entries) {
        if (placedIn.has(input.key))
            continue;
        const entry = built.get(input.key) ?? buildEntry(input, undefined, issues);
        unplaced.push(entry);
        // An entry inside a container that could not be placed is already reported through that container.
        if (!inContainer.has(input.key))
            issues.push({ code: 'DDN-PDCA-STAGE', message: 'This entry is in no stage; it is listed under the picture', key: input.key, incomplete: true });
    }
    const stages = PDCA_STAGES.map(stage => ({ stage, entries: held.get(stage) }));
    for (const { stage, entries: list } of stages)
        if (!list.length)
            issues.push({ code: 'DDN-PDCA-EMPTY', message: `The ${stage} stage has no entries`, ...(claimed.has(stage) ? { key: claimed.get(stage) } : {}) });
    return { stages, unplaced, issues };
}
function buildEntry(input, stage, issues) {
    const direction = clean(input.direction) === 'lower' ? 'lower' : 'higher';
    const base = { key: input.key, title: input.title, note: clean(input.note), direction };
    if (stage === 'check') {
        const target = pdcaNumber(input.target), observed = pdcaNumber(input.observed);
        for (const [name, raw, value] of [['target', input.target, target], ['observed', input.observed, observed]])
            if (given(raw) && value === undefined)
                issues.push({ code: 'DDN-PDCA-NUMBER', message: `${input.title}: the ${name} must be a number`, key: input.key });
        if ((given(input.target) && !given(input.observed)) || (!given(input.target) && given(input.observed)))
            issues.push({ code: 'DDN-PDCA-MEASURE', message: `${input.title}: a target and an observed value go together; the mark met or not met needs both`, key: input.key });
        return { ...base, measure: clean(input.measure), ...(target !== undefined ? { target } : {}), ...(observed !== undefined ? { observed } : {}), ...(target !== undefined && observed !== undefined ? { verdict: pdcaVerdict(target, observed, direction) } : {}), decision: '' };
    }
    if (stage === 'act') {
        const decision = clean(input.decision);
        if (decision && !PDCA_DECISIONS.includes(decision))
            issues.push({ code: 'DDN-PDCA-DECISION', message: `${input.title}: the decision "${decision}" is not adopt, adapt or abandon`, key: input.key });
        return { ...base, measure: '', decision };
    }
    return { ...base, measure: '', decision: '' };
}
//# sourceMappingURL=pdca.js.map