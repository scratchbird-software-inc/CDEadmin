// Structurizr DSL → DDN. A workspace holds a model (people, software systems, containers, components, deployment nodes and
// relationships) and several views of it; one view is converted at a time, as a C4 diagram (context, container, component,
// dynamic or deployment) written by the same writer as the Mermaid and PlantUML C4 converters. Layout, styles and themes are
// DDN's concern and are reported, not carried.
import { Notes } from '../common.js';
import { writeC4, PROFILES } from '../mermaid/c4.js';
/** Split one line into words and quoted strings, dropping `//` and `#` comments (outside quotes). `{` and `}` are tokens. */
function tokenize(text, state) {
    const tokens = [];
    let i = 0;
    while (i < text.length) {
        if (state.comment) {
            const end = text.indexOf('*/', i);
            if (end < 0)
                return tokens;
            i = end + 2;
            state.comment = false;
            continue;
        }
        const c = text[i];
        if (/\s/.test(c)) {
            i++;
            continue;
        }
        if (c === '/' && text[i + 1] === '*') {
            state.comment = true;
            i += 2;
            continue;
        }
        if ((c === '/' && text[i + 1] === '/') || (c === '#' && (i === 0 || /\s/.test(text[i - 1]))))
            break;
        if (c === '{' || c === '}') {
            tokens.push(c);
            i++;
            continue;
        }
        if (c === '"') {
            let value = '';
            i++;
            while (i < text.length && text[i] !== '"') {
                if (text[i] === '\\' && i + 1 < text.length) {
                    value += text[i + 1];
                    i += 2;
                }
                else
                    value += text[i++];
            }
            i++;
            tokens.push('"' + value);
            continue; // a leading quote mark tells a string from a word
        }
        let word = '';
        while (i < text.length && !/[\s{}"]/.test(text[i]) && !(text[i] === '/' && (text[i + 1] === '/' || text[i + 1] === '*')))
            word += text[i++];
        tokens.push(word);
    }
    return tokens;
}
const isString = (token) => !!token && token.startsWith('"');
const text = (token) => (token ?? '').replace(/^"/, '');
function parse(source, notes) {
    const root = [], stack = [root];
    let last;
    const state = { comment: false };
    const lines = source.replace(/^﻿/, '').replace(/\r\n?/g, '\n').split('\n');
    // A backslash at the end of a line continues the statement on the next line.
    const joined = [];
    lines.forEach((line, i) => { const p = joined.at(-1); if (p && /\\\s*$/.test(p.text))
        joined[joined.length - 1] = { n: p.n, text: p.text.replace(/\\\s*$/, ' ') + line };
    else
        joined.push({ n: i + 1, text: line }); });
    for (const { n, text: lineText } of joined) {
        const tokens = tokenize(lineText, state);
        if (!tokens.length)
            continue;
        const words = [];
        const flush = () => { if (words.length) {
            last = { tokens: words.splice(0), line: n };
            stack[stack.length - 1].push(last);
        } };
        for (let i = 0; i < tokens.length; i++) {
            const token = tokens[i];
            if (token === '{' && !isString(token)) {
                flush();
                if (!last) {
                    notes.unsupported(n, 'A "{" with nothing before it');
                    continue;
                }
                last.block = [];
                stack.push(last.block);
                last = undefined;
            }
            else if (token === '}' && !isString(token)) {
                flush();
                if (stack.length > 1)
                    stack.pop();
                else
                    notes.unsupported(n, 'A "}" with nothing open');
                last = undefined;
            }
            else
                words.push(token);
        }
        flush();
    }
    if (stack.length > 1)
        notes.unsupported(lines.length, 'A block is not closed with "}"; what was read is kept');
    return root;
}
const FORMAT = { person: 'person', softwaresystem: 'system', container: 'container', component: 'component', deploymentnode: 'node', infrastructurenode: 'infrastructure', containerinstance: 'instance', softwaresysteminstance: 'instance' };
const SETTINGS = new Set(['tags', 'tag', 'description', 'technology', 'url', 'properties', 'perspectives', 'title', 'metadata', 'instances', 'healthcheck', 'location']);
function readModel(root, notes, constants) {
    const model = { elements: [], byId: new Map(), relations: [] };
    const views = [];
    let hierarchical = false, anonymous = 0;
    const expand = (value) => value.replace(/\$\{(\w+)\}/g, (m, name) => constants.get(name) ?? m);
    const dropped = (s, what) => notes.dropped(s.line, `${what} not carried (DDN styles and lays out the diagram itself)`);
    const walk = (statements, parent, env) => {
        for (const s of statements) {
            const raw = s.tokens;
            const unq = raw.map(expand);
            const word0 = (unq[0] ?? '').toLowerCase();
            // identifier = element …
            let id, at = 0;
            if (unq[1] === '=' && !isString(raw[0])) {
                id = unq[0];
                at = 2;
            }
            const type = (unq[at] ?? '').toLowerCase();
            const args = unq.slice(at + 1);
            const kind = FORMAT[type];
            if (kind && !isString(raw[at])) {
                const argText = args.map(text);
                if (kind === 'instance') {
                    const targetId = argText[0] ?? '';
                    const of = lookup(targetId, parent);
                    const generated = id ?? `instance_${++anonymous}`;
                    if (!of) {
                        notes.unsupported(s.line, `${type} "${targetId}": no such element, so the instance is left out`);
                        continue;
                    }
                    const e = { id: key(generated, parent), kind, name: of.name, ...(of.techn ? { techn: of.techn } : {}), ...(of.descr ? { descr: of.descr } : {}), tags: [], line: s.line, children: [], of, ...(env ? { env } : {}), ...(parent ? { parent } : {}) };
                    add(e, parent);
                    if (s.block)
                        walk(s.block, e, env);
                    continue;
                }
                let name, descr, techn, tags = [];
                if (kind === 'person' || kind === 'system') {
                    name = argText[0] ?? '';
                    descr = argText[1];
                    tags = (argText[2] ?? '').split(',').map(x => x.trim()).filter(Boolean);
                }
                else {
                    name = argText[0] ?? '';
                    descr = argText[1];
                    techn = argText[2];
                    tags = (argText[3] ?? '').split(',').map(x => x.trim()).filter(Boolean);
                }
                if (!name) {
                    notes.unsupported(s.line, `${type} has no name`);
                    continue;
                }
                const generated = id ?? `e${++anonymous}`;
                const e = { id: key(generated, parent), kind, name, ...(descr ? { descr } : {}), ...(techn ? { techn } : {}), tags, line: s.line, children: [], ...(env ? { env } : {}), ...(parent ? { parent } : {}) };
                if (model.byId.has(e.id)) {
                    notes.unsupported(s.line, `"${generated}" is defined twice; the later definition is ignored`);
                    continue;
                }
                add(e, parent);
                if (s.block)
                    walk(s.block, e, env);
                continue;
            }
            if (type === 'deploymentenvironment') {
                const name = text(args[0]);
                if (!name) {
                    notes.unsupported(s.line, 'deploymentEnvironment has no name');
                    continue;
                }
                if (s.block)
                    walk(s.block, undefined, name);
                continue;
            }
            if ((word0 === 'group' || word0 === 'enterprise') && s.block) {
                notes.dropped(s.line, `${word0} "${text(unq[1])}": the grouping is not carried; its elements are kept`);
                walk(s.block, parent, env);
                continue;
            }
            if (word0 === '!identifiers') {
                hierarchical = /hierarchical/i.test(unq[1] ?? '');
                continue;
            }
            if (word0 === '!element' || word0 === '!relationship') {
                notes.unsupported(s.line, `"${word0}" (changing an element after it is defined) is not run`);
                continue;
            }
            if (unq.includes('->')) {
                const i = unq.indexOf('->');
                if (i === 1 && i + 1 < unq.length) {
                    const rest = unq.slice(i + 2).map(text);
                    const from = unq[0] === 'this' ? parent : lookup(unq[0], parent), to = unq[i + 1] === 'this' ? parent : lookup(unq[i + 1], parent);
                    if (!from || !to) {
                        notes.unsupported(s.line, `Relationship ${unq[0]} -> ${unq[i + 1]}: ${!from ? unq[0] : unq[i + 1]} is not an element defined before it`);
                        continue;
                    }
                    model.relations.push({ from: from.id, to: to.id, ...(rest[0] ? { label: rest[0] } : {}), ...(rest[1] ? { techn: rest[1] } : {}), line: s.line, ...(env ? { env } : {}) });
                    continue;
                }
                notes.unsupported(s.line, `Relationship not understood: ${unq.map(text).join(' ')}`);
                continue;
            }
            if (word0 === 'tags' || word0 === 'tag') {
                if (parent)
                    parent.tags.push(...unq.slice(1).map(text).flatMap(x => x.split(',')).map(x => x.trim()).filter(Boolean));
                continue;
            }
            if (word0 === 'description' && parent) {
                parent.descr = text(unq[1]);
                continue;
            }
            if (word0 === 'technology' && parent) {
                parent.techn = text(unq[1]);
                continue;
            }
            if (SETTINGS.has(word0)) {
                dropped(s, `"${word0}"`);
                continue;
            }
            if (word0.startsWith('!')) {
                notes.unsupported(s.line, `Directive "${word0}" is not run`);
                continue;
            }
            notes.unsupported(s.line, `Statement not understood: ${unq.map(text).join(' ')}`);
        }
    };
    const key = (id, parent) => hierarchical && parent ? `${parent.id}.${id}` : id;
    const add = (e, parent) => { model.elements.push(e); model.byId.set(e.id, e); parent?.children.push(e); };
    /** Find an element by the identifier as written: flat, or relative to the enclosing element when identifiers are hierarchical. */
    function lookup(name, scope) {
        for (let s = scope; s; s = s.parent) {
            const hit = model.byId.get(`${s.id}.${name}`);
            if (hit)
                return hit;
        }
        return model.byId.get(name);
    }
    // The workspace: a model block and a views block (and configuration, styles, …), or the same statements at the top level.
    const top = root.find(s => (s.tokens[0] ?? '').toLowerCase() === 'workspace');
    const sections = top?.block ?? root;
    if (top && top.tokens[1] && isString(top.tokens[1]))
        model.workspace = text(top.tokens[1]);
    if (top && top.tokens[0] && /extends/i.test(top.tokens[1] ?? ''))
        notes.unsupported(top.line, 'A workspace that extends another file cannot be followed');
    for (const section of sections) {
        const word = (section.tokens[0] ?? '').toLowerCase();
        if (word === 'model') {
            if (section.block)
                walk(section.block, undefined, undefined);
        }
        else if (word === 'views') {
            if (section.block)
                readViews(section.block, views, notes);
        }
        else if (word === 'configuration' || word === 'styles' || word === 'themes' || word === 'theme' || word === 'branding')
            notes.dropped(section.line, `"${word}" not carried (DDN styles and lays out the diagram itself)`);
        else if (word === 'name' || word === 'description' || word === 'properties') {
            if (word === 'name')
                model.workspace = text(section.tokens[1]);
        }
        else if (word === 'workspace')
            continue;
        else if (word.startsWith('!')) {
            if (word === '!identifiers')
                hierarchical = /hierarchical/i.test(section.tokens[1] ?? '');
            else
                notes.unsupported(section.line, `Directive "${word}" is not run`);
        }
        else if (!top && word)
            walk([section], undefined, undefined);
        else
            notes.unsupported(section.line, `Statement not understood: ${section.tokens.map(text).join(' ')}`);
    }
    return { model, views };
}
const VIEW_NAMES = { systemlandscape: 'systemLandscape', systemcontext: 'systemContext', container: 'container', component: 'component', dynamic: 'dynamic', deployment: 'deployment', filtered: 'filtered', custom: 'custom', image: 'image' };
const VIEW_TYPES = new Set(['systemlandscape', 'systemcontext', 'container', 'component', 'dynamic', 'deployment', 'filtered', 'custom', 'image']);
function readViews(block, out, notes) {
    let n = 0;
    for (const s of block) {
        const word = (s.tokens[0] ?? '').toLowerCase();
        if (word === 'styles' || word === 'theme' || word === 'themes' || word === 'branding' || word === 'terminology' || word === 'configuration') {
            notes.dropped(s.line, `"${word}" not carried (DDN styles and lays out the diagram itself)`);
            continue;
        }
        if (word.startsWith('!')) {
            notes.unsupported(s.line, `Directive "${word}" is not run`);
            continue;
        }
        if (!VIEW_TYPES.has(word)) {
            notes.unsupported(s.line, `Statement not understood: ${s.tokens.map(text).join(' ')}`);
            continue;
        }
        const args = s.tokens.slice(1);
        n++;
        let subject, env, rest = args;
        if (word === 'systemlandscape')
            rest = args;
        else if (word === 'deployment') {
            subject = args[0];
            env = text(args[1]);
            rest = args.slice(2);
        }
        else if (word === 'filtered' || word === 'image')
            rest = args.slice(1);
        else if (word !== 'custom') {
            subject = args[0];
            rest = args.slice(1);
        }
        out.push({ type: word, key: text(rest[0]) || `view-${n}`, ...(subject && subject !== '*' ? { subject } : {}), ...(env ? { env } : {}), body: s.block ?? [], line: s.line });
    }
}
// ---------------------------------------------------------------------------------------------------------------- views
const KIND_OF = { person: 'person', system: 'system', container: 'container', component: 'component' };
const shapeOf = (e) => e.tags.some(t => /^(database|datastore|data store)$/i.test(t)) ? 'db' : e.tags.some(t => /^(queue|message bus|messagebus|topic)$/i.test(t)) ? 'queue' : '';
const isExternal = (e) => e.tags.some(t => /^external$/i.test(t)) || e.tags.some(t => /^existing system$/i.test(t));
const label = (e) => e.name;
function ancestors(e) { const out = []; for (let x = e; x; x = x.parent)
    out.push(x); return out; }
const inside = (e, of) => ancestors(e).includes(of);
function owner(e, kind) { return ancestors(e).find(a => a.kind === kind); }
/** The element a model element is drawn as in a view: the nearest ancestor (or itself) of a kind the view shows. */
function representative(e, mode, subject) {
    const chain = ancestors(e);
    const find = (...kinds) => chain.find(a => kinds.includes(a.kind));
    if (mode === 'context')
        return find('person', 'system');
    if (mode === 'container') {
        if (subject && inside(e, subject) && e !== subject)
            return find('container');
        return find('person', 'system');
    }
    if (mode === 'component') {
        if (subject && inside(e, subject) && e !== subject)
            return find('component');
        if (e.kind === 'container' || e.kind === 'component')
            return owner(e, 'container');
        return find('person', 'system');
    }
    return e.kind === 'node' || e.kind === 'infrastructure' || e.kind === 'instance' ? undefined : e;
}
function convertView(model, view, notes, heading) {
    const type = view.type;
    const mode = type === 'systemlandscape' || type === 'systemcontext' ? 'context' : type === 'container' ? 'container' : type === 'component' ? 'component' : type === 'dynamic' ? 'dynamic' : type === 'deployment' ? 'deployment' : undefined;
    const fail = (message) => ({ ddn: '', diagram: type, report: [...notes.list, { line: view.line, kind: 'unsupported', message }] });
    if (!mode)
        return fail(`A "${type}" view is not supported yet`);
    if (type === 'systemlandscape')
        notes.approximated(view.line, 'A system landscape view is drawn as a system context view that shows every person and system');
    const subject = view.subject ? model.byId.get(view.subject) : undefined;
    if (view.subject && !subject)
        return fail(`The view's scope "${view.subject}" is not an element of the model`);
    const wantKind = { container: 'system', component: 'container', context: 'system' };
    if (subject && wantKind[mode] && subject.kind !== wantKind[mode] && type !== 'dynamic')
        return fail(`A ${type} view needs a ${wantKind[mode] === 'system' ? 'software system' : 'container'}; "${view.subject}" is a ${subject.kind}`);
    if (!subject && (mode === 'container' || mode === 'component'))
        return fail(`A ${type} view needs a ${mode === 'container' ? 'software system' : 'container'} to draw`);
    const nodes = new Map(), boundaries = new Map(), rels = [];
    const aliasOf = (e) => e.id;
    const addNode = (e, parent) => {
        if (nodes.has(aliasOf(e)))
            return;
        const kind = KIND_OF[e.kind] ?? 'component';
        const hasTech = kind === 'container' || kind === 'component';
        nodes.set(aliasOf(e), { alias: aliasOf(e), kind, shape: shapeOf(e), external: isExternal(e), label: label(e), ...(hasTech && e.techn ? { techn: e.techn } : {}), ...(e.descr ? { descr: e.descr } : {}), ...(parent ? { parent } : {}), line: e.line });
    };
    const addRel = (from, to, r, index) => {
        const dup = rels.some(x => x.from === aliasOf(from) && x.to === aliasOf(to) && x.label === r.label && x.techn === r.techn && x.index === index);
        if (!dup)
            rels.push({ from: aliasOf(from), to: aliasOf(to), ...(r.label ? { label: r.label } : {}), ...(r.techn ? { techn: r.techn } : {}), ...(index ? { index } : {}), line: r.line });
    };
    // ---- deployment
    if (mode === 'deployment') {
        const env = view.env ?? '';
        const inEnv = model.elements.filter(e => e.env === env);
        if (!inEnv.length)
            return fail(`The deployment environment "${env}" has no deployment nodes`);
        const roots = inEnv.filter(e => e.kind === 'node' && !e.parent);
        const built = new Map();
        const build = (e, parent) => {
            if (e.kind === 'node') {
                const b = { alias: aliasOf(e), label: e.name, role: 'node', ...(e.techn ? { techn: e.techn } : {}), ...(e.descr ? { descr: e.descr } : {}), ...(parent ? { parent } : {}), line: e.line };
                boundaries.set(b.alias, b);
                built.set(e, b);
                e.children.forEach(c => build(c, b));
            }
            else if (e.kind === 'instance' || e.kind === 'infrastructure') {
                const of = e.of;
                const kind = (of && KIND_OF[of.kind]) || 'component';
                nodes.set(aliasOf(e), { alias: aliasOf(e), kind: kind === 'person' ? 'component' : kind, shape: of ? shapeOf(of) : '', external: false, label: e.name, ...(e.techn ? { techn: e.techn } : {}), ...(e.descr ? { descr: e.descr } : {}), ...(parent ? { parent } : {}), line: e.line });
            }
        };
        roots.forEach(r => build(r));
        if (view.body.some(s => ['exclude'].includes((s.tokens[0] ?? '').toLowerCase())))
            notes.dropped(view.line, '"exclude" in a deployment view is not applied; every node of the environment is drawn');
        // Relationships between deployed things: model relationships between the containers they instantiate, and explicit ones between deployed elements.
        const instancesOf = new Map();
        for (const e of inEnv)
            if (e.kind === 'instance' && e.of)
                instancesOf.set(e.of, [...(instancesOf.get(e.of) ?? []), e]);
        for (const r of model.relations) {
            const a = model.byId.get(r.from), b = model.byId.get(r.to);
            if (!a || !b)
                continue;
            if (r.env === env && (a.env === env || b.env === env)) {
                if (nodes.has(aliasOf(a)) && nodes.has(aliasOf(b)))
                    addRel(a, b, r);
                continue;
            }
            const ia = instancesOf.get(a) ?? [], ib = instancesOf.get(b) ?? [];
            for (const x of ia)
                for (const y of ib)
                    addRel(x, y, r);
        }
        if (!nodes.size && !boundaries.size)
            return fail(`The deployment environment "${env}" has nothing to draw`);
        return finish(mode, nodes, boundaries, rels, notes, view, heading);
    }
    // ---- dynamic: the steps listed in the view, in order
    if (mode === 'dynamic') {
        let step = 0;
        for (const s of view.body) {
            const arrow = s.tokens.indexOf('->');
            const word = (s.tokens[0] ?? '').toLowerCase();
            if (arrow > 0) {
                const from = resolveName(model, s.tokens[arrow - 1]), to = resolveName(model, s.tokens[arrow + 1] ?? '');
                const rest = s.tokens.slice(arrow + 2).map(text);
                const lead = s.tokens.slice(0, arrow - 1).map(text).join('').replace(/[:.]$/, '');
                if (!from || !to) {
                    notes.unsupported(s.line, `Step not understood: ${s.tokens.map(text).join(' ')}`);
                    continue;
                }
                const index = /^\d+(\.\d+)*$/.test(lead) ? lead : String(++step);
                if (/^\d+$/.test(index))
                    step = Math.max(step, Number(index));
                const rel = { from: from.id, to: to.id, ...(rest[0] ? { label: rest[0] } : {}), ...(rest[1] ? { techn: rest[1] } : {}), line: s.line };
                for (const e of [from, to]) {
                    const rep = e.kind === 'person' || e.kind === 'system' || e.kind === 'container' || e.kind === 'component' ? e : undefined;
                    if (!rep) {
                        notes.unsupported(s.line, `${e.name}: a ${e.kind} cannot appear in a dynamic view`);
                    }
                    else
                        addNode(rep);
                }
                if (nodes.has(from.id) && nodes.has(to.id))
                    addRel(from, to, rel, index);
            }
            else if (word === 'autolayout' || word === 'animation' || word === 'title' || word === 'description' || word === 'properties' || word === 'default' || word === 'exclude' || word === 'include')
                notes.dropped(s.line, `"${word}" not carried`);
            else
                notes.unsupported(s.line, `Step not understood: ${s.tokens.map(text).join(' ')}`);
        }
        if (!nodes.size)
            return fail('The dynamic view has no steps to draw');
        return finish(mode, nodes, boundaries, rels, notes, view, heading);
    }
    // ---- context, container, component
    const base = new Set();
    const visible = new Set();
    const everything = () => {
        if (type === 'systemlandscape')
            model.elements.filter(e => e.kind === 'person' || e.kind === 'system').forEach(e => visible.add(e));
        else if (mode === 'context' && subject)
            base.add(subject);
        else if (mode === 'container' && subject)
            subject.children.filter(c => c.kind === 'container').forEach(c => base.add(c));
        else if (mode === 'component' && subject)
            subject.children.filter(c => c.kind === 'component').forEach(c => base.add(c));
        base.forEach(b => visible.add(b));
        // Elements directly related to what is drawn (through their descendants too) join the view.
        for (const r of model.relations) {
            const a = model.byId.get(r.from), b = model.byId.get(r.to);
            if (!a || !b || r.env)
                continue;
            const ra = representative(a, mode, subject), rb = representative(b, mode, subject);
            if (!ra || !rb || ra === rb)
                continue;
            if (type === 'systemlandscape')
                continue;
            const subjectSide = (x) => (mode === 'context' ? x === subject : base.has(x));
            if (subjectSide(ra) && !visible.has(rb) && rb !== subject)
                visible.add(rb);
            if (subjectSide(rb) && !visible.has(ra) && ra !== subject)
                visible.add(ra);
        }
    };
    let touchedAll = false;
    for (const s of view.body) {
        const word = (s.tokens[0] ?? '').toLowerCase();
        const targets = s.tokens.slice(1);
        if (word === 'include') {
            for (const t of targets) {
                if (t === '*') {
                    if (!touchedAll)
                        everything();
                    touchedAll = true;
                    continue;
                }
                if (/->|element\.|relationship\.|==|!=|&&|\|\|/.test(t) || isString(t) && /[=*]/.test(t)) {
                    notes.unsupported(s.line, `The include expression "${text(t)}" is not understood; it is skipped`);
                    continue;
                }
                const e = model.byId.get(t);
                if (!e) {
                    notes.unsupported(s.line, `include "${t}": no such element`);
                    continue;
                }
                const rep = representative(e, mode, subject);
                if (rep)
                    visible.add(rep);
                else
                    notes.unsupported(s.line, `include "${t}": a ${e.kind} cannot appear in this view`);
            }
        }
        else if (word === 'exclude') {
            for (const t of targets) {
                const e = model.byId.get(t);
                if (!e) {
                    notes.unsupported(s.line, `exclude "${text(t)}": no such element or expression`);
                    continue;
                }
                visible.delete(e);
                base.delete(e);
            }
        }
        else if (word === 'autolayout' || word === 'animation' || word === 'title' || word === 'description' || word === 'properties' || word === 'default' || word === 'enterpriseboundaryvisible' || word === 'pluginenabled')
            notes.dropped(s.line, `"${word}" not carried (DDN lays the diagram out itself)`);
        else if (word)
            notes.unsupported(s.line, `View statement not understood: ${s.tokens.map(text).join(' ')}`);
    }
    if (!touchedAll && !visible.size) {
        everything();
        notes.approximated(view.line, 'The view has no "include" line, so it draws everything that belongs to it, as "include *" does');
    }
    if (mode !== 'context' && subject) {
        // The scope is drawn as the frame (the system or container the view is about).
        const frame = { alias: aliasOf(subject), label: subject.name, role: mode === 'container' ? 'system' : 'container', ...(subject.descr ? { descr: subject.descr } : {}), line: subject.line };
        boundaries.set(frame.alias, frame);
        for (const e of visible)
            addNode(e, inside(e, subject) && e !== subject ? frame : undefined);
    }
    else {
        for (const e of visible)
            addNode(e);
        if (mode === 'context' && subject)
            addNode(subject);
    }
    // Relationships, lifted to what is drawn. Structurizr shows a relationship between two drawn elements, or between ancestors of the elements that have one.
    let lifted = 0;
    for (const r of model.relations) {
        const a = model.byId.get(r.from), b = model.byId.get(r.to);
        if (!a || !b || r.env)
            continue;
        const ra = visibleAncestor(a, visible), rb = visibleAncestor(b, visible);
        if (!ra || !rb || ra === rb)
            continue;
        if (ra !== a || rb !== b)
            lifted++;
        addRel(ra, rb, r);
    }
    if (lifted)
        notes.approximated(view.line, `${lifted} relationship${lifted === 1 ? ' is' : 's are'} drawn between the nearest drawn elements, because an end is inside a drawn element (Structurizr's implied relationships)`);
    if (!nodes.size)
        return fail('The view has nothing to draw');
    return finish(mode, nodes, boundaries, rels, notes, view, heading);
}
function visibleAncestor(e, visible) {
    for (let x = e; x; x = x.parent)
        if (visible.has(x))
            return x;
    return undefined;
}
function resolveName(model, token) { return model.byId.get(token) ?? model.byId.get(text(token)); }
function finish(mode, nodes, boundaries, rels, notes, view, heading) {
    const result = writeC4(mode, PROFILES[mode], 'structurizr', heading, nodes, boundaries, rels, notes);
    return { ...result, diagram: VIEW_NAMES[view.type] ?? view.type };
}
// ---------------------------------------------------------------------------------------------------------------- entry
/** Convert one view of a Structurizr DSL workspace to DDN (the first, or the one named by `options.view`). */
export function fromStructurizr(source, options = {}) {
    const notes = new Notes();
    const input = String(source ?? '');
    if (!input.trim())
        return { ddn: '', diagram: '', report: [{ line: 0, kind: 'unsupported', message: 'No Structurizr workspace found' }] };
    try {
        // !constant NAME "value" and !const are expanded in the rest of the file.
        const constants = new Map();
        const lines = input.split('\n');
        lines.forEach((l, i) => { const m = /^\s*!(?:constant|const|var)\s+(\w+)\s+"?([^"]*)"?\s*$/i.exec(l); if (m)
            constants.set(m[1], m[2]); });
        for (const [i, l] of lines.entries())
            if (/^\s*!(include|docs|adrs|plugin|script|ref|impliedrelationships|elements|relationships)\b/i.test(l))
                notes.unsupported(i + 1, `"${l.trim().split(/\s/)[0]}" is not run${/^\s*!include/i.test(l) ? ': the included text is not available, so what it defines is missing' : ''}`);
        const root = parse(input, notes);
        if (!root.length)
            return { ddn: '', diagram: '', report: [...notes.list, { line: 0, kind: 'unsupported', message: 'No Structurizr workspace found' }] };
        const { model, views } = readModel(root, notes, constants);
        if (!views.length)
            return { ddn: '', diagram: '', report: [...notes.list, { line: 0, kind: 'unsupported', message: 'The workspace has no views to convert (a Structurizr diagram is a view of the model)' }] };
        const wanted = options.view ?? 1;
        const index = typeof wanted === 'number' ? wanted - 1 : /^\d+$/.test(wanted) ? Number(wanted) - 1 : views.findIndex(v => v.key === wanted);
        const view = views[index];
        if (!view)
            return { ddn: '', diagram: '', report: [...notes.list, { line: 0, kind: 'unsupported', message: `The workspace has ${views.length} view${views.length === 1 ? '' : 's'}; there is no view ${String(wanted)}` }] };
        views.forEach((v, i) => { if (v !== view)
            notes.unsupported(v.line, `View ${i + 1} ("${v.key}", ${v.type}) is not converted: one view is converted at a time (this one is view ${index + 1})`); });
        const heading = view.title ?? (view.key.startsWith('view-') ? (view.subject ? model.byId.get(view.subject)?.name : undefined) ?? model.workspace : view.key);
        return convertView(model, view, notes, heading);
    }
    catch (error) {
        return { ddn: '', diagram: '', report: [...notes.list, { line: 0, kind: 'unsupported', message: 'The workspace could not be read: ' + (error instanceof Error ? error.message : String(error)) }] };
    }
}
//# sourceMappingURL=structurizr.js.map