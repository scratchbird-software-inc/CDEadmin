// Mermaid C4Context / C4Container / C4Component / C4Dynamic / C4Deployment → DDN C4 views (c4.context@1, c4.container@1, c4.component@1, c4.dynamic@1, c4.deployment@1).
import { label, Names, Notes, q, Writer } from '../common.js';
const MODES = { c4context: 'context', c4container: 'container', c4component: 'component', c4dynamic: 'dynamic', c4deployment: 'deployment' };
export const PROFILES = { context: 'c4.context@1', container: 'c4.container@1', component: 'c4.component@1', dynamic: 'c4.dynamic@1', deployment: 'c4.deployment@1' };
// Element functions: name pattern → [kind, positional argument names].
const ELEMENT = /^(Person|System|Container|Component)(Db|Queue)?(_Ext)?$/;
const BOUNDARY = { Boundary: 'boundary', Enterprise_Boundary: 'enterprise', System_Boundary: 'system', Container_Boundary: 'container' };
const REL = /^(Rel|BiRel|Rel_U|Rel_Up|Rel_D|Rel_Down|Rel_L|Rel_Left|Rel_R|Rel_Right|Rel_Back|Rel_Neighbor|BiRel_U|BiRel_D|BiRel_L|BiRel_R|BiRel_Neighbor|RelIndex)$/;
const IGNORED = /^(UpdateElementStyle|UpdateRelStyle|UpdateLayoutConfig|AddElementTag|AddRelTag|LAYOUT_TOP_DOWN|LAYOUT_LEFT_RIGHT|LAYOUT_LANDSCAPE|LAYOUT_WITH_LEGEND|SHOW_LEGEND|SHOW_FLOATING_LEGEND|HIDE_STEREOTYPE|SetPropertyHeader|WithoutPropertyHeader|AddProperty|ContainerQueue_Ext_x|accTitle|accDescr|title)$/;
/** Split a call's argument list on commas outside quotes; named arguments ($tags="x") are returned separately. */
function args(source) {
    const parts = [];
    let current = '', quoted = false;
    for (const ch of source) {
        if (ch === '"')
            quoted = !quoted;
        if (ch === ',' && !quoted) {
            parts.push(current);
            current = '';
        }
        else
            current += ch;
    }
    if (current.trim() || parts.length)
        parts.push(current);
    const positional = [];
    let named = 0;
    for (const part of parts) {
        if (/^\s*\$\w+\s*=/.test(part))
            named++;
        else
            positional.push(label(part.trim()));
    }
    return { positional, named };
}
export function c4(lines, title, notes) {
    const header = (lines[0]?.text.trim().split(/\s+/)[0] ?? '');
    const mode = MODES[header.toLowerCase()] ?? 'context';
    const profile = PROFILES[mode];
    const nodes = new Map(), boundaries = new Map(), rels = [], stack = [];
    let heading = title;
    for (const { n, text } of lines.slice(1)) {
        const t = text.trim();
        let m;
        if ((m = /^title\s+(.+)$/i.exec(t))) {
            heading = label(m[1]);
            continue;
        }
        if (t === '}') {
            if (!stack.pop())
                notes.unsupported(n, '"}" with no open boundary');
            continue;
        }
        if (!(m = /^(\w+)\s*\((.*)\)\s*(\{)?$/.exec(t))) {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        const fn = m[1], { positional: a, named } = args(m[2]), opens = !!m[3];
        const parent = stack[stack.length - 1];
        let e;
        if (IGNORED.test(fn)) {
            notes.dropped(n, `"${fn}" is styling or layout; DDN lays the diagram out itself`);
            continue;
        }
        if (named)
            notes.dropped(n, `${fn}: named arguments ($tags, $link, $sprite...) not carried`);
        if ((e = ELEMENT.exec(fn))) {
            const alias = a[0] ?? '';
            if (!alias) {
                notes.unsupported(n, `${fn} has no alias`);
                continue;
            }
            const kind = e[1].toLowerCase(), shape = (e[2] ? e[2].toLowerCase() : '');
            const hasTech = kind === 'container' || kind === 'component';
            if (nodes.has(alias) || boundaries.has(alias)) {
                notes.unsupported(n, `"${alias}" is defined twice; the later definition is ignored`);
                continue;
            }
            const techn = hasTech ? a[2] : undefined, descr = hasTech ? a[3] : a[2];
            nodes.set(alias, { alias, kind, shape, external: !!e[3], label: a[1] || alias, ...(techn ? { techn } : {}), ...(descr ? { descr } : {}), ...(parent ? { parent } : {}), line: n });
            if (opens)
                stack.push({ alias: alias + '#', label: alias, role: 'boundary', line: n });
            continue;
        }
        if (BOUNDARY[fn] || fn === 'Deployment_Node' || /^Node(_L|_R)?$/.test(fn)) {
            const alias = a[0] ?? '';
            if (!alias) {
                notes.unsupported(n, `${fn} has no alias`);
                continue;
            }
            if (nodes.has(alias) || boundaries.has(alias)) {
                notes.unsupported(n, `"${alias}" is defined twice; the later definition is ignored`);
                continue;
            }
            const node = !BOUNDARY[fn];
            const b = { alias, label: a[1] || alias, role: node ? 'node' : BOUNDARY[fn], ...(node && a[2] ? { techn: a[2] } : {}), ...(node && a[3] ? { descr: a[3] } : {}), ...(parent ? { parent } : {}), line: n };
            if (!node && fn === 'Boundary' && a[2])
                b.techn = a[2];
            boundaries.set(alias, b);
            if (opens)
                stack.push(b);
            else if (!node)
                notes.approximated(n, `${fn} "${alias}" has no body`);
            continue;
        }
        if (REL.test(fn)) {
            const dynamic = fn === 'RelIndex';
            const [index, from, to, text, techn] = dynamic ? a : [undefined, a[0], a[1], a[2], a[3]];
            if (!from || !to) {
                notes.unsupported(n, `${fn} needs a source and a target`);
                continue;
            }
            if (fn !== 'Rel' && fn !== 'RelIndex' && fn !== 'BiRel' && fn !== 'Rel_Back')
                notes.dropped(n, `${fn}: the direction hint is layout, not meaning`);
            const base = { from, to, line: n, ...(text ? { label: text } : {}), ...(techn ? { techn } : {}), ...(index ? { index } : {}) };
            rels.push(base);
            if (fn.startsWith('BiRel')) {
                rels.push({ ...base, from: to, to: from });
                notes.approximated(n, `${fn}: a two-way relationship is drawn as two relationships`);
            }
            if (fn === 'Rel_Back') {
                rels.pop();
                rels.push({ ...base, from: to, to: from });
            }
            continue;
        }
        notes.unsupported(n, `"${fn}" is not a C4 function this converter knows`);
    }
    if (stack.length)
        notes.unsupported(0, `The boundary "${stack[stack.length - 1].label}" is not closed with "}"`);
    // Anonymous scopes made by "Container(...) {" are not boundaries.
    for (const nd of nodes.values())
        if (nd.parent && nd.parent.alias.endsWith('#')) {
            notes.unsupported(nd.line, `${nd.alias}: a container opened with "{" is not a boundary; it is treated as the enclosing level`);
            delete nd.parent;
        }
    if (!nodes.size && !boundaries.size)
        return { ddn: '', diagram: header || 'C4Context', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: `The ${header || 'C4'} diagram has no elements to convert` }] };
    return writeC4(mode, profile, header, heading, nodes, boundaries, rels, notes);
}
/** Write the DDN for a C4 model (elements, boundaries, relationships); shared with the PlantUML converter. */
export function writeC4(mode, profile, header, heading, nodes, boundaries, rels, notes) {
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(heading ?? 'C4 view');
    const roleOf = new Map(); // alias → DDN role
    const nameOf = new Map(); // alias → DDN element name
    const approx = (nd, what) => notes.approximated(nd.line, `${nd.alias}: ${what}`);
    const roleFor = (nd) => {
        const c4 = (what) => `c4.${what}`;
        switch (mode) {
            case 'context':
                if (nd.kind === 'person')
                    return c4('person');
                if (nd.kind !== 'system')
                    approx(nd, `a ${nd.kind} cannot appear in a system context view; it is drawn as a system`);
                else if (nd.shape)
                    approx(nd, `the ${nd.shape === 'db' ? 'database' : 'queue'} shape is drawn as a plain system`);
                return c4('system');
            case 'container':
                if (nd.kind === 'person')
                    return c4('person');
                if (nd.kind === 'system') {
                    if (nd.shape)
                        approx(nd, `the ${nd.shape === 'db' ? 'database' : 'queue'} shape is drawn as a plain system`);
                    return c4('system');
                }
                if (nd.kind === 'component')
                    approx(nd, 'a component cannot appear in a container view; it is drawn as a container');
                return nd.shape === 'db' ? c4('store') : nd.shape === 'queue' ? c4('queue') : c4('container');
            case 'component':
                if (nd.kind === 'person')
                    return c4('person');
                if (nd.kind === 'system') {
                    if (nd.shape)
                        approx(nd, `the ${nd.shape === 'db' ? 'database' : 'queue'} shape is drawn as a plain system`);
                    return c4('system');
                }
                if (nd.shape === 'db')
                    return c4('store');
                if (nd.shape === 'queue')
                    approx(nd, `the queue shape is drawn as a plain ${nd.kind}`);
                return nd.kind === 'container' ? c4('container') : c4('component');
            case 'dynamic':
                if (nd.kind === 'person')
                    return c4('person');
                if (nd.shape === 'db')
                    return 'database';
                if (nd.shape === 'queue')
                    return 'queue';
                return nd.kind === 'system' ? 'application' : nd.kind === 'container' ? c4('container') : 'uml.component';
            case 'deployment':
                if (nd.kind === 'person') {
                    notes.unsupported(nd.line, `${nd.alias}: a person cannot appear in a deployment view`);
                    return undefined;
                }
                if (nd.shape)
                    approx(nd, `the ${nd.shape === 'db' ? 'database' : 'queue'} shape is drawn as a plain component`);
                return 'uml.component';
        }
    };
    for (const nd of nodes.values()) {
        const role = roleFor(nd);
        if (!role)
            continue;
        roleOf.set(nd.alias, role);
        nameOf.set(nd.alias, names.fresh(nd.label));
    }
    for (const b of boundaries.values())
        nameOf.set(b.alias, names.fresh(b.label));
    const frames = [];
    const membersOf = (b) => [...nodes.values()].filter(nd => nd.parent === b && roleOf.has(nd.alias)).map(nd => nd.alias)
        .concat([...boundaries.values()].filter(c => c.parent === b).map(c => c.alias));
    const framed = new Set();
    if (mode === 'container' || mode === 'component') {
        const want = mode === 'container' ? 'system' : 'container';
        const chosen = [...boundaries.values()].find(b => b.role === want) ?? (mode === 'container' ? [...boundaries.values()].find(b => b.role === 'boundary') : undefined);
        const others = [...boundaries.values()].filter(b => b !== chosen);
        if (chosen) {
            const owner = { alias: chosen.alias, kind: mode === 'container' ? 'system' : 'container', shape: '', external: false, label: chosen.label, ...(chosen.descr ? { descr: chosen.descr } : {}), line: chosen.line };
            nodes.set(owner.alias, owner);
            roleOf.set(owner.alias, mode === 'container' ? 'c4.system' : 'c4.container');
            if (chosen.role === 'boundary')
                notes.approximated(chosen.line, `${chosen.alias}: a generic boundary is drawn as the ${mode === 'container' ? 'system' : 'container'} that frames this view`);
            // Everything inside the chosen boundary (also inside its nested boundaries) is a member.
            const inside = (b) => !!b && (b === chosen || inside(b.parent));
            const members = [...nodes.values()].filter(nd => nd !== owner && nd.parent && inside(nd.parent) && roleOf.has(nd.alias)).map(nd => nd.alias);
            frames.push({ owner: owner.alias, label: chosen.label, members, scoped: true });
            members.forEach(x => framed.add(x));
            // DDN's frame must cover every interior element, so anything outside it is drawn as an external element of the next level up.
            for (const nd of nodes.values()) {
                if (nd === owner || framed.has(nd.alias) || !roleOf.has(nd.alias))
                    continue;
                const role = roleOf.get(nd.alias);
                if (mode === 'container' && ['c4.container', 'c4.store', 'c4.queue'].includes(role)) {
                    roleOf.set(nd.alias, 'c4.system');
                    approx(nd, `outside the framing boundary "${chosen.label}", so it is drawn as an external system`);
                }
                if (mode === 'component' && role === 'c4.component') {
                    roleOf.set(nd.alias, 'c4.container');
                    approx(nd, `outside the framing boundary "${chosen.label}", so it is drawn as an external container`);
                }
            }
        }
        for (const b of others)
            notes.dropped(b.line, `${b.role === 'enterprise' ? 'Enterprise boundary' : 'Boundary'} "${b.label}": a ${mode} view has exactly one frame${chosen ? ` (${chosen.label})` : ''}; the elements in it are kept`);
        if (!chosen)
            notes.approximated([...nodes.values()][0]?.line ?? 1, `A ${mode} view needs a ${want} boundary (${mode === 'container' ? 'System_Boundary' : 'Container_Boundary'}) to frame its ${mode === 'container' ? 'containers' : 'components'}; this diagram has none, so no frame is drawn`);
    }
    else if (mode === 'deployment') {
        for (const b of boundaries.values()) {
            if (b.role !== 'node') {
                notes.dropped(b.line, `Boundary "${b.label}": a deployment view groups by node; the elements in it are kept`);
                continue;
            }
            const kids = membersOf(b);
            const owner = { alias: b.alias, kind: 'node', shape: '', external: false, label: b.label, ...(b.techn ? { techn: b.techn } : {}), ...(b.descr ? { descr: b.descr } : {}), line: b.line };
            nodes.set(owner.alias, owner);
            roleOf.set(owner.alias, 'uml.node');
            if (kids.length)
                frames.push({ owner: b.alias, label: b.label, members: kids, scoped: true });
        }
    }
    else {
        for (const b of boundaries.values())
            notes.dropped(b.line, `Boundary "${b.label}": a ${mode === 'context' ? 'system context' : 'dynamic'} view has no frames; the elements in it are kept`);
    }
    for (const nd of nodes.values())
        if (nd.kind === 'node' && !nameOf.has(nd.alias))
            nameOf.set(nd.alias, names.fresh(nd.label));
    // Members of a node frame may be nested nodes, which are named above only when seen as boundaries.
    for (const f of frames)
        f.members = f.members.filter(x => nameOf.has(x) && roleOf.has(x));
    out.line(0, `view ${q(viewName)} as ${profile}`);
    if (frames.length) {
        out.line(1, 'with').line(2, 'regions');
        for (const f of frames) {
            out.line(3, 'item');
            out.block(4, { id: names.fresh(f.label + ' frame'), name: f.label, scope: { id: nameOf.get(f.owner) }, members: f.members.map(x => ({ id: nameOf.get(x) })) });
        }
    }
    const inFrame = new Set(frames.flatMap(f => [f.owner, ...f.members]));
    for (const nd of nodes.values()) {
        const role = roleOf.get(nd.alias);
        if (!role)
            continue;
        const name = nameOf.get(nd.alias), shown = nd.label !== name ? ' : ' + q(nd.label) : '';
        out.line(1, `element ${q(name)} as ${role}${shown}`);
        const description = [nd.techn ? `[${nd.techn}]` : '', nd.descr ?? ''].filter(Boolean).join(' ');
        if (description || nd.external || inFrame.has(nd.alias)) {
            out.line(2, 'with');
            if (inFrame.has(nd.alias))
                out.line(3, `id ${q(name)}`);
            if (description)
                out.line(3, `description ${q(description)}`);
            if (nd.external && role.startsWith('c4.'))
                out.line(3, 'metadata').block(4, { x_c4tag: { tags: ['external'] } });
            else if (nd.external)
                notes.approximated(nd.line, `${nd.alias}: "external" is not carried in a ${mode} view`);
        }
    }
    let seq = 0;
    const used = new Set();
    const numbers = new Set(rels.map(r => r.index).filter((x) => !!x && /^\d+(\.\d+)*$/.test(x)));
    const done = new Set();
    for (const r of rels) {
        const a = nodes.get(r.from), b = nodes.get(r.to);
        if (!a || !b || !roleOf.has(a.alias) || !roleOf.has(b.alias)) {
            notes.unsupported(r.line, `${r.from} to ${r.to}: ${!a || !roleOf.has(r.from) ? r.from : r.to} is not an element in this view`);
            continue;
        }
        if (a === b) {
            notes.unsupported(r.line, `${r.from} to ${r.to}: a relationship to itself cannot be drawn`);
            continue;
        }
        let relRole = 'c4.rel';
        if (mode === 'dynamic')
            relRole = 'uml.message';
        if (mode === 'deployment') {
            const ra = roleOf.get(a.alias), rb = roleOf.get(b.alias);
            if (ra === 'uml.node' && rb === 'uml.node')
                relRole = 'uml.commpath';
            else if (ra === 'uml.component' && rb === 'uml.component')
                relRole = 'uml.dependency';
            else {
                notes.unsupported(r.line, `${r.from} to ${r.to}: DDN deployment views connect node to node or component to component only`);
                continue;
            }
        }
        const key = `${r.from}>${r.to}>${r.label ?? ''}`;
        if (done.has(key) && mode !== 'dynamic') {
            notes.approximated(r.line, `${r.from} to ${r.to}: a repeated relationship with the same label is shown once`);
            continue;
        }
        done.add(key);
        const text = r.label ?? '';
        out.line(1, `connect ${q(nameOf.get(a.alias))} to ${q(nameOf.get(b.alias))} as ${relRole}` + (text ? ' : ' + q(text) : ''));
        const lines = [];
        if (r.techn)
            lines.push(() => out.line(3, `description ${q('[' + r.techn + ']')}`));
        if (mode === 'dynamic') {
            let own = r.index && /^\d+(\.\d+)*$/.test(r.index) && !used.has(r.index) ? r.index : '';
            if (!own) {
                while (numbers.has(String(++seq)) || used.has(String(seq))) { /* next unused number */ }
                own = String(seq);
            }
            used.add(own);
            if (r.index && own !== r.index)
                notes.approximated(r.line, `${r.from} to ${r.to}: the index "${r.index}" is ${/^\d+(\.\d+)*$/.test(r.index) ? 'already used' : 'not a number'}; the message is numbered ${own}`);
            if (!r.index)
                notes.approximated(r.line, `${r.from} to ${r.to}: no index given; the message is numbered ${own} by its place in the diagram`);
            lines.push(() => out.line(3, 'metadata').line(4, 'x_message').line(5, `seq ${q(own)}`));
        }
        if (lines.length) {
            out.line(2, 'with');
            lines.forEach(f => f());
        }
    }
    return { ddn: out.toString(), diagram: header || 'C4Context', profile, report: notes.list };
}
//# sourceMappingURL=c4.js.map