// PlantUML component diagram → DDN. A component diagram is read into the shared "description diagram" model (this file also
// holds that reader: use case, component and deployment diagrams share PlantUML's syntax for elements, groups and links) and
// written as DDN structure (uml.structure@2) or, when the diagram has ports, composite structure (uml.composite@1).
import { Names, Writer, q } from '../common.js';
import { plain } from './common.js';
const KEYWORD = /^(actor|usecase|component|interface|port|portin|portout|node|cloud|artifact|folder|frame|storage|database|queue|stack|file|card|agent|person|package|rectangle|boundary|control|entity|collections|label|hexagon|process|circle|archimate)(\/)?(?=\s|$)\s*(.*)$/i;
const unquote = (value) => /^"[\s\S]*"$/.test(value) ? value.slice(1, -1) : value;
const STARTS_LIKE_LINK = /^\s*(?:"[^"]*"\s*)?(<\||[<*+#xo^}{)(0]*)(-+|\.+|=+|~+)/;
/** Read what follows a keyword (or a `[x]`, `(x)`, `:x:` shorthand): name, `as alias`, stereotypes, colours, `{`, `[ body ]`. */
function declaration(rest, shorthand) {
    let s = (shorthand ? shorthand.after : rest).trim(), name = shorthand?.name, alias, styled = false, stereo = false, open = false, body, ok = true;
    if (name === undefined) {
        const m = /^("[^"]*"|\[[^\]]*\]|:[^:]+:|\([^)]*\)|[^\s{<#\[;]+)\s*/.exec(s);
        if (!m)
            return { label: '', alias: '', styled, stereo, open: /\{\s*$/.test(s), ok: false };
        name = m[1];
        s = s.slice(m[0].length);
        if (/^\[.*\]$/.test(name) || /^:.*:$/.test(name) || /^\(.*\)$/.test(name))
            name = name.slice(1, -1).trim();
    }
    for (let guard = 0; s && guard < 12; guard++) {
        let m;
        if ((m = /^as\s+("[^"]*"|[^\s{<#\[;]+)\s*/i.exec(s))) {
            alias = m[1];
            s = s.slice(m[0].length);
        }
        else if ((m = /^<<.*?>>\s*/.exec(s))) {
            stereo = true;
            s = s.slice(m[0].length);
        }
        else if ((m = /^(#[\w#\/\\|-]+|;[\w.=#,-]+)\s*/.exec(s))) {
            styled = true;
            s = s.slice(m[0].length);
        }
        else if ((m = /^\[\[[^\]]*\]\](?:\{[^}]*\})?\s*/.exec(s))) {
            styled = true;
            s = s.slice(m[0].length);
        }
        else if (/^\{\s*$/.test(s)) {
            open = true;
            s = '';
        }
        else if (/^\[\s*$/.test(s)) {
            body = true;
            s = '';
        }
        else if ((m = /^\[(.+)\]\s*$/.exec(s))) {
            body = m[1];
            s = '';
        }
        else {
            ok = false;
            break;
        }
    }
    let label = unquote(name);
    // `usecase UC1 as "text"`: the quoted part after `as` is the label.
    if (alias !== undefined && /^"/.test(alias) && !/^"/.test(name)) {
        const swap = unquote(alias);
        alias = name;
        label = swap;
    }
    else if (alias !== undefined)
        alias = unquote(alias);
    return { label, alias: alias ?? label, styled, stereo, open, ...(body !== undefined ? { body } : {}), ok };
}
function endpoint(s, from) {
    let i = from;
    while (s[i] === ' ')
        i++;
    const c = s[i];
    if (c === undefined)
        return undefined;
    if (c === '[') {
        const e = s.indexOf(']', i);
        return e < 0 ? undefined : { text: s.slice(i + 1, e).trim(), shape: 'component', end: e + 1 };
    }
    if (c === '(') {
        if (s[i + 1] === ')') {
            const m = /^\s*("[^"]*"|[^\s"]+)/.exec(s.slice(i + 2));
            return m ? { text: unquote(m[1]), shape: 'interface', end: i + 2 + m[0].length } : undefined;
        }
        const e = s.indexOf(')', i);
        return e < 0 ? undefined : { text: s.slice(i + 1, e).trim(), shape: 'usecase', end: e + 1 };
    }
    if (c === ':') {
        const e = s.indexOf(':', i + 1);
        if (e < 0)
            return undefined;
        return { text: s.slice(i + 1, e).trim(), shape: 'actor', end: e + (s[e + 1] === '/' ? 2 : 1) };
    }
    if (c === '"') {
        const e = s.indexOf('"', i + 1);
        return e < 0 ? undefined : { text: s.slice(i + 1, e), shape: 'quoted', end: e + 1 };
    }
    const m = /^[^\s"\[\](){}<>|*+#=,;:\\\/-]+/.exec(s.slice(i));
    if (!m)
        return undefined;
    let text = m[0];
    while (text.endsWith('.') && text.length > 1)
        text = text.slice(0, -1);
    return { text, shape: 'bare', end: i + text.length };
}
// 1 left head, 2 line, 3 [style], 4 direction word, 5 [style], 6 rest of the line, 7 right head
const ARROW = /^(<\||[<*+#xo^}{)(0]*)(-+|\.+|=+|~+)(\[[^\]]*\])?(up|down|left|right|u|d|l|r)?(\[[^\]]*\])?(-+|\.+|=+|~+)?(\|>|>>?|\*(?=\s)|o(?=\s)|x(?=\s)|#(?=\s)|\+(?=\s)|\^|\}(?=\s)|\{(?=\s)|\)(?=\s)|\((?=\s)|0\)?(?=\s))?/;
function headOf(s) {
    if (!s)
        return 'none';
    if (s.includes('|') || s === '^')
        return 'triangle';
    if (/[<>]/.test(s))
        return 'arrow';
    if (s === '*')
        return 'composition';
    if (s === 'o')
        return 'aggregation';
    return 'other';
}
/**
 * Read the lines of a use case, component or deployment diagram. `implicit` says what a name that is only used in a link
 * (never declared) becomes, from the shape it was written in ("bare", "usecase", "actor", "component", "interface", "quoted").
 */
export function parseDescription(lines, notes, implicit) {
    const ents = [], links = [];
    const stack = [];
    const noteAliases = new Set();
    let skip = 0, noteEnd, bodyOf, bodyText = [], next = 1;
    const top = () => { for (let i = stack.length - 1; i >= 0; i--)
        if (stack[i])
            return stack[i]; return undefined; };
    const add = (alias, kind, label, line, extra = {}) => {
        const ent = { id: next++, alias, kind, label, line, container: false, implicit: false, business: false, ...extra };
        const parent = top();
        if (parent)
            ent.parent = parent;
        ents.push(ent);
        return ent;
    };
    // A name in a link finds the element with that alias, else with that name. A `(use case)`, `:actor:`, `[component]` or `() interface`
    // can only be an element of that kind: a group of the same name (`rectangle checkout`) is a different thing.
    const KIND_OF_SHAPE = { usecase: 'usecase', actor: 'actor', component: 'component', interface: 'interface' };
    const find = (text, shape) => {
        const fits = (e) => KIND_OF_SHAPE[shape] ? e.kind === KIND_OF_SHAPE[shape] : true;
        return ents.find(e => e.alias === text && fits(e) && true) ?? ents.find(e => e.label === text && fits(e));
    };
    const resolve = (ep, line) => {
        const known = find(ep.text, ep.shape);
        if (known)
            return known;
        const kind = implicit(ep.shape);
        if (ep.shape === 'bare' || ep.shape === 'quoted')
            notes.approximated(line, `"${ep.text}" is used in a link but not declared; drawn as ${/^[aeio]/.test(kind) ? 'an' : 'a'} ${kind === 'usecase' ? 'use case' : kind}`);
        return add(ep.text, kind, ep.text, line, { implicit: true }); // an element first named inside a group belongs to it
    };
    const declare = (n, kind, d, business) => {
        if (!d.ok)
            notes.unsupported(n, `Part of this ${kind} declaration is not understood and was ignored`);
        if (d.styled)
            notes.dropped(n, `Colour or line style on "${d.label}" not carried`);
        if (d.stereo)
            notes.dropped(n, `Stereotype on "${d.label}" not carried`);
        if (!d.label) {
            notes.unsupported(n, `A ${kind} with no name`);
            if (d.open)
                stack.push(undefined);
            return undefined;
        }
        let ent = ents.find(e => e.alias === d.alias && (e.kind === kind || e.container === d.open));
        if (!ent) {
            ent = add(d.alias, kind, d.label, n, { business });
            if (business)
                notes.dropped(n, `"${d.label}": the business variant (${kind}/) is drawn as a plain ${kind}`);
        }
        else if (ent.kind !== kind)
            notes.unsupported(n, `"${d.alias}" is declared again as a ${kind}; the first declaration (${ent.kind}) is kept`);
        if (d.open) {
            ent.container = true;
            stack.push(ent);
        }
        if (d.body === true) {
            bodyOf = ent;
            bodyText = [];
        }
        else if (typeof d.body === 'string') {
            const text = plain(d.body);
            if (text)
                ent.label = text;
        }
        return ent;
    };
    for (const { n, text } of lines) {
        const t = text.trim();
        if (!t)
            continue;
        if (skip > 0) {
            skip += (t.match(/\{/g)?.length ?? 0) - (t.match(/\}/g)?.length ?? 0);
            continue;
        }
        if (noteEnd) {
            if (noteEnd.test(t))
                noteEnd = undefined;
            continue;
        }
        if (bodyOf) {
            if (/^\]\s*$/.test(t)) {
                const label = plain(bodyText.join(' '));
                if (label)
                    bodyOf.label = label;
                bodyOf = undefined;
            }
            else
                bodyText.push(t);
            continue;
        }
        let m;
        if (/^(floating\s+)?note\b/i.test(t)) {
            notes.dropped(n, 'A note is not carried');
            const na = /^(?:floating\s+)?note\s+(?:"[^"]*"\s+)?as\s+(\S+)/i.exec(t);
            if (na)
                noteAliases.add(na[1]);
            if (!/^(floating\s+)?note\s+.*:/i.test(t) && !/^note\s+"[^"]*"\s+as\s+\S+\s*$/i.test(t))
                noteEnd = /^end\s*note$/i;
            continue;
        }
        if ((m = /^(together|json|yaml)\b.*\{\s*$/i.exec(t))) {
            if (m[1].toLowerCase() === 'together') {
                notes.dropped(n, '"together" is a layout hint, not carried; its members are kept');
                stack.push(undefined);
            }
            else {
                notes.unsupported(n, `An embedded ${m[1].toLowerCase()} block is not carried`);
                skip = 1;
            }
            continue;
        }
        if (/^\}\s*$/.test(t)) {
            if (!stack.length)
                notes.unsupported(n, '"}" with no open group');
            else
                stack.pop();
            continue;
        }
        // Shorthand declarations: [component], () interface, :actor:, (use case)
        if ((m = /^(?:\[([^\]]+)\]|\(\)\s*("[^"]*"|[^\s"]+)|:([^:]+):\/?|\(([^()]+)\))(.*)$/.exec(t)) && !STARTS_LIKE_LINK.test(m[5])) {
            const shape = m[1] !== undefined ? 'component' : m[2] !== undefined ? 'interface' : m[3] !== undefined ? 'actor' : 'usecase';
            declare(n, shape, declaration('', { name: unquote((m[1] ?? m[2] ?? m[3] ?? m[4])).trim(), after: m[5] }), shape === 'actor' && /^:[^:]+:\//.test(t));
            continue;
        }
        if ((m = KEYWORD.exec(t)) && !STARTS_LIKE_LINK.test(m[3])) {
            const kind = m[1].toLowerCase(), d = declaration(m[3]);
            if (kind === 'port' || kind === 'portin' || kind === 'portout') {
                if (!top()) {
                    notes.unsupported(n, `The ${kind} "${d.label}" is outside a component, so it has no owner`);
                    continue;
                }
                const port = declare(n, 'port', { ...d, open: false }, false);
                if (port && port.kind === 'port' && kind !== 'port')
                    port.direction = kind === 'portin' ? 'input' : 'output';
                continue;
            }
            declare(n, kind, d, !!m[2] && (kind === 'actor' || kind === 'usecase'));
            continue;
        }
        // A link: endpoint, optional "multiplicity", arrow, optional "multiplicity", endpoint, optional `: label`.
        const a = endpoint(t, 0);
        let handled = false;
        if (a) {
            let i = a.end, fromMult = '', toMult = '', mm;
            while (t[i] === ' ')
                i++;
            if ((mm = /^"([^"]*)"\s*/.exec(t.slice(i)))) {
                fromMult = mm[1];
                i += mm[0].length;
            }
            const arrow = ARROW.exec(t.slice(i));
            if (arrow) {
                i += arrow[0].length;
                while (t[i] === ' ')
                    i++;
                const afterQuote = /^"([^"]*)"\s*(?=[^\s:])/.exec(t.slice(i));
                if (afterQuote) {
                    toMult = afterQuote[1];
                    i += afterQuote[0].length;
                }
                const b = endpoint(t, i);
                const tailRest = b ? t.slice(b.end).trim() : '';
                if (b && (tailRest === '' || tailRest.startsWith(':'))) {
                    handled = true;
                    if (noteAliases.has(a.text) || noteAliases.has(b.text)) {
                        notes.dropped(n, `A link to the note "${noteAliases.has(a.text) ? a.text : b.text}" is not carried`);
                        continue;
                    }
                    const style = [arrow[3], arrow[5]].filter(Boolean).join(',').toLowerCase();
                    if (/hidden/.test(style)) {
                        notes.dropped(n, `A hidden link between "${a.text}" and "${b.text}" is layout only; not carried`);
                        continue;
                    }
                    if (/#|bold|thickness|plain|norank/.test(style) || /^[=~]/.test(arrow[2]))
                        notes.dropped(n, `Colour or line style on the link "${a.text}" to "${b.text}" not carried`);
                    if (arrow[4])
                        notes.dropped(n, `Direction hint "${arrow[4]}" on the link "${a.text}" to "${b.text}" is layout, not meaning`);
                    const ea = resolve(a, n), eb = resolve(b, n);
                    const left = headOf(arrow[1]), right = headOf(arrow[7] ?? '');
                    const dotted = arrow[2].startsWith('.') || /dotted|dashed/.test(style) || (arrow[6] ?? '').startsWith('.');
                    const raw = tailRest.startsWith(':') ? tailRest.slice(1) : '';
                    const stereo = /<<\s*([^>]*?)\s*>>/.exec(raw)?.[1] ?? '';
                    const label = plain(raw.replace(/<<[^>]*>>/g, ' '));
                    if (left !== 'none' && right !== 'none')
                        notes.approximated(n, `The link "${a.text}" to "${b.text}" has a mark at both ends; both are kept as written`);
                    // Turn the link so its arrowhead (or triangle) points at `to`.
                    links.push(left !== 'none' && right === 'none'
                        ? { from: eb, to: ea, line: n, text: label, stereo, dotted, tail: 'none', head: left, fromMult: toMult, toMult: fromMult }
                        : { from: ea, to: eb, line: n, text: label, stereo, dotted, tail: left, head: right, fromMult, toMult });
                }
            }
        }
        if (handled)
            continue;
        if (/\{\s*$/.test(t)) {
            notes.unsupported(n, `Statement not understood, its block is skipped: ${t}`);
            skip = 1;
            continue;
        }
        notes.unsupported(n, 'Statement not understood: ' + t);
    }
    const open = stack.filter((e) => !!e).at(-1);
    if (open)
        notes.unsupported(open.line, `The group "${open.label}" is not closed with "}"`);
    return { ents, links };
}
/** The leaf elements below a group, at any depth. */
export function descendants(group, ents) {
    return ents.filter(e => { if (e.container)
        return false; for (let p = e.parent; p; p = p.parent)
        if (p === group)
            return true; return false; });
}
/** Would adding the edge from→to close a cycle among the edges already accepted? */
export class Acyclic {
    out = new Map();
    allows(from, to) {
        const seen = new Set(), todo = [to];
        while (todo.length) {
            const e = todo.pop();
            if (e === from)
                return false;
            if (seen.has(e))
                continue;
            seen.add(e);
            todo.push(...(this.out.get(e) ?? []));
        }
        return true;
    }
    add(from, to) { const list = this.out.get(from) ?? []; list.push(to); this.out.set(from, list); }
}
/** `x_endlabels` metadata for a link that carries end multiplicities. */
export function endLabels(link) {
    if (!link.fromMult && !link.toMult)
        return undefined;
    return { x_endlabels: { ...(link.fromMult ? { source: { multiplicity: link.fromMult } } : {}), ...(link.toMult ? { target: { multiplicity: link.toMult } } : {}) } };
}
/** The `with` block of a view: layout direction and frames. */
export function viewWith(out, direction, regions) {
    if (!direction && !regions.length)
        return;
    out.line(1, 'with');
    if (direction)
        out.block(2, { layout: { direction } });
    if (regions.length)
        out.block(2, { regions: regions.map(r => ({ id: r.id, name: r.name, ...(r.scope ? { scope: { id: r.scope } } : {}), members: r.members.map(id => ({ id })) })) });
}
export function fromPlantUmlComponent(lines, context) {
    const notes = context.notes, first = lines[0]?.n ?? 0;
    const { ents, links } = parseDescription(lines, notes, shape => shape === 'component' ? 'component' : 'interface'); // PlantUML draws a bare undeclared name in a component diagram as an interface
    if (context.header)
        notes.dropped(first, 'Header not carried');
    if (context.footer)
        notes.dropped(first, 'Footer not carried');
    if (!ents.some(e => !e.container || e.kind === 'component'))
        return { ddn: '', diagram: 'component', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The component diagram has no elements to convert' }] };
    const ports = ents.filter(e => e.kind === 'port');
    // Ports exist only in composite structure; without ports the richer structure profile (dependencies, interfaces) fits better.
    const composite = ports.length > 0;
    const profile = composite ? 'uml.composite@1' : 'uml.structure@2';
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(context.title ?? 'Component diagram');
    const nameOf = new Map(), roleOf = new Map();
    // Roles. Components and interfaces are exact; every other shape of element is drawn as a component.
    for (const e of ents) {
        if (e.kind === 'port' || (e.container && e.kind !== 'component'))
            continue;
        if (e.kind === 'component')
            roleOf.set(e, 'uml.component');
        else if (e.kind === 'interface')
            roleOf.set(e, 'uml.interface');
        else {
            roleOf.set(e, 'uml.component');
            notes.approximated(e.line, `${e.kind} "${e.label}" is drawn as a component (DDN's component diagram has no ${e.kind} shape)`);
        }
        nameOf.set(e, names.fresh(e.label));
    }
    for (const p of ports) {
        if (!p.parent || !roleOf.has(p.parent)) {
            notes.unsupported(p.line, `The port "${p.label}" belongs to no component, so it is left out`);
            continue;
        }
        nameOf.set(p, names.fresh(p.label));
    }
    // Groups: every group is a frame around its elements; a component that holds others is the frame's scope.
    const regions = [];
    for (const g of ents.filter(e => e.container)) {
        const inner = descendants(g, ents).filter(e => e.kind !== 'port' && nameOf.has(e)).map(e => nameOf.get(e));
        if (!inner.length && g.kind === 'component')
            continue;
        if (!inner.length) {
            notes.approximated(g.line, `The ${g.kind} "${g.label}" holds no element; no frame is drawn for it`);
            continue;
        }
        regions.push({ id: names.fresh(g.label + ' frame'), name: g.label, ...(g.kind === 'component' ? { scope: nameOf.get(g) } : {}), members: inner });
        if (g.kind !== 'component')
            notes.approximated(g.line, `The ${g.kind} "${g.label}" is drawn as a plain frame around its elements${g.kind === 'package' ? '' : ' (its shape is not carried)'}`);
    }
    const framed = new Set(regions.flatMap(r => [...r.members, ...(r.scope ? [r.scope] : [])]));
    // Relations.
    const conns = [], general = new Acyclic();
    for (const l of links) {
        let from = l.from, to = l.to, tail = l.tail, head = l.head;
        const tag = `${from.label} to ${to.label}`;
        const bad = [from, to].find(e => !nameOf.has(e));
        if (bad) {
            notes.unsupported(l.line, `${tag}: ${bad.container ? `the ${bad.kind} "${bad.label}" is a group, and DDN links elements, not frames` : `${bad.kind} "${bad.label}" is not an element here`}; the link is left out`);
            continue;
        }
        const portEnds = [from, to].filter(e => e.kind === 'port');
        const A = from.kind === 'port' ? from.parent : from, B = to.kind === 'port' ? to.parent : to, ra = roleOf.get(A), rb = roleOf.get(B);
        if (A === B) {
            notes.unsupported(l.line, `${tag}: a link from an element to itself`);
            continue;
        }
        let role;
        if (portEnds.length) {
            if (ra !== 'uml.component' || rb !== 'uml.component') {
                notes.unsupported(l.line, `${tag}: a port can be joined to a component or another port, not to an interface`);
                continue;
            }
            role = 'uml.assembly';
            if (head !== 'none' || tail !== 'none')
                notes.approximated(l.line, `${tag}: an assembly connector has no arrowhead; the direction is not carried`);
        }
        else if (ra === 'uml.interface' && rb === 'uml.interface') {
            if (head !== 'triangle') {
                notes.unsupported(l.line, `${tag}: DDN joins two interfaces only by generalization`);
                continue;
            }
            role = 'uml.generalization';
        }
        else if (ra === 'uml.interface' || rb === 'uml.interface') {
            if (ra === 'uml.interface') {
                [from, to] = [to, from];
                [tail, head] = [head, tail];
            }
            if (head === 'triangle' && l.dotted)
                role = 'uml.realization';
            else if (head === 'none' && tail === 'none') {
                role = 'uml.provided';
                notes.approximated(l.line, `${tag}: a plain link between a component and an interface is drawn as the interface the component provides`);
            }
            else if (composite) {
                role = 'uml.required';
                notes.approximated(l.line, `${tag}: a link to an interface is drawn as an interface the component requires (composite structure has no plain dependency)`);
            }
            else {
                role = 'uml.dependency';
                if (head === 'triangle')
                    notes.approximated(l.line, `${tag}: a solid inheritance arrow toward an interface is drawn as a dependency`);
            }
        }
        else if (composite) {
            role = 'uml.connector';
            if (head !== 'none' || tail !== 'none')
                notes.approximated(l.line, `${tag}: a connector has no arrowhead; the direction is not carried`);
        }
        else {
            role = 'uml.dependency';
            if (head === 'triangle')
                notes.approximated(l.line, `${tag}: inheritance between components has no DDN form; drawn as a dependency`);
            else if (head === 'none')
                notes.approximated(l.line, `${tag}: a plain link between components is drawn as a dependency`);
            else if (head !== 'arrow')
                notes.approximated(l.line, `${tag}: the ${head} end mark is not carried; drawn as a dependency`);
        }
        if (role === 'uml.generalization') {
            if (!general.allows(from, to)) {
                notes.unsupported(l.line, `${tag}: this inheritance would close a cycle`);
                continue;
            }
            general.add(from, to);
        }
        if ((l.fromMult || l.toMult) && role !== 'uml.connector')
            notes.dropped(l.line, `${tag}: end multiplicities are kept only on connectors`);
        if (l.stereo)
            notes.dropped(l.line, `${tag}: the stereotype <<${l.stereo}>> is not carried`);
        if (portEnds.length)
            conns.push({ from: A, to: B, role, text: l.text, link: l, ends: [from, to] });
        else
            conns.push({ from, to, role, text: l.text, link: { ...l, from, to, head, tail } });
    }
    // Ports are elements of their own, written before the view and listed as members of their component.
    const members = new Map();
    for (const p of ports)
        if (nameOf.has(p))
            members.set(p.parent, [...(members.get(p.parent) ?? []), p]);
    for (const p of ports) {
        if (!nameOf.has(p))
            continue;
        out.line(0, `element ${q(nameOf.get(p))} as core::Port`);
        out.line(1, 'with');
        out.line(2, `id ${q(nameOf.get(p))}`);
        out.line(2, 'content');
        out.line(3, 'owner').line(4, `id ${q(nameOf.get(p.parent))}`);
        if (p.direction)
            out.line(3, `direction ${q(p.direction)}`);
    }
    if (members.size)
        out.blank();
    out.line(0, `view ${q(viewName)} as ${profile}`);
    viewWith(out, context.direction, regions);
    for (const e of ents) {
        const role = roleOf.get(e);
        if (!role)
            continue;
        const name = nameOf.get(e), own = members.get(e);
        out.line(1, `element ${q(name)} as ${role}` + (e.label !== name ? ' : ' + q(e.label) : ''));
        if (framed.has(name) || own) {
            out.line(2, 'with').line(3, `id ${q(name)}`);
            if (own) {
                out.line(3, 'members');
                for (const p of own)
                    out.line(4, 'item').line(5, `id ${q(nameOf.get(p))}`);
            }
        }
    }
    for (const c of conns) {
        out.line(1, `connect ${q(nameOf.get(c.from))} to ${q(nameOf.get(c.to))} as ${c.role}` + (c.text ? ' : ' + q(c.text) : ''));
        const extra = c.role === 'uml.connector' ? endLabels(c.link) : undefined;
        if (c.ends || extra) {
            out.line(2, 'with');
            if (c.ends) {
                out.line(3, 'endpoints');
                for (const end of c.ends) {
                    out.line(4, 'item').line(5, 'definition').line(6, `id ${q(nameOf.get(end.kind === 'port' ? end.parent : end))}`);
                    if (end.kind === 'port')
                        out.line(5, 'member').line(6, `id ${q(nameOf.get(end))}`);
                }
            }
            if (extra)
                out.line(3, 'metadata').block(4, extra);
        }
    }
    return { ddn: out.toString(), diagram: 'component', profile, report: notes.list };
}
//# sourceMappingURL=component.js.map