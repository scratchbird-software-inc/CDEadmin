/**
 * ngt.record@1 (catalogue C032): the lists, the sums and the checks of one nominal group technique record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: a question, a ranking_scale text and a participants text (view options), private lists (containers, optionally with x_ngt.kind private, the title
 * being the participant) and ideas (objects, optionally with x_ngt.kind idea, by, clarification and ranks). The record is the RESULT of a nominal group session drawn as a static diagram;
 * nothing here runs a session, interprets the scale, orders or ranks the ideas, declares a winner or claims consensus. The only derived values are the total of each idea (the plain sum of
 * the numbers the participants wrote) and the caption "p participants, i ideas, r ranked". The rules are in standard/codex/NGT-RULES.md.
 */
export const NGT_IDEA_KIND = 'idea';
export const NGT_PRIVATE_KIND = 'private';
const clean = (value) => typeof value === 'string' ? value.trim() : '';
export const same = (text) => text.trim().toLowerCase().replace(/\s+/g, ' ');
const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;
/** Parses a ranks text "Name:number, Name:number": split at commas, each part split at its last colon, the name before it and the number after it. A part that is not of that form, or whose number is not finite, is counted in `bad` and left out. */
export function ngtParseRanks(value) {
    const text = clean(value), ranks = [];
    let bad = 0;
    if (text)
        for (const raw of text.split(',')) {
            const part = raw.trim(), colon = part.lastIndexOf(':'), name = part.slice(0, colon).trim(), number = part.slice(colon + 1).trim();
            if (colon > 0 && name && NUMBER.test(number) && Number.isFinite(Number(number)))
                ranks.push({ name, value: Number(number) });
            else
                bad++;
        }
    return { ranks, bad };
}
export function computeNgt(privatesIn, ideasIn, questionIn, scaleIn) {
    const issues = [];
    const question = clean(questionIn), scale = clean(scaleIn);
    const lists = new Set(privatesIn.map(p => p.key)), ideaKeys = new Set(ideasIn.map(i => i.key)), byKey = new Map(ideasIn.map(i => [i.key, i]));
    const add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    for (const p of privatesIn) {
        const kind = clean(p.kind);
        if (kind && kind !== NGT_PRIVATE_KIND)
            add('DDN-NGT-KIND', 'The kind of a list must be private', p.key, true);
    }
    for (const i of ideasIn) {
        const kind = clean(i.kind);
        if (kind && kind !== NGT_IDEA_KIND)
            add('DDN-NGT-KIND', 'The kind of an idea must be idea', i.key, true);
    }
    // The nesting: a list inside a list, a list or an idea inside an idea. The inner one is drawn as if it stood beside the outer one.
    const nested = new Set(), flag = (m, message) => { if (!nested.has(m)) {
        nested.add(m);
        add('DDN-NGT-NEST', message, m, true);
    } };
    for (const p of privatesIn)
        for (const m of p.members)
            if (lists.has(m))
                flag(m, 'A list cannot be inside a list');
    for (const i of ideasIn)
        for (const m of i.members ?? [])
            if (lists.has(m) || ideaKeys.has(m))
                flag(m, 'Nothing can be inside an idea');
    // The first list that lists an idea holds it; the ideas no list holds are the combined list, in the order written.
    const holder = new Map();
    for (const p of privatesIn)
        for (const m of p.members)
            if (ideaKeys.has(m) && !holder.has(m))
                holder.set(m, p.key);
    const privates = privatesIn.map(p => ({ key: p.key, heading: clean(p.title), ideas: p.members.filter(m => holder.get(m) === p.key).map(m => { const i = byKey.get(m); return { key: m, text: clean(i.title), by: clean(i.by), clarification: clean(i.clarification), ranks: clean(i.ranks) }; }) }));
    const participants = [], seenNames = new Set();
    const ideas = ideasIn.filter(i => !holder.has(i.key)).map((i, n) => {
        const { ranks, bad } = ngtParseRanks(i.ranks), names = new Set();
        if (bad)
            add('DDN-NGT-RANKS', 'Ranks must read Name:number with a finite number', i.key, true);
        for (const r of ranks) {
            const k = same(r.name);
            if (names.has(k))
                add('DDN-NGT-RANKS', `${r.name} is named twice: both numbers are drawn and added`, i.key);
            names.add(k);
            if (!seenNames.has(k)) {
                seenNames.add(k);
                participants.push(r.name);
            }
        }
        return { key: i.key, number: n + 1, text: clean(i.title), by: clean(i.by), clarification: clean(i.clarification), ranks, total: ranks.length ? ranks.reduce((sum, r) => sum + r.value, 0) : undefined };
    });
    for (const name of participants) {
        const k = same(name), ranked = ideas.filter(i => i.ranks.some(r => same(r.name) === k)).length;
        if (ranked < ideas.length)
            add('DDN-NGT-PARTICIPANT', `${name} ranked only ${ranked} of ${ideas.length} ideas`);
    }
    if (privatesIn.length) {
        const written = new Set(privates.flatMap(p => p.ideas.map(i => same(i.text))));
        for (const i of ideas)
            if (!written.has(same(i.text)))
                add('DDN-NGT-PRIVATE', 'This idea is in no private list', i.key);
    }
    if (!ideas.length)
        add('DDN-NGT-EMPTY', 'No idea in the combined list');
    if (!question)
        add('DDN-NGT-QUESTION', 'No question is written', undefined, false, true);
    if (!scale && ideas.some(i => clean(byKey.get(i.key)?.ranks)))
        add('DDN-NGT-SCALE', 'Ranks are written but no ranking_scale', undefined, false, true);
    return { privates, ideas, participants, issues };
}
// The words and numbers the renderer draws.
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 participants, 5 ideas, 4 ranked" ("1 participant", "1 idea" when the number is 1; ranked is always "ranked"). */
export const ngtCaption = (people, ideas, ranked) => `${plural(people, 'participant', 'participants')}, ${plural(ideas, 'idea', 'ideas')}, ${ranked} ranked`;
/** "3 ideas": the count line of a private list. */
export const ngtCount = (ideas) => plural(ideas, 'idea', 'ideas');
/** p: the distinct names (ignoring case) of the private lists and of the ranks. */
export const ngtPeople = (result) => new Set([...result.privates.map(p => same(p.heading)).filter(Boolean), ...result.participants.map(same)]).size;
/** A number as drawn: rounded to 4 decimals, trailing zeros and a bare point trimmed ("3", "2.5", "0.3333"); never "-0". */
export function ngtNumber(value) {
    let text = value.toFixed(4);
    if (text.includes('.'))
        text = text.replace(/0+$/, '').replace(/\.$/, '');
    return text === '-0' ? '0' : text;
}
//# sourceMappingURL=ngt.js.map