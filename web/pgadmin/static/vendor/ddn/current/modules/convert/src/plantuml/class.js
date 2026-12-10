import { writeClassDiagram } from '../mermaid/class.js';
import { plain } from './common.js';
const KINDS = 'abstract\\s+class|abstract|class|interface|enum|annotation|protocol|struct|exception|metaclass|stereotype|entity|dataclass|record|circle|diamond';
const DECLARATION = new RegExp(`^(${KINDS})\\s+(.+)$`, 'i');
const CONTAINER = /^(package|namespace|folder|frame|node|cloud|database|rectangle)\s+(.+?)\s*\{$/i;
export const NAME = String.raw `"[^"]+"|\.?[^\s"\-.=<>*#+^|(){}\[\]:,;]+(?:\.[^\s"\-.=<>*#+^|(){}\[\]:,;]+)*`;
export const BODY = String.raw `[-.=]+(?:\[[^\]]*\])?(?:(?:up|down|left|right|u|d|l|r)\b)?(?:\[[^\]]*\])?[-.=]*`;
export const relationPattern = (name) => new RegExp(String.raw `^(${name})\s*(?:"([^"]*)"\s*)?(<\||<<|<|\*|o|#|x|\+|\^|\}|\{|\(\))?(${BODY})(\|>|>>|>|\*|o|#|x|\+|\^|\{|\}|\(\))?\s*(?:"([^"]*)"\s*)?(${name})\s*(?::\s*(.*))?$`);
const RELATION = relationPattern(NAME);
const VISIBILITY = { '+': 'public', '-': 'private', '#': 'protected', '~': 'package' };
const STEREOTYPE_WORDS = new Set(['annotation', 'protocol', 'struct', 'exception', 'metaclass', 'stereotype', 'entity', 'dataclass', 'record']);
const MODIFIER = /\s*\{(static|abstract|field|method|classifier)\}\s*/i;
const unquote = (value) => { const t = value.trim(); return /^"[\s\S]*"$/.test(t) ? t.slice(1, -1) : t; };
/** Split on commas that are not inside <> () []. */
const splitTop = (text) => {
    const parts = [];
    let depth = 0, current = '';
    for (const c of text) {
        if ('<([{'.includes(c))
            depth++;
        else if ('>)]}'.includes(c))
            depth--;
        if (c === ',' && depth <= 0) {
            parts.push(current.trim());
            current = '';
        }
        else
            current += c;
    }
    if (current.trim())
        parts.push(current.trim());
    return parts.filter(Boolean);
};
/** One member line, taken apart; 'separator' for a compartment separator, undefined for nothing. */
export function parseMember(raw, literal) {
    let t = plain(raw).replace(/;$/, '').trim();
    if (/^(--|\.\.|==|__)/.test(t))
        return 'separator';
    let isStatic = false, isAbstract = false, force;
    for (let m; (m = MODIFIER.exec(t));) {
        const word = m[1].toLowerCase();
        if (word === 'static' || word === 'classifier')
            isStatic = true;
        else if (word === 'abstract')
            isAbstract = true;
        else
            force = word === 'field' ? 'attribute' : 'operation';
        t = (t.slice(0, m.index) + ' ' + t.slice(m.index + m[0].length)).trim();
    }
    const visibility = VISIBILITY[t[0] ?? ''];
    if (visibility)
        t = t.slice(1).trim();
    if (!t)
        return undefined;
    const flags = { ...(visibility ? { visibility } : {}), ...(isStatic ? { static: true } : {}), ...(isAbstract ? { abstract: true } : {}) };
    if (literal && force !== 'operation')
        return { name: t, kind: 'literal', ...flags };
    const open = t.indexOf('(');
    if (force === 'operation' || (open >= 0 && force !== 'attribute')) {
        if (open < 0)
            return { name: t, kind: 'operation', ...flags };
        let depth = 0, close = -1;
        for (let i = open; i < t.length; i++) {
            if (t[i] === '(')
                depth++;
            else if (t[i] === ')' && --depth === 0) {
                close = i;
                break;
            }
        }
        if (close < 0)
            return { name: t, kind: 'operation', ...flags };
        const before = t.slice(0, open).trim(), signature = t.slice(open, close + 1), after = t.slice(close + 1).trim();
        let name = before, type;
        const typed = /^(.*\S)\s+(\S+)$/.exec(before);
        if (typed) {
            type = typed[1].trim();
            name = typed[2];
        }
        let tail = '';
        if (after.startsWith(':'))
            type = after.slice(1).trim() || type;
        else if (after)
            tail = ' ' + after;
        return { name: name + signature + tail, kind: 'operation', ...(type ? { type } : {}), ...flags };
    }
    const colon = /^(.*?[^:\s])\s*:(?!:)\s*(.+)$/.exec(t);
    if (colon)
        return { name: colon[1].trim(), type: colon[2].trim(), kind: 'attribute', ...flags };
    return { name: t, kind: 'attribute', ...flags };
}
export function fromPlantUmlClass(lines, context) {
    const notes = context.notes, classes = new Map(), packages = new Map(), relations = [], comments = [];
    const alias = new Map(), noteAliases = new Map(), junctions = new Set();
    const frames = [];
    const resolve = (raw) => { const id = unquote(raw).replace(/^\.(?=[^.])/, ''); return alias.get(id) ?? id; };
    const currentPackage = () => { for (let i = frames.length - 1; i >= 0; i--) {
        const f = frames[i];
        if (f.type === 'package')
            return f.id;
    } return undefined; };
    let last, lastRelation, body, noteBlock;
    const klass = (raw, n) => {
        const id = resolve(raw);
        let found = classes.get(id);
        if (!found) {
            const pkg = currentPackage();
            found = { id, members: [], line: n, ...(pkg ? { pkg } : {}) };
            classes.set(id, found);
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
    const attachToLink = (text, n) => {
        if (!lastRelation) {
            notes.unsupported(n, 'A note on a link with no link before it is not carried');
            return;
        }
        (lastRelation.notes ??= []).push(text);
        notes.approximated(n, `${lastRelation.from} to ${lastRelation.to}: the note on the link is kept in the link's notes`);
    };
    const closeNote = () => {
        if (!noteBlock)
            return;
        const text = noteBlock.lines.join(' ').replace(/\s+/g, ' ').trim();
        if (noteBlock.alias)
            noteAliases.set(noteBlock.alias, { text, line: noteBlock.line, used: false });
        else if (noteBlock.link)
            attachToLink(text, noteBlock.line);
        else
            addNote(noteBlock.target, text, noteBlock.line);
        noteBlock = undefined;
    };
    const declare = (word, rest, n) => {
        // name, then in any order: <generics>, <<stereotypes>>, as ALIAS, #colour, [[url]], extends/implements, {
        let text = rest.trim(), name;
        const quoted = /^"([^"]+)"\s*/.exec(text);
        if (quoted) {
            name = quoted[1];
            text = text.slice(quoted[0].length);
        }
        else {
            const m = /^([^\s{<#;]+)\s*/.exec(text);
            if (!m) {
                notes.unsupported(n, 'Declaration not understood: ' + word + ' ' + rest);
                return undefined;
            }
            name = m[1];
            text = text.slice(m[0].length);
        }
        let id = name, title, open = false;
        const stereotypes = [], templates = [], extendsList = [], implementsList = [];
        for (let guard = 0; text && guard < 30; guard++) {
            let m;
            if ((m = /^<<\s*([\s\S]*?)\s*>>\s*/.exec(text))) {
                const stereotype = m[1].replace(/^\(\s*\S\s*,\s*#?\w+\s*\)\s*/, spot => { notes.dropped(n, `Spot "${spot.trim()}" in a stereotype not carried`); return ''; });
                if (stereotype)
                    stereotypes.push(stereotype);
            }
            else if ((m = /^<([^<>]*(?:<[^<>]*>[^<>]*)*)>\s*/.exec(text)))
                templates.push(...splitTop(m[1]));
            else if ((m = /^as\s+("[^"]+"|\S+)\s*/i.exec(text))) {
                title = name;
                id = unquote(m[1]);
            }
            else if ((m = /^#\S*\s*/.exec(text)))
                notes.dropped(n, `Colour "${m[0].trim()}" not carried`);
            else if ((m = /^\[\[[^\]]*\]\]\s*/.exec(text)))
                notes.dropped(n, 'Link not carried');
            else if ((m = /^extends\s+(.+?)(?=\s+implements\b|\s*\{|\s*$)\s*/i.exec(text)))
                extendsList.push(...splitTop(m[1]));
            else if ((m = /^implements\s+(.+?)(?=\s+extends\b|\s*\{|\s*$)\s*/i.exec(text)))
                implementsList.push(...splitTop(m[1]));
            else if ((m = /^\{\s*\}?\s*/.exec(text)))
                open = !/\}/.test(m[0]);
            else if ((m = /^;\s*/.exec(text))) { /* nothing */ }
            else {
                notes.unsupported(n, `Part of the declaration not understood: ${text}`);
                break;
            }
            text = text.slice(m[0].length);
        }
        if (/^(circle|diamond)$/i.test(word)) {
            junctions.add(id);
            notes.unsupported(n, `"${word} ${name}" (a junction point) cannot be drawn in a class diagram; links to it are not carried`);
            return undefined;
        }
        if (!/^"/.test(rest.trim()) && /\./.test(name) && !title)
            notes.approximated(n, `${name}: the dotted name is kept whole (PlantUML would place it in a namespace by its dots)`);
        const k = klass(id, n);
        if (title)
            k.title = title;
        const kind = word.toLowerCase().replace(/\s+/g, ' ');
        if (kind === 'interface')
            k.role = 'uml.interface';
        else if (kind === 'enum')
            k.role = 'uml.enumeration';
        else {
            k.role = 'uml.class';
            if (kind === 'abstract class' || kind === 'abstract')
                stereotypes.unshift('abstract');
            else if (STEREOTYPE_WORDS.has(kind))
                stereotypes.unshift(kind);
        }
        if (stereotypes.length)
            k.stereotype = [k.stereotype, ...stereotypes].filter(Boolean).join(', ');
        if (templates.length) {
            if (templates.length > 8)
                notes.dropped(n, `${id}: more than 8 template parameters; the first 8 are kept`);
            k.templates = templates.slice(0, 8);
        }
        for (const parent of extendsList)
            relations.push({ from: k.id, to: klass(parent, n).id, kind: 'Rinherit solid', line: n });
        for (const parent of implementsList)
            relations.push({ from: k.id, to: klass(parent, n).id, kind: 'Rinherit dashed', line: n });
        if (open)
            body = k;
        return k;
    };
    const notePrefix = String.raw `(?:floating\s+)?[hr]?note`;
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
        if (body) {
            if (t === '}') {
                body = undefined;
                continue;
            }
            if ((m = /^<<\s*(.+?)\s*>>$/.exec(t))) {
                body.stereotype = [body.stereotype, m[1]].filter(Boolean).join(', ');
                continue;
            }
            const member = parseMember(t, body.role === 'uml.enumeration');
            if (member === 'separator') {
                notes.dropped(n, `${body.id}: compartment separator "${t}" not carried (members keep their order)`);
                continue;
            }
            if (member)
                body.members.push({ text: t, line: n, parsed: member });
            continue;
        }
        if (t === '}') {
            if (frames.length)
                frames.pop();
            else
                notes.unsupported(n, 'A closing brace with nothing open');
            continue;
        }
        if (/^together\s*\{$/i.test(t)) {
            frames.push({ type: 'together' });
            notes.dropped(n, '"together" grouping is a layout hint, not carried');
            continue;
        }
        if ((m = CONTAINER.exec(t))) {
            const rest = m[2].replace(/<<[^>]*>>/g, ' ').replace(/#\S+/g, ' ').replace(/\s+/g, ' ').trim();
            if (/<<[^>]*>>|#\S+/.test(m[2]))
                notes.dropped(n, `${m[1].toLowerCase()} stereotype or colour not carried`);
            const named = /^(?:"([^"]+)"|(\S+))(?:\s+as\s+(\S+))?$/i.exec(rest);
            const title = named ? (named[1] ?? named[2]) : rest, id = (named?.[3] ?? title).replace(/^"|"$/g, '');
            if (!/^(package|namespace)$/i.test(m[1]))
                notes.approximated(n, `"${m[1].toLowerCase()} ${title}" is drawn as a package`);
            if (!packages.has(id)) {
                const parent = currentPackage();
                packages.set(id, { id, title, line: n, ...(parent ? { parent } : {}) });
            }
            frames.push({ type: 'package', id });
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+(?:left|right|top|bottom)?\s*of\s+("[^"]+"|[^\s:#]+?)(?:::\S+)?\s*(#\S+)?\s*(?::\s*(.*))?$`, 'i').exec(t)) || (m = new RegExp(String.raw `^${notePrefix}\s+(?:left|right|top|bottom)\s*(#\S+)?\s*(?::\s*(.*))?$`, 'i').exec(t))) {
            const withTarget = /\bof\b/i.test(t.split(':')[0]), colour = withTarget ? m[2] : m[1], inline = withTarget ? m[3] : m[2];
            if (colour)
                notes.dropped(n, 'Note colour not carried');
            const target = withTarget ? klass(m[1], n) : last;
            if (withTarget && /::/.test(t.split(/\s:\s|:\s/)[0]))
                notes.approximated(n, 'A note on a member is attached to its class');
            if (inline)
                addNote(target, plain(inline), n);
            else
                noteBlock = { ...(target ? { target } : {}), lines: [], line: n };
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+on\s+link\s*(#\S+)?\s*(?::\s*(.*))?$`, 'i').exec(t))) {
            if (m[1])
                notes.dropped(n, 'Note colour not carried');
            if (m[2])
                attachToLink(plain(m[2]), n);
            else
                noteBlock = { link: true, lines: [], line: n };
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+(?:(?:left|right|top|bottom)\s+)?"([^"]*)"\s+as\s+(\S+)\s*(#\S+)?$`, 'i').exec(t))) {
            noteAliases.set(m[2], { text: plain(m[1]), line: n, used: false });
            if (m[3])
                notes.dropped(n, 'Note colour not carried');
            continue;
        }
        if ((m = new RegExp(String.raw `^${notePrefix}\s+as\s+(\S+)\s*(#\S+)?$`, 'i').exec(t))) {
            noteBlock = { alias: m[1], lines: [], line: n };
            if (m[2])
                notes.dropped(n, 'Note colour not carried');
            continue;
        }
        if (new RegExp(String.raw `^${notePrefix}\b`, 'i').test(t) && !/^notes?\s*:?\s*[-.=<>]/.test(t)) {
            notes.unsupported(n, 'Note form not understood: ' + t);
            continue;
        }
        if ((m = /^\(\s*("[^"]+"|[^,()]+?)\s*,\s*("[^"]+"|[^,()]+?)\s*\)\s*(?:\.\.|--|-|\.)\s*("[^"]+"|\S+)$/.exec(t))) {
            const a = klass(m[1], n), b = klass(m[2], n), cls = klass(m[3], n);
            let rel = [...relations].reverse().find(r => (r.from === a.id && r.to === b.id) || (r.from === b.id && r.to === a.id));
            if (!rel) {
                rel = { from: a.id, to: b.id, kind: 'solid', line: n };
                relations.push(rel);
                notes.approximated(n, `${a.id} and ${b.id} have no link of their own; the association class ${cls.id} is drawn on a plain association between them`);
            }
            rel.associationClass = cls.id;
            continue;
        }
        if ((m = DECLARATION.exec(t))) {
            const k = declare(m[1], m[2], n);
            if (k)
                last = k;
            continue;
        }
        if (/^(?:url|link)\s+(?:of|for)\s+/i.test(t)) {
            notes.dropped(n, 'Link not carried');
            continue;
        }
        if ((m = RELATION.exec(t))) {
            const [, rawA, multA, leftToken, arrow, rightToken, multB, rawB, rawLabel] = m;
            const idA = resolve(rawA), idB = resolve(rawB);
            const noteA = noteAliases.get(idA), noteB = noteAliases.get(idB);
            if (noteA || noteB) {
                const note = (noteA ?? noteB), other = noteA ? idB : idA;
                note.used = true;
                if (noteA && noteB)
                    notes.unsupported(n, 'A link between two notes is not carried');
                else if (/^\(/.test(other))
                    notes.unsupported(n, 'A note attached to a link point is not carried');
                else
                    addNote(klass(other, n), note.text, n);
                continue;
            }
            if (/\[hidden\]/i.test(arrow)) {
                notes.dropped(n, `Hidden link ${idA} to ${idB} (a layout aid) not carried`);
                continue;
            }
            if (junctions.has(idA) || junctions.has(idB)) {
                notes.unsupported(n, `Link ${idA} to ${idB} involves a junction point and is not carried`);
                continue;
            }
            if (/\[[^\]]*(?:#|bold|dashed|dotted|plain|thickness)[^\]]*\]/i.test(arrow))
                notes.dropped(n, `Link style in "${arrow}" not carried`);
            if (/=/.test(arrow))
                notes.dropped(n, 'Thick link style not carried');
            const a = klass(rawA, n), b = klass(rawB, n);
            let left = leftToken, right = rightToken;
            if (left === '()' || right === '()') {
                const ball = left === '()' ? a : b, user = left === '()' ? b : a;
                if (ball.role && ball.role !== 'uml.interface') {
                    notes.approximated(n, `${ball.id} is drawn as a lollipop interface but is declared as another kind; the lollipop is not carried`);
                    if (left === '()')
                        left = undefined;
                    else
                        right = undefined;
                }
                else {
                    ball.role = 'uml.interface';
                    const rel = { from: user.id, to: ball.id, kind: 'solid', role: 'uml.provided', line: n, ...(rawLabel ? { text: plain(rawLabel) } : {}) };
                    if (multA || multB)
                        notes.dropped(n, `${user.id} to ${ball.id}: multiplicities on a lollipop link are not carried`);
                    relations.push(rel);
                    lastRelation = rel;
                    continue;
                }
            }
            const semantic = (token) => {
                switch (token) {
                    case '<|':
                    case '|>':
                    case '^': return 'inherit';
                    case '<':
                    case '<<':
                    case '>':
                    case '>>': return 'arrow';
                    case '*': return 'composition';
                    case 'o': return 'aggregation';
                    case undefined: return undefined;
                    case 'x':
                        notes.dropped(n, `${idA} to ${idB}: the "not navigable" cross end is not carried`);
                        return undefined;
                    case '#':
                        notes.dropped(n, `${idA} to ${idB}: the square end "#" has no DDN counterpart and is not carried`);
                        return undefined;
                    case '+':
                        notes.approximated(n, `${idA} to ${idB}: the nested ("+") end is drawn as a plain association end`);
                        return undefined;
                    default:
                        notes.dropped(n, `${idA} to ${idB}: the end mark "${token}" is not carried`);
                        return undefined;
                }
            };
            const l = semantic(left), r = semantic(right), dashed = /\./.test(arrow.replace(/\[[^\]]*\]/g, ''));
            const kind = [l ? 'L' + l : '', r ? 'R' + r : '', dashed ? 'dashed' : 'solid'].filter(Boolean).join(' ');
            let label = rawLabel ? plain(rawLabel) : '';
            if (/\s[<>]$/.test(label) || /^[<>]\s/.test(label) || /^[<>]$/.test(label)) {
                label = label.replace(/\s*[<>]$/, '').replace(/^[<>]\s*/, '').trim();
                notes.approximated(n, `${idA} to ${idB}: the reading-direction arrow in the label is not drawn`);
            }
            const rel = { from: a.id, to: b.id, kind, line: n, ...(multA ? { fromMult: multA } : {}), ...(multB ? { toMult: multB } : {}), ...(label ? { text: label } : {}) };
            relations.push(rel);
            lastRelation = rel;
            continue;
        }
        if ((m = /^("[^"]+"|[^\s:]+)\s*:\s*(.+)$/.exec(t))) {
            const k = klass(m[1], n), member = parseMember(m[2], k.role === 'uml.enumeration');
            if (member === 'separator')
                notes.dropped(n, `${k.id}: compartment separator not carried`);
            else if (member)
                k.members.push({ text: m[2], line: n, parsed: member });
            last = k;
            continue;
        }
        if (/^(object|map)\s+\S/i.test(t)) {
            notes.unsupported(n, `"${t.split(/\s+/).slice(0, 2).join(' ')}": objects and maps cannot be mixed into a class diagram here; convert them as an object diagram (a diagram with only object/map elements)`);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (frames.length)
        notes.unsupported(lines.at(-1)?.n ?? 0, 'A package block is not closed with }; what was read is kept');
    if (body)
        notes.unsupported(body.line, `${body.id}: the { block is not closed with }; what was read is kept`);
    closeNote();
    for (const [id, note] of noteAliases)
        if (!note.used) {
            comments.push(`Note ${id}: ${note.text}`);
            notes.approximated(note.line, `Note ${id} is not attached to anything; kept as a comment in the DDN text`);
        }
    if (!classes.size)
        return { ddn: '', diagram: 'class', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The class diagram has no classes: nothing to convert' }] };
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header text not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer text not carried');
    const result = writeClassDiagram({ classes, relations, comments, packages, exact: true, ...(context.direction ? { direction: context.direction } : {}) }, context.title, notes);
    return { ...result, diagram: 'class' };
}
//# sourceMappingURL=class.js.map