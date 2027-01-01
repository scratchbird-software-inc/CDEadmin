/**
 * doc.explain@1 (catalogue C126): the question, the concepts, the rationales, the alternatives, the evidence and the links of one explanation, and the checks, shared by the verifier and the renderer.
 * Everything comes from what the author wrote: elements with the role object and x_explain.kind question, concept, rationale, alternative or evidence, and links (assoc, x_explain.kind supports) from an evidence item to the rationale
 * or alternative it supports. The only derived values are counts of what is written: the links of each claim, the claims of each evidence item, the claims with no evidence linked and the evidence linked to no claim.
 * Nothing is run, proved, graded, published or certified: the picture states what is linked, not whether it is true. The rules are in standard/codex/DOC-EXPLAIN-RULES.md.
 */
export const EXPLAIN_SECTION_KINDS = ['concept', 'rationale', 'alternative'];
export const EXPLAIN_MAX_SECTIONS = 30;
export const EXPLAIN_MAX_EVIDENCE = 20;
const text = (v) => v === undefined || v === null ? '' : typeof v === 'string' ? v.trim() : String(v);
const fold = (t) => t.trim().toLowerCase().replace(/\s+/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** "6 sections, 4 evidence items, 5 links" ("1 section", "1 evidence item", "1 link"). */
export const explainCaption = (s, e, l) => `${plural(s, 'section', 'sections')}, ${plural(e, 'evidence item', 'evidence items')}, ${plural(l, 'link', 'links')}`;
/** The words of the kinds, as drawn. */
export const explainKindLabel = (kind) => kind.charAt(0).toUpperCase() + kind.slice(1);
export function computeExplain(objectsIn, linksIn) {
    const issues = [], add = (code, message, key, error, incomplete) => issues.push({ code, message, key, error, incomplete });
    const notDrawn = [], notes = [];
    const objKeys = new Set(objectsIn.map(o => o.key));
    // The nesting: an object inside an object is an error and the inner one is not read.
    const inner = new Set();
    for (const o of objectsIn)
        for (const m of o.members ?? [])
            if (objKeys.has(m) && !inner.has(m)) {
                inner.add(m);
                add('SBN-EXPLAIN-OUTSIDE', 'No element inside an element', m, true);
            }
    const body = (o) => [text(o.text), text(o.note)].filter(Boolean).join(': ');
    const named = (o) => text(o.title) || text(o.id) || 'no title';
    // The fields no part of the picture uses for an element are written under it, so no authored text is lost.
    const fields = (o, keys) => keys.filter(k => text(o[k])).map(k => `${k}: ${text(o[k])}`).join('; ');
    const rest = (o) => fields(o, ['id', 'source', 'diagram']) ? ` [${fields(o, ['id', 'source', 'diagram'])}]` : '';
    // What each element is, in the order written.
    const todo = [];
    for (const o of objectsIn) {
        const kind = text(o.kind);
        if (inner.has(o.key)) {
            notDrawn.push(`Inside another element, not read: ${named(o)}${body(o) ? ': ' + body(o) : ''}${rest(o)}`);
            continue;
        }
        if (kind === '') {
            add('SBN-EXPLAIN-KIND', 'This element needs a kind (question, concept, rationale, alternative or evidence)', o.key, false, true);
            notDrawn.push(`No kind written: ${named(o)}${body(o) ? ': ' + body(o) : ''}${rest(o)}`);
            continue;
        }
        if (kind !== 'question' && kind !== 'evidence' && !EXPLAIN_SECTION_KINDS.includes(kind)) {
            add('SBN-EXPLAIN-KIND', `Unknown element kind: ${kind}`, o.key, true);
            notDrawn.push(`${named(o)} (kind written: ${kind})${body(o) ? ': ' + body(o) : ''}${rest(o)}`);
            continue;
        }
        todo.push({ o, kind });
    }
    // The question: one, with a title.
    let question;
    let questions = 0;
    for (const { o, kind } of todo) {
        if (kind !== 'question')
            continue;
        questions++;
        const title = text(o.title);
        if (questions > 1) {
            add('SBN-EXPLAIN-QUESTION', `Only one question is read: ${title || 'a second one'} is left out`, o.key, true);
            notDrawn.push(`Second question, not read: ${title || 'no title'}${body(o) ? ': ' + body(o) : ''}${rest(o)}`);
            continue;
        }
        if (!title) {
            add('SBN-EXPLAIN-QUESTION', 'The question needs its text (the title)', o.key, false, true);
            notDrawn.push(`A question with no title${body(o) ? ': ' + body(o) : ''}${rest(o)}`);
            continue;
        }
        question = { key: o.key, title, text: text(o.text) };
        if (fields(o, ['id', 'source', 'diagram']))
            notDrawn.push(`Not used by a question, ${title}: ${fields(o, ['id', 'source', 'diagram'])}`);
        if (text(o.note))
            notes.push(`Question: ${text(o.note)}`);
    }
    if (!question && questions === 0)
        add('SBN-EXPLAIN-QUESTION', 'No question is written (an element with the kind question)', undefined, false, true);
    // The limits: the first 30 sections and the first 20 evidence items, in the order written, are read; the rest are listed.
    const dropped = new Set();
    let sectionCount = 0, evidenceCount = 0, sectionsOver = 0, evidenceOver = 0;
    const kept = [];
    for (const item of todo) {
        if (item.kind === 'question')
            continue;
        if (item.kind === 'evidence') {
            if (evidenceCount >= EXPLAIN_MAX_EVIDENCE) {
                evidenceOver++;
                dropped.add(item.o.key);
                notDrawn.push(`Past the limit of ${EXPLAIN_MAX_EVIDENCE} evidence items, not read: ${text(item.o.id) ? text(item.o.id) + ' ' : ''}${named(item.o)}${text(item.o.source) ? ' (source: ' + text(item.o.source) + ')' : ''}${text(item.o.diagram) ? ' (diagram: ' + text(item.o.diagram) + ')' : ''}${body(item.o) ? ': ' + body(item.o) : ''}`);
                continue;
            }
            evidenceCount++;
        }
        else {
            if (sectionCount >= EXPLAIN_MAX_SECTIONS) {
                sectionsOver++;
                dropped.add(item.o.key);
                notDrawn.push(`Past the limit of ${EXPLAIN_MAX_SECTIONS} sections, not read: ${named(item.o)}${body(item.o) ? ': ' + body(item.o) : ''}${rest(item.o)}`);
                continue;
            }
            sectionCount++;
        }
        kept.push(item);
    }
    if (sectionsOver)
        add('SBN-EXPLAIN-LIMIT', `${sectionCount + sectionsOver} sections are written: the limit is ${EXPLAIN_MAX_SECTIONS}, the other ${sectionsOver} are not read`, undefined, true);
    if (evidenceOver)
        add('SBN-EXPLAIN-LIMIT', `${evidenceCount + evidenceOver} evidence items are written: the limit is ${EXPLAIN_MAX_EVIDENCE}, the other ${evidenceOver} are not read`, undefined, true);
    // The sections and the evidence.
    const sections = [], evidence = [], seenIds = new Set();
    const sectionAt = new Map(), evidenceAt = new Map(), left = new Set();
    for (const { o, kind } of kept) {
        if (kind === 'evidence') {
            const id = text(o.id), statement = text(o.title), source = text(o.source);
            const label = id || statement || 'an evidence item';
            if (!id)
                add('SBN-EXPLAIN-EVIDENCE', `An evidence item needs an id${statement ? ': ' + statement : ''}`, o.key, false, true);
            if (!statement)
                add('SBN-EXPLAIN-EVIDENCE', `${label} needs its statement (the title)`, o.key, false, true);
            if (!source)
                add('SBN-EXPLAIN-EVIDENCE', `${label} needs its source`, o.key, false, true);
            if (id) {
                if (seenIds.has(fold(id)))
                    add('SBN-EXPLAIN-EVIDENCE', `Two evidence items have the id ${id}`, o.key, true);
                else
                    seenIds.add(fold(id));
            }
            if (fields(o, ['text']))
                notDrawn.push(`Not used by an evidence item, ${label}: ${fields(o, ['text'])}`);
            evidenceAt.set(o.key, evidence.length);
            evidence.push({ key: o.key, id, statement, source, diagram: text(o.diagram), note: text(o.note), claims: 0 });
            if (text(o.note))
                notes.push(`${label}: ${text(o.note)}`);
        }
        else {
            const title = text(o.title);
            if (!title) {
                add('SBN-EXPLAIN-SECTION', `A ${kind} needs its heading (the title)`, o.key, false, true);
                notDrawn.push(`A ${kind} with no title${body(o) ? ': ' + body(o) : ''}${rest(o)}`);
                left.add(o.key);
                continue;
            }
            if (!text(o.text))
                add('SBN-EXPLAIN-SECTION', `${title} needs its text`, o.key, false, true);
            if (fields(o, ['id', 'source', 'diagram']))
                notDrawn.push(`Not used by a ${kind}, ${title}: ${fields(o, ['id', 'source', 'diagram'])}`);
            sectionAt.set(o.key, sections.length);
            sections.push({ key: o.key, kind: kind, title, text: text(o.text), note: text(o.note), claim: kind !== 'concept', links: [] });
            if (text(o.note))
                notes.push(`${title}: ${text(o.note)}`);
        }
    }
    // The links: an assoc with kind supports from an evidence item to a rationale or an alternative, once for each pair.
    const pairs = new Set(), linksOf = sections.map(() => []), linkNotes = [];
    const written = new Map(objectsIn.map(o => [o.key, named(o)]));
    const nameOf = (key) => { const s = sectionAt.get(key), e = evidenceAt.get(key); return s !== undefined ? sections[s].title : e !== undefined ? (evidence[e].id || evidence[e].statement || 'an evidence item') : written.get(key) ?? 'an element that is not in the view'; };
    for (const l of linksIn) {
        const kind = text(l.kind), label = `${nameOf(l.from)} to ${nameOf(l.to)}`, said = [text(l.title), text(l.note)].filter(Boolean).join(': ');
        const out = (why) => notDrawn.push(`Link left out (${why}): ${label}${said ? ': ' + said : ''}`);
        if (kind && kind !== 'supports') {
            add('SBN-EXPLAIN-LINK', `A link kind must be supports: ${kind}`, l.key, true);
            out('kind ' + kind);
            continue;
        }
        const fe = evidenceAt.get(l.from), te = evidenceAt.get(l.to), fs = sectionAt.get(l.from), ts = sectionAt.get(l.to);
        const isQuestion = (k) => question?.key === k;
        if ((fe === undefined && fs === undefined && !isQuestion(l.from)) || (te === undefined && ts === undefined && !isQuestion(l.to))) {
            const gone = [l.from, l.to].some(k => dropped.has(k));
            add('SBN-EXPLAIN-LINK', gone ? 'An end of this link is past the limit and is not read' : 'Both ends of a link must be elements that are read (a question, a concept, a rationale, an alternative or an evidence item)', l.key, true);
            out(gone ? 'an end past the limit' : 'an end that is not read');
            continue;
        }
        if (fe === undefined) {
            add('SBN-EXPLAIN-LINK', fs !== undefined && te !== undefined ? `A link goes from the evidence to the claim it supports, not the other way: ${label}` : 'A link goes from an evidence item to a rationale or an alternative', l.key, true);
            out(fs !== undefined && te !== undefined ? 'written from the claim to the evidence' : 'it does not start at an evidence item');
            continue;
        }
        if (ts === undefined) {
            add('SBN-EXPLAIN-LINK', te !== undefined ? 'A link goes from an evidence item to a rationale or an alternative, not to evidence' : 'A link goes from an evidence item to a rationale or an alternative', l.key, true);
            out('it does not end at a rationale or an alternative');
            continue;
        }
        if (!sections[ts].claim) {
            add('SBN-EXPLAIN-LINK', `A concept has no evidence linked to it: ${sections[ts].title}`, l.key, true);
            out('a concept');
            continue;
        }
        const id = fe + ':' + ts;
        if (pairs.has(id)) {
            add('SBN-EXPLAIN-LINK', `The link from ${label} is written twice`, l.key);
            out('written twice');
            continue;
        }
        pairs.add(id);
        linksOf[ts].push(fe);
        if (said)
            linkNotes.push(`Link ${label}: ${said}`);
    }
    const finished = sections.map((s, i) => ({ ...s, links: linksOf[i] }));
    const claimsOf = evidence.map(() => 0);
    let total = 0;
    for (const s of finished)
        for (const e of s.links) {
            claimsOf[e]++;
            total++;
        }
    const evidenceOut = evidence.map((e, i) => ({ ...e, claims: claimsOf[i] }));
    if (!sections.length)
        add('SBN-EXPLAIN-EMPTY', 'No concept, rationale or alternative is written');
    return {
        question, sections: finished, evidence: evidenceOut, links: total,
        unsupported: finished.filter(s => s.claim && !s.links.length).map(s => s.title), unlinked: evidenceOut.flatMap((e, i) => e.claims ? [] : [i]),
        notes: [...notes, ...linkNotes], notDrawn, issues,
    };
}
//# sourceMappingURL=explain.js.map