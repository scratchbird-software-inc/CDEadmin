/** The two sides, in the order of the picture: driving at the left, restraining at the right. */
export const FORCE_SIDES = ['driving', 'restraining'];
/** The line weight of the arrow for each score; a force with no valid score is drawn with the weight of score 1. */
export const FORCE_WEIGHTS = { 1: 1.5, 2: 2.5, 3: 4, 4: 5.5, 5: 7 };
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const known = (value) => FORCE_SIDES.includes(value);
const given = (value) => value !== undefined && value !== null && !(typeof value === 'string' && value.trim() === '');
/** A score as written by the author: an integer from 1 to 5 (a text such as "3" is not one). */
export const forceScore = (value) => typeof value === 'number' && Number.isInteger(value) && value >= 1 && value <= 5 ? value : undefined;
/** The line weight of the arrow of a force. */
export const forceWeight = (score) => FORCE_WEIGHTS[score ?? 1];
/** The plain heading of a side, as drawn. */
export const forceName = (side) => side === 'driving' ? 'Driving forces' : 'Restraining forces';
/** "1 force", "3 forces". */
export const forceCountText = (count) => `${count} ${count === 1 ? 'force' : 'forces'}`;
export function computeForce(containers, entries, change, viewKey) {
    const issues = [];
    const built = new Map();
    const placedIn = new Map(), inContainer = new Set(), claimed = new Map();
    const held = new Map(FORCE_SIDES.map(s => [s, []]));
    for (const container of containers) {
        const written = clean(container.side);
        let side;
        if (!written)
            issues.push({ code: 'DDN-FORCE-SIDE', message: 'A side needs x_force.side: driving or restraining', key: container.key, incomplete: true });
        else if (!known(written))
            issues.push({ code: 'DDN-FORCE-SIDE', message: `"${written}" is not a side: use driving or restraining`, key: container.key });
        else if (claimed.has(written)) {
            issues.push({ code: 'DDN-FORCE-SIDE', message: `Two containers are the ${written} side; their forces are drawn together on it`, key: container.key });
            side = written;
        }
        else {
            claimed.set(written, container);
            side = written;
        }
        for (const member of container.members) {
            const input = entries.find(e => e.key === member);
            if (!input)
                continue;
            if (inContainer.has(member)) {
                issues.push({ code: 'DDN-FORCE-SIDE', message: 'A force can be on only one side', key: container.key });
                continue;
            }
            inContainer.add(member);
            const force = buildForce(input, issues);
            built.set(member, force);
            if (side) {
                held.get(side).push(force);
                placedIn.set(member, side);
            }
        }
    }
    const unplaced = [];
    for (const input of entries) {
        if (placedIn.has(input.key))
            continue;
        const force = built.get(input.key) ?? buildForce(input, issues);
        unplaced.push(force);
        // A force inside a container that could not be placed is already reported through that container.
        if (!inContainer.has(input.key))
            issues.push({ code: 'DDN-FORCE-SIDE', message: 'This force is on no side; it is listed under the picture', key: input.key, incomplete: true });
    }
    const sides = FORCE_SIDES.map(side => ({ side, forces: held.get(side), claimed: claimed.has(side) }));
    if (!clean(change))
        issues.push({ code: 'DDN-FORCE-CHANGE', message: 'The view has no change option: say which change is being considered', ...(viewKey ? { key: viewKey } : {}), incomplete: true });
    for (const { side, forces, claimed: has } of sides) {
        if (!forces.length)
            issues.push({ code: 'DDN-FORCE-EMPTY', message: `The ${side} side has no forces`, ...(has ? { key: claimed.get(side).key } : {}) });
        const scored = forces.filter(f => f.score !== undefined).length;
        if (scored > 0 && scored < forces.length)
            issues.push({ code: 'DDN-FORCE-MIXED', message: `On the ${side} side some forces have a score and some do not: an unscored force looks weaker`, ...(has ? { key: claimed.get(side).key } : {}) });
    }
    for (const f of [...sides.flatMap(s => s.forces), ...unplaced])
        if (!f.evidence)
            issues.push({ code: 'DDN-FORCE-EVIDENCE', message: `The force "${f.title}" has no evidence`, key: f.key });
    return { sides, unplaced, issues };
}
function buildForce(input, issues) {
    const score = forceScore(input.score);
    if (given(input.score) && score === undefined)
        issues.push({ code: 'DDN-FORCE-SCORE', message: `${input.title}: the score must be a whole number from 1 to 5`, key: input.key });
    return { key: input.key, title: input.title, note: clean(input.note), evidence: clean(input.evidence), ...(score !== undefined ? { score } : {}) };
}
//# sourceMappingURL=force.js.map