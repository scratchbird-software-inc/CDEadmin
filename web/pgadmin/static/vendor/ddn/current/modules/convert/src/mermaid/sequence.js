// Mermaid sequenceDiagram → DDN UML sequence diagram (uml.sequence@2). Messages keep their order and kind.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'uml.sequence@2';
// Mermaid arrows, longest first → DDN message sort.
const ARROWS = [
    ['<<-->>', 'synch', 'a two-way message is drawn one way'], ['<<->>', 'synch', 'a two-way message is drawn one way'],
    ['-->>', 'reply'], ['->>', 'synch'], ['--x', 'asynch', 'a cross end is drawn as an asynchronous message'], ['-x', 'asynch', 'a cross end is drawn as an asynchronous message'],
    ['--)', 'asynch'], ['-)', 'asynch'],
    ['-->', 'reply', 'a dotted line without an arrowhead is drawn as a reply'], ['->', 'synch', 'a line without an arrowhead is drawn as a call'],
];
const OPERATORS = { loop: 'loop', alt: 'alt', opt: 'opt', par: 'par', critical: 'critical', break: 'break' };
const CONTINUE = { else: 'alt', and: 'par', option: 'critical' };
export function sequence(lines, title, notes) {
    const participants = new Map(), messages = [], comments = [];
    const root = { messages: [], fragments: [] };
    const stack = [{ operand: root }];
    let boxes = 0;
    const participant = (id, line, actor = false, text) => {
        const known = participants.get(id);
        if (!known)
            participants.set(id, { id, title: text ?? id, role: actor ? 'uml.actor' : 'object', line });
        else {
            if (text)
                known.title = text;
            if (actor)
                known.role = 'uml.actor';
        }
    };
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^(participant|actor)\s+(.+?)(?:\s+as\s+(.+))?$/.exec(t))) {
            let id = m[2].trim();
            const at = /^(.+?)@\{(.*)\}$/.exec(id);
            if (at) {
                id = at[1].trim();
                notes.approximated(n, `${id}: participant type "${/type\s*:\s*"?([\w-]+)/.exec(at[2])?.[1] ?? 'custom'}" drawn as a plain lifeline`);
            }
            participant(id, n, m[1] === 'actor', m[3] ? label(m[3]) : undefined);
            continue;
        }
        if ((m = /^create\s+(participant|actor)\s+(.+?)(?:\s+as\s+(.+))?$/.exec(t))) {
            participant(m[2].trim(), n, m[1] === 'actor', m[3] ? label(m[3]) : undefined);
            notes.approximated(n, `${m[2]}: created part-way; the creating message is marked "create"`);
            continue;
        }
        if ((m = /^destroy\s+(.+)$/.exec(t))) {
            notes.dropped(n, `Destruction of ${m[1]} not carried`);
            continue;
        }
        if (/^autonumber\b/.test(t)) {
            notes.dropped(n, 'Automatic message numbering not carried');
            continue;
        }
        if (/^(activate|deactivate)\s/.test(t)) {
            notes.dropped(n, 'Activation bars not carried');
            continue;
        }
        if ((m = /^box\b(.*)$/.exec(t))) {
            boxes++;
            notes.dropped(n, 'Box grouping of participants not carried' + (m[1].trim() ? ': ' + m[1].trim() : ''));
            continue;
        }
        if ((m = /^note\s+(left of|right of|over)\s+([^:]+):\s*(.*)$/i.exec(t))) {
            comments.push(`Note ${m[1]} ${m[2].trim()}: ${label(m[3])}`);
            notes.approximated(n, 'Note kept as a comment in the DDN text');
            continue;
        }
        if ((m = /^(loop|alt|opt|par|critical|break)\b\s*(.*)$/.exec(t))) {
            const operand = { messages: [], fragments: [], ...(m[2].trim() ? { guard: m[2].trim() } : {}) };
            const fragment = { operator: OPERATORS[m[1]], operands: [operand], line: n };
            stack[stack.length - 1].operand.fragments.push(fragment);
            stack.push({ fragment, operand });
            continue;
        }
        if ((m = /^(else|and|option)\b\s*(.*)$/.exec(t))) {
            const top = stack[stack.length - 1];
            if (!top.fragment || top.fragment.operator !== CONTINUE[m[1]]) {
                notes.unsupported(n, `"${m[1]}" outside a matching block`);
                continue;
            }
            const operand = { messages: [], fragments: [], ...(m[2].trim() ? { guard: m[2].trim() } : {}) };
            top.fragment.operands.push(operand);
            top.operand = operand;
            continue;
        }
        if (/^rect\b/.test(t)) {
            stack.push({ operand: stack[stack.length - 1].operand });
            notes.dropped(n, 'Background highlight (rect) not carried');
            continue;
        }
        if (t === 'end') {
            if (boxes && stack.length === 1) {
                boxes--;
                continue;
            }
            if (stack.length > 1)
                stack.pop();
            else
                notes.unsupported(n, '"end" with no open block');
            continue;
        }
        if (/^(title|accTitle|accDescr)\b/.test(t)) {
            const value = /^title\s*:?\s*(.*)$/.exec(t)?.[1];
            if (value && !title)
                title = label(value);
            else
                notes.dropped(n, 'Accessibility text not carried');
            continue;
        }
        if (/^(links?|properties|details)\b/.test(t)) {
            notes.dropped(n, 'Participant menu links not carried');
            continue;
        }
        const arrow = ARROWS.find(([a]) => t.includes(a));
        const parts = arrow ? new RegExp(`^(.+?)\\s*${arrow[0].replace(/[-)>(]/g, '\\$&')}\\s*([+-]?)(.+?)\\s*:\\s*(.*)$`).exec(t) ?? new RegExp(`^(.+?)\\s*${arrow[0].replace(/[-)>(]/g, '\\$&')}\\s*([+-]?)(.+?)\\s*$`).exec(t) : null;
        if (arrow && parts) {
            const from = parts[1].trim(), to = parts[3].trim();
            participant(from, n);
            participant(to, n);
            if (parts[2])
                notes.dropped(n, 'Activation shorthand (+/-) not carried');
            if (arrow[2])
                notes.approximated(n, `${from} to ${to}: ${arrow[2]}`);
            const created = participants.get(to).line === n && lines.some(l => l.n < n && new RegExp(`^\\s*create\\s+(participant|actor)\\s+${to.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(l.text));
            const message = { from, to, text: label(parts[4] ?? ''), sort: created ? 'create' : arrow[1], line: n };
            messages.push(message);
            stack[stack.length - 1].operand.messages.push(message);
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (stack.length > 1)
        notes.unsupported(stack[stack.length - 1].fragment?.line ?? 0, 'A block is not closed with "end"');
    return writeSequence({ participants, messages, comments, root }, title, notes, PROFILE, 'sequenceDiagram');
}
/** Write a sequence model as DDN (uml.sequence@2): lifelines, messages in order, combined fragments on their first message. */
export function writeSequence(model, title, notes, profile, diagram) {
    const { participants, messages, comments, root } = model;
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(title ?? 'Sequence');
    const ids = new Map([...participants.keys()].map(id => [id, names.name(id)]));
    messages.forEach((message, index) => { message.name = names.fresh(`message ${index + 1}`); });
    // A fragment is recorded on its first message (DDN's x_fragment), listing the messages of each operand.
    const holder = new Map();
    const first = (operand) => operand.messages[0] ?? operand.fragments.map(f => f.operands.map(first).find(Boolean)).find(Boolean);
    const toRecord = (fragment) => {
        const operands = fragment.operands.map(operand => {
            const nested = operand.fragments.map(toRecord).filter(Boolean);
            const list = operand.messages.map(message => ({ id: message.name }));
            if (!list.length && !nested.length)
                return undefined;
            return { ...(operand.guard ? { guard: operand.guard } : {}), messages: list.length ? list : [{ id: first(operand).name }], ...(nested.length ? { fragments: nested } : {}) };
        }).filter(Boolean);
        if (!operands.length) {
            notes.dropped(fragment.line, `Empty "${fragment.operator}" block not carried`);
            return undefined;
        }
        return { operator: fragment.operator, operands };
    };
    for (const fragment of root.fragments) {
        const anchor = first(fragment.operands[0]) ?? fragment.operands.map(first).find(Boolean);
        if (!anchor) {
            notes.dropped(fragment.line, `Empty "${fragment.operator}" block not carried`);
            continue;
        }
        holder.set(anchor, [...(holder.get(anchor) ?? []), fragment]);
    }
    out.line(0, `view ${q(viewName)} as ${profile}`);
    for (const p of participants.values()) {
        out.line(1, `element ${q(ids.get(p.id))} as ${p.role}` + (p.title !== ids.get(p.id) ? ' : ' + q(p.title) : ''));
        const bars = (p.activations ?? []).map(a => ({ from: { id: a.from.name }, ...(a.to ? { to: { id: a.to.name } } : {}) }));
        if (bars.length)
            out.line(2, 'with').block(3, { id: ids.get(p.id), metadata: { x_activation: bars } });
    }
    for (const comment of comments)
        out.comment(1, comment);
    for (const message of messages) {
        for (const comment of message.before ?? [])
            out.comment(1, comment);
        out.line(1, `connect ${q(ids.get(message.from))} to ${q(ids.get(message.to))} as uml.message named ${q(message.name)}` + (message.text ? ' : ' + q(message.text) : ''));
        const fragments = (holder.get(message) ?? []).map(toRecord).filter(Boolean);
        if (fragments.length > 1)
            notes.approximated(message.line, `Several blocks start at the same message; only the first is kept`);
        out.line(2, 'with').block(3, { id: message.name, metadata: { x_message: { sort: message.sort, ...(message.gate ? { gate: message.gate } : {}), ...(message.seq ? { seq: message.seq } : {}) }, ...(message.reply ? { x_return: true } : {}), ...(fragments[0] ? { x_fragment: fragments[0] } : {}) } });
    }
    for (const comment of model.trailing ?? [])
        out.comment(1, comment);
    return { ddn: out.toString(), diagram, profile, report: notes.list };
}
//# sourceMappingURL=sequence.js.map