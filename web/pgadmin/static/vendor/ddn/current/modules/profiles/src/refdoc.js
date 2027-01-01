/**
 * doc.reference@1 (catalogue C125): the sections, the entries, the selection and the checks of one reference sheet, shared by the verifier and the renderer.
 * Everything comes from what the author wrote or pasted: sections (containers, in the order written), entries (objects inside a section: a name, a type word, a definition and the optional default, constraint and since),
 * and two view options: `include` (the names of the entries to show, separated by `;`) and `order` (`authored` or `alphabetical`).
 * Nothing is read from a schema, a program or a database; the only derived values are counts (entries for each section, entries with no definition, entries that repeat a name of their section) and the selection.
 * Nothing says that an entry is right, complete or current. The rules are in standard/codex/DOC-REFERENCE-RULES.md.
 */
export const REFDOC_ORDERS = ['authored', 'alphabetical'];
/** The most entries one view reads; the entries after that (in the order written, section by section) are listed under the picture and not drawn. */
export const REFDOC_LIMIT = 120;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
export const refdocFold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "3 sections, 11 entries, order authored"; with a selection "3 sections, 4 of 11 entries selected, order alphabetical". */
export const refdocCaption = (sections, shown, read, selected, order) => `${plural(sections, 'section', 'sections')}, ${selected ? `${shown} of ${read} entries selected` : plural(read, 'entry', 'entries')}, order ${order}`;
export function computeRefdoc(sectionsIn, entriesIn, options = {}) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [];
    const sectionKeys = new Set(sectionsIn.map(s => s.key)), entryKeys = new Set(entriesIn.map(o => o.key));
    for (const s of sectionsIn) {
        const kind = text(s.kind);
        if (kind && kind !== 'section')
            add('SBN-REFDOC-SECTION', 'A section kind must be section', s.key, true);
    }
    // The nesting: a section inside a section, an entry inside an entry (errors, flagged once). The first section that lists an entry holds it.
    const flagged = new Set(), flag = (k, message) => { if (!flagged.has(k)) {
        flagged.add(k);
        add('SBN-REFDOC-OUTSIDE', message, k, true);
    } };
    for (const s of sectionsIn)
        for (const m of s.members)
            if (sectionKeys.has(m))
                flag(m, 'No section inside a section');
    for (const o of entriesIn)
        for (const m of o.members ?? [])
            if (sectionKeys.has(m) || entryKeys.has(m))
                flag(m, 'No entry inside an entry');
    const holder = new Map();
    for (const s of sectionsIn)
        for (const m of s.members)
            if (entryKeys.has(m) && !holder.has(m))
                holder.set(m, s.key);
    // Which objects are read as entries: those held by a section whose kind is entry (or not written: a missing kind is a draft warning and a review error, and the object is still read as an entry).
    const read = new Set();
    for (const o of entriesIn) {
        const kind = text(o.kind), name = text(o.title) || 'Untitled';
        if (holder.has(o.key)) {
            if (kind === 'entry')
                read.add(o.key);
            else if (kind === '') {
                add('SBN-REFDOC-KIND', 'This element needs a kind (entry); it is read as an entry', o.key, false, true);
                read.add(o.key);
            }
            else {
                add('SBN-REFDOC-KIND', 'An element kind inside a section must be entry', o.key, true);
                notDrawn.push(`${name} (kind written: ${kind})`);
            }
        }
        else if (kind === 'entry') {
            flag(o.key, 'An entry must stand inside a section');
            notDrawn.push(`Outside every section, not read as an entry: ${name}`);
        }
        else if (kind === '') {
            add('SBN-REFDOC-KIND', 'This element needs a kind (entry) and a section to stand in', o.key, false, true);
            notDrawn.push(`No kind written and outside every section: ${name}`);
        }
        else {
            add('SBN-REFDOC-KIND', 'An element kind outside every section must be entry, and an entry must stand inside a section', o.key, true);
            notDrawn.push(`${name} (kind written: ${kind})`);
        }
    }
    const byKey = new Map(entriesIn.map(o => [o.key, o]));
    const drafts = [], sectionNotes = [];
    let readCount = 0, over = 0;
    for (const s of sectionsIn) {
        const title = text(s.title);
        if (!title)
            add('SBN-REFDOC-SECTION', 'This section has no title', s.key, false, true);
        const label = title || 'a section with no title', entries = [], names = new Set();
        for (const m of s.members) {
            const o = byKey.get(m);
            if (!o || holder.get(m) !== s.key || !read.has(m))
                continue;
            const name = text(o.title), type = text(o.type), definition = text(o.definition), id = name || 'an entry with no name';
            if (readCount >= REFDOC_LIMIT) {
                over++;
                notDrawn.push(`Over the limit of ${REFDOC_LIMIT} entries, not drawn: ${label}, ${name || 'no name'}`);
                continue;
            }
            readCount++;
            if (!name)
                add('SBN-REFDOC-ENTRY', `An entry of ${label} needs a name (the title)`, m, false, true);
            if (!type)
                add('SBN-REFDOC-ENTRY', `${id} needs a type word`, m, false, true);
            if (!definition)
                add('SBN-REFDOC-DEFINITION', `${id} has no definition`, m, false, true);
            let duplicate = false;
            if (name) {
                if (names.has(refdocFold(name))) {
                    duplicate = true;
                    add('SBN-REFDOC-DUPLICATE', `Two entries of ${label} are named ${name}`, m, true);
                }
                else
                    names.add(refdocFold(name));
            }
            entries.push({ key: m, name, type, definition, default: text(o.default), constraint: text(o.constraint), since: text(o.since), note: text(o.note), duplicate });
        }
        if (!entries.length && !s.members.some(m => byKey.has(m) && holder.get(m) === s.key && read.has(m)))
            add('SBN-REFDOC-EMPTY', `The section ${label} has no entry`, s.key);
        drafts.push({ key: s.key, title, note: text(s.note), entries });
        if (text(s.note))
            sectionNotes.push(`${label}: ${text(s.note)}`);
    }
    if (!sectionsIn.length)
        add('SBN-REFDOC-EMPTY', 'No section is written');
    if (over)
        add('SBN-REFDOC-LIMIT', `${readCount + over} entries are written, more than the limit of ${REFDOC_LIMIT}: ${over} are not drawn and are listed under the picture`, undefined, true);
    // The options: include (names separated by ;) and order (authored or alphabetical). A wrong value is an error and the option is then not used.
    let include;
    const inc = options.include;
    if (inc !== undefined && inc !== null) {
        if (typeof inc !== 'string')
            add('SBN-REFDOC-OPTION', 'The include option must be text: names of entries separated by ;', undefined, true);
        else {
            const wanted = inc.split(';').map(refdocFold).filter(Boolean);
            if (wanted.length) {
                include = new Set(wanted);
                const known = new Set(drafts.flatMap(d => d.entries.map(e => refdocFold(e.name))));
                for (const w of new Set(wanted))
                    if (!known.has(w)) {
                        const shown = inc.split(';').map(t => t.trim()).find(t => refdocFold(t) === w) ?? w;
                        add('SBN-REFDOC-OPTION', `include names no entry: ${shown}`, undefined, true);
                        notDrawn.push(`include names no entry: ${shown}`);
                    }
            }
        }
    }
    let order = 'authored';
    const ord = options.order;
    if (ord !== undefined && ord !== null) {
        const w = typeof ord === 'string' ? refdocFold(ord) : '';
        if (w === 'authored' || w === 'alphabetical')
            order = w;
        else
            add('SBN-REFDOC-OPTION', `The order option must be authored or alphabetical: ${typeof ord === 'string' ? ord : 'not text'}`, undefined, true);
    }
    const sections = drafts.map(d => {
        let shown = include ? d.entries.filter(e => include.has(refdocFold(e.name))) : [...d.entries];
        if (order === 'alphabetical')
            shown = shown.map((e, i) => ({ e, i, k: refdocFold(e.name) })).sort((a, b) => a.k < b.k ? -1 : a.k > b.k ? 1 : a.i - b.i).map(x => x.e);
        return { key: d.key, title: d.title, note: d.note, entries: shown, total: d.entries.length, noDefinition: shown.filter(e => !e.definition).length, duplicates: shown.filter(e => e.duplicate).length };
    });
    const notes = [...sectionNotes, ...sections.flatMap(s => s.entries.filter(e => e.note).map(e => `${s.title || 'a section with no title'}, ${e.name || 'no name'}: ${e.note}`))];
    return { sections, read: readCount, shown: sections.reduce((a, s) => a + s.entries.length, 0), selected: include !== undefined, order, noDefinition: sections.reduce((a, s) => a + s.noDefinition, 0), duplicates: sections.reduce((a, s) => a + s.duplicates, 0), notes, notDrawn, issues };
}
//# sourceMappingURL=refdoc.js.map