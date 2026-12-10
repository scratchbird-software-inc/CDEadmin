// Graphviz DOT → DDN. A plain graph becomes a generic DDN diagram (ddn@1): boxes and connections with their labels, clusters
// as groups. A directed graph that uses flowchart shapes (diamond, cylinder, parallelogram) becomes a documented flowchart,
// written by the same code as the Mermaid flowchart converter. Meaning is carried; layout and styling are DDN's, and are reported.
import { Names, Notes, q, Writer } from '../common.js';
import { writeFlowchart } from '../mermaid/flowchart.js';
const PROFILE = 'ddn@1';
/** Read DOT text into tokens: names, numerals, quoted strings (joined by +), HTML strings, punctuation. Comments are dropped. */
function tokenize(text, notes) {
    const tokens = [];
    let i = 0, line = 1;
    const peek = (n = 0) => text[i + n] ?? '';
    while (i < text.length) {
        const c = text[i];
        if (c === '\n') {
            line++;
            i++;
            continue;
        }
        if (/\s/.test(c)) {
            i++;
            continue;
        }
        if (c === '/' && peek(1) === '/') {
            while (i < text.length && text[i] !== '\n')
                i++;
            continue;
        }
        if (c === '/' && peek(1) === '*') {
            const end = text.indexOf('*/', i + 2);
            const stop = end < 0 ? text.length : end + 2;
            for (const ch of text.slice(i, stop))
                if (ch === '\n')
                    line++;
            i = stop;
            continue;
        }
        if (c === '#' && (i === 0 || text[i - 1] === '\n')) {
            notes.dropped(line, 'Preprocessor line not carried');
            while (i < text.length && text[i] !== '\n')
                i++;
            continue;
        }
        if (c === '-' && (peek(1) === '>' || peek(1) === '-')) {
            tokens.push({ kind: 'punct', value: peek(1) === '>' ? '->' : '--', line });
            i += 2;
            continue;
        }
        if ('{}[]=;,:'.includes(c)) {
            tokens.push({ kind: 'punct', value: c, line });
            i++;
            continue;
        }
        if (c === '"') {
            // One or more quoted strings joined with +; \" is a quote, any other backslash sequence is kept for label handling.
            let value = '', startLine = line;
            for (;;) {
                i++;
                let part = '';
                while (i < text.length && text[i] !== '"') {
                    if (text[i] === '\\' && text[i + 1] === '"') {
                        part += '"';
                        i += 2;
                        continue;
                    }
                    if (text[i] === '\\' && text[i + 1] === '\n') {
                        i += 2;
                        line++;
                        continue;
                    }
                    if (text[i] === '\n')
                        line++;
                    part += text[i];
                    i++;
                }
                if (i >= text.length) {
                    notes.unsupported(startLine, 'A quoted string is not closed');
                    value += part;
                    break;
                }
                value += part;
                i++;
                let j = i;
                while (j < text.length && /\s/.test(text[j])) {
                    if (text[j] === '\n')
                        line++;
                    j++;
                }
                if (text[j] === '+') {
                    j++;
                    while (j < text.length && /\s/.test(text[j])) {
                        if (text[j] === '\n')
                            line++;
                        j++;
                    }
                    if (text[j] === '"') {
                        i = j;
                        continue;
                    }
                }
                break;
            }
            tokens.push({ kind: 'id', value, quoted: true, html: false, line: startLine });
            continue;
        }
        if (c === '<') {
            let depth = 0, j = i;
            const startLine = line;
            for (; j < text.length; j++) {
                if (text[j] === '<')
                    depth++;
                else if (text[j] === '>') {
                    depth--;
                    if (!depth)
                        break;
                }
                else if (text[j] === '\n')
                    line++;
            }
            if (depth) {
                notes.unsupported(startLine, 'An HTML-like string is not closed');
                j = text.length - 1;
            }
            tokens.push({ kind: 'id', value: text.slice(i + 1, j), quoted: false, html: true, line: startLine });
            i = j + 1;
            continue;
        }
        const word = /^(?:[A-Za-z_\u0080-￿][A-Za-z0-9_\u0080-￿]*|-?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?))/.exec(text.slice(i))?.[0];
        if (word) {
            tokens.push({ kind: 'id', value: word, quoted: false, html: false, line });
            i += word.length;
            continue;
        }
        notes.unsupported(line, `Character "${c}" not understood`);
        i++;
    }
    return tokens;
}
/** Attributes DOT has and DDN draws itself: reported once each, with the first line and the number of uses. */
const LAYOUT_OR_STYLE = new Set(['rankdir', 'rank', 'ranksep', 'nodesep', 'splines', 'size', 'ratio', 'rotate', 'layout', 'concentrate', 'compound', 'newrank', 'ordering', 'overlap', 'pos', 'pin', 'width', 'height', 'fixedsize', 'margin', 'pad', 'dpi', 'center', 'landscape', 'page', 'normalize', 'sep', 'mclimit', 'nslimit', 'searchsize', 'remincross', 'clusterrank', 'rankType', 'group', 'weight', 'minlen', 'constraint', 'samehead', 'sametail', 'headport', 'tailport', 'lhead', 'ltail', 'len', 'peripheries', 'orientation', 'regular', 'sides', 'skew', 'distortion', 'penwidth', 'arrowsize', 'labelangle', 'labeldistance', 'labelfloat', 'decorate', 'headclip', 'tailclip', 'bb', 'lp', 'nojustify', 'imagescale', 'image', 'labelloc', 'labeljust', 'forcelabels', 'outputorder', 'quantum', 'resolution', 'start', 'sortv', 'truecolor', 'viewport', 'zoom', 'k', 'epsilon', 'maxiter', 'mode', 'model', 'levels', 'levelsgap', 'esep', 'inputscale', 'dim', 'dimen', 'diredgeconstraints', 'smoothing', 'repulsiveforce', 'defaultdist', 'beautify', 'showboxes', 'splines']);
const STYLE_ATTRS = new Set(['color', 'fillcolor', 'fontcolor', 'fontname', 'fontsize', 'bgcolor', 'pencolor', 'style', 'gradientangle', 'colorscheme', 'fontnames', 'fontpath', 'charset', 'stylesheet', 'class', 'id', 'labelfontcolor', 'labelfontname', 'labelfontsize', 'headlabel', 'taillabel', 'labeltooltip', 'tooltip', 'URL', 'href', 'target', 'edgeURL', 'edgehref', 'edgetarget', 'edgetooltip', 'headURL', 'headhref', 'headtarget', 'headtooltip', 'tailURL', 'tailhref', 'tailtarget', 'tailtooltip', 'labelURL', 'labelhref', 'labeltarget', 'comment', 'xlabel', 'xlp', 'fontcolor', 'arrowhead', 'arrowtail', 'dir']);
/** The text of a DOT label: \n, \l and \r break lines; \N is the node's name; other backslash escapes lose the backslash. */
function labelText(value, name, html, notes, line) {
    if (html) {
        notes.approximated(line, 'An HTML-like label is shown as its plain text (tables and fonts are not carried)');
        return value.replace(/<br\s*\/?>/gi, ' ').replace(/<[^>]*>/g, '').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/\s+/g, ' ').trim() || name;
    }
    return value.replace(/\\N/g, name).replace(/\\[nlr]/g, ' ').replace(/\\(.)/g, '$1').replace(/\s+/g, ' ').trim();
}
function parse(tokens, notes) {
    let p = 0;
    const peek = () => tokens[p];
    const isPunct = (value) => { const t = peek(); return t?.kind === 'punct' && t.value === value; };
    const isKeyword = (word) => { const t = peek(); return t?.kind === 'id' && !t.quoted && !t.html && t.value.toLowerCase() === word; };
    const lineOf = () => tokens[p]?.line ?? tokens.at(-1)?.line ?? 0;
    class Stop extends Error {
    }
    const fail = (message) => { notes.unsupported(lineOf(), message); throw new Stop(message); };
    let strict = false;
    if (isKeyword('strict')) {
        strict = true;
        p++;
    }
    if (!isKeyword('graph') && !isKeyword('digraph')) {
        notes.unsupported(lineOf(), 'No "graph" or "digraph" found');
        return undefined;
    }
    const directed = isKeyword('digraph');
    p++;
    let name;
    if (peek()?.kind === 'id') {
        name = peek().value;
        p++;
    }
    if (!isPunct('{')) {
        notes.unsupported(lineOf(), 'Expected "{" after the graph name');
        return undefined;
    }
    p++;
    const nodes = new Map(), edges = [], clusters = [], graphAttrs = {}, htmlLabels = new Set();
    let order = 0;
    const edgeOp = directed ? '->' : '--';
    const wrongOp = directed ? '--' : '->';
    const attrUse = new Map();
    const noteAttr = (key, line, scope) => {
        const known = attrUse.get(scope + ':' + key);
        if (known)
            known.count++;
        else
            attrUse.set(scope + ':' + key, { line, count: 1, scope });
    };
    const readId = () => { const t = peek(); if (t?.kind !== 'id')
        return fail('Expected a name'); p++; return t; };
    function readAttrs(scopeName) {
        const attrs = {};
        while (isPunct('[')) {
            p++;
            while (!isPunct(']')) {
                if (!peek())
                    return fail('An attribute list is not closed with "]"');
                const key = readId();
                let value = 'true', html = false;
                if (isPunct('=')) {
                    p++;
                    const v = readId();
                    value = v.value;
                    html = v.html;
                }
                attrs[key.value] = value;
                if (html)
                    htmlLabels.add(`${scopeName}:${key.value}:${key.line}`);
                if (key.value === 'label' && html)
                    attrs['\0labelHtml'] = '1';
                else if (key.value === 'label')
                    delete attrs['\0labelHtml'];
                noteAttr(key.value, key.line, scopeName);
                if (isPunct(',') || isPunct(';'))
                    p++;
            }
            p++;
        }
        return attrs;
    }
    function node(id, line, scope, attrs) {
        let n = nodes.get(id);
        if (!n) {
            n = { id, attrs: { ...scope.node }, line, order: order++, ...(scope.cluster ? { cluster: scope.cluster } : {}) };
            nodes.set(id, n);
        }
        Object.assign(n.attrs, attrs);
        for (let c = clusters.find(x => x.id === scope.cluster); c; c = clusters.find(x => x.id === c.parent))
            c.members.add(id);
        return n;
    }
    /** Read `{ ... }` or `subgraph [name] { ... }`: returns the nodes it declares, so an edge can join to all of them. */
    function subgraph(parent) {
        let id;
        const startLine = lineOf();
        if (isKeyword('subgraph')) {
            p++;
            if (peek()?.kind === 'id' && !isPunct('{'))
                id = readId().value;
        }
        if (!isPunct('{'))
            return fail('Expected "{" to open a subgraph');
        p++;
        const scope = { node: { ...parent.node }, edge: { ...parent.edge }, graph: { ...parent.graph }, ...(parent.cluster ? { cluster: parent.cluster } : {}) };
        let cluster;
        if (id && /^cluster/i.test(id)) {
            cluster = { id, title: id, members: new Set(), line: startLine, ...(parent.cluster ? { parent: parent.cluster } : {}) };
            clusters.push(cluster);
            scope.cluster = id;
        }
        const declared = new Set();
        statements(scope, declared);
        if (cluster) {
            const label = scope.graph.label;
            if (label !== undefined) {
                cluster.title = label;
                if (scope.graph['\0labelHtml'] === '1')
                    cluster.html = true;
            }
        }
        return [...declared];
    }
    function statements(scope, declared) {
        for (;;) {
            if (!peek())
                return fail('The graph is not closed with "}"');
            if (isPunct('}')) {
                p++;
                return;
            }
            if (isPunct(';') || isPunct(',')) {
                p++;
                continue;
            }
            const line = lineOf();
            // attribute statements: graph [...], node [...], edge [...]
            const attributeWord = ['graph', 'node', 'edge'].find(word => isKeyword(word));
            if (attributeWord) {
                p++;
                const attrs = readAttrs(attributeWord);
                if (attributeWord === 'node')
                    Object.assign(scope.node, attrs);
                else if (attributeWord === 'edge')
                    Object.assign(scope.edge, attrs);
                else {
                    Object.assign(scope.graph, attrs);
                    if (!scope.cluster)
                        Object.assign(graphAttrs, attrs);
                }
                continue;
            }
            // a name, an attribute assignment, or the start of an edge
            let ends;
            const first = peek();
            if (isKeyword('subgraph') || isPunct('{'))
                ends = subgraph(scope);
            else if (first?.kind === 'id') {
                const id = readId();
                if (isPunct('=')) {
                    p++;
                    const v = readId();
                    scope.graph[id.value] = v.value;
                    if (!scope.cluster)
                        graphAttrs[id.value] = v.value;
                    noteAttr(id.value, id.line, 'graph');
                    if (v.html && id.value === 'label')
                        graphAttrs['\0labelHtml'] = '1';
                    continue;
                }
                const nodeId = id.value;
                if (isPunct(':')) {
                    p++;
                    readId();
                    if (isPunct(':')) {
                        p++;
                        readId();
                    }
                    notes.approximated(line, `Port on ${nodeId} not carried (DDN attaches connections itself)`);
                }
                node(nodeId, line, scope, {});
                declared.add(nodeId);
                ends = [nodeId];
            }
            else
                return fail('Statement not understood');
            const chain = [ends];
            while (peek()?.kind === 'punct' && (peek().value === '->' || peek().value === '--')) {
                const op = peek().value;
                p++;
                if (op === wrongOp)
                    notes.approximated(lineOf(), `"${op}" in a ${directed ? 'digraph' : 'graph'} is read as "${edgeOp}"`);
                let right;
                if (isKeyword('subgraph') || isPunct('{'))
                    right = subgraph(scope);
                else {
                    const id = readId();
                    const nodeId = id.value;
                    if (isPunct(':')) {
                        p++;
                        readId();
                        if (isPunct(':')) {
                            p++;
                            readId();
                        }
                        notes.approximated(line, `Port on ${nodeId} not carried (DDN attaches connections itself)`);
                    }
                    node(nodeId, id.line, scope, {});
                    declared.add(nodeId);
                    right = [nodeId];
                }
                chain.push(right);
            }
            const attrs = readAttrs(chain.length > 1 ? 'edge' : 'node');
            if (chain.length > 1) {
                const merged = { ...scope.edge, ...attrs };
                for (let k = 0; k + 1 < chain.length; k++)
                    for (const a of chain[k])
                        for (const b of chain[k + 1])
                            edges.push({ from: a, to: b, attrs: merged, directed, line });
            }
            else
                for (const id of chain[0]) {
                    const n = nodes.get(id);
                    Object.assign(n.attrs, attrs);
                }
        }
    }
    const root = { node: {}, edge: {}, graph: {} };
    try {
        statements(root, new Set());
    }
    catch (error) {
        if (!(error instanceof Stop))
            throw error;
        notes.unsupported(tokens.at(-1)?.line ?? 0, 'Conversion stopped here; what was read before this is kept');
    }
    if (p < tokens.length)
        notes.unsupported(tokens[p].line, 'More than one graph in the file: only the first is converted');
    for (const [key, use] of attrUse) {
        const name = key.slice(key.indexOf(':') + 1);
        if (name === 'label' || name === 'shape' || name === 'rankdir' || name === 'dir' || name === 'arrowhead')
            continue; // carried, or reported where they are used
        notes.dropped(use.line, `${use.scope} attribute "${name}" is not carried (DDN does its own ${LAYOUT_OR_STYLE.has(name) ? 'layout' : 'styling'})${use.count > 1 ? `; used ${use.count} times` : ''}`);
    }
    return { strict, directed, ...(graphAttrs.label !== undefined ? { title: graphAttrs.label } : {}), ...(name ? { name } : {}), nodes, edges, clusters, graphAttrs, htmlLabels };
}
// ----- Writers -----
const FLOWCHART_SHAPES = {
    diamond: 'rhombus', mdiamond: 'rhombus', cylinder: 'cylinder', parallelogram: 'lean-r', invtrapezium: 'trapezoid-alt', trapezium: 'trapezoid', hexagon: 'hexagon', house: 'asymmetric', invhouse: 'asymmetric',
    ellipse: 'stadium', oval: 'stadium', circle: 'circle', doublecircle: 'double', msquare: 'subroutine', note: 'document', tab: 'document', folder: 'document',
};
/** Shapes that make a directed graph read as a flowchart: a decision, a store, an input/output step. */
const FLOW_SIGNS = new Set(['diamond', 'mdiamond', 'cylinder', 'parallelogram', 'invtrapezium', 'trapezium']);
/** The report in source order (the parser and the writer add notes at different times). */
const byLine = (notes) => notes.map((note, i) => ({ note, i })).sort((a, b) => a.note.line - b.note.line || a.i - b.i).map(x => x.note);
export function fromDot(text) {
    const notes = new Notes();
    const tokens = tokenize(String(text ?? ''), notes);
    if (!tokens.length)
        return { ddn: '', diagram: '', report: [...notes.list, { line: 0, kind: 'unsupported', message: 'No DOT graph found' }] };
    const graph = parse(tokens, notes);
    if (!graph)
        return { ddn: '', diagram: '', report: notes.list };
    const diagram = graph.directed ? 'digraph' : 'graph';
    if (!graph.nodes.size)
        return { ddn: '', diagram, report: [...notes.list, { line: tokens[0].line, kind: 'unsupported', message: 'The graph has no nodes' }] };
    const shown = new Map();
    const display = (n) => {
        const known = shown.get(n.id);
        if (known !== undefined)
            return known;
        const raw = n.attrs.label, text = raw === undefined ? n.id : labelText(raw, n.id, n.attrs['\0labelHtml'] === '1', notes, n.line) || n.id;
        shown.set(n.id, text);
        return text;
    };
    const edgeText = (e, from) => { const raw = e.attrs.label; if (raw === undefined)
        return undefined; const t = labelText(raw, from, e.attrs['\0labelHtml'] === '1', notes, e.line); return t || undefined; };
    let edges = graph.edges;
    if (graph.strict) {
        const seen = new Set(), kept = [];
        for (const e of edges) {
            const key = graph.directed ? `${e.from}\0${e.to}` : [e.from, e.to].sort().join('\0');
            if (seen.has(key)) {
                notes.dropped(e.line, `Repeated edge ${e.from} ${graph.directed ? '->' : '--'} ${e.to} merged (the graph is "strict")`);
                continue;
            }
            seen.add(key);
            kept.push(e);
        }
        edges = kept;
    }
    for (const e of edges) {
        const style = e.attrs.style;
        if (style && /invis/.test(style))
            notes.dropped(e.line, `Invisible edge ${e.from} to ${e.to} not carried (DDN does the layout)`);
    }
    edges = edges.filter(e => !(e.attrs.style && /invis/.test(e.attrs.style)));
    for (const n of graph.nodes.values())
        if (n.attrs.shape === 'point')
            notes.approximated(n.line, `${n.id}: a point is drawn as a box`);
    const direction = graph.graphAttrs.rankdir ? { TB: 'TB', LR: 'LR', BT: 'BT', RL: 'RL' }[graph.graphAttrs.rankdir.toUpperCase()] : undefined;
    if (graph.graphAttrs.rankdir && !direction)
        notes.dropped(graph.nodes.values().next().value.line, `rankdir "${graph.graphAttrs.rankdir}" not understood`);
    const shapeOf = (n) => (n.attrs.shape ?? '').toLowerCase();
    const flowchart = graph.directed && [...graph.nodes.values()].some(n => FLOW_SIGNS.has(shapeOf(n)));
    if (flowchart) {
        const nodes = new Map();
        for (const n of [...graph.nodes.values()].sort((a, b) => a.order - b.order)) {
            const shape = shapeOf(n), mapped = FLOWCHART_SHAPES[shape];
            const fn = { id: n.id, text: display(n), line: n.line, ...(mapped ? { shape: mapped } : { shape: 'rect' }) };
            if (shape && !mapped && shape !== 'box' && shape !== 'rect' && shape !== 'rectangle' && shape !== 'square' && shape !== 'plaintext' && shape !== 'plain' && shape !== 'none' && shape !== 'record' && shape !== 'mrecord')
                notes.approximated(n.line, `${n.id}: shape "${shape}" drawn as a process box`);
            nodes.set(n.id, fn);
        }
        const flowEdges = edges.map(e => {
            const dir = e.attrs.dir, none = dir === 'none' || (e.attrs.arrowhead === 'none' && dir !== 'both' && dir !== 'back');
            const kind = dir === 'both' ? 'both' : none ? 'open' : /dashed|dotted/.test(e.attrs.style ?? '') ? 'dotted' : 'arrow';
            if (dir === 'back')
                notes.approximated(e.line, `${e.from} -> ${e.to} with dir=back is drawn from ${e.from} to ${e.to}`);
            return { from: dir === 'back' ? e.to : e.from, to: dir === 'back' ? e.from : e.to, kind, line: e.line, ...(edgeText(e, e.from) ? { text: edgeText(e, e.from) } : {}) };
        });
        const groups = graph.clusters.map(c => ({ id: c.id, title: c.title === c.id ? c.id : labelText(c.title, c.id, c.html === true, notes, c.line), members: [...c.members].filter(m => nodes.has(m)), line: c.line }));
        for (const c of graph.clusters)
            if (c.parent)
                notes.approximated(c.line, `Nested cluster "${c.id}" drawn as its own group`);
        const result = writeFlowchart(nodes, flowEdges, groups, direction, graph.title ? labelText(graph.title, graph.name ?? '', graph.graphAttrs['\0labelHtml'] === '1', notes, 1) : graph.name, notes, diagram);
        return { ...result, report: byLine([...notes.list.filter(n => !result.report.includes(n)), ...result.report]) };
    }
    // A generic DDN diagram: every node is an object; a directed edge is a dependency arrow, an undirected one an association line.
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(graph.title ? labelText(graph.title, graph.name ?? '', graph.graphAttrs['\0labelHtml'] === '1', notes, 1) : graph.name ?? (graph.directed ? 'Directed graph' : 'Graph'));
    // The DDN name is the node's own id (unique in the file); its label is the text shown. Two nodes with the same label stay two nodes.
    const ids = new Map([...graph.nodes.values()].sort((a, b) => a.order - b.order).map(n => [n.id, names.name(n.id)]));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    const regions = graph.clusters.filter(c => c.members.size);
    for (const c of graph.clusters)
        if (c.parent)
            notes.approximated(c.line, `Nested cluster "${c.id}" drawn as its own group`);
    if (direction || regions.length) {
        out.line(1, 'with');
        if (direction)
            out.block(2, { layout: { direction: { TB: 'down', LR: 'right', BT: 'up', RL: 'left' }[direction] } });
        if (regions.length)
            out.block(2, { regions: regions.map(c => ({ id: names.fresh(c.id + ' group'), name: c.title === c.id ? c.id : labelText(c.title, c.id, c.html === true, notes, c.line), members: [...c.members].map(m => ({ id: ids.get(m) })) })) });
    }
    const inGroup = new Set(regions.flatMap(c => [...c.members]));
    for (const n of [...graph.nodes.values()].sort((a, b) => a.order - b.order)) {
        const name = ids.get(n.id), shape = shapeOf(n);
        if (shape && !['box', 'rect', 'rectangle', 'square', 'ellipse', 'oval', 'circle', 'plaintext', 'plain', 'none', 'record', 'mrecord', 'point'].includes(shape))
            notes.approximated(n.line, `${n.id}: shape "${shape}" drawn as a plain box (in a generic diagram a shape is only drawing)`);
        out.line(1, `element ${q(name)} as object` + (display(n) !== name ? ' : ' + q(display(n)) : ''));
        if (inGroup.has(n.id))
            out.line(2, 'with').block(3, { id: name });
    }
    const relationNote = new Set();
    for (const e of edges) {
        const dir = e.attrs.dir, plain = !graph.directed || dir === 'none' || (e.attrs.arrowhead === 'none' && dir !== 'both' && dir !== 'back');
        const reversed = dir === 'back', both = dir === 'both';
        const from = reversed ? e.to : e.from, to = reversed ? e.from : e.to;
        const kind = !graph.directed || plain ? 'assoc' : 'depends';
        if (both)
            notes.approximated(e.line, `${e.from} <-> ${e.to}: a two-way arrow is drawn as two arrows, one each way`);
        if (reversed)
            notes.approximated(e.line, `${e.from} -> ${e.to} with dir=back is drawn from ${to} to ${from}`);
        if (!relationNote.has(kind)) {
            relationNote.add(kind);
            notes.approximated(e.line, kind === 'depends' ? 'A DOT edge carries no meaning beyond its direction, so a directed edge is drawn as a dependency arrow (source depends on target)' : 'A DOT edge carries no meaning, so an undirected edge is drawn as an "associated" line without arrowheads');
        }
        if (/dashed|dotted|bold/.test(e.attrs.style ?? ''))
            notes.dropped(e.line, `${e.from} to ${e.to}: line style "${e.attrs.style}" not carried`);
        const text = edgeText(e, e.from), a = ids.get(from), b = ids.get(to);
        out.line(1, `connect ${q(a)} to ${q(b)} as ${kind}` + (text ? ' : ' + q(text) : ''));
        if (both && !plain)
            out.line(1, `connect ${q(b)} to ${q(a)} as ${kind}` + (text ? ' : ' + q(text) : ''));
    }
    return { ddn: out.toString(), diagram, profile: PROFILE, report: byLine(notes.list) };
}
//# sourceMappingURL=dot.js.map