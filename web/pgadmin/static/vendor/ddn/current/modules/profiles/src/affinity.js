/**
 * affinity.record@1 (catalogue C031): the blocks, the numbers, the counts and the checks of one affinity grouping record, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: groups (containers, optionally with x_affinity.kind group and a note) holding notes (objects, optionally with x_affinity.kind note, also,
 * pin and contributor). The record is the grouping the author formed, drawn as a static diagram; nothing here runs a session, counts a pin as a vote, claims consensus, ranks or moves a note.
 * Every note keeps its original number (its position among all the notes in the order written). The derived values are only the count line of each group ("n notes", "+m also") and the
 * caption "g groups, n notes, p pins". The rules are in standard/codex/AFFINITY-RULES.md.
 */
export const AFFINITY_NOTE_KIND = 'note';
export const AFFINITY_GROUP_KIND = 'group';
/** The most group blocks in one row. */
export const AFFINITY_PER_ROW = 4;
/** The heading of the block that holds the notes written outside every group. */
export const AFFINITY_UNGROUPED = 'Ungrouped';
const clean = (value) => typeof value === 'string' ? value.trim() : '';
const same = (text) => text.trim().toLowerCase();
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 groups, 7 notes, 2 pins" ("1 group", "1 note", "1 pin" when the number is 1). */
export const affinityCaption = (groups, notes, pins) => `${plural(groups, 'group', 'groups')}, ${plural(notes, 'note', 'notes')}, ${plural(pins, 'pin', 'pins')}`;
/** "4 notes" or "4 notes (+2 also)": the count line of a block. */
export const affinityCount = (notes, also) => `${plural(notes, 'note', 'notes')}${also > 0 ? ` (+${also} also)` : ''}`;
/** The names of an also text: split at commas, trimmed, empty names dropped, a name once (ignoring case). */
export function affinityNames(value) {
    const seen = new Set(), names = [];
    for (const part of clean(value).split(',')) {
        const name = part.trim();
        if (name && !seen.has(same(name))) {
            seen.add(same(name));
            names.push(name);
        }
    }
    return names;
}
export function computeAffinity(groupsIn, notesIn) {
    const issues = [];
    const groupKeys = new Set(groupsIn.map(g => g.key)), noteKeys = new Set(notesIn.map(n => n.key)), byKey = new Map(notesIn.map(n => [n.key, n]));
    const numberOf = new Map(notesIn.map((n, i) => [n.key, i + 1]));
    // The kinds.
    for (const g of groupsIn) {
        const kind = clean(g.kind);
        if (kind && kind !== AFFINITY_GROUP_KIND)
            issues.push({ code: 'DDN-AFFINITY-KIND', message: `The kind of a group must be ${AFFINITY_GROUP_KIND}, and "${kind}" is not`, key: g.key, error: true });
    }
    for (const n of notesIn) {
        const kind = clean(n.kind);
        if (kind && kind !== AFFINITY_NOTE_KIND)
            issues.push({ code: 'DDN-AFFINITY-KIND', message: `The kind of a note must be ${AFFINITY_NOTE_KIND}, and "${kind}" is not`, key: n.key, error: true });
    }
    // The nesting: a group inside a group or inside a note, a note inside a note.
    const nested = new Set();
    for (const g of groupsIn)
        for (const m of g.members)
            if (groupKeys.has(m) && !nested.has(m)) {
                nested.add(m);
                issues.push({ code: 'DDN-AFFINITY-NEST', message: 'A group cannot be inside another group: it is drawn as a group of its own, after the others; write it at the top level', key: m, error: true });
            }
    for (const n of notesIn)
        for (const m of n.members ?? []) {
            if (noteKeys.has(m) && !nested.has(m)) {
                nested.add(m);
                issues.push({ code: 'DDN-AFFINITY-NEST', message: 'A note cannot be inside another note: it is drawn after its holder; write it beside it', key: m, error: true });
            }
            else if (groupKeys.has(m) && !nested.has(m)) {
                nested.add(m);
                issues.push({ code: 'DDN-AFFINITY-NEST', message: 'A group cannot be inside a note: it is drawn as a group of its own; write it at the top level', key: m, error: true });
            }
        }
    // Which group holds which note: the first group that lists it. The notes nested in a note follow it. A note is placed once.
    const holder = new Map();
    for (const g of groupsIn)
        for (const m of g.members)
            if (noteKeys.has(m) && !holder.has(m))
                holder.set(m, g.key);
    const inNote = new Set();
    for (const n of notesIn)
        for (const m of n.members ?? [])
            if (noteKeys.has(m) && !holder.has(m))
                inNote.add(m);
    const placed = new Set();
    const toNote = (input) => ({ key: input.key, number: numberOf.get(input.key), text: clean(input.title), contributor: clean(input.contributor), pin: clean(input.pin), also: affinityNames(input.also) });
    const walk = (key, into) => {
        if (placed.has(key))
            return;
        const note = byKey.get(key);
        if (!note)
            return;
        placed.add(key);
        into.push(toNote(note));
        for (const m of note.members ?? [])
            if (noteKeys.has(m) && !holder.has(m))
                walk(m, into);
    };
    const groupBlocks = groupsIn.map(g => { const notes = []; for (const m of g.members)
        if (noteKeys.has(m) && holder.get(m) === g.key)
            walk(m, notes); return { key: g.key, heading: clean(g.title), notes, remark: clean(g.note) }; });
    // The notes outside every group, in the order written; a note left over (nested in a note that is itself in a cycle) is drawn here too.
    const loose = [];
    for (const n of notesIn)
        if (!holder.has(n.key) && !inNote.has(n.key) && !placed.has(n.key))
            walk(n.key, loose);
    for (const n of notesIn)
        if (!placed.has(n.key))
            walk(n.key, loose);
    // The also names: matched against the group titles ignoring case (the first group with the title); a name that matches nothing is a warning, the note's own group an error.
    const firstWithTitle = new Map();
    groupBlocks.forEach((b, i) => { const t = same(b.heading); if (t && !firstWithTitle.has(t))
        firstWithTitle.set(t, i); });
    const alsoCounts = new Array(groupBlocks.length).fill(0);
    const checkAlso = (note, own) => {
        for (const name of note.also) {
            const at = firstWithTitle.get(same(name));
            if (at === undefined) {
                issues.push({ code: 'DDN-AFFINITY-ALSO', message: `The also name "${name}" matches no group: write the title of a group`, key: note.key });
                continue;
            }
            if (own !== undefined && same(groupBlocks[own].heading) === same(name)) {
                issues.push({ code: 'DDN-AFFINITY-ALSO', message: `The also name "${name}" is the group this note is already in: name another group`, key: note.key, error: true });
                continue;
            }
            alsoCounts[at]++;
        }
    };
    groupBlocks.forEach((b, i) => b.notes.forEach(n => checkAlso(n, i)));
    loose.forEach(n => checkAlso(n, undefined));
    const blocks = groupBlocks.map((b, i) => ({ key: b.key, heading: b.heading, source: 'group', remark: b.remark, notes: b.notes, alsoCount: alsoCounts[i] }));
    if (loose.length)
        blocks.push({ key: undefined, heading: AFFINITY_UNGROUPED, source: 'ungrouped', remark: '', notes: loose, alsoCount: 0 });
    const all = blocks.flatMap(b => b.notes);
    // The other checks.
    const titles = new Set();
    for (const b of groupBlocks) {
        const t = same(b.heading);
        if (!t)
            continue;
        if (titles.has(t))
            issues.push({ code: 'DDN-AFFINITY-DUPLICATE', message: 'This group has the same title as an earlier group (ignoring capitals)', key: b.key });
        titles.add(t);
    }
    for (const b of groupBlocks) {
        const seen = new Set();
        for (const n of b.notes) {
            const t = same(n.text);
            if (!t)
                continue;
            if (seen.has(t))
                issues.push({ code: 'DDN-AFFINITY-DUPLICATE', message: 'This note has the same text as an earlier note in the same group (ignoring capitals)', key: n.key });
            seen.add(t);
        }
    }
    if (!all.length)
        issues.push({ code: 'DDN-AFFINITY-EMPTY', message: 'This record has no note yet: add the notes that were written' });
    for (const b of groupBlocks)
        if (!b.notes.length)
            issues.push({ code: 'DDN-AFFINITY-EMPTY', message: 'This group has no note: put the notes written for this group inside it', key: b.key });
    for (const n of loose)
        issues.push({ code: 'DDN-AFFINITY-UNGROUPED', message: 'This note is in no group: write it inside a group', key: n.key, incomplete: true });
    return { blocks, groups: groupBlocks.length, notes: all.length, pins: all.filter(n => n.pin).length, issues };
}
//# sourceMappingURL=affinity.js.map