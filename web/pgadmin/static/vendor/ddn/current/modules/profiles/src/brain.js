/**
 * brain.record@1 (catalogue C030): the blocks, the counts and the checks of one brainstorm record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a prompt (the question the group was asked), rounds (containers, optionally with x_brain.kind round) holding ideas (objects, optionally
 * with x_brain.kind idea, a contributor, a round label, a note and a status). The record is the output of a brainstorm drawn as a static diagram; nothing here runs or controls a session,
 * and nothing ranks, groups, scores or judges an idea. The only derived value is the caption "n ideas in r rounds (p parked)". The rules are in standard/codex/BRAIN-RULES.md.
 */
export const BRAIN_IDEA_KIND = 'idea';
export const BRAIN_ROUND_KIND = 'round';
/** The status words the profile knows; any other word is drawn as written, with a warning. */
export const BRAIN_STATUSES = ['kept', 'parked'];
/** The most ideas in one row of a block. */
export const BRAIN_PER_ROW = 4;
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "5 ideas in 2 rounds (1 parked)" ("1 idea", "1 round" when the number is 1). */
export const brainCaption = (ideas, rounds, parked) => `${plural(ideas, 'idea', 'ideas')} in ${plural(rounds, 'round', 'rounds')} (${parked} parked)`;
export function computeBrain(roundsIn, ideasIn, promptIn) {
    const issues = [];
    const prompt = clean(promptIn);
    if (!prompt)
        issues.push({ code: 'DDN-BRAIN-PROMPT', message: 'This record has no prompt: write the question the group was asked as the view option prompt', incomplete: true });
    const roundKeys = new Set(roundsIn.map(r => r.key)), ideaKeys = new Set(ideasIn.map(i => i.key)), byKey = new Map(ideasIn.map(i => [i.key, i]));
    // The kinds.
    for (const r of roundsIn) {
        const kind = clean(r.kind);
        if (kind && kind !== BRAIN_ROUND_KIND)
            issues.push({ code: 'DDN-BRAIN-KIND', message: `The kind of a round must be ${BRAIN_ROUND_KIND}, and "${kind}" is not`, key: r.key, error: true });
    }
    for (const i of ideasIn) {
        const kind = clean(i.kind);
        if (kind && kind !== BRAIN_IDEA_KIND)
            issues.push({ code: 'DDN-BRAIN-KIND', message: `The kind of an idea must be ${BRAIN_IDEA_KIND}, and "${kind}" is not`, key: i.key, error: true });
    }
    // The nesting: a round inside a round or inside an idea, an idea inside an idea.
    const nested = new Set();
    for (const r of roundsIn)
        for (const m of r.members)
            if (roundKeys.has(m) && !nested.has(m)) {
                nested.add(m);
                issues.push({ code: 'DDN-BRAIN-NEST', message: 'A round cannot be inside another round: it is drawn as a round of its own, after the others; write it at the top level', key: m, error: true });
            }
    for (const i of ideasIn)
        for (const m of i.members ?? []) {
            if (ideaKeys.has(m) && !nested.has(m)) {
                nested.add(m);
                issues.push({ code: 'DDN-BRAIN-NEST', message: 'An idea cannot be inside another idea: it is drawn after its holder; write it beside it', key: m, error: true });
            }
            else if (roundKeys.has(m) && !nested.has(m)) {
                nested.add(m);
                issues.push({ code: 'DDN-BRAIN-NEST', message: 'A round cannot be inside an idea: it is drawn as a round of its own; write it at the top level', key: m, error: true });
            }
        }
    // Which round holds which idea: the first round that lists it.
    const holder = new Map();
    for (const r of roundsIn)
        for (const m of r.members)
            if (ideaKeys.has(m) && !holder.has(m))
                holder.set(m, r.key);
    // The ideas nested in an idea follow it. An idea is placed once.
    const inIdea = new Set();
    for (const i of ideasIn)
        for (const m of i.members ?? [])
            if (ideaKeys.has(m) && !holder.has(m))
                inIdea.add(m);
    const placed = new Set();
    const toIdea = (input) => { const status = clean(input.status); return { key: input.key, text: clean(input.title), contributor: clean(input.contributor), note: clean(input.note), status, parked: status === 'parked' }; };
    const walk = (key, into) => {
        if (placed.has(key))
            return;
        const idea = byKey.get(key);
        if (!idea)
            return;
        placed.add(key);
        into.push(toIdea(idea));
        for (const m of idea.members ?? [])
            if (ideaKeys.has(m) && !holder.has(m))
                walk(m, into);
    };
    const blockOf = (round) => { const ideas = []; for (const m of round.members)
        if (ideaKeys.has(m) && holder.get(m) === round.key)
            walk(m, ideas); return { key: round.key, heading: clean(round.title), source: 'container', ideas }; };
    const containerBlocks = roundsIn.map(blockOf);
    // The ideas outside every round: the unlabelled block, and a block for each round text.
    const loose = [], plain = [], byText = new Map();
    for (const i of ideasIn) {
        if (holder.has(i.key) || inIdea.has(i.key) || placed.has(i.key))
            continue;
        const text = clean(i.round), into = text ? (byText.get(text) ?? (byText.set(text, []), byText.get(text))) : plain;
        walk(i.key, into);
    }
    // Anything left over (an idea nested in an idea that is itself in a cycle) is drawn in the unlabelled block.
    for (const i of ideasIn)
        if (!placed.has(i.key))
            walk(i.key, plain);
    if (plain.length)
        loose.push({ key: undefined, heading: '', source: 'unlabelled', ideas: plain });
    for (const [text, ideas] of byText)
        loose.push({ key: undefined, heading: text, source: 'text', ideas });
    const blocks = [...loose, ...containerBlocks];
    const all = blocks.flatMap(b => b.ideas);
    // The checks.
    for (const idea of all)
        if (idea.status && !BRAIN_STATUSES.includes(idea.status))
            issues.push({ code: 'DDN-BRAIN-STATUS', message: `The status "${idea.status}" is not kept or parked: it is drawn as written`, key: idea.key });
    if (!all.length)
        issues.push({ code: 'DDN-BRAIN-EMPTY', message: 'This record has no idea yet: add the ideas that were written' });
    for (const b of containerBlocks)
        if (!b.ideas.length && b.key)
            issues.push({ code: 'DDN-BRAIN-EMPTY', message: 'This round has no idea: put the ideas written in this round inside it', key: b.key });
    const seen = new Set();
    for (const idea of all) {
        const same = idea.text.toLowerCase();
        if (!same)
            continue;
        if (seen.has(same))
            issues.push({ code: 'DDN-BRAIN-DUPLICATE', message: 'This idea has the same text as an earlier idea (ignoring capitals)', key: idea.key });
        seen.add(same);
    }
    return { prompt, blocks, ideas: all.length, rounds: blocks.filter(b => b.source !== 'unlabelled').length, parked: all.filter(i => i.parked).length, issues };
}
//# sourceMappingURL=brain.js.map