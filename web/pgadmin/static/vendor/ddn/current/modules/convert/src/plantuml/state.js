import { writeState } from '../mermaid/state.js';
import { plain } from './common.js';
const PROFILE = 'uml.statemachine@1';
const STEREOTYPES = {
    choice: 'choice', fork: 'forkjoin', join: 'forkjoin', start: 'initial', end: 'final', entrypoint: 'entrypoint', exitpoint: 'exitpoint',
};
const AS_STATE = new Set(['inputpin', 'outputpin', 'expansioninput', 'expansionoutput', 'sdlreceive']);
const REF = String.raw `\[\*\]|\[H\*?\]|"[^"]+"|[\p{L}\p{N}_.$]+(?:\[H\*?\])?`;
const TRANSITION = new RegExp(String.raw `^(${REF})\s*(<?)((?:-+|\.+)(?:\[[^\]]*\])?[A-Za-z]*(?:-+|\.+)*)(>?)\s*(${REF})\s*(?::\s*(.*))?$`, 'u');
/** `event [guard] / effect`: the parts of a transition label, when it has that shape. */
function parts(text) {
    let rest = text.trim(), effect, guard;
    const slash = /(^|\s|\])\/(\s|$)/.exec(rest);
    if (slash) {
        effect = rest.slice(slash.index + slash[0].length).trim();
        rest = rest.slice(0, slash.index + slash[1].length).trim();
    }
    const bracket = /\[([^\]]*)\]\s*$/.exec(rest);
    if (bracket) {
        guard = bracket[1].trim();
        rest = rest.slice(0, bracket.index).trim();
    }
    return { ...(rest ? { event: rest } : {}), ...(guard ? { guard } : {}), ...(effect ? { effect } : {}) };
}
export function fromPlantUmlState(lines, context) {
    const notes = context.notes;
    const states = new Map(), transitions = [], comments = [];
    const frames = [];
    const titles = new Map(); // long name → id, so a quoted long name finds its state
    let lastLink = '';
    let block;
    const frame = () => frames[frames.length - 1];
    const ensure = (id, line) => {
        let s = states.get(id);
        if (!s) {
            const f = frame();
            s = { id, kind: 'state', line, ...(f ? { parent: f.owner, ...(f.section ? { section: f.section } : {}) } : {}) };
            states.set(id, s);
        }
        return s;
    };
    const join = (a, b) => a ? a + '; ' + b : b;
    const describe = (s, text) => {
        const t = plain(text);
        let m;
        if (!t)
            return;
        if ((m = /^(entry|exit|do)\s*\/\s*(.+)$/i.exec(t))) {
            const key = m[1].toLowerCase();
            if (key === 'entry')
                s.entry = join(s.entry, m[2]);
            else if (key === 'exit')
                s.exit = join(s.exit, m[2]);
            else
                s.doing = join(s.doing, m[2]);
            return;
        }
        if (/\s\/\s|^\/\s/.test(t)) {
            const internal = (s.internal ??= []);
            if (internal.length < 12)
                internal.push(t);
            else {
                s.description = join(s.description, t);
                notes.approximated(s.line, `${s.id}: more than 12 internal activities; the rest are kept in the description`);
            }
            return;
        }
        s.description = join(s.description, t);
    };
    const addNote = (id, text, line) => {
        const s = states.get(id);
        if (s) {
            s.description = join(s.description, 'Note: ' + text);
            notes.approximated(line, `Note on ${id} kept in its description`);
        }
        else {
            comments.push(`Note on ${id}: ${text}`);
            notes.approximated(line, `Note on ${id}, which is not a state of this diagram, kept as a comment in the DDN text`);
        }
    };
    const finishNote = () => {
        if (!block)
            return;
        const text = block.text.join(' ').trim();
        if (block.target)
            addNote(block.target, text, block.line);
        else {
            comments.push((block.prefix ?? 'Note:') + ' ' + text);
            notes.approximated(block.line, 'Note kept as a comment in the DDN text');
        }
        block = undefined;
    };
    /** The state a name in a transition stands for; undefined when it cannot be placed. */
    const resolve = (raw, line, role) => {
        let id = raw.trim(), m;
        const f = frame();
        if (id === '[*]') {
            const key = `${f?.owner ?? ''}#${f?.section ?? 0}[*]${role}`;
            if (!states.has(key))
                states.set(key, { id: key, kind: role === 'source' ? 'initial' : 'final', ...(f ? { parent: f.owner, ...(f.section ? { section: f.section } : {}) } : {}), line });
            return key;
        }
        if (id === '[H]' || id === '[H*]') {
            if (!f) {
                notes.unsupported(line, `${id} outside a composite state: history belongs to a composite state`);
                return undefined;
            }
            const deep = id === '[H*]', key = `${f.owner}${id}`;
            if (!states.has(key))
                states.set(key, { id: key, kind: deep ? 'deephistory' : 'history', parent: f.owner, line, label: `${f.owner} ${deep ? 'deep history' : 'history'}` });
            return key;
        }
        if ((m = /^(.+?)\[(H\*?)\]$/.exec(id))) {
            const owner = titles.get(m[1]) ?? m[1], deep = m[2] === 'H*', key = `${owner}[${m[2]}]`;
            ensure(owner, line);
            if (!states.has(key))
                states.set(key, { id: key, kind: deep ? 'deephistory' : 'history', parent: owner, line, label: `${owner} ${deep ? 'deep history' : 'history'}` });
            return key;
        }
        if (/^".*"$/.test(id))
            id = id.slice(1, -1);
        id = titles.get(id) ?? id;
        ensure(id, line);
        return id;
    };
    const stateStatement = (t, n) => {
        const m = /^state\s+(?:"([^"]+)"\s+as\s+([^\s{:<#]+)|([^\s{:<#"]+)\s+as\s+"([^"]+)"|([^\s{:<#"]+))\s*(.*)$/i.exec(t);
        if (!m)
            return false;
        const id = m[2] ?? m[3] ?? m[5], long = m[1] ?? m[4];
        let rest = m[6], desc, open = false, stereotype;
        const colon = rest.indexOf(':');
        if (colon >= 0) {
            desc = rest.slice(colon + 1);
            rest = rest.slice(0, colon);
        }
        rest = rest.replace(/<<\s*([^>]*?)\s*>>/g, (_all, name) => { stereotype = name; return ' '; });
        if (/#/.test(rest)) {
            notes.dropped(n, `${id}: colour or line style not carried`);
            rest = rest.replace(/##?(\[[^\]]*\])?\S*/g, ' ');
        }
        if (/\[\[/.test(rest)) {
            notes.dropped(n, `${id}: link not carried`);
            rest = rest.replace(/\[\[[^\]]*\]\]/g, ' ');
        }
        if (/\{\s*$/.test(rest)) {
            open = true;
            rest = rest.replace(/\{\s*$/, '');
        }
        if (rest.trim())
            notes.unsupported(n, `Part of the state declaration not understood: ${rest.trim()}`);
        const s = ensure(id, n);
        if (long) {
            s.title = long;
            titles.set(long, id);
        }
        if (stereotype) {
            const key = stereotype.toLowerCase().replace(/[\s_-]/g, '');
            if (STEREOTYPES[key]) {
                s.kind = STEREOTYPES[key];
                s.label = long ?? id;
                if (key === 'start' || key === 'end')
                    notes.approximated(n, `${id}: «${stereotype}» drawn as the ${key === 'start' ? 'initial' : 'final'} pseudostate`);
            }
            else if (AS_STATE.has(key))
                notes.approximated(n, `${id}: «${stereotype}» pin drawn as a state`);
            else
                notes.dropped(n, `${id}: stereotype «${stereotype}» not carried`);
        }
        if (desc !== undefined)
            describe(s, desc);
        if (open) {
            if (s.kind !== 'state') {
                notes.approximated(n, `${id}: a pseudostate cannot hold states; it is drawn as a composite state`);
                s.kind = 'state';
            }
            frames.push({ owner: id, section: 0 });
        }
        return true;
    };
    for (const { n, text } of lines) {
        const t = text.trim();
        let m;
        if (block) {
            if (/^end\s*note$/i.test(t))
                finishNote();
            else
                block.text.push(plain(t));
            continue;
        }
        if ((m = /^(?:floating\s+)?note\s+(left|right|top|bottom)(?:\s+of)?\s+(\S+)\s*(?::\s*(.*))?$/i.exec(t))) {
            const target = m[2].replace(/^"|"$/g, ''), id = titles.get(target) ?? target;
            if (m[3] !== undefined)
                addNote(id, plain(m[3]), n);
            else
                block = { target: id, text: [], line: n };
            continue;
        }
        if ((m = /^note\s+on\s+link\s*(?::\s*(.*))?$/i.exec(t))) {
            const prefix = `Note on the link${lastLink ? ' "' + lastLink + '"' : ''}:`;
            if (m[1] !== undefined) {
                comments.push(prefix + ' ' + plain(m[1]));
                notes.approximated(n, 'Note on a link kept as a comment in the DDN text');
            }
            else
                block = { prefix, text: [], line: n };
            continue;
        }
        if ((m = /^(?:floating\s+)?note\s+"([^"]*)"\s+as\s+\S+$/i.exec(t))) {
            comments.push('Note: ' + plain(m[1]));
            notes.approximated(n, 'Floating note kept as a comment in the DDN text');
            continue;
        }
        if ((m = /^(?:floating\s+)?note\s*:\s*(.*)$/i.exec(t))) {
            comments.push('Note: ' + plain(m[1]));
            notes.approximated(n, 'Floating note kept as a comment in the DDN text');
            continue;
        }
        if (/^note\s+as\s+\S+\s*$/i.test(t)) {
            block = { text: [], line: n };
            continue;
        }
        if (/^(skinparam|hide|show|scale)\b/i.test(t)) {
            notes.dropped(n, `"${t.split(/\s/)[0]}" not carried`);
            continue;
        }
        if (t === '}') {
            if (!frames.pop())
                notes.unsupported(n, '"}" with no open composite state');
            continue;
        }
        if (/^-{2,}$/.test(t) || /^\|{2,}$/.test(t) || /^[-=.|]{2,}\s*$/.test(t) && !/>/.test(t)) {
            const f = frame();
            if (!f) {
                notes.unsupported(n, 'A concurrent-region separator outside a composite state');
                continue;
            }
            f.section++;
            notes.approximated(n, `Concurrent regions of "${f.owner}" are drawn as separate groups inside it; DDN has no dashed region divider`);
            continue;
        }
        if (/^state\s/i.test(t) && stateStatement(t, n))
            continue;
        if ((m = TRANSITION.exec(t))) {
            const [, from, left, line, right, to, label] = m;
            const style = /\[([^\]]*)\]/.exec(line)?.[1] ?? '';
            if (!left && !right) {
                notes.unsupported(n, 'A line without an arrowhead is not a transition: ' + t);
                continue;
            }
            if (/hidden/i.test(style)) {
                notes.dropped(n, `${from} → ${to}: a hidden link is layout only and not carried`);
                continue;
            }
            if (style || /\.\./.test(line))
                notes.dropped(n, `${from} → ${to}: line style not carried`);
            const reversed = Boolean(left) && !right;
            const a = resolve(from, n, reversed ? 'target' : 'source'), b = resolve(to, n, reversed ? 'source' : 'target');
            if (!a || !b)
                continue;
            if (left && right)
                notes.approximated(n, `${from} ↔ ${to}: a two-way arrow is drawn one way, from ${from}`);
            const text = label ? plain(label) : '';
            lastLink = text;
            transitions.push({ from: reversed ? b : a, to: reversed ? a : b, line: n, ...(text ? { text, ...parts(text) } : {}) });
            continue;
        }
        if ((m = /^([^\s:\[]+)\s*:\s*(.*)$/.exec(t))) {
            const name = m[1].replace(/^"|"$/g, '');
            describe(ensure(titles.get(name) ?? name, n), m[2]);
            continue;
        }
        if (/^[\p{L}\p{N}_.$]+$/u.test(t)) {
            ensure(t, n);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (block)
        notes.unsupported(block.line, 'A note is not closed with "end note"');
    finishNote();
    const open = frames.at(-1);
    if (open)
        notes.unsupported(lines.at(-1)?.n ?? 0, `The composite state "${open.owner}" is not closed with "}"`);
    if (!states.size)
        return { ddn: '', diagram: 'state', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The state diagram has no states' }] };
    return writeState(states, transitions, comments, context.direction, context.title, notes, { profile: PROFILE, diagram: 'state', tree: true });
}
//# sourceMappingURL=state.js.map