// PlantUML deployment diagram → DDN UML deployment (uml.deployment@1): nodes, artifacts and components, nesting as frames,
// communication paths and the deploy / manifest relations. The reader is shared with the component converter.
import { Names, Writer, q } from '../common.js';
import { endLabels, parseDescription, viewWith } from './component.js';
const PROFILE = 'uml.deployment@1';
/** Keywords that PlantUML draws as a box holding other things, with no meaning of their own: drawn as a frame only. */
const GROUPING = new Set(['package', 'rectangle', 'folder', 'frame']);
/** Keywords DDN's deployment diagram has no shape for at all. */
const NO_SHAPE = new Set(['actor', 'usecase', 'interface', 'port', 'boundary', 'control', 'entity', 'circle']);
const roleOf = (e) => {
    if (NO_SHAPE.has(e.kind))
        return undefined;
    if (e.kind === 'artifact' || e.kind === 'file')
        return 'uml.artifact';
    if (e.kind === 'component')
        return 'uml.component';
    return 'uml.node';
};
export function fromPlantUmlDeployment(lines, context) {
    const notes = context.notes, first = lines[0]?.n ?? 0;
    // A name used in a link but never declared: PlantUML draws a plain box, so a component for [x] and a node otherwise.
    const { ents, links } = parseDescription(lines, notes, shape => shape === 'component' ? 'component' : 'node');
    if (context.header)
        notes.dropped(first, 'Header not carried');
    if (context.footer)
        notes.dropped(first, 'Footer not carried');
    if (!ents.length)
        return { ddn: '', diagram: 'deployment', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The deployment diagram has no elements to convert' }] };
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(context.title ?? 'Deployment diagram');
    const nameOf = new Map(), role = new Map();
    for (const e of ents) {
        if (e.container && GROUPING.has(e.kind))
            continue;
        const r = roleOf(e);
        if (!r) {
            notes.unsupported(e.line, `${e.kind} "${e.label}" has no shape in a deployment diagram; it and its links are left out`);
            continue;
        }
        role.set(e, r);
        nameOf.set(e, names.fresh(e.label));
        if (e.kind === 'file')
            notes.approximated(e.line, `file "${e.label}" is drawn as an artifact`);
        else if (r === 'uml.node' && e.kind !== 'node')
            notes.approximated(e.line, `${e.kind} "${e.label}" is drawn as a node (DDN's deployment diagram has no ${e.kind} shape)`);
    }
    if (!nameOf.size)
        return { ddn: '', diagram: 'deployment', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The deployment diagram has no element DDN can draw' }] };
    // Frames. A node that holds others scopes its frame; other containers (package, folder, or a component or artifact that holds
    // things) are plain frames.
    const regions = [];
    for (const g of ents.filter(e => e.container)) {
        const members = ents.filter(e => nameOf.has(e) && isBelow(e, g)).map(e => nameOf.get(e));
        if (!members.length) {
            notes.approximated(g.line, `The ${g.kind} "${g.label}" holds no element; no frame is drawn for it`);
            continue;
        }
        const scoped = role.get(g) === 'uml.node';
        regions.push({ id: names.fresh(g.label + ' frame'), name: g.label, ...(scoped ? { scope: nameOf.get(g) } : {}), members });
        if (GROUPING.has(g.kind))
            notes.approximated(g.line, `The ${g.kind} "${g.label}" is drawn as a plain frame around its elements (its shape is not carried)`);
    }
    const framed = new Set(regions.flatMap(r => [...r.members, ...(r.scope ? [r.scope] : [])]));
    const conns = [];
    for (const l of links) {
        let { from, to } = l;
        const tag = `${from.label} to ${to.label}`, stereo = l.stereo.toLowerCase();
        const bad = [from, to].find(e => !nameOf.has(e));
        if (bad) {
            notes.unsupported(l.line, `${tag}: ${bad.container ? `the ${bad.kind} "${bad.label}" is a group, and DDN links elements, not frames` : `${bad.kind} "${bad.label}" has no shape here`}; the link is left out`);
            continue;
        }
        if (from === to) {
            notes.unsupported(l.line, `${tag}: a link from an element to itself`);
            continue;
        }
        let ra = role.get(from), rb = role.get(to), text = l.text, kind;
        if (/^<?deploy(s|ment|ed)?>?$/.test(stereo))
            kind = 'uml.deploy';
        else if (/^manifest(s|ation)?$/.test(stereo))
            kind = 'uml.manifest';
        let relation;
        if (kind === 'uml.deploy') {
            if (rb !== 'uml.node' && ra === 'uml.node') {
                [from, to] = [to, from];
                [ra, rb] = [rb, ra];
                notes.approximated(l.line, `${tag}: a deployment goes from the deployed item to the node; the link is turned around`);
            }
            if (rb !== 'uml.node') {
                notes.unsupported(l.line, `${tag}: a deployment must end at a node`);
                continue;
            }
            relation = 'uml.deploy';
        }
        else if (kind === 'uml.manifest') {
            if (ra !== 'uml.artifact' || (rb !== 'uml.artifact' && rb !== 'uml.component')) {
                notes.unsupported(l.line, `${tag}: a manifestation goes from an artifact to an artifact or component`);
                continue;
            }
            relation = 'uml.manifest';
        }
        else if (ra === 'uml.node' && rb === 'uml.node') {
            relation = 'uml.commpath';
            if (l.head !== 'none' || l.tail !== 'none')
                notes.approximated(l.line, `${tag}: a communication path has no direction; the arrowhead is not carried`);
            if (stereo)
                text = `«${l.stereo}»` + (text ? ' ' + text : '');
        }
        else if (ra === 'uml.component' && rb === 'uml.component') {
            relation = 'uml.dependency';
            if (l.head === 'none')
                notes.approximated(l.line, `${tag}: a plain link between components is drawn as a dependency`);
            if (stereo)
                text = `«${l.stereo}»` + (text ? ' ' + text : '');
        }
        else {
            notes.unsupported(l.line, `${tag}: DDN's deployment diagram joins node to node, component to component, or an artifact or component to a node with <<deploy>>; a link between ${article(ra)} and ${article(rb)} says none of these`);
            continue;
        }
        if ((l.fromMult || l.toMult) && relation !== 'uml.commpath')
            notes.dropped(l.line, `${tag}: end multiplicities are kept only on communication paths`);
        conns.push({ from, to, role: relation, text, link: l });
    }
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    viewWith(out, context.direction, regions);
    for (const e of ents) {
        const r = role.get(e);
        if (!r)
            continue;
        const name = nameOf.get(e);
        out.line(1, `element ${q(name)} as ${r}` + (e.label !== name ? ' : ' + q(e.label) : ''));
        if (framed.has(name))
            out.line(2, 'with').line(3, `id ${q(name)}`);
    }
    for (const c of conns) {
        out.line(1, `connect ${q(nameOf.get(c.from))} to ${q(nameOf.get(c.to))} as ${c.role}` + (c.text ? ' : ' + q(c.text) : ''));
        const extra = c.role === 'uml.commpath' ? endLabels(c.link) : undefined;
        if (extra)
            out.line(2, 'with').line(3, 'metadata').block(4, extra);
    }
    return { ddn: out.toString(), diagram: 'deployment', profile: PROFILE, report: notes.list };
}
function isBelow(e, group) { for (let p = e.parent; p; p = p.parent)
    if (p === group)
        return true; return false; }
const article = (role) => { const w = role.slice(4); return (/^[aeiou]/.test(w) ? 'an ' : 'a ') + w; };
//# sourceMappingURL=deployment.js.map