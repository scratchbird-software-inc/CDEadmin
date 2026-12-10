// PlantUML usecase diagram → DDN use-case diagram (uml.usecase@1): actors, use cases, associations, include / extend /
// generalization, and groups (package, rectangle, ...) as frames. The reader is shared with the component converter.
import { Names, Writer, q } from '../common.js';
import { Acyclic, descendants, parseDescription, viewWith } from './component.js';
const PROFILE = 'uml.usecase@1';
const ROLE = { actor: 'uml.actor', usecase: 'uml.usecase' };
export function fromPlantUmlUsecase(lines, context) {
    const notes = context.notes, first = lines[0]?.n ?? 0;
    // A name used in a link but never declared is drawn by PlantUML as an actor.
    const { ents, links } = parseDescription(lines, notes, shape => shape === 'usecase' ? 'usecase' : shape === 'component' || shape === 'interface' ? shape : 'actor');
    if (context.header)
        notes.dropped(first, 'Header not carried');
    if (context.footer)
        notes.dropped(first, 'Footer not carried');
    const leaves = ents.filter(e => !e.container);
    if (!leaves.length)
        return { ddn: '', diagram: 'usecase', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The use case diagram has no actors or use cases to convert' }] };
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(context.title ?? 'Use case diagram');
    const nameOf = new Map();
    for (const e of leaves) {
        if (!ROLE[e.kind]) {
            notes.unsupported(e.line, `${e.kind} "${e.label}" is not part of a use case diagram; it and its links are left out`);
            continue;
        }
        nameOf.set(e, names.fresh(e.label));
    }
    if (!nameOf.size)
        return { ddn: '', diagram: 'usecase', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The use case diagram has no actor or use case to convert' }] };
    const regions = [];
    for (const g of ents.filter(e => e.container)) {
        const members = descendants(g, ents).filter(e => nameOf.has(e)).map(e => nameOf.get(e));
        if (!members.length) {
            notes.approximated(g.line, `The ${g.kind} "${g.label}" holds no actor or use case; no frame is drawn for it`);
            continue;
        }
        regions.push({ id: names.fresh(g.label + ' frame'), name: g.label, members });
        // DDN has a subject role for a system boundary, but a PlantUML rectangle or package does not say it is one.
        notes.approximated(g.line, `The ${g.kind} "${g.label}" is drawn as a plain frame around its elements, not as the system boundary of the use cases (PlantUML does not say it is one)`);
    }
    const framed = new Set(regions.flatMap(r => r.members));
    // DDN requires the include and generalization relationships together to be acyclic.
    const conns = [], cycles = new Acyclic();
    for (const l of links) {
        let from = l.from, to = l.to, head = l.head, tail = l.tail;
        const tag = `${from.label} to ${to.label}`;
        const bad = [from, to].find(e => !nameOf.has(e));
        if (bad) {
            notes.unsupported(l.line, `${tag}: ${bad.container ? `the ${bad.kind} "${bad.label}" is a group, and DDN links elements, not frames` : `${bad.kind} "${bad.label}" is not an actor or use case`}; the link is left out`);
            continue;
        }
        if (from === to) {
            notes.unsupported(l.line, `${tag}: a link from an element to itself`);
            continue;
        }
        const ra = ROLE[from.kind], rb = ROLE[to.kind];
        let stereo = l.stereo.toLowerCase(), text = l.text;
        if (!stereo && /^(includes?|extends?)$/i.test(text)) {
            stereo = text.toLowerCase().replace(/s$/, '');
            notes.approximated(l.line, `${tag}: the label "${text}" is read as the <<${stereo}>> relationship`);
            text = '';
        }
        if (/^(include|extend)s?$/.test(stereo))
            stereo = stereo.replace(/s$/, '');
        else if (stereo && stereo !== 'include' && stereo !== 'extend') {
            notes.dropped(l.line, `${tag}: the stereotype <<${stereo}>> is not carried`);
            stereo = '';
        }
        let role;
        if (head === 'triangle' || tail === 'triangle') {
            if (ra !== rb) {
                notes.unsupported(l.line, `${tag}: inheritance between an actor and a use case`);
                continue;
            }
            role = 'uml.generalization';
            if (l.dotted)
                notes.approximated(l.line, `${tag}: a dotted inheritance arrow is drawn as a generalization`);
            if (!cycles.allows(from, to)) {
                notes.unsupported(l.line, `${tag}: this inheritance would close a cycle with the includes and inheritance before it`);
                continue;
            }
            cycles.add(from, to);
        }
        else if (ra === 'uml.usecase' && rb === 'uml.usecase') {
            if (stereo === 'include') {
                role = 'uml.include';
                if (!cycles.allows(from, to)) {
                    notes.unsupported(l.line, `${tag}: this include would close a cycle with the includes and inheritance before it`);
                    continue;
                }
                cycles.add(from, to);
            }
            else if (stereo === 'extend')
                role = 'uml.extend';
            else {
                notes.unsupported(l.line, `${tag}: DDN joins two use cases only by include, extend or generalization, and this link says none of them`);
                continue;
            }
            if (tail === 'arrow' && head === 'arrow')
                notes.approximated(l.line, `${tag}: an arrowhead at both ends is drawn one way, as written`);
            if (head === 'none' && tail === 'none')
                notes.approximated(l.line, `${tag}: a link with no arrowhead is read as pointing from ${from.label} to ${to.label}`);
        }
        else if (ra !== rb) {
            role = 'uml.uses';
            if (ra === 'uml.usecase') {
                [from, to] = [to, from];
                if (head !== 'none')
                    notes.approximated(l.line, `${tag}: DDN draws an actor's use of a use case from the actor, so the arrow direction is not carried`);
            }
            if (stereo)
                notes.dropped(l.line, `${tag}: <<${stereo}>> does not apply between an actor and a use case`);
        }
        else {
            notes.unsupported(l.line, `${tag}: DDN joins two actors only by generalization`);
            continue;
        }
        if (l.fromMult || l.toMult)
            notes.dropped(l.line, `${tag}: end multiplicities are not carried`);
        conns.push({ from, to, role, text });
    }
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    viewWith(out, context.direction, regions);
    for (const e of leaves) {
        const name = nameOf.get(e);
        if (!name)
            continue;
        out.line(1, `element ${q(name)} as ${ROLE[e.kind]}` + (e.label !== name ? ' : ' + q(e.label) : ''));
        if (framed.has(name))
            out.line(2, 'with').line(3, `id ${q(name)}`);
    }
    for (const c of conns)
        out.line(1, `connect ${q(nameOf.get(c.from))} to ${q(nameOf.get(c.to))} as ${c.role}` + (c.text ? ' : ' + q(c.text) : ''));
    return { ddn: out.toString(), diagram: 'usecase', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=usecase.js.map