import { writeSequence } from '../mermaid/sequence.js';
import { plain } from './common.js';
const PROFILE = 'uml.sequence@2';
const KINDS = {
    participant: { role: 'object' }, actor: { role: 'uml.actor' }, entity: { role: 'entity' }, database: { role: 'database' }, collections: { role: 'collection' }, queue: { role: 'queue' },
    boundary: { role: 'object', note: 'boundary lifeline drawn as a plain lifeline' }, control: { role: 'object', note: 'control lifeline drawn as a plain lifeline' },
};
const OPERATORS = { alt: 'alt', opt: 'opt', loop: 'loop', par: 'par', par2: 'par', critical: 'critical', break: 'break', group: 'seq' };
const NAME = /^(?:"[^"]*"|[^\s"]+)$/;
const mask = (s) => s.replace(/"[^"]*"/g, m => '\u0001'.repeat(m.length));
const unq = (s) => { const t = s.trim(); return /^"[\s\S]*"$/.test(t) ? t.slice(1, -1) : t; };
const HEAD = String.raw `(?:<<|<|\\\\|\\|\/\/|\/)`, TAIL = String.raw `(?:>>|>|\\\\|\\|\/\/|\/)`;
const ARROW = new RegExp(String.raw `((?:[ox](?=[<\\/-]))?)(${HEAD}?)(-(?:\[[^\]]*\])?-*)(${TAIL}?)([ox]?)`, 'g');
const SHORT = String.raw `((?:(?:\+\+|--|\*\*|!!)\s*)*)((?:#\S+\s*)*)`;
/** Find the arrow in a (quote-masked) message head: markers, heads and body, checked so that names ending in o or x stay names. */
function findArrow(masked) {
    ARROW.lastIndex = 0;
    for (let m = ARROW.exec(masked); m; m = ARROW.exec(masked)) {
        const lx = m[1] ?? '', lh = m[2] ?? '', body = m[3] ?? '', rh = m[4] ?? '';
        let rx = m[5] ?? '';
        const start = m.index;
        if (lx && start > 0 && !/\s/.test(masked[start - 1])) {
            ARROW.lastIndex = start + 1;
            continue;
        }
        let end = start + m[0].length;
        if (rx && end < masked.length && !/[\s\]?]/.test(masked[end])) {
            rx = '';
            end--;
        }
        if (!lh && !rh) {
            ARROW.lastIndex = start + 1;
            continue;
        }
        return { start, end, lx, lh, body, rh, rx };
    }
    return undefined;
}
export function fromPlantUmlSequence(lines, context) {
    const notes = context.notes;
    const participants = new Map(), messages = [], comments = [], orders = new Map();
    const root = { messages: [], fragments: [] };
    const stack = [{ operand: root }];
    const model = { participants, messages, comments, root };
    const byTitle = new Map();
    let pending = [];
    let numbering, autoactivate = false;
    const creates = new Set(), open = new Map(), calls = [], deferred = [];
    let block;
    const last = () => messages[messages.length - 1];
    const clean = (text, n) => {
        if (/\[\[/.test(text)) {
            notes.dropped(n, 'Link in text not carried');
            text = text.replace(/\[\[[^\]\s]+(?:\{[^}]*\})?\s*([^\]]*)\]\]/g, '$1');
        }
        return plain(text);
    };
    const participant = (id, n, role = 'object', title) => {
        let p = participants.get(id);
        if (!p) {
            p = { id, title: title ?? id, role, line: n };
            participants.set(id, p);
            orders.set(id, orders.size * 10 + 10);
            const box = stack.find(s => s.box)?.box;
            if (box)
                box.members.push(id);
        }
        if (title)
            p.title = title;
        byTitle.set(p.title, id);
        return p;
    };
    /** A name as written in a message or note: an id, or a quoted title or id; unknown names are new lifelines, as in PlantUML. */
    const ref = (token, n) => {
        const t = token.trim(), inner = unq(t);
        if (participants.has(inner))
            return inner;
        const viaTitle = byTitle.get(plain(inner));
        if (viaTitle)
            return viaTitle;
        return participant(inner, n, 'object', /^"/.test(t) ? plain(inner) : undefined).id;
    };
    const titleOf = (id) => participants.get(id)?.title ?? id;
    const dropColour = (text, n, what) => {
        if (/(^|\s)#\w+/.test(text)) {
            notes.dropped(n, `${what} colour not carried`);
            return text.replace(/(^|\s)#[\w;|/\\-]+/g, ' ').trim();
        }
        return text;
    };
    const barsOf = (id) => open.get(id) ?? open.set(id, []).get(id);
    const beginBar = (id, from, caller) => {
        const bar = { from };
        barsOf(id).push(bar);
        (participants.get(id).activations ??= []).push(bar);
        calls.push({ id, ...(caller ? { caller } : {}) });
    };
    const startBar = (id, from, caller) => { if (from)
        beginBar(id, from, caller);
    else
        deferred.push({ id, ...(caller ? { caller } : {}) }); };
    const endBar = (id, at, n) => {
        const k = calls.map(c => c.id).lastIndexOf(id);
        if (k >= 0)
            calls.splice(k, 1);
        const bar = open.get(id)?.pop();
        if (!bar) {
            const d = deferred.findIndex(x => x.id === id);
            if (d >= 0)
                deferred.splice(d, 1);
            else
                notes.dropped(n, `Deactivation of ${titleOf(id)}, which is not active, not carried`);
            return;
        }
        if (at)
            bar.to = at;
    };
    const numberOf = () => {
        if (!numbering)
            return undefined;
        const value = numbering.next;
        numbering.next += numbering.step;
        const f = numbering.format, slot = /[0#]+/.exec(f);
        if (!slot)
            return String(value);
        const digits = String(value).padStart(slot[0].replace(/#/g, '').length, '0');
        return plain(f.slice(0, slot.index) + digits + f.slice(slot.index + slot[0].length));
    };
    const emit = (from, to, text, sort, n, extra = {}) => {
        if (sort !== 'reply' && sort !== 'delete' && creates.has(to) && !extra.gate) {
            creates.delete(to);
            sort = 'create';
        }
        const seq = numberOf();
        const message = { from, to, text, sort, line: n, ...(pending.length ? { before: pending } : {}), ...(seq ? { seq } : {}), ...extra };
        pending = [];
        messages.push(message);
        stack[stack.length - 1].operand.messages.push(message);
        for (const d of deferred.splice(0))
            beginBar(d.id, message, d.caller);
        return message;
    };
    const noteText = (head, text, n, what) => {
        pending.push(`${what} ${head}${text ? ': ' + text : ''}`);
        notes.approximated(n, `${what} kept as a comment in the DDN text`);
    };
    const targets = (list, n) => list.split(',').map(x => x.trim()).filter(Boolean).map(x => titleOf(ref(x, n))).join(', ');
    /** `over A, B : text` / `left of A` tails: the targets and the text (undefined when the body follows on later lines). */
    const splitText = (rest) => { const c = mask(rest).indexOf(':'); return c < 0 ? { before: rest } : { before: rest.slice(0, c), text: rest.slice(c + 1) }; };
    for (const { n, text } of lines) {
        const t0 = text.trim();
        if (block) {
            if (block.end.test(t0)) {
                noteText(block.head, block.lines.join(' ').trim(), block.line, block.kind === 'note' ? 'Note' : 'Interaction reference');
                block = undefined;
            }
            else
                block.lines.push(clean(t0, n));
            continue;
        }
        let t = t0, m;
        if (/^&/.test(t)) {
            notes.approximated(n, 'A parallel message (&) is drawn in sequence');
            t = t.replace(/^&\s*/, '');
        }
        if (/^newpage\b/i.test(t)) {
            notes.approximated(n, 'Page break not carried: the diagram continues on one page');
            pending.push('New page' + (t.length > 7 ? ': ' + clean(t.slice(7), n) : ''));
            continue;
        }
        // Participant declarations (a line with an arrow in it is a message, even if it starts with one of these words).
        if ((m = /^(create\s+)?(participant|actor|boundary|control|entity|database|collections|queue)\s+(.+)$/i.exec(t)) && !findArrow(mask(m[3]))) {
            const kind = KINDS[m[2].toLowerCase()];
            let rest = m[3];
            if (/<<.*>>/.test(rest)) {
                notes.dropped(n, 'Stereotype not carried');
                rest = rest.replace(/<<.*?>>/g, ' ');
            }
            if (/\[\[/.test(rest)) {
                notes.dropped(n, 'Link not carried');
                rest = rest.replace(/\[\[[^\]]*\]\]/g, ' ');
            }
            const order = /\border\s+(-?\d+)\b/.exec(rest);
            rest = rest.replace(/\border\s+-?\d+\b/, ' ');
            rest = dropColour(rest, n, 'Participant').trim();
            const named = /^("[^"]*"|[^\s"]+)(?:\s+as\s+("[^"]*"|[^\s"]+))?$/i.exec(rest);
            if (!named) {
                notes.unsupported(n, 'Participant declaration not understood: ' + t0);
                continue;
            }
            const first = named[1], second = named[2];
            let id, title;
            if (second) {
                if (/^"/.test(first) || !/^"/.test(second)) {
                    id = unq(second);
                    title = plain(first);
                }
                else {
                    id = first;
                    title = plain(second);
                }
            }
            else if (/^"/.test(first))
                id = plain(first);
            else
                id = first;
            const known = participants.has(id), p = participant(id, n, kind.role, title);
            if (!known || p.role === 'object')
                p.role = kind.role;
            if (kind.note)
                notes.approximated(n, `${titleOf(id)}: ${kind.note}`);
            if (order)
                orders.set(id, Number(order[1]));
            if (m[1])
                creates.add(id);
            continue;
        }
        if ((m = /^create\s+(.+)$/i.exec(t))) {
            creates.add(ref(dropColour(m[1], n, 'Participant'), n));
            continue;
        }
        if ((m = /^autonumber\b\s*(.*)$/i.exec(t))) {
            const rest = m[1].trim();
            if (/^(inc|stop|resume)\b/i.test(rest)) {
                notes.unsupported(n, `"autonumber ${rest.split(/\s/)[0]}" is not carried: numbering is left unchanged`);
                continue;
            }
            const f = /"([^"]*)"\s*$/.exec(rest), nums = (f ? rest.slice(0, f.index) : rest).trim();
            const parts = nums ? nums.split(/\s+/) : [];
            if (parts.some(x => !/^\d+$/.test(x))) {
                notes.unsupported(n, `Automatic numbering "${rest}" is not carried (only whole numbers are)`);
                numbering = undefined;
                continue;
            }
            numbering = { next: parts[0] ? Number(parts[0]) : 1, step: parts[1] ? Number(parts[1]) : 1, format: f ? f[1] : '0' };
            if (f && !/[0#]/.test(f[1])) {
                notes.approximated(n, 'The numbering format has no digit placeholder; plain numbers are used');
                numbering.format = '0';
            }
            continue;
        }
        if ((m = /^autoactivate\s+(on|off)$/i.exec(t))) {
            autoactivate = m[1].toLowerCase() === 'on';
            continue;
        }
        if ((m = /^(activate|deactivate)\s+(.+)$/i.exec(t))) {
            const id = ref(dropColour(m[2], n, 'Activation'), n), prev = last();
            if (m[1].toLowerCase() === 'activate') {
                const touches = prev !== undefined && (prev.from === id || prev.to === id);
                startBar(id, touches ? prev : undefined, touches && prev.to === id && prev.from !== id ? prev.from : undefined);
            }
            else
                endBar(id, prev, n);
            continue;
        }
        if ((m = /^destroy\s+(.+)$/i.exec(t))) {
            const id = ref(m[1], n), prev = last();
            if (open.get(id)?.length)
                endBar(id, prev, n);
            if (prev && prev.to === id && prev.sort !== 'reply' && prev.sort !== 'create' && !prev.gate) {
                prev.sort = 'delete';
                notes.approximated(n, `${titleOf(id)} ends: the last message to it is marked "delete"`);
            }
            else
                notes.dropped(n, `End of the lifeline ${titleOf(id)} (destroy) not carried: no message ends it`);
            continue;
        }
        if ((m = /^return\b\s*(.*)$/i.exec(t))) {
            const call = calls[calls.length - 1];
            if (!call || !call.caller) {
                notes.unsupported(n, call ? 'return: the caller of the activation is not known' : 'return with no active call: PlantUML needs an activation to return from');
                continue;
            }
            endBar(call.id, emit(call.id, call.caller, clean(m[1], n), 'reply', n, { reply: true }), n);
            continue;
        }
        if ((m = /^(\/\s*)?(note|hnote|rnote)\s+(left|right|over|across)\b(?:\s+of)?\s*(.*)$/i.exec(t))) {
            if (m[1])
                notes.approximated(n, 'A note shown beside the previous one is drawn in sequence');
            if (m[2].toLowerCase() !== 'note')
                notes.dropped(n, `${m[2].toLowerCase()} shape not carried: drawn as a note`);
            const split = splitText(m[4]), rest = dropColour(split.before, n, 'Note').trim(), where = m[3].toLowerCase();
            const head = where === 'across' ? 'across' : where === 'over' ? 'over ' + targets(rest, n) : rest ? `${where} of ${targets(rest, n)}` : `${where} of the previous message`;
            if (split.text === undefined)
                block = { kind: 'note', head, lines: [], line: n, end: /^end\s*(h|r)?note$/i };
            else
                noteText(head, clean(split.text, n), n, 'Note');
            continue;
        }
        if ((m = /^ref\s+over\s+(.*)$/i.exec(t))) {
            const split = splitText(m[1]), head = 'over ' + targets(dropColour(split.before, n, 'Reference'), n);
            if (split.text === undefined)
                block = { kind: 'ref', head, lines: [], line: n, end: /^end\s*ref$/i };
            else
                noteText(head, clean(split.text, n), n, 'Interaction reference');
            continue;
        }
        if ((m = /^box\b\s*(.*)$/i.exec(t))) {
            const name = clean(dropColour(m[1], n, 'Box').replace(/<<.*?>>/g, ' '), n);
            stack.push({ operand: stack[stack.length - 1].operand, box: { name, members: [], line: n } });
            continue;
        }
        if ((m = /^(alt|opt|loop|par2?|critical|break|group)(?:\s+(.*))?$/i.exec(t)) && !findArrow(mask(t))) {
            const key = m[1].toLowerCase();
            let rest = dropColour(m[2] ?? '', n, 'Frame'), sub = '';
            if (key === 'group') {
                const b = /^(.*?)\s*\[(.*)\]\s*$/.exec(rest);
                if (b) {
                    rest = b[1];
                    sub = b[2];
                }
            }
            const guard = [rest, sub].map(x => clean(x, n)).filter(Boolean).join(': ');
            const operand = { messages: [], fragments: [], ...(guard ? { guard } : {}) };
            const fragment = { operator: OPERATORS[key], operands: [operand], line: n };
            stack[stack.length - 1].operand.fragments.push(fragment);
            stack.push({ fragment, operand });
            if (key === 'group')
                notes.approximated(n, 'A group frame is drawn as a plain sequence fragment (seq); its label is the guard');
            continue;
        }
        if ((m = /^(else|also)(?:\s+(.*))?$/i.exec(t))) {
            const top = stack[stack.length - 1], word = m[1].toLowerCase();
            if (!top.fragment || (word === 'also') !== (top.fragment.operator === 'par')) {
                notes.unsupported(n, `"${word}" outside a matching block`);
                continue;
            }
            const guard = clean(dropColour(m[2] ?? '', n, 'Frame'), n);
            const operand = { messages: [], fragments: [], ...(guard ? { guard } : {}) };
            top.fragment.operands.push(operand);
            top.operand = operand;
            continue;
        }
        if (/^end(\s*box)?$/i.test(t)) {
            if (stack.length === 1) {
                notes.unsupported(n, '"end" with no open block');
                continue;
            }
            const top = stack.pop();
            if (top.box) {
                pending.push(`Box ${top.box.name ? '"' + top.box.name + '" ' : ''}groups lifelines: ${top.box.members.map(titleOf).join(', ')}`);
                notes.approximated(top.box.line, 'Box grouping of participants kept as a comment in the DDN text');
            }
            continue;
        }
        if ((m = /^==\s*(.*?)\s*==$/.exec(t))) {
            pending.push('Divider: ' + clean(m[1], n));
            notes.approximated(n, 'Divider kept as a comment in the DDN text');
            continue;
        }
        if (/^\.\.\.[^.]*\.\.\.$|^\.\.\.$/.test(t)) {
            const d = clean(t.replace(/^\.\.\.|\.\.\.$/g, ''), n);
            pending.push('Delay' + (d ? ': ' + d : ''));
            notes.approximated(n, 'Delay kept as a comment in the DDN text');
            continue;
        }
        if (/^\|\|\|$|^\|\|\d+\|\|$/.test(t)) {
            notes.dropped(n, 'Extra spacing not carried');
            continue;
        }
        if (/^\{\w+\}\s*(?:<->|-+>)\s*\{\w+\}/.test(t)) {
            notes.dropped(n, 'Duration constraint not carried: ' + t0);
            continue;
        }
        // Messages: `<sender> <arrow> <receiver> [shorthand] : text`, or a gateway `[->`, `->]`, `?->`, `->?` on one end.
        const colon = mask(t).indexOf(':');
        const head = colon >= 0 ? t.slice(0, colon) : t, tail = colon >= 0 ? t.slice(colon + 1) : '';
        const arrow = findArrow(mask(head));
        if (!arrow) {
            notes.unsupported(n, 'Statement not understood: ' + t0);
            continue;
        }
        const lhs = head.slice(0, arrow.start).trim(), rhsAll = head.slice(arrow.end).trim();
        const leftGate = lhs === '[' || lhs === '?', rightGate = rhsAll === ']' || rhsAll === '?';
        const rhs = rightGate ? null : new RegExp(String.raw `^("[^"]*"|\S+?)\s*` + SHORT + '$').exec(rhsAll);
        if ((!leftGate && !NAME.test(lhs)) || (!rightGate && !rhs) || (leftGate && rightGate)) {
            notes.unsupported(n, 'Statement not understood: ' + t0);
            continue;
        }
        if (/hidden/i.test(arrow.body)) {
            notes.dropped(n, 'A hidden arrow (layout only) is not a message: not carried');
            continue;
        }
        const reversed = !!arrow.lh && !arrow.rh, both = !!arrow.lh && !!arrow.rh;
        const style = /\[([^\]]*)\]/.exec(arrow.body)?.[1] ?? '';
        if (/#/.test(style))
            notes.dropped(n, 'Arrow colour not carried');
        const dotted = arrow.body.replace(/\[[^\]]*\]/g, '').length >= 2 || /dash|dott/i.test(style);
        const headText = reversed ? arrow.lh : arrow.rh, marker = reversed ? arrow.lx : arrow.rx, other = reversed ? arrow.rx : arrow.lx;
        const shorthand = rhs?.[2]?.match(/\+\+|--|\*\*|!!/g) ?? [];
        if (rhs?.[3])
            notes.dropped(n, 'Activation colour not carried');
        let sort = dotted ? 'reply' : /^(>>|\/\/|\\\\)$/.test(headText) ? 'asynch' : 'synch';
        if (headText === '/' || headText === '\\')
            notes.dropped(n, 'Half arrowhead style not carried: drawn as a call');
        if (marker === 'x' && (leftGate || rightGate))
            sort = 'lost';
        else if (marker === 'x')
            notes.approximated(n, 'A cross at the arrow end (lost message) is drawn as an ordinary message: DDN lost messages end at a gateway');
        else if (marker === 'o')
            notes.dropped(n, 'Circle at the arrow end not carried');
        if (other)
            notes.dropped(n, 'Marker at the sending end of the arrow not carried');
        if (both)
            notes.approximated(n, 'A two-way message is drawn one way');
        let sender, receiver, gate;
        if (leftGate || rightGate) {
            sender = receiver = ref(leftGate ? rhs[1] : lhs, n);
            gate = (leftGate !== reversed) ? 'source' : 'target';
        }
        else if (reversed) {
            receiver = ref(lhs, n);
            sender = ref(rhs[1], n);
        }
        else {
            sender = ref(lhs, n);
            receiver = ref(rhs[1], n);
        }
        if (shorthand.includes('**') && sort !== 'reply')
            creates.add(receiver);
        const message = emit(sender, receiver, clean(tail, n), shorthand.includes('!!') && !gate ? 'delete' : sort, n, gate ? { gate } : {});
        for (const s of shorthand) {
            if (s === '++')
                startBar(receiver, message, sender);
            else if (s === '--') {
                const r = open.get(receiver)?.length, snd = open.get(sender)?.length;
                endBar(r && !snd ? receiver : sender, message, n);
            }
        }
        if (autoactivate && sort !== 'reply' && !shorthand.includes('++') && !gate)
            startBar(receiver, message, sender);
    }
    if (block)
        notes.unsupported(block.line, `A ${block.kind} block is not closed`);
    if (stack.length > 1) {
        const top = stack[stack.length - 1];
        notes.unsupported(top.fragment?.line ?? top.box?.line ?? 0, 'A block is not closed with "end"');
    }
    for (const d of deferred)
        notes.dropped(lines[lines.length - 1]?.n ?? 0, `Activation of ${titleOf(d.id)} with no message after it not carried`);
    if (!messages.length && !participants.size)
        return { ddn: '', diagram: 'sequence', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The PlantUML sequence diagram has no participants or messages' }] };
    // An activation never ended runs to the end of the diagram (DDN needs both anchors).
    const finish = messages[messages.length - 1];
    if (finish)
        for (const p of participants.values())
            for (const bar of p.activations ?? [])
                if (!bar.to)
                    bar.to = finish;
    const stopped = notes.list.find(x => x.kind === 'dropped' && /^"autonumber" /.test(x.message));
    if (stopped)
        notes.unsupported(stopped.line, 'An "autonumber stop/resume" line was removed before conversion: numbering after it may differ from PlantUML');
    if (context.header)
        notes.dropped(lines[0]?.n ?? 0, 'Header not carried');
    if (context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Footer not carried');
    // Lifelines in PlantUML's `order` (default: first appearance).
    model.participants = new Map([...participants.values()].sort((a, b) => (orders.get(a.id) ?? 0) - (orders.get(b.id) ?? 0)).map(p => [p.id, p]));
    model.trailing = pending;
    return writeSequence(model, context.title, notes, PROFILE, 'sequence');
}
//# sourceMappingURL=sequence.js.map