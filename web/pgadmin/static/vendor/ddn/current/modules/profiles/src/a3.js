/**
 * a3.sheet@1 (catalogue C057): the placing, the checks and the figures of one A3 problem-solving sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: seven sections (a container each, with x_a3.section) and the entries written inside them (objects, each with
 * an optional x_a3.note, kind and owner, on an action a due date, and on a measure a baseline, a target and a unit). The only derived value is, in
 * Countermeasures and in Plan, how many actions have an owner. The rules are in standard/codex/A3-RULES.md. It records the team's thinking; it never
 * claims that the analysis found the true root cause.
 */
import { parseDay } from './flow-metrics.js';
/** The seven sections, in the order of the sheet: the first four in the left column, the last three in the right. */
export const A3_SECTIONS = ['background', 'current', 'target', 'analysis', 'countermeasures', 'plan', 'followup'];
export const A3_KINDS = ['fact', 'measure', 'action', 'evidence'];
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const known = (value) => A3_SECTIONS.includes(value);
const given = (value) => value !== undefined && value !== null && !(typeof value === 'string' && value.trim() === '');
/** A number as written by the author: a finite number (a text such as "12" is not one). */
export const a3Number = (value) => typeof value === 'number' && Number.isFinite(value) ? value : undefined;
/** The plain name of a section, as drawn. */
export function a3Name(section) {
    return { background: 'Background', current: 'Current condition', target: 'Target', analysis: 'Analysis', countermeasures: 'Countermeasures', plan: 'Plan', followup: 'Follow-up' }[section];
}
/** The one-line plain description under the name, as drawn. */
export function a3Description(section) {
    return { background: 'Why this matters', current: 'What is happening now', target: 'What we want to reach', analysis: 'Why it is happening', countermeasures: 'What we will change', plan: 'Who does what, and by when', followup: 'How we will check it worked' }[section];
}
/** "2 of 3 actions have an owner". */
export const a3OwnerText = (owned, actions) => `${owned} of ${actions} ${actions === 1 ? 'action has' : 'actions have'} an owner`;
/** The text of a measure entry: "12.5 -> 8 min", "Baseline 12.5 min" or "Target 8 min", with the unit after the numbers; '' when it has no number. */
export function a3MeasureText(entry) {
    const { baseline, target, unit } = entry;
    const text = baseline !== undefined && target !== undefined ? `${baseline} -> ${target}` : baseline !== undefined ? `Baseline ${baseline}` : target !== undefined ? `Target ${target}` : '';
    return text && unit ? `${text} ${unit}` : text;
}
/** Only these two sections count their actions in a line of their own. */
export const a3CountsActions = (section) => section === 'countermeasures' || section === 'plan';
export function computeA3(containers, entries) {
    const issues = [];
    const built = new Map();
    const placedIn = new Map(), inContainer = new Set(), claimed = new Map();
    const held = new Map(A3_SECTIONS.map(s => [s, []]));
    for (const container of containers) {
        const written = clean(container.section);
        let section;
        if (!written)
            issues.push({ code: 'DDN-A3-SECTION', message: 'A section needs x_a3.section: background, current, target, analysis, countermeasures, plan or followup', key: container.key, incomplete: true });
        else if (!known(written))
            issues.push({ code: 'DDN-A3-SECTION', message: `"${written}" is not an A3 section: use background, current, target, analysis, countermeasures, plan or followup`, key: container.key });
        else if (claimed.has(written)) {
            issues.push({ code: 'DDN-A3-SECTION', message: `Two containers are the ${written} section; their entries are drawn together in it`, key: container.key });
            section = written;
        }
        else {
            claimed.set(written, container);
            section = written;
        }
        for (const member of container.members) {
            const input = entries.find(e => e.key === member);
            if (!input)
                continue;
            if (inContainer.has(member)) {
                issues.push({ code: 'DDN-A3-SECTION', message: 'An entry can be in only one section', key: container.key });
                continue;
            }
            inContainer.add(member);
            const entry = buildEntry(input, issues);
            built.set(member, entry);
            if (section) {
                held.get(section).push(entry);
                placedIn.set(member, section);
            }
        }
    }
    const unplaced = [];
    for (const input of entries) {
        if (placedIn.has(input.key))
            continue;
        const entry = built.get(input.key) ?? buildEntry(input, issues);
        unplaced.push(entry);
        // An entry inside a container that could not be placed is already reported through that container.
        if (!inContainer.has(input.key))
            issues.push({ code: 'DDN-A3-SECTION', message: 'This entry is in no section; it is listed under the sheet', key: input.key, incomplete: true });
    }
    const sections = A3_SECTIONS.map(section => {
        const list = held.get(section), actions = list.filter(e => e.kind === 'action');
        return { section, entries: list, claimed: claimed.has(section), actions: actions.length, owned: actions.filter(e => e.owner).length };
    });
    const at = (s) => sections[A3_SECTIONS.indexOf(s)];
    for (const { section, entries: list } of sections)
        if (!list.length)
            issues.push({ code: 'DDN-A3-EMPTY', message: `The ${a3Name(section)} section has no entries`, ...(claimed.has(section) ? { key: claimed.get(section).key } : {}) });
    if (at('target').claimed && !at('target').entries.some(e => e.kind === 'measure' && e.target !== undefined))
        issues.push({ code: 'DDN-A3-TARGET', message: 'The Target section has no measure entry with a numeric target', key: claimed.get('target').key });
    if (at('countermeasures').entries.length && !at('analysis').entries.length)
        issues.push({ code: 'DDN-A3-ANALYSIS', message: 'Countermeasures are written but the Analysis section has no entries: countermeasures need some analysis behind them', key: claimed.get('countermeasures').key });
    for (const { entries: list } of sections)
        for (const e of list)
            if (e.kind === 'action' && !e.owner)
                issues.push({ code: 'DDN-A3-OWNER', message: `The action "${e.title}" has no owner`, key: e.key });
    for (const e of unplaced)
        if (e.kind === 'action' && !e.owner)
            issues.push({ code: 'DDN-A3-OWNER', message: `The action "${e.title}" has no owner`, key: e.key });
    return { sections, unplaced, issues };
}
function buildEntry(input, issues) {
    const written = clean(input.kind), kind = A3_KINDS.includes(written) ? written : '';
    const base = { key: input.key, title: input.title, note: clean(input.note), owner: clean(input.owner), kind };
    if (kind === 'action') {
        const due = clean(input.due);
        if (due && parseDay(due) === undefined)
            issues.push({ code: 'DDN-A3-DATE', message: `${input.title}: the due date "${due}" is not a date (use YYYY-MM-DD)`, key: input.key });
        return { ...base, due, unit: '' };
    }
    if (kind !== 'measure')
        return { ...base, due: '', unit: '' };
    const baseline = a3Number(input.baseline), target = a3Number(input.target);
    for (const [name, raw, value] of [['baseline', input.baseline, baseline], ['target', input.target, target]])
        if (given(raw) && value === undefined)
            issues.push({ code: 'DDN-A3-NUMBER', message: `${input.title}: the ${name} must be a number`, key: input.key });
    return { ...base, due: '', ...(baseline !== undefined ? { baseline } : {}), ...(target !== undefined ? { target } : {}), unit: clean(input.unit) };
}
//# sourceMappingURL=a3.js.map