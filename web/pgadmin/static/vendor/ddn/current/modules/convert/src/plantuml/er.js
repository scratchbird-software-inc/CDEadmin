import { writeEr } from '../mermaid/er.js';
import { plain } from './common.js';
const LEFT = { '|o': 'zeroone', '||': 'one', '}o': 'zeromany', '}|': 'many' };
const RIGHT = { 'o|': 'zeroone', '||': 'one', 'o{': 'zeromany', '|{': 'many' };
const NAME = String.raw `"[^"]+"|[^\s"\-.=<>*#+^|(){}\[\]:,;]+(?:\.[^\s"\-.=<>*#+^|(){}\[\]:,;]+)*`;
const BODY = String.raw `[-.=]+(?:\[[^\]]*\])?(?:(?:up|down|left|right|u|d|l|r)\b)?(?:\[[^\]]*\])?[-.=]*`;
const RELATION = new RegExp(String.raw `^(${NAME})\s*(?:"([^"]*)"\s*)?(\|o|\|\||\}o|\}\|)(${BODY})(o\||\|\||o\{|\|\{)\s*(?:"([^"]*)"\s*)?(${NAME})\s*(?::\s*(.*))?$`);
const KEYS = { PK: 'primary', FK: 'foreign', UK: 'candidate', UNIQUE: 'candidate' };
const unquote = (value) => { const t = value.trim(); return /^"[\s\S]*"$/.test(t) ? t.slice(1, -1) : t; };
/** One attribute line of an entity body; undefined for a separator. */
export function parseAttribute(raw) {
    let t = raw.trim();
    if (/^(--|\.\.|==|__)/.test(t))
        return 'separator';
    const stereotypes = [];
    t = t.replace(/<<\s*([^>]*?)\s*>>/g, (_all, body) => { stereotypes.push(...body.split(',').map(s => s.trim()).filter(Boolean)); return ' '; }).trim();
    const mandatory = /^\*/.test(t);
    if (mandatory)
        t = t.slice(1).trim();
    t = plain(t);
    if (!t)
        return undefined;
    const colon = /^(.*?[^:\s])\s*:(?!:)\s*(.+)$/.exec(t);
    const name = colon ? colon[1].trim() : t, type = colon ? colon[2].trim() : '';
    const keys = stereotypes.filter(s => KEYS[s.toUpperCase().replace(/\(.*$/, '')]), others = stereotypes.filter(s => !keys.includes(s));
    const key = keys[0] ? KEYS[keys[0].toUpperCase().replace(/\(.*$/, '')] : undefined;
    const comment = [...(mandatory ? ['mandatory'] : []), ...keys.slice(1), ...others].join(', ');
    return { name, type, ...(key ? { key } : {}), ...(comment ? { comment } : {}), extraKeys: keys.slice(1), mandatory };
}
export function fromPlantUmlEr(lines, context) {
    const notes = context.notes, entities = new Map(), relationships = [], comments = [];
    const alias = new Map(), floating = new Map();
    const resolve = (raw) => { const id = unquote(raw); return alias.get(id) ?? id; };
    const mandatoryMarks = [];
    let open, last, noteBlock;
    const entity = (raw, n) => {
        const id = resolve(raw);
        let found = entities.get(id);
        if (!found) {
            found = { id, attributes: [], line: n };
            entities.set(id, found);
        }
        return found;
    };
    const addNote = (target, text, n) => {
        if (target) {
            (target.notes ??= []).push(text);
            return;
        }
        comments.push('Note: ' + text);
        notes.approximated(n, 'A note that is not attached to anything is kept as a comment in the DDN text');
    };
    const closeNote = () => {
        if (!noteBlock)
            return;
        const text = noteBlock.lines.join(' ').replace(/\s+/g, ' ').trim();
        if (noteBlock.alias)
            floating.set(noteBlock.alias, { text, line: noteBlock.line, used: false });
        else
            addNote(noteBlock.target, text, noteBlock.line);
        noteBlock = undefined;
    };
    for (const { n, text } of lines) {
        const t = text.trim();
        let m;
        if (noteBlock) {
            if (/^end\s*note$/i.test(t))
                closeNote();
            else
                noteBlock.lines.push(plain(t));
            continue;
        }
        if (open) {
            if (t === '}') {
                open = undefined;
                continue;
            }
            const attribute = parseAttribute(t);
            if (attribute === 'separator') {
                notes.dropped(n, `${open.id}: separator "${t}" not carried (attributes keep their order)`);
                continue;
            }
            if (!attribute)
                continue;
            const { extraKeys, mandatory, ...plainAttribute } = attribute;
            if (extraKeys.length)
                notes.approximated(n, `${open.id}.${attribute.name}: a column has one key in DDN; ${extraKeys.join(', ')} is kept in its comment`);
            if (mandatory)
                mandatoryMarks.push(n);
            open.attributes.push(plainAttribute);
            continue;
        }
        if ((m = /^entity\s+(.+?)\s*$/i.exec(t))) {
            let rest = m[1], name, title, id, opens = false;
            const quoted = /^"([^"]+)"\s*/.exec(rest);
            if (quoted) {
                name = quoted[1];
                rest = rest.slice(quoted[0].length);
            }
            else {
                const w = /^([^\s{<#]+)\s*/.exec(rest);
                if (!w) {
                    notes.unsupported(n, 'Entity declaration not understood: ' + t);
                    continue;
                }
                name = w[1];
                rest = rest.slice(w[0].length);
            }
            id = name;
            for (let guard = 0; rest && guard < 10; guard++) {
                let p;
                if ((p = /^as\s+("[^"]+"|\S+)\s*/i.exec(rest))) {
                    title = name;
                    id = unquote(p[1]);
                }
                else if ((p = /^<<[\s\S]*?>>\s*/.exec(rest)))
                    notes.dropped(n, `Entity stereotype ${p[0].trim()} not carried`);
                else if ((p = /^#\S*\s*/.exec(rest)))
                    notes.dropped(n, `Colour "${p[0].trim()}" not carried`);
                else if ((p = /^\{\s*\}?\s*/.exec(rest)))
                    opens = !/\}/.test(p[0]);
                else if ((p = /^\[\[[^\]]*\]\]\s*/.exec(rest)))
                    notes.dropped(n, 'Link not carried');
                else {
                    notes.unsupported(n, `Part of the entity declaration not understood: ${rest}`);
                    break;
                }
                rest = rest.slice(p[0].length);
            }
            const e = entity(id, n);
            if (title)
                e.title = title;
            last = e;
            if (opens)
                open = e;
            continue;
        }
        if ((m = /^(?:floating\s+)?[hr]?note\s+(?:left|right|top|bottom)\s+of\s+("[^"]+"|[^\s:#]+)\s*(#\S+)?\s*(?::\s*(.*))?$/i.exec(t))) {
            if (m[2])
                notes.dropped(n, 'Note colour not carried');
            const target = entity(m[1], n);
            if (m[3])
                addNote(target, plain(m[3]), n);
            else
                noteBlock = { target, lines: [], line: n };
            continue;
        }
        if ((m = /^(?:floating\s+)?[hr]?note\s+(?:(?:left|right|top|bottom)\s+)?"([^"]*)"\s+as\s+(\S+)$/i.exec(t))) {
            floating.set(m[2], { text: plain(m[1]), line: n, used: false });
            continue;
        }
        if ((m = /^(?:floating\s+)?[hr]?note\s+as\s+(\S+)$/i.exec(t))) {
            noteBlock = { alias: m[1], lines: [], line: n };
            continue;
        }
        if (/^(?:floating\s+)?[hr]?note\b/i.test(t)) {
            notes.unsupported(n, 'Note form not understood: ' + t);
            continue;
        }
        if ((m = RELATION.exec(t))) {
            const [, rawA, multA, leftMark, arrow, rightMark, multB, rawB, rawLabel] = m;
            if (/\[hidden\]/i.test(arrow)) {
                notes.dropped(n, `Hidden link ${resolve(rawA)} to ${resolve(rawB)} (a layout aid) not carried`);
                continue;
            }
            if (/\[[^\]]*(?:#|bold|dashed|dotted|plain|thickness)[^\]]*\]/i.test(arrow))
                notes.dropped(n, `Link style in "${arrow}" not carried`);
            if (multA || multB)
                notes.dropped(n, `Quoted text next to a link end ("${multA ?? multB}") not carried: the cardinality marks say it`);
            const from = entity(rawA, n).id, to = entity(rawB, n).id;
            const label = rawLabel ? plain(rawLabel) : '';
            relationships.push({ from, to, fromMark: LEFT[leftMark], toMark: RIGHT[rightMark], identifying: !/\./.test(arrow.replace(/\[[^\]]*\]/g, '')), line: n, ...(label ? { text: label } : {}) });
            continue;
        }
        if ((m = new RegExp(String.raw `^(${NAME})\s*(?:"[^"]*"\s*)?(?:<\||<<|<|\*|o|#|x|\+|\^|\}|\{)?${BODY}(?:\|>|>>|>|\*|o|#|x|\+|\^|\{|\})?\s*(?:"[^"]*"\s*)?(${NAME})\s*(?::\s*.*)?$`).exec(t))) {
            const a = resolve(m[1]), b = resolve(m[2]);
            const noteA = floating.get(a), noteB = floating.get(b);
            if (noteA || noteB) {
                const note = (noteA ?? noteB);
                note.used = true;
                const target = entities.get(noteA ? b : a);
                if (target && !(noteA && noteB))
                    addNote(target, note.text, n);
                else
                    notes.unsupported(n, 'A note link that does not end at an entity is not carried');
                continue;
            }
            notes.unsupported(n, `${a} to ${b}: a link without crow's-foot marks cannot be drawn (DDN's ERD needs a cardinality at each end): ${t}`);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    closeNote();
    void last;
    if (mandatoryMarks.length)
        notes.approximated(mandatoryMarks[0], `${mandatoryMarks.length} mandatory markers (*) on attributes (first here) are kept as the word "mandatory" in the comment column`);
    for (const [id, note] of floating)
        if (!note.used) {
            comments.push(`Note ${id}: ${note.text}`);
            notes.approximated(note.line, `Note ${id} is not attached to anything; kept as a comment in the DDN text`);
        }
    if (!entities.size)
        return { ddn: '', diagram: 'er', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The entity diagram has no entities: nothing to convert' }] };
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header text not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer text not carried');
    return writeEr(entities, relationships, context.title, notes, 'er', context.direction);
}
//# sourceMappingURL=er.js.map