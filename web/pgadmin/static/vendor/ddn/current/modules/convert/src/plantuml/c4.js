// PlantUML C4 diagram (the C4-PlantUML macros) → DDN C4 views (c4.context@1, c4.container@1, c4.component@1, c4.dynamic@1,
// c4.deployment@1). The macros are read here; the DDN is written by the Mermaid C4 converter's writer, so both notations
// produce the same DDN for the same model.
import {} from '../common.js';
import { writeC4, PROFILES } from '../mermaid/c4.js';
import { plain } from './common.js';
const ELEMENT = /^(Person|System|Container|Component)(Db|Queue)?(_Ext)?$/;
const BOUNDARY = { Boundary: 'boundary', Enterprise_Boundary: 'enterprise', System_Boundary: 'system', Container_Boundary: 'container' };
const NODE = /^(Deployment_Node|Node)(_L|_R)?$/;
const REL = /^(Rel|BiRel|Rel_(?:U|Up|D|Down|L|Left|R|Right|Back|Neighbor|Back_Neighbor)|BiRel_(?:U|D|L|R|Neighbor)|RelIndex(?:_(?:U|Up|D|Down|L|Left|R|Right|Back|Neighbor|Back_Neighbor))?)$/;
/** Settings, styling and layout macros of the C4 library: none of them says anything about the model. */
const SETTING = /^((Update|Add|Set|Remove|Hide|Show|Without|With)[A-Z]\w*|Lay_\w+|[A-Z][A-Z0-9_]+|increment|Increment)$/;
/** Split a call's argument list on commas outside quotes and brackets: positional values and `$name=value` pairs. */
function args(source) {
    const parts = [];
    let current = '', quoted = false, depth = 0;
    for (const ch of source) {
        if (ch === '"')
            quoted = !quoted;
        else if (!quoted && (ch === '(' || ch === '['))
            depth++;
        else if (!quoted && (ch === ')' || ch === ']'))
            depth--;
        if (ch === ',' && !quoted && depth <= 0) {
            parts.push(current);
            current = '';
        }
        else
            current += ch;
    }
    if (current.trim() || parts.length)
        parts.push(current);
    const positional = [], named = new Map();
    for (const part of parts) {
        const m = /^\s*\$(\w+)\s*=\s*([\s\S]*)$/.exec(part);
        if (m)
            named.set(m[1], plain(m[2].trim()));
        else
            positional.push(plain(part.trim()));
    }
    return { positional, named };
}
/** Which C4 level the macros belong to: the include line that says so is not available, so the macros used decide. */
function inferMode(names) {
    if (names.some(n => NODE.test(n)))
        return 'deployment';
    if (names.some(n => n.startsWith('RelIndex')))
        return 'dynamic';
    if (names.some(n => /^Component/.test(n)))
        return 'component';
    if (names.some(n => /^Container|^System_Boundary$/.test(n)))
        return 'container';
    return 'context';
}
function balance(text) {
    let depth = 0, quoted = false;
    for (const ch of text) {
        if (ch === '"')
            quoted = !quoted;
        else if (!quoted) {
            if (ch === '(')
                depth++;
            else if (ch === ')')
                depth--;
        }
    }
    return depth;
}
export function fromPlantUmlC4(lines, context) {
    const notes = context.notes, first = lines[0]?.n ?? 0;
    // Join calls that continue on the next line (an open parenthesis).
    const calls = [];
    for (const line of lines) {
        const prev = calls.at(-1);
        if (prev && balance(prev.text) > 0)
            calls[calls.length - 1] = { n: prev.n, text: prev.text + ' ' + line.text.trim() };
        else
            calls.push(line);
    }
    const names = [];
    for (const { text } of calls) {
        const m = /^\s*(\w+)\s*\(/.exec(text);
        if (m && !SETTING.test(m[1]))
            names.push(m[1]);
    }
    const named = (context.includes ?? []).map(i => /Context/i.test(i) ? 'context' : /Container/i.test(i) ? 'container' : /Component/i.test(i) ? 'component' : /Dynamic/i.test(i) ? 'dynamic' : /Deployment/i.test(i) ? 'deployment' : undefined).find(Boolean);
    const mode = named ?? inferMode(names), profile = PROFILES[mode];
    const nodes = new Map(), boundaries = new Map(), rels = [], stack = [];
    if (context.header)
        notes.dropped(first, 'Header not carried');
    if (context.footer)
        notes.dropped(first, 'Footer not carried');
    if (context.direction)
        notes.dropped(first, 'The layout direction is not carried; DDN lays the diagram out itself');
    for (const { n, text } of calls) {
        const t = text.trim();
        let m;
        if (t === '}') {
            if (!stack.pop())
                notes.unsupported(n, '"}" with no open boundary');
            continue;
        }
        if (!(m = /^(\w+)\s*\((.*)\)\s*(\{)?$/.exec(t))) {
            notes.unsupported(n, 'Statement not understood: ' + t);
            continue;
        }
        const fn = m[1], opens = !!m[3];
        const known = ELEMENT.test(fn) || BOUNDARY[fn] || NODE.test(fn) || REL.test(fn);
        if (!known && SETTING.test(fn)) {
            notes.dropped(n, `"${fn}" is a styling, legend or layout setting; DDN lays the diagram out itself`);
            continue;
        }
        const { positional: a, named } = args(m[2]);
        const parent = stack[stack.length - 1];
        const pick = (...keys) => keys.map(k => named.get(k)).find(v => v);
        const lost = [...named.keys()].filter(k => !['label', 'techn', 'descr', 'type', 'index', 'e_index'].includes(k));
        if (lost.length)
            notes.dropped(n, `${fn}: ${lost.map(k => '$' + k).join(', ')} (sprites, tags, links, styling) not carried`);
        let e;
        if ((e = ELEMENT.exec(fn))) {
            const alias = a[0] ?? '';
            if (!alias) {
                notes.unsupported(n, `${fn} has no alias`);
                continue;
            }
            if (nodes.has(alias) || boundaries.has(alias)) {
                notes.unsupported(n, `"${alias}" is defined twice; the later definition is ignored`);
                continue;
            }
            const kind = e[1].toLowerCase(), shape = (e[2] ? e[2].toLowerCase() : '');
            const hasTech = kind === 'container' || kind === 'component';
            const label = pick('label') ?? a[1] ?? '';
            const techn = hasTech ? (pick('techn') ?? a[2]) : undefined;
            const descr = pick('descr') ?? (hasTech ? a[3] : a[2]);
            nodes.set(alias, { alias, kind, shape, external: !!e[3], label: label || alias, ...(techn ? { techn } : {}), ...(descr ? { descr } : {}), ...(parent ? { parent } : {}), line: n });
            if (opens) {
                notes.unsupported(n, `${fn} "${alias}" is opened with "{", but only boundaries and nodes hold other elements; its contents are treated as being at the enclosing level`);
                stack.push({ alias: alias + '#', label: alias, role: 'boundary', line: n });
            }
            continue;
        }
        if (BOUNDARY[fn] || NODE.test(fn)) {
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
            const label = pick('label') ?? a[1] ?? '';
            const techn = pick('type', 'techn') ?? a[2], descr = pick('descr') ?? (node ? a[3] : undefined);
            const b = { alias, label: label || alias, role: node ? 'node' : BOUNDARY[fn], ...(techn && (node || fn === 'Boundary') ? { techn } : {}), ...(node && descr ? { descr } : {}), ...(parent ? { parent } : {}), line: n };
            boundaries.set(alias, b);
            if (opens)
                stack.push(b);
            else if (!node)
                notes.approximated(n, `${fn} "${alias}" has no body`);
            continue;
        }
        if (REL.test(fn)) {
            const dynamic = fn.startsWith('RelIndex');
            const index = dynamic ? (a[0] || pick('index', 'e_index')) : undefined;
            const [from, to, label, techn] = dynamic ? [a[1], a[2], a[3], a[4]] : [a[0], a[1], a[2], a[3]];
            const text = pick('label') ?? label, tech = pick('techn') ?? techn;
            if (!from || !to) {
                notes.unsupported(n, `${fn} needs a source and a target`);
                continue;
            }
            // The C4-PlantUML library draws Rel_Back as `to <- from` (the same relationship as Rel, placed the other way round): a layout hint.
            if (!/^(Rel|BiRel|RelIndex)$/.test(fn))
                notes.dropped(n, `${fn}: the direction hint is layout, not meaning (the relationship still goes from ${from} to ${to})`);
            const base = { from, to, line: n, ...(text ? { label: text } : {}), ...(tech ? { techn: tech } : {}), ...(index ? { index } : {}) };
            rels.push(base);
            if (fn.startsWith('BiRel')) {
                rels.push({ ...base, from: to, to: from });
                notes.approximated(n, `${fn}: a two-way relationship is drawn as two relationships`);
            }
            continue;
        }
        notes.unsupported(n, `"${fn}" is not a C4 macro this converter knows`);
    }
    if (stack.length)
        notes.unsupported(stack[stack.length - 1].line, `The boundary "${stack[stack.length - 1].label}" is not closed with "}"`);
    // Anonymous scopes made by "Container(...) {" are not boundaries.
    for (const nd of nodes.values())
        if (nd.parent && nd.parent.alias.endsWith('#'))
            delete nd.parent;
    if (!nodes.size && !boundaries.size)
        return { ddn: '', diagram: 'c4', report: [...notes.list, { line: first, kind: 'unsupported', message: 'The C4 diagram has no elements to convert' }] };
    if (!named)
        notes.approximated(first, `The C4 level is not written in the text (the !include line that names it is not followed); it is read from the macros used, as ${mode === 'context' ? 'a system context' : 'a ' + mode} view`);
    return { ...writeC4(mode, profile, 'c4', context.title, nodes, boundaries, rels, notes), diagram: 'c4' };
}
//# sourceMappingURL=c4.js.map