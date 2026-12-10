// PlantUML nwdiag (network diagram) → DDN network.basic@1. A `network` is a bus (network.bus); every node is a server
// (network.server) that attaches to each network it is listed in (network.attaches, labelled with the node's address on that
// network); a peer link `a -- b` is an association. Addresses, groups and shapes are kept as data on the element (x_record).
import { Names, q, Writer } from '../common.js';
import { plain } from './common.js';
const PROFILE = 'network.basic@1';
const unq = (v) => { const t = v.trim(); return /^(["']).*\1$/s.test(t) ? t.slice(1, -1) : t; };
/** Text of a nwdiag value: sprites such as <&cog> and creole markup are removed, line breaks become spaces. */
const text = (v) => plain(unq(v).replace(/<&[^>]*>/g, ''));
/** Split lines into `{`, `}` and `;`-separated statements, leaving quotes and [attribute lists] whole. */
function tokens(lines) {
    const out = [];
    for (const { n, text: line } of lines) {
        let current = '', quote = '', depth = 0;
        const flush = () => { if (current.trim())
            out.push({ kind: 'stmt', text: current.trim(), n }); current = ''; };
        for (const ch of line) {
            if (quote) {
                current += ch;
                if (ch === quote)
                    quote = '';
                continue;
            }
            if (ch === '"' || ch === "'") {
                quote = ch;
                current += ch;
                continue;
            }
            if (ch === '[')
                depth++;
            else if (ch === ']')
                depth = Math.max(0, depth - 1);
            if (depth === 0 && ch === ';') {
                flush();
                continue;
            }
            if (depth === 0 && (ch === '{' || ch === '}')) {
                if (ch === '{' && current.trim()) {
                    out.push({ kind: 'stmt', text: current.trim() + ' {', n });
                    current = '';
                }
                else {
                    flush();
                }
                if (ch === '}')
                    out.push({ kind: '}', n });
                continue;
            }
            current += ch;
        }
        flush();
    }
    return out;
}
/** `key = value, key = "value"` inside [ ... ] (or after a node name). */
function attributes(list) {
    const out = {};
    const re = /([A-Za-z_]\w*)\s*=\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[^,\]]+)/g;
    let m;
    while ((m = re.exec(list)))
        out[m[1].toLowerCase()] = unq(m[2]);
    return out;
}
export function fromPlantUmlNetwork(lines, context) {
    const notes = context.notes, nodes = new Map(), nets = [], links = [];
    const node = (key, n) => { let v = nodes.get(key); if (!v) {
        v = { key, groups: [], nets: [], line: n };
        nodes.set(key, v);
    } return v; };
    const stack = [];
    let groupCount = 0;
    const toks = tokens(lines);
    for (const tok of toks) {
        const top = stack[stack.length - 1];
        if (tok.kind === '}') {
            const closed = stack.pop();
            if (!closed)
                notes.unsupported(tok.n, 'A closing brace with nothing open');
            else if (closed.kind === 'group')
                for (const key of closed.members) {
                    const v = node(key, tok.n);
                    if (closed.group)
                        v.groups.push(closed.group);
                }
            continue;
        }
        const t = tok.text, n = tok.n;
        let m;
        if ((m = /^(nwdiag|blockdiag|actdiag|rackdiag|packetdiag|seqdiag)\s*(?:\S+\s*)?\{$/i.exec(t))) {
            if (m[1].toLowerCase() !== 'nwdiag') {
                notes.unsupported(n, `"${m[1]}" is not a network diagram and is not converted`);
                return { ddn: '', diagram: 'network', report: [...notes.list] };
            }
            stack.push({ kind: 'root', members: [], line: n });
            continue;
        }
        if (!stack.length) {
            notes.unsupported(n, 'Text outside the nwdiag { } block: ' + t);
            continue;
        }
        if ((m = /^network\s+(?:"([^"]+)"|(\S+?))\s*\{$/i.exec(t))) {
            const title = m[1] ?? m[2], net = { key: title, title: plain(title), line: n };
            if (nets.some(x => x.key === net.key))
                notes.approximated(n, `Network "${title}" appears twice; the second block adds its nodes to a separate network with the same name`);
            nets.push(net);
            stack.push({ kind: 'network', net, members: [], line: n });
            continue;
        }
        if ((m = /^group(?:\s+(?:"([^"]+)"|([^\s{]+)))?\s*\{$/i.exec(t))) {
            stack.push({ kind: 'group', group: m[1] ?? m[2] ?? `unnamed group ${++groupCount}`, members: [], line: n });
            notes.approximated(n, `Group "${m[1] ?? m[2] ?? 'unnamed'}" is not drawn as a box; each member records the group name as data (x_record)`);
            continue;
        }
        if ((m = /^([A-Za-z_]\w*)\s*=\s*(.+)$/.exec(t)) && top) {
            const key = m[1].toLowerCase(), value = m[2];
            if (top.kind === 'network' && top.net) {
                if (key === 'address')
                    top.net.address = text(value);
                else if (key === 'description')
                    top.net.description = text(value);
                else
                    notes.dropped(n, `Network setting "${key}" not carried`);
            }
            else if (top.kind === 'group' && key === 'description')
                notes.dropped(n, 'Group description not carried');
            else if (key === 'default_shape' || key === 'default_node_color')
                notes.dropped(n, `Default "${key}" not carried`);
            else
                notes.dropped(n, `Setting "${key}" not carried`);
            continue;
        }
        // Peer links: a -- b -- c [attributes]
        if (t.includes('--')) {
            const body = t.replace(/\[[^\]]*\]\s*$/, '');
            const parts = body.split(/\s*--\s*/).map(unq).filter(Boolean);
            if (parts.length >= 2 && parts.every((p) => p.length > 0)) {
                if (/\[[^\]]*\]\s*$/.test(t))
                    notes.dropped(n, 'Link style not carried');
                for (let i = 0; i + 1 < parts.length; i++) {
                    node(parts[i], n);
                    node(parts[i + 1], n);
                    links.push({ a: parts[i], b: parts[i + 1], line: n });
                }
                continue;
            }
        }
        // A node (with optional attributes), inside a network or a group; or at the top (declared, attached nowhere).
        if ((m = /^("[^"]+"|[A-Za-z_][\w.\-]*)\s*(?:\[(.*)\])?$/s.exec(t))) {
            const key = unq(m[1]), attrs = m[2] ? attributes(m[2]) : {}, v = node(key, n);
            if (attrs.label)
                v.title = text(attrs.label);
            if (attrs.description)
                v.description = text(attrs.description);
            if (attrs.shape)
                v.shape = attrs.shape;
            for (const k of Object.keys(attrs))
                if (!['address', 'label', 'description', 'shape'].includes(k))
                    notes.dropped(n, `Node "${key}" attribute "${k}" not carried`);
            if (top?.kind === 'network' && top.net) {
                const addresses = attrs.address ? attrs.address.split(',').map(a => a.trim()).filter(Boolean) : [];
                v.nets.push({ net: top.net.key + '\u0000' + nets.indexOf(top.net), addresses, line: n });
            }
            else if (top?.kind === 'group')
                top.members.push(key);
            else if (top?.kind === 'root' && !Object.keys(attrs).length) { /* a bare node at the top */ }
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    if (stack.length)
        notes.unsupported(stack[stack.length - 1].line, 'A block is not closed with "}"');
    if (!nets.length && !nodes.size)
        return { ddn: '', diagram: 'network', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The nwdiag has no networks or nodes, so there is nothing to draw' }] };
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(context.title ?? 'Network');
    const netIds = nets.map(net => names.fresh(net.title));
    const nodeIds = new Map([...nodes.keys()].map(k => [k, names.fresh(nodes.get(k).title ?? k)]));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    nets.forEach((net, i) => {
        const record = net.address ? { address: net.address } : undefined;
        out.line(1, `element ${q(netIds[i])} as network.bus`).line(2, 'with');
        out.block(3, { id: netIds[i], ...(net.description ? { description: net.description } : {}), ...(record ? { metadata: { x_record: record } } : {}) });
    });
    for (const [key, v] of nodes) {
        const id = nodeIds.get(key), record = {};
        if (v.shape) {
            record.shape = v.shape;
            notes.approximated(v.line, `Node "${key}" has shape "${v.shape}"; it is drawn as a server and the shape is kept as data (x_record)`);
        }
        if (v.groups.length)
            record.group = v.groups.join(', ');
        const multi = v.nets.some(x => x.addresses.length > 1);
        if (multi)
            notes.approximated(v.line, `Node "${key}" has several addresses on one network; they are listed in one label`);
        out.line(1, `element ${q(id)} as network.server` + (id !== key && !v.title ? ' : ' + q(key) : ''));
        out.line(2, 'with').block(3, { id, ...(v.description ? { description: v.description } : {}), ...(Object.keys(record).length ? { metadata: { x_record: record } } : {}) });
    }
    for (const [key, v] of nodes)
        for (const x of v.nets) {
            const index = Number(x.net.split('\u0000')[1]);
            out.line(1, `connect ${q(nodeIds.get(key))} to ${q(netIds[index])} as network.attaches` + (x.addresses.length ? ' : ' + q(x.addresses.join(', ')) : ''));
        }
    for (const link of links)
        out.line(1, `connect ${q(nodeIds.get(link.a))} to ${q(nodeIds.get(link.b))} as assoc`);
    return { ddn: out.toString(), diagram: 'network', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=network.js.map