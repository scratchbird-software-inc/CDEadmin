// Mermaid flowchart / graph → DDN documented flowchart (flow.documented@2). Meaning is carried; layout is DDN's.
import { label, Names, Notes, q, Writer } from '../common.js';
const PROFILE = 'flow.documented@2';
// Opening → [closing, shape]; longest openings first.
const SHAPES = [
    ['(((', ')))', 'double'], ['((', '))', 'circle'], ['([', '])', 'stadium'], ['[[', ']]', 'subroutine'], ['[(', ')]', 'cylinder'],
    ['{{', '}}', 'hexagon'], ['[/', '/]', 'lean-r'], ['[\\', '\\]', 'lean-l'], ['[/', '\\]', 'trapezoid'], ['[\\', '/]', 'trapezoid-alt'],
    ['(', ')', 'round'], ['[', ']', 'rect'], ['{', '}', 'rhombus'], ['>', ']', 'asymmetric'],
];
const NEW_SHAPES = {
    rect: 'rect', rectangle: 'rect', proc: 'rect', process: 'rect', rounded: 'round', event: 'round', stadium: 'stadium', pill: 'stadium', terminal: 'stadium',
    subproc: 'subroutine', subroutine: 'subroutine', 'fr-rect': 'subroutine', 'framed-rectangle': 'subroutine', cyl: 'cylinder', cylinder: 'cylinder', database: 'cylinder', db: 'cylinder',
    circle: 'circle', circ: 'circle', sm: 'circle', start: 'circle', 'small-circle': 'circle', 'dbl-circ': 'double', 'double-circle': 'double', 'fr-circ': 'double', stop: 'double', 'framed-circle': 'double',
    diam: 'rhombus', diamond: 'rhombus', decision: 'rhombus', question: 'rhombus', hex: 'hexagon', hexagon: 'hexagon', prepare: 'hexagon',
    'lean-r': 'lean-r', 'lean-right': 'lean-r', 'in-out': 'lean-r', 'lean-l': 'lean-l', 'lean-left': 'lean-l', 'out-in': 'lean-l',
    'trap-b': 'trapezoid', trapezoid: 'trapezoid', priority: 'trapezoid', 'trap-t': 'trapezoid-alt', 'inv-trapezoid': 'trapezoid-alt', manual: 'trapezoid-alt',
    doc: 'document', document: 'document', docs: 'document', documents: 'document', 'st-doc': 'document', 'stacked-document': 'document', 'lin-doc': 'document',
};
class Cursor {
    s;
    i = 0;
    constructor(s) {
        this.s = s;
    }
    ws() { while (this.i < this.s.length && /\s/.test(this.s[this.i]))
        this.i++; }
    done() { this.ws(); return this.i >= this.s.length; }
    rest() { return this.s.slice(this.i); }
}
/** Read up to `close`, honouring a quoted text. */
function readText(c, close) {
    const start = c.i;
    if (c.s[c.i] === '"') {
        const end = c.s.indexOf('"', c.i + 1);
        if (end > 0 && c.s.startsWith(close, end + 1)) {
            c.i = end + 1 + close.length;
            return c.s.slice(start, end + 1);
        }
    }
    const end = c.s.indexOf(close, c.i);
    if (end < 0)
        return undefined;
    c.i = end + close.length;
    return c.s.slice(start, end);
}
function readNode(c, notes, line) {
    c.ws();
    // Hyphens and dots only join word characters, so A---B and A-.->B end the id at A.
    const id = /^[\p{L}\p{N}_]+(?:[-.][\p{L}\p{N}_]+)*/u.exec(c.rest())?.[0];
    if (!id)
        return undefined;
    c.i += id.length;
    const node = { id, line };
    if (c.s.startsWith('@{', c.i)) {
        const body = readText((c.i += 2, c), '}') ?? '';
        const shape = /shape\s*:\s*([\w-]+)/.exec(body)?.[1], text = /label\s*:\s*("[^"]*"|'[^']*'|[^,]+)/.exec(body)?.[1];
        if (shape) {
            node.shape = NEW_SHAPES[shape] ?? 'other';
            if (!NEW_SHAPES[shape])
                notes.approximated(line, `Shape "${shape}" drawn as a process box`);
        }
        if (text)
            node.text = label(text);
    }
    else
        for (const [open, close, shape] of SHAPES) {
            if (!c.s.startsWith(open, c.i))
                continue;
            const save = c.i;
            c.i += open.length;
            const text = readText(c, close);
            if (text === undefined) {
                c.i = save;
                continue;
            }
            node.text = label(text);
            node.shape = shape;
            break;
        }
    const style = /^:::([\w-]+)/.exec(c.rest());
    if (style) {
        c.i += style[0].length;
        notes.dropped(line, `Class ":::${style[1]}" on ${id} not carried`);
    }
    return node;
}
/** A link with its optional text: -->, ---, -.->, ==>, <-->, --o, --x, ~~~, "-- text -->", "-->|text|". */
function readLink(c) {
    c.ws();
    const rest = c.rest();
    const inline = /^([<ox]?)(--|==|-\.)\s+([^|]+?)\s+(-{2,}[>ox-]|={2,}[>=ox]|\.+-[>]?|\.-)/.exec(rest);
    const plain = /^([<ox]?)(-{2,}[>ox-]|={2,}[>=ox]|-\.+->?|~{3,})(?:\s*\|([^|]*)\|)?/.exec(rest);
    const match = plain ?? inline;
    if (!match)
        return undefined;
    c.i += match[0].length;
    const body = plain ? match[2] : match[2] + match[4], start = match[1];
    const end = body.slice(-1);
    const kind = body.startsWith('~') ? 'invisible' : start === '<' && end === '>' ? 'both' : 'ox'.includes(end) || 'ox'.includes(start) && start ? 'marker'
        : end === '>' ? (body.includes('.') ? 'dotted' : body.startsWith('=') ? 'thick' : 'arrow') : 'open';
    const text = plain ? match[3] : match[3];
    return { kind, ...(text?.trim() ? { text: label(text) } : {}) };
}
export function flowchart(lines, title, notes) {
    const header = lines[0];
    const direction = /^\s*(?:flowchart|graph)\s+(TB|TD|BT|LR|RL)\b/i.exec(header.text)?.[1]?.toUpperCase();
    const nodes = new Map(), edges = [], groups = [], stack = [];
    const declare = (node) => {
        const known = nodes.get(node.id);
        if (!known) {
            nodes.set(node.id, { ...node, ...(stack.length ? { group: stack[stack.length - 1].id } : {}) });
            if (stack.length)
                stack[stack.length - 1].members.push(node.id);
        }
        else {
            if (node.text !== undefined)
                known.text = node.text;
            if (node.shape)
                known.shape = node.shape;
            // Naming an existing node inside a subgraph puts it in that subgraph, as Mermaid does.
            if (stack.length && !known.group && standalone) {
                known.group = stack[stack.length - 1].id;
                stack[stack.length - 1].members.push(node.id);
            }
        }
    };
    let standalone = false;
    for (const { n, text: raw } of lines.slice(1)) {
        for (const statement of raw.split(/;(?=(?:[^"]*"[^"]*")*[^"]*$)/)) {
            const text = statement.trim();
            if (!text)
                continue;
            const sub = /^subgraph\s+(.*)$/.exec(text);
            if (sub) {
                const spec = sub[1].trim(), bracket = /^([^\s[]+)\s*\[(.*)\]$/.exec(spec);
                const group = { id: bracket ? bracket[1] : spec, title: label(bracket ? bracket[2] : spec), members: [], line: n };
                if (stack.length)
                    notes.approximated(n, `Nested subgraph "${group.title}" drawn as its own group`);
                groups.push(group);
                stack.push(group);
                continue;
            }
            if (text === 'end') {
                if (!stack.pop())
                    notes.dropped(n, 'An "end" with no open subgraph');
                continue;
            }
            if (/^direction\s+\w+$/.test(text)) {
                notes.dropped(n, 'Direction inside a subgraph not carried; the whole flowchart has one direction');
                continue;
            }
            const keyword = /^(classDef|class|style|linkStyle|click|accTitle|accDescr)\b/.exec(text)?.[1];
            if (keyword) {
                notes.dropped(n, keyword.startsWith('acc') ? 'Accessibility text not carried' : `"${keyword}" styling or interaction not carried`);
                continue;
            }
            const c = new Cursor(text);
            const group = () => {
                const list = [];
                for (;;) {
                    const node = readNode(c, notes, n);
                    if (!node)
                        return list.length ? list : undefined;
                    list.push(node);
                    c.ws();
                    if (c.s[c.i] === '&') {
                        c.i++;
                        continue;
                    }
                    return list;
                }
            };
            let left = group();
            if (!left) {
                notes.unsupported(n, 'Statement not understood: ' + text);
                continue;
            }
            standalone = c.done();
            left.forEach(declare);
            standalone = false;
            while (!c.done()) {
                const link = readLink(c);
                if (!link) {
                    notes.unsupported(n, 'Statement not understood: ' + text);
                    break;
                }
                const right = group();
                if (!right) {
                    notes.unsupported(n, 'A link with no target: ' + text);
                    break;
                }
                right.forEach(declare);
                for (const a of left)
                    for (const b of right)
                        edges.push({ from: a.id, to: b.id, kind: link.kind, line: n, ...(link.text ? { text: link.text } : {}) });
                left = right;
            }
        }
    }
    for (const group of stack)
        notes.dropped(group.line, `Subgraph "${group.title}" is not closed with "end"`);
    return writeFlowchart(nodes, edges, groups, direction, title, notes, 'flowchart');
}
/** The flowchart a parsed graph becomes: roles from shapes, groups as regions, everything approximated reported. Shared by the
 * Mermaid and Graphviz DOT converters. `diagram` names the source diagram type in the result. */
export function writeFlowchart(nodes, edges, groups, direction, title, notes, diagram) {
    // A subgraph used as a link end: link to its members instead is not possible without guessing, so report it.
    const groupIds = new Set(groups.map(g => g.id));
    const kept = edges.filter(edge => {
        if (groupIds.has(edge.from) || groupIds.has(edge.to)) {
            notes.dropped(edge.line, `Link to or from the subgraph "${groupIds.has(edge.from) ? edge.from : edge.to}" not carried`);
            return false;
        }
        if (edge.kind === 'invisible') {
            notes.dropped(edge.line, `Invisible link ${edge.from} ~~~ ${edge.to} not carried (DDN does the layout)`);
            return false;
        }
        return true;
    });
    for (const id of groupIds) {
        const node = nodes.get(id);
        if (node && !node.shape && node.text === undefined)
            nodes.delete(id);
    }
    const incoming = new Map(), outgoing = new Map();
    for (const edge of kept) {
        outgoing.set(edge.from, (outgoing.get(edge.from) ?? 0) + 1);
        incoming.set(edge.to, (incoming.get(edge.to) ?? 0) + 1);
    }
    const role = (node) => {
        switch (node.shape) {
            case 'rhombus': return 'flow.decision';
            case 'lean-r':
            case 'lean-l': return 'flow.io';
            case 'subroutine': return 'flow.subprocess';
            case 'cylinder': return 'flow.storage';
            case 'document': return 'flow.document';
            case 'stadium':
            case 'circle':
            case 'double':
                if (!incoming.get(node.id))
                    return 'flow.start';
                if (!outgoing.get(node.id))
                    return 'flow.end';
                notes.approximated(node.line, `${node.id}: a ${node.shape} shape in the middle of the flow is drawn as a connector`);
                return 'flow.connector';
            case 'hexagon':
                notes.approximated(node.line, `${node.id}: hexagon (preparation) drawn as a process box`);
                return 'flow.process';
            case 'trapezoid':
            case 'trapezoid-alt':
                notes.approximated(node.line, `${node.id}: trapezoid (manual operation) drawn as a process box`);
                return 'flow.process';
            case 'asymmetric':
                notes.approximated(node.line, `${node.id}: flag shape drawn as a process box`);
                return 'flow.process';
            default: return 'flow.process';
        }
    };
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(title ?? 'Flowchart');
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    const layout = direction ? { TB: 'down', TD: 'down', BT: 'up', LR: 'right', RL: 'left' }[direction] : undefined;
    const regions = groups.filter(g => g.members.length);
    const ids = new Map([...nodes.keys()].map(id => [id, names.name(id)]));
    if (layout || regions.length) {
        out.line(1, 'with');
        if (layout)
            out.block(2, { layout: { direction: layout } });
        if (regions.length)
            out.block(2, { regions: regions.map(g => ({ id: names.fresh(g.id + ' group'), name: g.title, members: g.members.filter(m => ids.has(m)).map(m => ({ id: ids.get(m) })) })) });
    }
    const inGroup = new Set(regions.flatMap(g => g.members));
    for (const node of nodes.values()) {
        const name = ids.get(node.id), text = node.text ?? node.id;
        const kind = role(node);
        out.line(1, `element ${q(name)} as ${kind}` + (text !== name ? ' : ' + q(text) : ''));
        // DDN's review check asks more of a finished flowchart than Mermaid does; say where this one falls short.
        if (kind !== 'flow.end' && !outgoing.get(node.id))
            notes.approximated(node.line, `${node.id} leads nowhere; DDN's review check asks every step to reach an end`);
        if (kind !== 'flow.start' && !incoming.get(node.id))
            notes.approximated(node.line, `Nothing leads to ${node.id}; DDN's review check asks every step to be reachable from a start`);
        if (kind === 'flow.decision') {
            const branches = kept.filter(e => e.from === node.id);
            if (branches.length < 2 || branches.some(e => !e.text))
                notes.approximated(node.line, `${node.id}: DDN's review check asks a decision for two or more labelled branches`);
        }
        if (inGroup.has(node.id))
            out.line(2, 'with').block(3, { id: name });
    }
    for (const edge of kept) {
        if (edge.kind === 'open')
            notes.approximated(edge.line, `${edge.from} --- ${edge.to}: a line without an arrow is drawn as a flow arrow`);
        else if (edge.kind === 'both')
            notes.approximated(edge.line, `${edge.from} <--> ${edge.to}: a two-way arrow is drawn one way, from ${edge.from}`);
        else if (edge.kind === 'marker')
            notes.approximated(edge.line, `${edge.from} → ${edge.to}: circle or cross ends are drawn as an arrow`);
        else if (edge.kind === 'dotted' || edge.kind === 'thick')
            notes.dropped(edge.line, `${edge.from} → ${edge.to}: ${edge.kind} line style not carried`);
        out.line(1, `connect ${q(ids.get(edge.from))} to ${q(ids.get(edge.to))} as flow.next` + (edge.text ? ' : ' + q(edge.text) : ''));
    }
    return { ddn: out.toString(), diagram, profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=flowchart.js.map