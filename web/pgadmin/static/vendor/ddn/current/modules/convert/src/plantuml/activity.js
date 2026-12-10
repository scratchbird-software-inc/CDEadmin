// PlantUML activity diagram → DDN UML activity (uml.activity@2). Reads the current ("beta") syntax: start/stop/end, :action;,
// if/elseif/else, while, repeat, switch, fork/split, partitions and swimlanes, notes, detach/kill, connectors, backward; and, as
// far as it reasonably can, the legacy `(*) --> "x"` syntax. The flow is built as nodes and edges, the way the diagram reads.
import { Names, q, Writer } from '../common.js';
import { plain } from './common.js';
const PROFILE = 'uml.activity@2';
/** `:text;` and its relatives: the closing character picks the DDN role. */
const TERMINATORS = {
    ';': { role: 'flow.process' },
    '|': { role: 'flow.process', note: 'the "|" action ending is drawn as an ordinary action' },
    '<': { role: 'flow.acceptsignal' },
    '>': { role: 'flow.sendsignal' },
    '/': { role: 'flow.io', note: 'the "/" (save) action ending is drawn as an input/output step' },
    '\\': { role: 'flow.io', note: 'the "\\" (load) action ending is drawn as an input/output step' },
    ']': { role: 'flow.process', note: 'the "]" (continuous) action ending is drawn as an ordinary action' },
    '}': { role: 'flow.subprocess', note: 'the "}" (procedure) action ending is drawn as a subprocess' },
};
const ENDING = /([;|<>/\\\]}])\s*(<<.*>>)?\s*$/;
/** The text between a parenthesis and its match. */
function parenthesised(text, from) {
    if (text[from] !== '(')
        return undefined;
    let depth = 0;
    for (let i = from; i < text.length; i++) {
        if (text[i] === '(')
            depth++;
        else if (text[i] === ')' && --depth === 0)
            return { inner: text.slice(from + 1, i), end: i + 1 };
    }
    return undefined;
}
/** `(cond) is (label) then (label) not (label)`: the condition and the labels after the keywords. */
function head(rest) {
    const first = parenthesised(rest, 0);
    if (!first)
        return undefined;
    const labels = {};
    let at = first.end;
    for (;;) {
        const m = /^\s*(is|then|not|equals)\b\s*/i.exec(rest.slice(at));
        if (!m)
            break;
        const word = m[1].toLowerCase();
        const group = parenthesised(rest, at + m[0].length);
        if (group) {
            labels[word] = group.inner;
            at = group.end;
        }
        else {
            labels[word] = '';
            at += m[0].length;
        }
    }
    return { cond: first.inner, labels, left: rest.slice(at).trim() };
}
export function fromPlantUmlActivity(lines, context) {
    const notes = context.notes;
    const nodes = [], edges = [], frames = [];
    let front = [], last, lane;
    const groups = [];
    const connectors = new Map();
    const legacy = new Map(), aliases = new Map();
    let legacyStart, legacyLast;
    let blockNote;
    let splitNoted = false;
    let action;
    const queue = [...lines];
    const link = (from, to, text, line, fb) => {
        if (edges.some(e => e.from === from && e.to === to && e.text === text))
            return;
        edges.push({ from, to, line, ...(text ? { text } : fb ? { fb } : {}) });
    };
    const make = (role, text, line) => {
        const node = { id: nodes.length, role, line, ...(text ? { text } : {}), ...(lane ? { lane } : {}), ...(groups.length ? { group: groups[groups.length - 1] } : {}) };
        nodes.push(node);
        last = node.id;
        return node;
    };
    /** A new element, drawn after everything that is waiting for one. */
    const add = (role, text, line) => {
        const node = make(role, text, line);
        for (const p of front)
            link(p.from, node.id, p.text, line, p.fb);
        front = [{ from: node.id }];
        return node.id;
    };
    /** The flow after branches come together: a merge element when two or more ends meet. */
    const join = (branches, line) => {
        const all = branches.flat();
        if (all.length > 1) {
            const node = make('flow.merge', undefined, line);
            for (const p of all)
                link(p.from, node.id, p.text, line, p.fb);
            front = [{ from: node.id }];
        }
        else
            front = all;
    };
    const top = () => frames[frames.length - 1];
    const closeFrame = (n, what, ...types) => {
        const f = top();
        if (!f || !types.includes(f.type)) {
            notes.unsupported(n, `"${what}" with no matching opening statement`);
            return undefined;
        }
        frames.pop();
        return f;
    };
    const loopFrame = () => {
        for (let i = frames.length - 1; i >= 0; i--) {
            const f = frames[i];
            if (f.type === 'while' || f.type === 'repeat')
                return f;
        }
        return undefined;
    };
    const addNote = (text, n) => {
        if (last === undefined) {
            notes.dropped(n, 'A note before any step is not carried');
            return;
        }
        const node = nodes[last], joined = plain(text);
        node.note = node.note ? node.note + '; ' + joined : joined;
        notes.approximated(n, 'Note kept in the description of the step it belongs to');
    };
    const doAction = (text, terminator, n, prefix) => {
        const kind = TERMINATORS[terminator] ?? TERMINATORS[';'];
        if (kind.note)
            notes.approximated(n, kind.note);
        if (prefix)
            notes.dropped(n, `Colour "${prefix}" on an action not carried`);
        if (/<<.*?>>/.test(text))
            notes.dropped(n, 'Stereotype on an action not carried');
        add(kind.role, plain(text.replace(/<<.*?>>/g, '')), n);
    };
    // ----- legacy syntax: (*) --> "First" --> "Second", -->[label] "x", ===B1===, if "c" then … endif
    const REF = String.raw `\(\*(?:top)?\)|"[^"]*"|===[^=]+===|[A-Za-z_]\w*`;
    const ARC = new RegExp(String.raw `^(?:(${REF})\s*)?((?:-+|\.+)(?:\[[^\]]*\])?[A-Za-z]*(?:-+|\.+)*>)(?:\[([^\]]*)\])?\s*(${REF})\s*(?:as\s+([A-Za-z_]\w*))?$`);
    const legacyNode = (ref, role, line) => {
        if (/^\(\*/.test(ref)) {
            if (role === 'target')
                return make('flow.end', undefined, line).id;
            legacyStart ??= make('flow.start', undefined, line).id;
            return legacyStart;
        }
        const text = ref.startsWith('"') ? ref.slice(1, -1) : ref.startsWith('===') ? ref : aliases.get(ref) ?? ref;
        const known = legacy.get(text);
        if (known !== undefined) {
            last = known;
            return known;
        }
        const node = make(ref.startsWith('===') ? 'flow.forkjoin' : 'flow.process', ref.startsWith('===') ? undefined : plain(text), line);
        legacy.set(text, node.id);
        return node.id;
    };
    const legacyArc = (t, n) => {
        const m = ARC.exec(t);
        if (!m)
            return false;
        const [, from, arrow, label, to, as] = m;
        if (as)
            aliases.set(as, to.startsWith('"') ? to.slice(1, -1) : to);
        const style = /\[([^\]]*)\]/.exec(arrow)?.[1];
        if (style)
            notes.dropped(n, `Arrow style "${style}" not carried`);
        if (/\.\./.test(arrow))
            notes.dropped(n, 'Dotted arrow style not carried');
        const source = from ? { from: legacyNode(from, 'source', n) } : legacyLast;
        if (!source) {
            notes.unsupported(n, 'An arrow with no source: ' + t);
            return true;
        }
        const target = legacyNode(to, 'target', n);
        link(source.from, target, plain(label ?? '') || source.text || undefined, n);
        legacyLast = { from: target };
        front = [{ from: target }];
        return true;
    };
    const statement = (n, t) => {
        let m;
        // ----- notes
        if ((m = /^(?:floating\s+)?note\s+(?:left|right|top|bottom)(?:\s+of\s+\S+)?\s*:\s*(.*)$/i.exec(t))) {
            addNote(m[1], n);
            return;
        }
        if (/^(?:floating\s+)?note\s+(?:left|right|top|bottom)(?:\s+of\s+\S+)?\s*(?:#\S+)?$/i.test(t)) {
            blockNote = { text: [], line: n };
            return;
        }
        // ----- start and stop
        if (/^start$/i.test(t)) {
            add('flow.start', undefined, n);
            return;
        }
        if (/^(stop|end)$/i.test(t)) {
            add('flow.end', undefined, n);
            front = [];
            return;
        }
        if (/^kill$/i.test(t)) {
            add('flow.flowfinal', undefined, n);
            front = [];
            return;
        }
        if (/^detach$/i.test(t)) {
            if (front.length)
                notes.approximated(n, 'detach: the flow stops here with no end marker; DDN\'s review check asks every step to reach an end');
            front = [];
            return;
        }
        // ----- conditions
        if ((m = /^if\s*(\(.*)$/i.exec(t))) {
            const h = head(m[1]);
            if (!h) {
                notes.unsupported(n, 'Statement not understood: ' + t);
                return;
            }
            const decision = add('flow.decision', plain(h.cond), n), label = plain(h.labels.then ?? h.labels.is ?? '');
            front = [{ from: decision, ...(label ? { text: label } : { fb: 'then' }) }];
            frames.push({ type: 'if', cur: decision, ends: [], hasElse: false, legacy: false, line: n });
            if (h.left)
                notes.unsupported(n, 'Text after the condition not understood: ' + h.left);
            return;
        }
        if ((m = /^if\s+"(.*?)"\s+then\s*$/i.exec(t)) || (m = /^if\s+([^"(\s].*?)\s+then\s*$/i.exec(t))) {
            const decision = add('flow.decision', plain(m[1]), n);
            legacyLast = { from: decision };
            frames.push({ type: 'if', cur: decision, ends: [], hasElse: false, legacy: true, line: n });
            return;
        }
        if ((m = /^then\s*(?:\((.*)\))?$/i.exec(t))) {
            const f = top();
            if (f && f.type === 'if' && front.length === 1 && front[0].from === f.cur) {
                if (m[1])
                    front = [{ from: f.cur, text: plain(m[1]) }];
                return;
            }
            notes.unsupported(n, '"then" outside an if');
            return;
        }
        if ((m = /^elseif\s*(\(.*)$/i.exec(t))) {
            const f = top(), h = head(m[1]);
            if (!f || f.type !== 'if' || !h) {
                notes.unsupported(n, f?.type === 'if' ? 'Statement not understood: ' + t : '"elseif" with no matching if');
                return;
            }
            f.ends.push(front);
            front = [{ from: f.cur, fb: 'else' }];
            const decision = add('flow.decision', plain(h.cond), n), label = plain(h.labels.then ?? h.labels.is ?? '');
            f.cur = decision;
            front = [{ from: decision, ...(label ? { text: label } : { fb: 'then' }) }];
            return;
        }
        if ((m = /^else\b\s*(?:\((.*)\))?\s*$/i.exec(t))) {
            const f = top();
            if (!f || f.type !== 'if') {
                notes.unsupported(n, '"else" with no matching if');
                return;
            }
            f.ends.push(front);
            f.hasElse = true;
            const label = plain(m[1] ?? '');
            front = [{ from: f.cur, ...(label ? { text: label } : { fb: 'else' }) }];
            if (f.legacy)
                legacyLast = front[0];
            return;
        }
        if (/^end\s*if$/i.test(t)) {
            const f = closeFrame(n, t, 'if');
            if (!f || f.type !== 'if')
                return;
            if (f.legacy) {
                legacyLast = undefined;
                front = [];
                return;
            } // legacy branches meet only where later arrows name a node
            f.ends.push(front);
            if (!f.hasElse)
                f.ends.push([{ from: f.cur, fb: 'else' }]);
            join(f.ends, n);
            return;
        }
        // ----- switch
        if ((m = /^switch\s*(\(.*)$/i.exec(t))) {
            const h = head(m[1]);
            if (!h) {
                notes.unsupported(n, 'Statement not understood: ' + t);
                return;
            }
            const decision = add('flow.decision', plain(h.cond), n);
            front = [];
            frames.push({ type: 'switch', decision, ends: [], started: false, line: n });
            return;
        }
        if ((m = /^case\s*(\(.*)$/i.exec(t))) {
            const f = top(), h = head(m[1]);
            if (!f || f.type !== 'switch' || !h) {
                notes.unsupported(n, f?.type === 'switch' ? 'Statement not understood: ' + t : '"case" outside a switch');
                return;
            }
            if (f.started)
                f.ends.push(front);
            f.started = true;
            const label = plain(h.cond);
            front = [{ from: f.decision, ...(label ? { text: label } : { fb: 'case' }) }];
            return;
        }
        if (/^end\s*switch$/i.test(t)) {
            const f = closeFrame(n, t, 'switch');
            if (!f || f.type !== 'switch')
                return;
            f.ends.push(front);
            join(f.ends, n);
            return;
        }
        // ----- loops
        if ((m = /^while\s*(\(.*)$/i.exec(t))) {
            const h = head(m[1]);
            if (!h) {
                notes.unsupported(n, 'Statement not understood: ' + t);
                return;
            }
            const decision = add('flow.decision', plain(h.cond), n), label = plain(h.labels.is ?? '');
            front = [{ from: decision, ...(label ? { text: label } : { fb: 'loop' }) }];
            frames.push({ type: 'while', decision, breaks: [], line: n });
            return;
        }
        if ((m = /^end\s*while\s*(?:\((.*)\))?\s*$/i.exec(t))) {
            const f = closeFrame(n, t, 'while');
            if (!f || f.type !== 'while')
                return;
            for (const p of front)
                link(p.from, f.decision, p.text, n, p.fb);
            const label = plain(m[1] ?? '');
            front = [{ from: f.decision, ...(label ? { text: label } : { fb: 'exit' }) }, ...f.breaks];
            return;
        }
        if ((m = /^repeat(?:\s+(:.*))?$/i.exec(t))) {
            const entry = add('flow.merge', undefined, n);
            frames.push({ type: 'repeat', merge: entry, breaks: [], line: n });
            if (m[1])
                queue.unshift({ n, text: m[1] });
            return;
        }
        if ((m = /^backward\s*(:.*)$/i.exec(t))) {
            const f = top();
            if (!f || f.type !== 'repeat') {
                notes.unsupported(n, '"backward" outside a repeat loop');
                return;
            }
            const a = /^:([\s\S]*?)([;|<>/\\\]}])\s*(?:<<.*>>)?$/.exec(m[1]);
            if (!a) {
                notes.unsupported(n, 'Statement not understood: ' + t);
                return;
            }
            f.backward = { text: plain(a[1]), line: n, role: (TERMINATORS[a[2]] ?? TERMINATORS[';']).role };
            return;
        }
        if ((m = /^repeat\s*while\s*(\(.*)$/i.exec(t))) {
            const f = closeFrame(n, t, 'repeat'), h = head(m[1]);
            if (!f || f.type !== 'repeat')
                return;
            if (!h) {
                notes.unsupported(n, 'Statement not understood: ' + t);
                return;
            }
            const decision = add('flow.decision', plain(h.cond), n);
            const again = plain(h.labels.is ?? ''), exit = plain(h.labels.not ?? '');
            if (f.backward) {
                const b = make(f.backward.role, f.backward.text, f.backward.line);
                link(decision, b.id, again || undefined, n, 'repeat');
                link(b.id, f.merge, undefined, n);
            }
            else
                link(decision, f.merge, again || undefined, n, 'repeat');
            front = [{ from: decision, ...(exit ? { text: exit } : { fb: 'exit' }) }, ...f.breaks];
            return;
        }
        if (/^break$/i.test(t)) {
            const f = loopFrame();
            if (!f) {
                notes.unsupported(n, '"break" outside a loop');
                return;
            }
            f.breaks.push(...front);
            front = [];
            return;
        }
        // ----- parallel flows
        if (/^(fork|split)$/i.test(t)) {
            const kind = t.toLowerCase();
            if (kind === 'split' && !splitNoted) {
                splitNoted = true;
                notes.approximated(n, 'split: drawn as a fork bar and a join bar (PlantUML draws no bar)');
            }
            frames.push({ type: kind, start: add('flow.forkjoin', undefined, n), ends: [], line: n });
            return;
        }
        if ((m = /^(fork|split)\s+again$/i.exec(t))) {
            const f = top();
            if (!f || (f.type !== 'fork' && f.type !== 'split')) {
                notes.unsupported(n, `"${t}" with no matching ${m[1].toLowerCase()}`);
                return;
            }
            f.ends.push(front);
            front = [{ from: f.start }];
            return;
        }
        if ((m = /^end\s*(fork|split|merge)\s*(?:\{\s*(and|or)\s*\})?$/i.exec(t))) {
            const f = closeFrame(n, t, 'fork', 'split');
            if (!f || (f.type !== 'fork' && f.type !== 'split'))
                return;
            f.ends.push(front);
            const all = f.ends.flat();
            if (!all.length) {
                front = [];
                return;
            }
            const node = make(m[1].toLowerCase() === 'merge' || m[2]?.toLowerCase() === 'or' ? 'flow.merge' : 'flow.forkjoin', undefined, n);
            for (const p of all)
                link(p.from, node.id, p.text, n, p.fb);
            front = [{ from: node.id }];
            return;
        }
        // ----- groups and lanes
        if ((m = /^(partition|group|rectangle|card|package|frame|file|folder|node|cloud|database)\s+(.+?)\s*\{$/i.exec(t))) {
            const name = plain(m[2].replace(/\s*#\S+\s*$/, ''));
            if (groups.length)
                notes.approximated(n, `Partition "${name}" inside another is drawn as its own group`);
            if (m[1].toLowerCase() !== 'partition')
                notes.approximated(n, `"${m[1]}" container drawn as a partition group`);
            groups.push(name);
            return;
        }
        if (t === '}') {
            if (groups.length)
                groups.pop();
            else
                notes.unsupported(n, '"}" with no open partition');
            return;
        }
        if ((m = /^\|(?:#[^|]*\|)?\s*([^|]+?)\s*\|$/.exec(t))) {
            lane = plain(m[1]);
            return;
        }
        // ----- connectors, arrows, labels
        if ((m = /^\(([^()*][^()]*)\)$/.exec(t))) {
            const key = m[1].trim(), known = connectors.get(key);
            if (known !== undefined) {
                for (const p of front)
                    link(p.from, known, p.text, n, p.fb);
                front = [{ from: known }];
                last = known;
                return;
            }
            connectors.set(key, add('flow.connector', plain(key), n));
            return;
        }
        if ((m = /^-+(?:\[([^\]]*)\])?[A-Za-z]*-*>\s*(.*?)\s*;$/.exec(t)) || (m = /^-+(?:\[([^\]]*)\])?[A-Za-z]*-*>\s*()$/.exec(t))) {
            const style = m[1];
            if (style && /hidden/i.test(style)) {
                notes.dropped(n, 'A hidden arrow is layout only and not carried');
                return;
            }
            if (style)
                notes.dropped(n, `Arrow style "${style}" not carried`);
            const text = plain(m[2] ?? '');
            if (text) {
                if (!front.length)
                    notes.dropped(n, `Arrow label "${text}" with nothing before it is not carried`);
                else
                    front = front.map(p => p.text ? p : { ...p, text });
            }
            return;
        }
        if (/^(label|goto)\b/i.test(t)) {
            notes.unsupported(n, `"${t.split(/\s/)[0]}" jumps are not carried`);
            return;
        }
        if (legacyArc(t, n))
            return;
        notes.unsupported(n, 'Statement not understood: ' + t);
    };
    while (queue.length) {
        const { n, text } = queue.shift();
        const t = text.trim();
        if (blockNote) {
            if (/^end\s*note$/i.test(t)) {
                addNote(blockNote.text.join(' '), blockNote.line);
                blockNote = undefined;
            }
            else
                blockNote.text.push(t);
            continue;
        }
        if (action) {
            const end = ENDING.exec(t);
            if (end) {
                action.text.push(t.slice(0, end.index));
                doAction(action.text.join(' '), end[1], action.line, action.prefix);
                action = undefined;
            }
            else
                action.text.push(t);
            continue;
        }
        const colon = /^(#\w+(?:[\\/]\w+)?)?:(.*)$/.exec(t);
        if (colon) {
            const body = colon[2], end = ENDING.exec(body);
            if (end)
                doAction(body.slice(0, end.index), end[1], n, colon[1] ?? '');
            else
                action = { text: [body], line: n, prefix: colon[1] ?? '' };
            continue;
        }
        statement(n, t);
    }
    if (action)
        notes.unsupported(action.line, 'An action is not closed with ";"');
    if (blockNote)
        notes.unsupported(blockNote.line, 'A note is not closed with "end note"');
    for (const f of frames)
        notes.unsupported(f.line, `"${f.type}" is not closed`);
    if (!nodes.length)
        return { ddn: '', diagram: 'activity', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The activity diagram has no steps' }] };
    return write(nodes, edges, context, notes);
}
function write(nodes, edges, context, notes) {
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(context.title ?? 'Activity');
    // DDN asks a decision for two or more distinct, labelled branches. Where PlantUML leaves a branch unlabelled, name it by its
    // keyword (then, else, loop, exit, repeat, case); a decision with a single way out is drawn as an ordinary step.
    for (const node of nodes.filter(x => x.role === 'flow.decision')) {
        const outs = edges.filter(e => e.from === node.id);
        if (outs.length < 2) {
            node.role = 'flow.process';
            notes.approximated(node.line, `"${node.text}": a decision with a single branch is drawn as an ordinary step`);
            continue;
        }
        if (outs.every(e => e.text))
            continue;
        const labels = outs.map(e => e.text ?? e.fb ?? '');
        if (labels.some(l => !l) || new Set(labels).size !== labels.length)
            continue;
        outs.forEach((e, i) => { if (!e.text)
            e.text = labels[i]; });
        notes.approximated(node.line, `"${node.text}": branch${outs.filter(e => e.fb).length === 1 ? '' : 'es'} PlantUML leaves unlabelled named by keyword (${outs.filter(e => e.fb).map(e => e.fb).join(', ')}), because DDN asks every decision branch for a label`);
    }
    const incoming = new Map(), outgoing = new Map();
    for (const e of edges) {
        incoming.set(e.to, (incoming.get(e.to) ?? 0) + 1);
        const list = outgoing.get(e.from) ?? [];
        list.push(e);
        outgoing.set(e.from, list);
    }
    const base = (node) => {
        if (node.text)
            return node.text;
        if (node.role === 'flow.forkjoin')
            return (incoming.get(node.id) ?? 0) > 1 && (outgoing.get(node.id)?.length ?? 0) <= 1 ? 'Join' : 'Fork';
        return { 'flow.start': 'Start', 'flow.end': 'End', 'flow.flowfinal': 'Kill', 'flow.merge': 'Merge' }[node.role] ?? 'Decision';
    };
    const ids = new Map();
    for (const node of nodes)
        ids.set(node.id, names.fresh(base(node)));
    // Lanes and partitions become named groups with explicit members.
    const lanes = [...new Set(nodes.map(x => x.lane).filter(Boolean))], groupNames = [...new Set(nodes.map(x => x.group).filter(Boolean))];
    const regions = [];
    const inRegion = new Set();
    for (const [kind, list] of [['lane', lanes], ['group', groupNames]])
        for (const name of list) {
            const members = nodes.filter(x => (kind === 'lane' ? x.lane : x.group) === name);
            members.forEach(x => inRegion.add(x.id));
            regions.push({ id: names.fresh(`${name} ${kind}`), name, members: members.map(x => ({ id: ids.get(x.id) })) });
        }
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    if (context.direction || regions.length) {
        out.line(1, 'with');
        if (context.direction)
            out.block(2, { layout: { direction: context.direction } });
        if (regions.length)
            out.block(2, { regions });
    }
    for (const node of nodes) {
        const name = ids.get(node.id), shown = node.text;
        out.line(1, `element ${q(name)} as ${node.role}` + (shown && shown !== name ? ' : ' + q(shown) : ''));
        const props = { ...(inRegion.has(node.id) ? { id: name } : {}), ...(node.note ? { description: node.note } : {}) };
        if (Object.keys(props).length)
            out.line(2, 'with').block(3, props);
        // DDN's review check asks more of a finished activity than PlantUML does; say where this one falls short.
        const label = node.text ?? name, outs = outgoing.get(node.id) ?? [];
        if (node.role !== 'flow.end' && node.role !== 'flow.flowfinal' && !outs.length)
            notes.approximated(node.line, `"${label}" leads nowhere; DDN's review check asks every step to reach an end`);
        if (node.role !== 'flow.start' && !incoming.get(node.id))
            notes.approximated(node.line, `Nothing leads to "${label}"; DDN's review check asks every step to be reachable from a start`);
        if (node.role === 'flow.decision' && (outs.length < 2 || outs.some(e => !e.text)))
            notes.approximated(node.line, `"${label}": DDN's review check asks a decision for two or more labelled branches`);
    }
    for (const edge of edges)
        out.line(1, `connect ${q(ids.get(edge.from))} to ${q(ids.get(edge.to))} as uml.flow` + (edge.text ? ' : ' + q(edge.text) : ''));
    return { ddn: out.toString(), diagram: 'activity', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=activity.js.map