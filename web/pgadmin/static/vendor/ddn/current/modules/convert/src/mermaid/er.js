// Mermaid erDiagram → DDN crow's-foot ERD (erd.crowfoot@1): entities, attributes with keys, and cardinalities.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'erd.crowfoot@1';
const LEFT = { '|o': 'zeroone', '||': 'one', '}o': 'zeromany', '}|': 'many' };
const RIGHT = { 'o|': 'zeroone', '||': 'one', 'o{': 'zeromany', '|{': 'many' };
const KEYS = { PK: 'primary', FK: 'foreign', UK: 'candidate' };
const RELATIONSHIP = /^("[^"]+"|[^\s|}{o]+?)\s*(\|o|\|\||\}o|\}\|)(--|\.\.)(o\||\|\||o\{|\|\{)\s*("[^"]+"|\S+)\s*:\s*(.*)$/;
export function erDiagram(lines, title, notes) {
    const entities = new Map(), relationships = [];
    const entity = (raw, line) => {
        let id = raw.trim().replace(/^"|"$/g, ''), shown;
        const alias = /^(.+?)\["?(.*?)"?\]$/.exec(id);
        if (alias) {
            id = alias[1];
            shown = alias[2];
        }
        let found = entities.get(id);
        if (!found) {
            found = { id, attributes: [], line };
            entities.set(id, found);
        }
        if (shown)
            found.title = shown;
        return found;
    };
    let open;
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if (open) {
            if (t === '}') {
                open = undefined;
                continue;
            }
            m = /^(\S+)\s+(\S+)((?:\s+(?:PK|FK|UK)\s*,?)*)\s*(?:"(.*)")?$/.exec(t);
            if (!m) {
                notes.unsupported(n, 'Attribute not understood: ' + t);
                continue;
            }
            const keys = m[3].match(/PK|FK|UK/g) ?? [];
            if (keys.length > 1)
                notes.approximated(n, `${open.id}.${m[2]}: several keys (${keys.join(', ')}); the first is kept`);
            open.attributes.push({ type: m[1], name: m[2], ...(keys[0] ? { key: KEYS[keys[0]] } : {}), ...(m[4] ? { comment: m[4] } : {}) });
            continue;
        }
        if ((m = /^(.+?)\s*\{$/.exec(t))) {
            open = entity(m[1], n);
            continue;
        }
        if ((m = RELATIONSHIP.exec(t))) {
            const from = entity(m[1], n).id, to = entity(m[5], n).id;
            relationships.push({ from, to, fromMark: LEFT[m[2]], toMark: RIGHT[m[4]], identifying: m[3] === '--', line: n, ...(label(m[6]) ? { text: label(m[6]) } : {}) });
            continue;
        }
        if (/^(classDef|class|style|direction|accTitle|accDescr)\b/.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried`);
            continue;
        }
        if ((m = /^("[^"]+"|[\w-]+(?:\[[^\]]*\])?)$/.exec(t))) {
            entity(m[1], n);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    return writeEr(entities, relationships, title, notes);
}
/** Write the DDN for an entity model (shared by the Mermaid and PlantUML converters). */
export function writeEr(entities, relationships, title, notes, diagram = 'erDiagram', direction) {
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(title ?? 'Entities');
    const ids = new Map([...entities.keys()].map(id => [id, names.name(id)]));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    if (direction)
        out.line(1, 'with').block(2, { layout: { direction } });
    for (const e of entities.values()) {
        const name = ids.get(e.id);
        out.line(1, `element ${q(name)} as entity` + (e.title && e.title !== name ? ' : ' + q(e.title) : ''));
        if (e.notes?.length)
            out.line(2, 'with').block(3, { notes: e.notes.map(text => ({ text, format: 'plain' })) });
        if (!e.attributes.length)
            continue;
        const comment = e.attributes.some(a => a.comment), key = e.attributes.some(a => a.key);
        out.line(2, 'data').line(3, ['field', 'type', ...(key ? ['key'] : []), ...(comment ? ['comment'] : [])].join('.'));
        for (const a of e.attributes)
            out.line(3, [q(a.name), q(a.type), ...(key ? [a.key ? a.key : ''] : []), ...(comment ? [a.comment ? q(a.comment) : ''] : [])].join('.').replace(/\.+$/, ''));
    }
    for (const r of relationships) {
        if (!r.identifying)
            notes.approximated(r.line, `${r.from} to ${r.to}: a non-identifying (dashed) relationship is drawn like an identifying one`);
        out.line(1, `connect ${q(ids.get(r.from))} to ${q(ids.get(r.to))} as ref` + (r.text ? ' : ' + q(r.text) : ''))
            .line(2, 'with').block(3, { properties: { source_mark: r.fromMark, target_mark: r.toMark } });
    }
    return { ddn: out.toString(), diagram, profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=er.js.map