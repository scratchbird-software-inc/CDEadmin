// PlantUML Chen ER diagram (@startchen) → DDN Chen ERD. Entities are entities, attributes are field members (key, partial key, derived,
// multivalued, composite), and a relationship becomes one association between its two entities, titled with the relationship's name.
// A relationship with three or more entities needs chen.nary@3; cardinalities, weak entities, derived, multivalued and composite
// attributes need chen.binary@2; otherwise chen.basic@1 is used.
import { Names, q, Writer } from '../common.js';
import { plain } from './common.js';
const stereo = (text) => [...text.matchAll(/<<\s*([^>]+?)\s*>>/g)].map(m => m[1].toLowerCase());
/** `1`, `N`, `M`, `*`, `(0,N)`, `0..1` → bounds when they state them. */
function bounds(label) {
    const t = label.trim();
    let m;
    const max = (v) => /^\d+$/.test(v) ? Number(v) : /^[NMnm*]$/.test(v) ? 'many' : undefined;
    if ((m = /^\(\s*(\d+)\s*[,.]+\s*(\d+|[NMnm*])\s*\)$/.exec(t)) || (m = /^(\d+)\s*\.\.\s*(\d+|[NMnm*])$/.exec(t))) {
        const hi = max(m[2]);
        return { min: Number(m[1]), ...(hi !== undefined ? { max: hi } : {}), text: t };
    }
    const hi = max(t);
    return { ...(hi !== undefined ? { max: hi } : {}), text: t };
}
export function fromPlantUmlChen(lines, context) {
    const notes = context.notes, ents = new Map(), rels = new Map(), ends = [];
    const stack = [];
    const resolve = (name) => name;
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer not carried');
    const attribute = (text, n) => {
        const m = /^("[^"]+"|[^\s:<{]+)\s*(?::\s*([^<{]+?))?\s*((?:<<[^>]*>>\s*)*)(\{)?\s*$/.exec(text.trim());
        if (!m)
            return undefined;
        const marks = stereo(m[3] ?? ''), known = ['key', 'derived', 'multi', 'multivalued', 'partial', 'partialkey', 'partial key', 'discriminator'];
        for (const s of marks)
            if (!known.includes(s))
                notes.dropped(n, `Attribute mark <<${s}>> not carried`);
        const attr = { name: plain(m[1]), key: marks.includes('key'), partial: marks.some(s => /^partial|^discriminator/.test(s)), derived: marks.includes('derived'), multi: marks.includes('multi') || marks.includes('multivalued'), children: [], line: n, ...(m[2] ? { type: plain(m[2]) } : {}) };
        if ((attr.key || attr.partial) && (attr.derived || attr.multi)) {
            notes.approximated(n, `Attribute "${attr.name}" is a key and also derived or multivalued; DDN does not allow that, so the derived/multivalued mark is not carried`);
            attr.derived = attr.multi = false;
        }
        return attr;
    };
    const expanded = [];
    for (const line of lines) {
        let rest = line.text;
        for (;;) {
            const m = /^(.*?\{)\s*([^{}]+?)\s*(\}.*|\{.*)?$/.exec(rest);
            if (!m || /\{\s*$/.test(rest))
                break;
            expanded.push({ n: line.n, text: m[1] });
            const inner = m[2].split(/\s*[,;]\s*/);
            for (const part of inner)
                if (part)
                    expanded.push({ n: line.n, text: part });
            rest = m[3] ?? '';
            if (!rest)
                break;
        }
        if (rest.trim() || rest === line.text)
            expanded.push({ n: line.n, text: rest });
    }
    for (const { n, text } of expanded) {
        const t = text.trim();
        let m;
        const top = stack[stack.length - 1];
        if (t === '}') {
            if (stack.pop() === undefined)
                notes.unsupported(n, 'A closing brace with nothing open');
            continue;
        }
        if (top) {
            const attr = attribute(t, n);
            if (!attr) {
                notes.unsupported(n, 'Attribute not understood: ' + t);
                if (/\{\s*$/.test(t))
                    stack.push({ owner: top.owner, attrs: [] });
                continue;
            }
            top.attrs.push(attr);
            if (/\{\s*$/.test(t))
                stack.push({ owner: attr, attrs: attr.children });
            continue;
        }
        if ((m = /^(entity|relationship)\s+(?:"([^"]+)"|(\S+?))(?:\s+as\s+(\S+?))?\s*((?:<<[^>]*>>\s*)*)(\{)?\s*$/i.exec(t))) {
            const isEntity = m[1].toLowerCase() === 'entity', title = plain(m[2] ?? m[3]), id = m[4] ?? m[3] ?? m[2], marks = stereo(m[5] ?? '');
            const weak = marks.includes('weak'), identifying = marks.includes('identifying');
            for (const s of marks)
                if (!['weak', 'identifying'].includes(s))
                    notes.dropped(n, `Mark <<${s}>> on "${title}" not carried`);
            if (weak && !isEntity)
                notes.approximated(n, `Relationship "${title}" is marked <<weak>>; only entities can be weak, so the mark is read as <<identifying>>`);
            if (isEntity && identifying)
                notes.dropped(n, `<<identifying>> on entity "${title}" not carried`);
            if (ents.has(id) || rels.has(id)) {
                notes.unsupported(n, `"${id}" is declared twice; the second declaration is ignored`);
                if (m[6])
                    stack.push({ owner: ents.get(id) ?? rels.get(id), attrs: [] });
                continue;
            }
            const owner = isEntity ? { id, title, weak, attrs: [], line: n } : { id, title, identifying: identifying || weak, attrs: [], line: n };
            (isEntity ? ents : rels).set(id, owner);
            if (m[6])
                stack.push({ owner, attrs: owner.attrs });
            continue;
        }
        // Links: A -1- B, A =N= B, A -(0,N)- B, A - B
        if ((m = /^(\w+)\s*(?:(-|=)\s*([^-=\s][^-=]*?)?\s*(?:-|=)|(-|=))\s*(\w+)\s*(?::\s*(.*))?$/.exec(t))) {
            const a = m[1], b = m[5], double = (m[2] ?? m[4]) === '=', label = m[3]?.trim();
            const add = (element, relation, tag) => { ends.push({ element, relation, total: double, line: n, ...(tag ? { label: tag } : {}) }); };
            const labels = label ? label.split(/\s*[-=]\s*/) : [];
            if (labels.length > 1 && !/^\(/.test(label ?? '')) {
                notes.unsupported(n, 'Link label not understood: ' + t);
                continue;
            }
            if (rels.has(b) && !rels.has(a)) {
                add(a, b, label);
                continue;
            }
            if (rels.has(a) && !rels.has(b)) {
                add(b, a, label);
                continue;
            }
            if (!rels.has(a) && !rels.has(b)) {
                // Not (yet) a declared relationship: a relationship may be declared later, so decide at the end.
                ends.push({ element: a, relation: '\u0000' + b, total: double, line: n, ...(label ? { label } : {}) });
                continue;
            }
            notes.unsupported(n, 'A relationship is linked to another relationship: ' + t);
            continue;
        }
        if (/^(left to right direction|top to bottom direction)$/i.test(t))
            continue;
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (stack.length)
        notes.unsupported(lines[lines.length - 1]?.n ?? 0, 'A block is not closed with "}"');
    void resolve;
    // Links between two declared entities (or an undeclared name): kept as an unnamed association; undeclared names become entities.
    const direct = [];
    const real = [];
    for (const e of ends) {
        if (e.relation.startsWith('\u0000')) {
            const other = e.relation.slice(1);
            if (rels.has(other)) {
                real.push({ ...e, relation: other });
                continue;
            }
            if (rels.has(e.element)) {
                real.push({ element: other, relation: e.element, total: e.total, line: e.line, ...(e.label ? { label: e.label } : {}) });
                continue;
            }
            direct.push({ a: e.element, b: other, total: e.total, line: e.line, ...(e.label ? { label: e.label } : {}) });
        }
        else
            real.push(e);
    }
    for (const e of real)
        if (!ents.has(e.element)) {
            ents.set(e.element, { id: e.element, title: e.element, weak: false, attrs: [], line: e.line });
            notes.approximated(e.line, `"${e.element}" is used but never declared; it is added as an entity`);
        }
    for (const d of direct)
        for (const id of [d.a, d.b])
            if (!ents.has(id))
                ents.set(id, { id, title: id, weak: false, attrs: [], line: d.line });
    if (!ents.size)
        return { ddn: '', diagram: 'chen', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The Chen diagram has no entities, so there is nothing to draw' }] };
    const assocs = [];
    for (const rel of rels.values()) {
        const mine = real.filter(e => e.relation === rel.id);
        if (mine.length < 2) {
            notes.unsupported(rel.line, `Relationship "${rel.title}" connects ${mine.length} entit${mine.length === 1 ? 'y' : 'ies'}; DDN needs at least two, so it is not carried`);
            continue;
        }
        assocs.push({ title: rel.title, relation: rel, ends: mine.slice(0, 2), extra: mine.slice(2), line: rel.line });
        if (rel.attrs.length)
            notes.dropped(rel.line, `Attributes of relationship "${rel.title}" (${rel.attrs.map(a => a.name).join(', ')}) are not carried: DDN Chen attributes belong to entities`);
    }
    for (const d of direct)
        assocs.push({ ends: [{ element: d.a, relation: '', total: d.total, line: d.line, ...(d.label ? { label: d.label } : {}) }, { element: d.b, relation: '', total: d.total, line: d.line }], extra: [], line: d.line });
    for (const d of direct)
        notes.approximated(d.line, `${d.a} and ${d.b} are linked directly, with no relationship between them; drawn as an untitled association`);
    const flat = (attrs) => attrs.flatMap(a => [a, ...flat(a.children)]);
    const weakAny = [...ents.values()].some(e => e.weak), allAttrs = [...ents.values()].flatMap(e => flat(e.attrs));
    const nary = assocs.some(a => a.extra.length);
    const cardinality = real.some(e => e.label) || direct.some(d => d.label);
    const binary = weakAny || cardinality || allAttrs.some(a => a.derived || a.multi || a.partial || a.children.length);
    const profile = nary ? 'chen.nary@3' : binary ? 'chen.binary@2' : 'chen.basic@1';
    const names = new Names(), out = new Writer(), ids = new Map(), fieldIds = new Map();
    const viewName = names.fresh(context.title ?? 'Chen diagram');
    for (const e of ents.values())
        ids.set(e.id, names.fresh(e.title));
    // Weak entities need an owner: the other entity of their identifying relationship.
    const owners = new Map();
    for (const e of ents.values()) {
        if (!e.weak)
            continue;
        const via = assocs.filter(a => a.relation?.identifying && !a.extra.length && a.ends.some(x => x.element === e.id));
        if (via.length === 1) {
            const other = via[0].ends.find(x => x.element !== e.id);
            if (other)
                owners.set(e.id, other.element);
        }
        if (!owners.has(e.id))
            notes.approximated(e.line, `Weak entity "${e.title}" has no single identifying relationship to another entity, so its owner is unknown`);
    }
    const fieldOut = new Writer();
    out.line(0, `view ${q(viewName)} as ${profile}`);
    const writeFields = (e) => {
        const members = [];
        let ordinal = 0;
        const walk = (attrs, parent) => {
            for (const a of attrs) {
                const id = names.fresh(`${ids.get(e.id)}.${a.name}`), x = {};
                fieldIds.set(a, id);
                members.push(id);
                if (a.key)
                    x.key = true;
                if (a.partial || (a.key && e.weak && false))
                    x.partial_key = true;
                if (a.derived)
                    x.derived = true;
                if (a.multi)
                    x.multivalued = true;
                if (a.children.length)
                    x.composite = true;
                fieldOut.line(0, `element ${q(id)} as field` + (id !== a.name ? ' : ' + q(a.name) : ''));
                fieldOut.line(1, 'with').block(2, { id, ...(Object.keys(x).length ? { metadata: { x_chen: x } } : {}), content: { parent: { id: parent }, ordinal: ordinal++, ...(a.type ? { datatype: a.type } : {}) } });
                walk(a.children, id);
            }
        };
        walk(e.attrs, ids.get(e.id));
        return members;
    };
    for (const e of ents.values()) {
        // A weak entity's own key attribute is its partial key.
        if (e.weak)
            for (const a of e.attrs)
                if (a.key) {
                    a.key = false;
                    a.partial = true;
                    notes.approximated(a.line, `"${a.name}" is <<key>> on the weak entity "${e.title}"; it is carried as a partial key`);
                }
        const members = writeFields(e), owner = owners.get(e.id);
        out.line(1, `element ${q(ids.get(e.id))} as entity` + (ids.get(e.id) !== e.title ? ' : ' + q(e.title) : ''));
        out.line(2, 'with').block(3, { id: ids.get(e.id), ...(e.weak && owner ? { metadata: { x_chen: { weak: true, owner: { id: ids.get(owner) } } } } : {}), ...(members.length ? { members: members.map(id => ({ id })) } : {}) });
    }
    const end = (e) => {
        if (!e.label) {
            notes.approximated(e.line, `No cardinality is given for "${e.element}"; DDN needs bounds on every end, so the minimum is read from the line (${e.total ? 'double: 1' : 'single: 0'}) and the maximum is recorded as "many" (no limit stated)`);
            return { min: e.total ? 1 : 0, max: 'many' };
        }
        const b = bounds(e.label);
        if (b.max === undefined && b.min === undefined) {
            notes.dropped(e.line, `Cardinality "${e.label}" not understood and not carried`);
            return {};
        }
        // A single line is partial participation (minimum 0); a double line is total participation (minimum 1), when the label gives no minimum.
        return { min: b.min ?? (e.total ? 1 : 0), ...(b.max !== undefined ? { max: b.max } : {}) };
    };
    for (const a of assocs) {
        const [first, second] = a.ends, x = {};
        if (profile !== 'chen.basic@1') {
            const f = end(first), s = end(second);
            if (first.label && f.min !== undefined && !/[(.]/.test(first.label))
                notes.approximated(first.line, `Cardinality "${first.label}" gives the maximum; the minimum is read from the line (${first.total ? 'double: 1' : 'single: 0'})`);
            if (second.label && s.min !== undefined && !/[(.]/.test(second.label))
                notes.approximated(second.line, `Cardinality "${second.label}" gives the maximum; the minimum is read from the line (${second.total ? 'double: 1' : 'single: 0'})`);
            x.from = f;
            x.to = s;
            if (a.relation?.identifying) {
                const weak = [...ents.values()].find(e => e.weak && a.ends.some(en => en.element === e.id)), owner = weak && owners.get(weak.id);
                if (weak && owner) {
                    x.identifying = true;
                    x.owner = { id: ids.get(owner) };
                    x.weak = { id: ids.get(weak.id) };
                }
                else
                    notes.approximated(a.line, `Relationship "${a.title}" is <<identifying>> but no weak entity is among its ends; the mark is not carried`);
            }
            if (a.extra.length) {
                x.nary = true;
            }
        }
        else if (first.label || second.label) { /* cannot occur: cardinality selects binary */ }
        const meta = {};
        if (a.extra.length)
            meta.x_nary = { ends: a.extra.map(e => ({ element: { id: ids.get(e.element) }, ...(e.label ? { multiplicity: e.label } : {}) })) };
        const chen = { ...x };
        delete chen.nary;
        if (Object.keys(chen).length)
            meta.x_chen = chen;
        out.line(1, `connect ${q(ids.get(first.element))} to ${q(ids.get(second.element))} as assoc` + (a.title ? ' : ' + q(a.title) : ''));
        if (Object.keys(meta).length)
            out.line(2, 'with').block(3, { metadata: meta });
    }
    return { ddn: (fieldOut.toString() + '\n' + out.toString()).replace(/^\n+/, ''), diagram: 'chen', profile, report: notes.list };
}
//# sourceMappingURL=chen.js.map