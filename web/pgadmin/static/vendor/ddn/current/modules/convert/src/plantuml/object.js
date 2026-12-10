import { Names, q, Writer } from '../common.js';
import { relationPattern } from './class.js';
import { plain } from './common.js';
const NAME = String.raw `"[^"]+"|\.?[^\s"\-.=<>*#+^|(){}\[\]:,;]+(?:(?:\.|::)[^\s"\-.=<>*#+^|(){}\[\]:,;]+)*`;
const RELATION = relationPattern(NAME);
const unquote = (value) => { const t = value.trim(); return /^"[\s\S]*"$/.test(t) ? t.slice(1, -1) : t; };
/** Creole text without the unquoting `plain` does (values keep their quotes). */
const text = (value) => plain('​' + value).replace(/^​/, '').trim();
export function fromPlantUmlObject(lines, context) {
    const notes = context.notes, objects = new Map(), links = [], comments = [];
    const floating = new Map();
    const resolve = (raw) => unquote(raw).replace(/^\.(?=[^.])/, '');
    const object = (raw, n) => {
        const id = resolve(raw);
        let found = objects.get(id);
        if (!found) {
            found = { id, map: false, slots: [], notes: [], line: n };
            objects.set(id, found);
        }
        return found;
    };
    /** An endpoint such as `o1::field`: the object, with the part after :: noted. */
    const endpoint = (raw, n) => {
        const id = resolve(raw), at = id.indexOf('::');
        if (at > 0 && objects.has(id.slice(0, at))) {
            notes.approximated(n, `${id}: a link to a single field is drawn to the whole object ${id.slice(0, at)}`);
            return objects.get(id.slice(0, at));
        }
        return object(id, n);
    };
    const addNote = (target, value, n) => {
        if (target) {
            target.notes.push(value);
            return;
        }
        comments.push('Note: ' + value);
        notes.approximated(n, 'A note that is not attached to anything is kept as a comment in the DDN text');
    };
    let body, last, lastLink, depth = 0;
    let noteBlock;
    const closeNote = () => {
        if (!noteBlock)
            return;
        const value = noteBlock.lines.join(' ').replace(/\s+/g, ' ').trim();
        if (noteBlock.alias)
            floating.set(noteBlock.alias, { text: value, line: noteBlock.line, used: false });
        else if (noteBlock.link)
            attachLink(value, noteBlock.line);
        else
            addNote(noteBlock.target, value, noteBlock.line);
        noteBlock = undefined;
    };
    const attachLink = (value, n) => {
        if (!lastLink) {
            notes.unsupported(n, 'A note on a link with no link before it is not carried');
            return;
        }
        lastLink.notes.push(value);
        notes.approximated(n, `${lastLink.from} to ${lastLink.to}: the note on the link is kept in the link's notes`);
    };
    const slot = (target, raw, n) => {
        const t = raw.trim().replace(/;$/, '');
        if (!t || /^(--|\.\.|==|__)/.test(t)) {
            if (t)
                notes.dropped(n, `${target.id}: separator "${t}" not carried`);
            return;
        }
        let m;
        if (target.map && (m = /^(.+?)\s*(\*?-+>|\*?\.+>)\s*(\S.*)$/.exec(t)) && !/=>/.test(m[1])) {
            const to = object(m[3], n);
            links.push({ from: target.id, to: to.id, text: text(m[1]), notes: [], line: n, ...(m[2].startsWith('*') ? { source: 'diamond' } : {}), ...(/>$/.test(m[2]) ? { target: 'open' } : {}) });
            notes.approximated(n, `${target.id}: the entry link "${text(m[1])}" is drawn from the map as a whole, labelled with the entry key`);
            return;
        }
        if ((m = /^(.+?)\s*=>\s*(.*)$/.exec(t)) && target.map) {
            target.slots.push({ name: text(m[1]), ...(m[2] ? { value: text(m[2]) } : {}) });
            return;
        }
        if ((m = /^(.+?)\s*(?:=|:)\s*(.*)$/.exec(t))) {
            target.slots.push({ name: text(m[1]), ...(m[2] ? { value: text(m[2]) } : {}) });
            return;
        }
        target.slots.push({ name: text(t) });
    };
    const declare = (word, rest, n) => {
        let r = rest.trim(), name;
        const quoted = /^"([^"]+)"\s*/.exec(r);
        if (quoted) {
            name = quoted[1];
            r = r.slice(quoted[0].length);
        }
        else {
            const w = /^([^\s{<#;]+)\s*/.exec(r);
            if (!w) {
                notes.unsupported(n, `Declaration not understood: ${word} ${rest}`);
                return undefined;
            }
            name = w[1];
            r = r.slice(w[0].length);
        }
        let id = name, title, opens = false;
        const stereotypes = [];
        for (let guard = 0; r && guard < 20; guard++) {
            let m;
            if ((m = /^as\s+("[^"]+"|\S+)\s*/i.exec(r))) {
                title = name;
                id = unquote(m[1]);
            }
            else if ((m = /^<<\s*([\s\S]*?)\s*>>\s*/.exec(r))) {
                const s = m[1].replace(/^\(\s*\S\s*,\s*#?\w+\s*\)\s*/, spot => { notes.dropped(n, `Spot "${spot.trim()}" in a stereotype not carried`); return ''; });
                if (s)
                    stereotypes.push(s);
            }
            else if ((m = /^#\S*\s*/.exec(r)))
                notes.dropped(n, `Colour "${m[0].trim()}" not carried`);
            else if ((m = /^\[\[[^\]]*\]\]\s*/.exec(r)))
                notes.dropped(n, 'Link not carried');
            else if ((m = /^\{\s*\}?\s*/.exec(r)))
                opens = !/\}/.test(m[0]);
            else if ((m = /^;\s*/.exec(r))) { /* nothing */ }
            else {
                notes.unsupported(n, `Part of the declaration not understood: ${r}`);
                break;
            }
            r = r.slice(m[0].length);
        }
        const o = object(id, n);
        o.map = /^map$/i.test(word);
        if (title)
            o.title = title;
        if (stereotypes.length) {
            o.stereotype = stereotypes.join(', ');
            notes.approximated(n, `${id}: stereotype «${o.stereotype}» kept in its title`);
        }
        if (opens)
            body = o;
        return o;
    };
    const notePrefix = String.raw `(?:floating\s+)?[hr]?note`;
    for (const { n, text: line } of lines) {
        const t = line.trim();
        let m;
        if (noteBlock) {
            if (/^end\s*note$/i.test(t))
                closeNote();
            else
                noteBlock.lines.push(plain(t));
            continue;
        }
        if (body) {
            if (t === '}') {
                body = undefined;
                continue;
            }
            slot(body, t, n);
            continue;
        }
        if (t === '}') {
            if (depth > 0)
                depth--;
            else
                notes.unsupported(n, 'A closing brace with nothing open');
            continue;
        }
        if (/^(package|namespace|folder|frame|node|cloud|database|rectangle|together)\b.*\{$/i.test(t)) {
            depth++;
            notes.dropped(n, `Grouping "${t.replace(/\s*\{$/, '')}" not carried (objects are listed without the group)`);
            continue;
        }
        if ((m = /^(object|map)\s+(.+)$/i.exec(t))) {
            const o = declare(m[1], m[2], n);
            if (o)
                last = o;
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+(?:left|right|top|bottom)?\s*of\s+("[^"]+"|[^\s:#]+?)(?:::\S+)?\s*(#\S+)?\s*(?::\s*(.*))?$`, 'i').exec(t)) || (m = new RegExp(String.raw `^${notePrefix}\s+(?:left|right|top|bottom)\s*(#\S+)?\s*(?::\s*(.*))?$`, 'i').exec(t))) {
            const withTarget = /\bof\b/i.test(t.split(':')[0]), colour = withTarget ? m[2] : m[1], inline = withTarget ? m[3] : m[2];
            if (colour)
                notes.dropped(n, 'Note colour not carried');
            const target = withTarget ? object(m[1], n) : last;
            if (inline)
                addNote(target, plain(inline), n);
            else
                noteBlock = { ...(target ? { target } : {}), lines: [], line: n };
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+on\s+link\s*(#\S+)?\s*(?::\s*(.*))?$`, 'i').exec(t))) {
            if (m[2])
                attachLink(plain(m[2]), n);
            else
                noteBlock = { link: true, lines: [], line: n };
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+(?:(?:left|right|top|bottom)\s+)?"([^"]*)"\s+as\s+(\S+)$`, 'i').exec(t))) {
            floating.set(m[2], { text: plain(m[1]), line: n, used: false });
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+as\s+(\S+)$`, 'i').exec(t))) {
            noteBlock = { alias: m[1], lines: [], line: n };
            continue;
        }
        if (new RegExp(String.raw `^${notePrefix}\b`, 'i').test(t)) {
            notes.unsupported(n, 'Note form not understood: ' + t);
            continue;
        }
        if (/^(?:url|link)\s+(?:of|for)\s+/i.test(t)) {
            notes.dropped(n, 'Link not carried');
            continue;
        }
        if ((m = RELATION.exec(t))) {
            const [, rawA, multA, leftToken, arrow, rightToken, multB, rawB, rawLabel] = m;
            const idA = resolve(rawA), idB = resolve(rawB), noteA = floating.get(idA), noteB = floating.get(idB);
            if (noteA || noteB) {
                const note = (noteA ?? noteB);
                note.used = true;
                if (noteA && noteB)
                    notes.unsupported(n, 'A link between two notes is not carried');
                else
                    addNote(endpoint(noteA ? rawB : rawA, n), note.text, n);
                continue;
            }
            if (/\[hidden\]/i.test(arrow)) {
                notes.dropped(n, `Hidden link ${idA} to ${idB} (a layout aid) not carried`);
                continue;
            }
            if (/\[[^\]]*(?:#|bold|dashed|dotted|plain|thickness)[^\]]*\]/i.test(arrow))
                notes.dropped(n, `Link style in "${arrow}" not carried`);
            const a = endpoint(rawA, n), b = endpoint(rawB, n);
            if (a === b) {
                notes.unsupported(n, `${a.id} to itself: DDN does not allow a link from an object to itself`);
                continue;
            }
            if (leftToken === '()' || rightToken === '()')
                notes.dropped(n, `${a.id} to ${b.id}: the lollipop end is not carried`);
            if (/\./.test(arrow.replace(/\[[^\]]*\]/g, '')))
                notes.approximated(n, `${a.id} to ${b.id}: a dotted link is drawn as a solid one`);
            const link = { from: a.id, to: b.id, notes: [], line: n, ...(multA ? { fromMult: multA } : {}), ...(multB ? { toMult: multB } : {}), ...(rawLabel ? { text: plain(rawLabel).replace(/\s*[<>]$/, '').replace(/^[<>]\s*/, '') } : {}) };
            const end = (token, side) => {
                switch (token) {
                    case undefined:
                    case '()': return;
                    case '<|':
                    case '|>':
                    case '^':
                        link[side] = 'triangle';
                        return;
                    case '<':
                    case '<<':
                    case '>':
                    case '>>':
                        link[side] = 'open';
                        return;
                    case '*':
                        link[side] = 'diamond';
                        return;
                    case 'o':
                        if (side === 'source')
                            link.hollowSource = true;
                        else
                            link.hollowTarget = true;
                        return;
                    case 'x':
                        notes.dropped(n, `${a.id} to ${b.id}: the "not navigable" cross end is not carried`);
                        return;
                    case '#':
                        notes.dropped(n, `${a.id} to ${b.id}: the square end "#" has no DDN counterpart and is not carried`);
                        return;
                    case '+':
                        notes.approximated(n, `${a.id} to ${b.id}: the nested ("+") end is drawn as a plain link end`);
                        return;
                    default: notes.dropped(n, `${a.id} to ${b.id}: the end mark "${token}" is not carried`);
                }
            };
            end(leftToken, 'source');
            end(rightToken, 'target');
            if (rawLabel && /^[<>]|[<>]$/.test(plain(rawLabel)) && /\s[<>]$|^[<>]\s/.test(plain(rawLabel)))
                notes.approximated(n, `${a.id} to ${b.id}: the reading-direction arrow in the label is not drawn`);
            links.push(link);
            lastLink = link;
            continue;
        }
        if ((m = /^("[^"]+"|[^\s:]+)\s*:\s*(.+)$/.exec(t))) {
            const o = object(m[1], n);
            slot(o, m[2], n);
            last = o;
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (body)
        notes.unsupported(body.line, `${body.id}: the { block is not closed with }; what was read is kept`);
    closeNote();
    for (const [id, note] of floating)
        if (!note.used) {
            comments.push(`Note ${id}: ${note.text}`);
            notes.approximated(note.line, `Note ${id} is not attached to anything; kept as a comment in the DDN text`);
        }
    if (!objects.size)
        return { ddn: '', diagram: 'object', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The object diagram has no objects: nothing to convert' }] };
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header text not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer text not carried');
    const names = new Names(), out = new Writer(), PROFILE = 'uml.object@2';
    const viewName = names.fresh(context.title ?? 'Objects');
    const ids = new Map([...objects.keys()].map(id => [id, names.name(id)]));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    if (context.direction)
        out.line(1, 'with').block(2, { layout: { direction: context.direction } });
    for (const o of objects.values()) {
        const name = ids.get(o.id), shown = (o.stereotype ? `«${o.stereotype}» ` : '') + (o.title ?? o.id);
        out.line(1, `element ${q(name)} as record` + (shown !== name ? ' : ' + q(shown) : ''));
        if (o.notes.length)
            out.line(2, 'with').block(3, { notes: o.notes.map(value => ({ text: value, format: 'plain' })) });
        if (o.slots.length) {
            const values = o.slots.some(s => s.value !== undefined);
            out.line(2, 'data').line(3, values ? 'field.value' : 'field');
            for (const s of o.slots)
                out.line(3, q(s.name) + (values ? '.' + (s.value !== undefined ? q(s.value) : '') : '').replace(/\.$/, ''));
        }
    }
    for (const c of comments)
        out.comment(1, c);
    for (const l of links) {
        out.line(1, `connect ${q(ids.get(l.from))} to ${q(ids.get(l.to))} as uml.link` + (l.text ? ' : ' + q(l.text) : ''));
        const marks = { ...(l.source ? { source_mark: l.source } : {}), ...(l.target ? { target_mark: l.target } : {}) };
        const hollow = { ...(l.hollowSource ? { source: { mark: 'hollow-diamond' } } : {}), ...(l.hollowTarget ? { target: { mark: 'hollow-diamond' } } : {}) };
        const ends = { ...(l.fromMult ? { source: { multiplicity: l.fromMult } } : {}), ...(l.toMult ? { target: { multiplicity: l.toMult } } : {}) };
        const body2 = {};
        if (Object.keys(marks).length)
            body2.properties = marks;
        if (Object.keys(hollow).length)
            body2.qualifiers = hollow;
        if (Object.keys(ends).length)
            body2.metadata = { x_endlabels: ends };
        if (l.notes.length)
            body2.notes = l.notes.map(value => ({ text: value, format: 'plain' }));
        if (Object.keys(body2).length)
            out.line(2, 'with').block(3, body2);
    }
    return { ddn: out.toString(), diagram: 'object', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=object.js.map