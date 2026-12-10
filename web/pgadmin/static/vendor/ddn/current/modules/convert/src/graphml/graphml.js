// GraphML → DDN. GraphML is the XML exchange format for graphs (yEd, Gephi, NetworkX, igraph, Cytoscape, Neo4j tools and others
// write it). A graph becomes a generic DDN diagram (ddn@1): every node is a box, a directed edge a dependency arrow and an
// undirected edge a plain association line; nested graphs (yEd groups) are groups; a node's data keys are its data table.
// Where the file records shape geometry (yEd's yFiles extension), the positions are kept as pinned.
import { Names, Notes, Writer, q } from '../common.js';
import { attr, kid, kids, parseXml, textOf } from '../bpmn/xml.js';
const PROFILE = 'ddn@1';
const MAX_ROWS = 40, MAX_TEXT = 2000;
const LABEL_KEYS = new Set(['label', 'name', 'title', 'text']);
const NODE_GRAPHICS = new Set(['ShapeNode', 'GenericNode', 'ImageNode', 'SVGNode', 'TableNode', 'GroupNode']);
const EDGE_GRAPHICS = new Set(['PolyLineEdge', 'ArcEdge', 'QuadCurveEdge', 'SplineEdge', 'GenericEdge', 'BezierEdge']);
const num = (value) => { const n = value === undefined ? NaN : Number(value); return Number.isFinite(n) ? n : undefined; };
const clip = (value) => value.length > MAX_TEXT ? value.slice(0, MAX_TEXT) : value;
const clean = (value) => clip((value ?? '').replace(/\s+/g, ' ').trim());
const kindOf = (type, value) => /^(int|long|float|double)$/.test(type) && value !== '' && Number.isFinite(Number(value)) ? 'number' : type === 'boolean' && /^(true|false)$/i.test(value) ? 'boolean' : 'string';
/** Convert one graph of a GraphML file to DDN. Never throws. */
export function fromGraphMl(source, options = {}) {
    const notes = new Notes();
    const empty = (message) => ({ ddn: '', diagram: 'graphml', report: [...notes.list, { line: 0, kind: 'unsupported', message }] });
    try {
        const text = String(source ?? '');
        if (!text.trim())
            return empty('No GraphML found');
        const xml = parseXml(text);
        for (const p of xml.problems)
            notes.unsupported(p.line, p.message);
        const root = xml.root;
        if (!root || root.local !== 'graphml')
            return empty(root ? `The file is "${root.name}", not GraphML (<graphml>)` : 'No GraphML found');
        return convert(root, options, notes);
    }
    catch (error) {
        return empty('The file could not be read: ' + (error instanceof Error ? error.message : String(error)));
    }
}
function convert(root, options, notes) {
    const once = new Set();
    const report = (kind, key, line, message) => { if (once.has(key))
        return; once.add(key); notes[kind](line, message); };
    // ---- keys
    const keys = new Map();
    for (const k of kids(root, 'key')) {
        const id = attr(k, 'id');
        if (!id) {
            notes.unsupported(k.line, 'A <key> without an id is ignored');
            continue;
        }
        const def = kid(k, 'default');
        const yfiles = /yfiles|yworks/i.test(attr(k, 'yfiles.type') ?? '') || /yfiles|yworks/i.test(Object.values(k.attrs).join(' '));
        keys.set(id, { id, for: attr(k, 'for') ?? 'all', name: attr(k, 'attr.name') ?? id, type: attr(k, 'attr.type') ?? 'string', ...(def ? { default: textOf(def) } : {}), ...(yfiles ? { yfiles: true } : {}), line: k.line });
    }
    const graphs = kids(root, 'graph');
    if (!graphs.length)
        return { ddn: '', diagram: 'graphml', report: [...notes.list, { line: root.line, kind: 'unsupported', message: 'The file has no <graph>' }] };
    const wanted = options.graph ?? 1;
    const index = typeof wanted === 'number' ? wanted - 1 : /^\d+$/.test(wanted) ? Number(wanted) - 1 : graphs.findIndex(g => attr(g, 'id') === wanted);
    const top = graphs[index];
    if (!top)
        return { ddn: '', diagram: 'graphml', report: [...notes.list, { line: root.line, kind: 'unsupported', message: `The file has ${graphs.length} graph${graphs.length === 1 ? '' : 's'}; there is no graph ${String(wanted)}` }] };
    graphs.forEach((g, i) => { if (g !== top)
        notes.unsupported(g.line, `Graph ${i + 1}${attr(g, 'id') ? ` ("${attr(g, 'id')}")` : ''} is not converted: one graph is converted at a time (this one is graph ${index + 1})`); });
    // ---- reading
    const nodes = new Map(), edges = [], groups = [];
    let order = 0, positioned = 0;
    const dataOf = (el) => {
        const values = new Map();
        let graphics;
        for (const d of kids(el, 'data')) {
            const key = keys.get(attr(d, 'key') ?? '');
            const inner = d.children.find(c => c.local !== 'data');
            if (inner && (NODE_GRAPHICS.has(inner.local) || EDGE_GRAPHICS.has(inner.local) || inner.local === 'ProxyAutoBoundsNode' || /^(Realizers|ShapeNode|GroupNode)$/.test(inner.local))) {
                graphics = inner;
                continue;
            }
            if (inner) {
                report('dropped', 'data:' + inner.local, d.line, `Data of kind <${inner.name}> is not carried`);
                continue;
            }
            const name = key?.name ?? attr(d, 'key') ?? 'data';
            if (key?.yfiles)
                continue;
            values.set(name, d.text.trim());
        }
        // Values from <key><default> for keys the element does not set.
        return { values, ...(graphics ? { graphics } : {}) };
    };
    const defaultsFor = (scope, values) => {
        for (const k of keys.values())
            if ((k.for === scope || k.for === 'all') && k.default !== undefined && !k.yfiles && !values.has(k.name))
                values.set(k.name, k.default);
    };
    const typeOf = (name) => [...keys.values()].find(k => k.name === name)?.type ?? 'string';
    const readBounds = (graphics) => {
        if (!graphics)
            return undefined;
        // GroupNode inside ProxyAutoBoundsNode/Realizers: take the first realizer that has a geometry.
        const find = (n) => kid(n, 'Geometry') ? kid(n, 'Geometry') : n.children.map(find).find(Boolean);
        const g = find(graphics);
        if (!g)
            return undefined;
        const x = num(attr(g, 'x')), y = num(attr(g, 'y')), width = num(attr(g, 'width')), height = num(attr(g, 'height'));
        return x !== undefined && y !== undefined && width !== undefined && height !== undefined && width > 0 && height > 0 ? { x, y, width, height } : undefined;
    };
    const labelOf = (graphics, edge) => {
        if (!graphics)
            return undefined;
        const find = (n) => [...kids(n, edge ? 'EdgeLabel' : 'NodeLabel'), ...n.children.flatMap(c => c.local === 'NodeLabel' || c.local === 'EdgeLabel' ? [] : find(c))];
        const labels = find(graphics).map(l => clean(textOf(l))).filter(Boolean);
        return labels[0] ? labels.slice(0, 1)[0] : undefined;
    };
    const readGraph = (g, parent, defaultDirected, ownerNode) => {
        const graph = { id: attr(g, 'id') ?? `graph${g.line}`, line: g.line, nodes: [], ...(parent ? { parent } : {}), ...(ownerNode ? { node: ownerNode } : {}) };
        // GraphML requires edgedefault; a nested graph without one takes its parent's, and a file with none anywhere is undirected.
        const edgedefault = attr(g, 'edgedefault'), directed = edgedefault === 'directed' || (edgedefault === undefined && defaultDirected);
        const own = dataOf(g);
        const title = own.values.get('label') ?? own.values.get('name') ?? own.values.get('title');
        if (!parent && title)
            graph.label = clean(title);
        if (g.children.some(c => c.local === 'desc'))
            report('dropped', 'desc', g.line, 'Descriptions (<desc>) are not carried');
        for (const el of g.children) {
            if (el.local === 'node') {
                const id = attr(el, 'id');
                if (!id) {
                    notes.unsupported(el.line, 'A <node> without an id is ignored');
                    continue;
                }
                if (nodes.has(id)) {
                    notes.unsupported(el.line, `Node "${id}" is defined twice; the later definition is ignored`);
                    continue;
                }
                const { values, graphics } = dataOf(el);
                defaultsFor('node', values);
                const node = { id, line: el.line, order: order++, rows: [], ...(parent ? { parent } : {}) };
                const bounds = readBounds(graphics);
                if (bounds) {
                    node.bounds = bounds;
                    positioned++;
                }
                const gl = labelOf(graphics, false);
                const shape = graphics ? attr(kid(graphics, 'Shape') ?? graphics, 'type') : undefined;
                if (shape)
                    node.shape = shape;
                let label = gl;
                for (const [name, value] of values) {
                    if (!label && LABEL_KEYS.has(name.toLowerCase()) && value) {
                        label = clean(value);
                        continue;
                    }
                    if (LABEL_KEYS.has(name.toLowerCase()) && label && clean(value) === label)
                        continue;
                    node.rows.push([name, kindOf(typeOf(name), value.trim()), clean(value)]);
                }
                if (label)
                    node.label = label;
                if (el.children.some(c => c.local === 'port'))
                    report('dropped', 'port', el.line, 'Ports are not carried; an edge that names a port is drawn between the nodes');
                if (el.children.some(c => c.local === 'desc'))
                    report('dropped', 'desc', el.line, 'Descriptions (<desc>) are not carried');
                if (el.children.some(c => c.local === 'locator'))
                    report('dropped', 'locator', el.line, 'Locators (links to other documents) are not carried');
                nodes.set(id, node);
                const nested = kid(el, 'graph');
                if (nested) {
                    // A node that holds a graph is a group (a yEd folder or group): drawn as a region, not as a box.
                    const group = readGraph(nested, graph, directed, node);
                    group.id = id;
                    group.label = node.label ?? id;
                    if (bounds)
                        group.bounds = bounds;
                    node.group = group;
                    groups.push(group);
                }
                else
                    graph.nodes.push(node);
            }
            else if (el.local === 'edge') {
                const from = attr(el, 'source'), to = attr(el, 'target');
                if (!from || !to) {
                    notes.unsupported(el.line, 'An <edge> needs a source and a target; it is ignored');
                    continue;
                }
                const { values, graphics } = dataOf(el);
                defaultsFor('edge', values);
                const dirAttr = attr(el, 'directed');
                const edge = { from, to, line: el.line, directed: dirAttr === 'true' ? true : dirAttr === 'false' ? false : directed, ...(attr(el, 'id') ? { id: attr(el, 'id') } : {}) };
                const arrows = graphics ? kid(graphics, 'Arrows') : undefined;
                if (arrows) {
                    const on = (v) => !!v && v !== 'none';
                    edge.arrows = { source: on(attr(arrows, 'source')), target: on(attr(arrows, 'target')) };
                }
                let label = labelOf(graphics, true);
                const rest = [];
                for (const [name, value] of values) {
                    if (!label && LABEL_KEYS.has(name.toLowerCase()) && value) {
                        label = clean(value);
                        continue;
                    }
                    if (value !== '')
                        rest.push(`${name}: ${clean(value)}`);
                }
                if (label)
                    edge.label = label;
                if (rest.length)
                    edge.description = rest.join('; ');
                if (attr(el, 'sourceport') || attr(el, 'targetport'))
                    report('dropped', 'port', el.line, 'Ports are not carried; an edge that names a port is drawn between the nodes');
                if (graphics && kid(graphics, 'Path'))
                    report('approximated', 'bends', el.line, 'Edge routes (bends and anchors) are not carried; DDN routes connections itself');
                edges.push(edge);
            }
            else if (el.local === 'hyperedge')
                notes.unsupported(el.line, 'Hyperedges (an edge between more than two nodes) are not supported; it is left out');
            else if (!['data', 'desc', 'locator'].includes(el.local))
                notes.unsupported(el.line, `<${el.name}> is not understood; it is ignored`);
        }
        return graph;
    };
    const rootGraph = readGraph(top, undefined, false, undefined);
    // ---- checks
    const shown = new Map([...nodes].filter(([, n]) => !n.group));
    const good = [];
    for (const e of edges) {
        const a = nodes.get(e.from), b = nodes.get(e.to);
        if (!a || !b) {
            notes.unsupported(e.line, `Edge ${e.from} to ${e.to}: ${!a ? e.from : e.to} is not a node of the graph; it is left out`);
            continue;
        }
        if (a.group || b.group) {
            notes.unsupported(e.line, `Edge ${e.from} to ${e.to} ends at a group, which DDN cannot connect to; it is left out`);
            continue;
        }
        if (a === b) {
            notes.unsupported(e.line, `Edge ${e.from} to itself cannot be drawn in DDN; it is left out`);
            continue;
        }
        good.push(e);
    }
    if (!shown.size)
        return { ddn: '', diagram: 'graphml', report: [...notes.list, { line: top.line, kind: 'unsupported', message: 'The graph has no nodes that can be drawn' }] };
    // ---- writing
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(rootGraph.label ?? attr(top, 'id') ?? 'Graph');
    const ids = new Map([...shown.values()].sort((x, y) => x.order - y.order).map(n => [n.id, names.name(n.id)]));
    const display = (n) => n.label ?? n.id;
    const regionId = new Map(), usedRegions = [];
    const hasMembers = (g) => g.nodes.length > 0 || groups.some(c => c.parent === g && hasMembers(c));
    for (const g of groups)
        if (hasMembers(g)) {
            regionId.set(g, names.fresh((g.label ?? g.id) + ' group'));
            usedRegions.push(g);
        }
        else
            notes.dropped(g.line, `Group "${g.label ?? g.id}" has no nodes; it is not drawn`);
    const useBounds = positioned > 0;
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    const inRegion = new Set(usedRegions.flatMap(g => g.nodes.map(n => n.id)));
    if (useBounds || usedRegions.length) {
        out.line(1, 'with');
        if (useBounds)
            out.block(2, { layout: { algorithm: 'manual', routing: 'orthogonal' } });
        if (usedRegions.length)
            out.block(2, {
                regions: usedRegions.map(g => ({
                    id: regionId.get(g), name: g.label ?? g.id,
                    ...(g.parent && regionId.has(g.parent) ? { parent: regionId.get(g.parent) } : {}),
                    ...(useBounds && g.bounds ? { bounds: { x: g.bounds.x, y: g.bounds.y, width: g.bounds.width, height: g.bounds.height } } : {}),
                    ...(g.nodes.length ? { members: g.nodes.map(n => ({ id: ids.get(n.id) })) } : {}),
                })),
            });
        if (groups.some(g => g.parent && g.parent !== rootGraph && !regionId.has(g.parent)))
            report('approximated', 'nested', top.line, 'A group inside a group that has nothing else in it is drawn on its own');
    }
    let rowsCut = 0, shapeLine = 0, enlarged = 0;
    for (const n of [...shown.values()].sort((x, y) => x.order - y.order)) {
        const name = ids.get(n.id);
        out.line(1, `element ${q(name)} as object` + (display(n) !== name ? ' : ' + q(display(n)) : ''));
        const body = {};
        if (inRegion.has(n.id))
            body.id = name;
        if (useBounds && n.bounds) {
            // DDN's box needs room for its label and badges: a pinned box that is smaller is enlarged around the same centre.
            const b = n.bounds, width = Math.max(b.width, 150, Math.ceil(display(n).length * 9) + 60), height = Math.max(b.height, 60);
            if (width > b.width || height > b.height)
                enlarged = enlarged || n.line;
            Object.assign(body, { position: { x: Math.round((b.x - (width - b.width) / 2) * 100) / 100, y: Math.round((b.y - (height - b.height) / 2) * 100) / 100 }, size: { width, height }, pinned: true });
        }
        const hasBody = Object.keys(body).length > 0, rows = n.rows.slice(0, MAX_ROWS);
        if (n.rows.length > MAX_ROWS)
            rowsCut = rowsCut || n.line;
        if (n.shape && !['rectangle', 'roundrectangle'].includes(n.shape))
            shapeLine = shapeLine || n.line;
        // The data table is a direct part of the element (as in the JSON converter), not of its `with` block.
        if (rows.length) {
            out.line(2, 'data').line(3, 'key.type.value');
            for (const [k, t, v] of rows)
                out.line(3, [q(k), t, q(v)].join('.'));
        }
        if (hasBody) {
            out.line(2, 'with');
            out.block(3, body);
        }
    }
    const relation = new Set();
    for (const e of good) {
        const arrowsKnown = e.arrows !== undefined;
        const arrowTo = arrowsKnown ? e.arrows.target : e.directed, arrowFrom = arrowsKnown ? e.arrows.source : false;
        const a = ids.get(e.from), b = ids.get(e.to);
        const text = e.label ? ' : ' + q(e.label) : '';
        const write = (x, y, kind) => {
            out.line(1, `connect ${q(x)} to ${q(y)} as ${kind}${text}`);
            if (e.description)
                out.line(2, 'with').block(3, { description: e.description });
            if (!relation.has(kind)) {
                relation.add(kind);
                notes.approximated(e.line, kind === 'depends' ? 'A GraphML edge carries no meaning beyond its direction, so a directed edge is drawn as a dependency arrow (source depends on target)' : 'A GraphML edge carries no meaning, so an undirected edge is drawn as an "associated" line without arrowheads');
            }
        };
        if (arrowTo && arrowFrom) {
            notes.approximated(e.line, `${e.from} <-> ${e.to}: arrowheads at both ends are drawn as two arrows, one each way`);
            write(a, b, 'depends');
            write(b, a, 'depends');
        }
        else if (arrowTo)
            write(a, b, 'depends');
        else if (arrowFrom) {
            notes.approximated(e.line, `${e.from} -> ${e.to} has its arrowhead at the source end; it is drawn from ${e.to} to ${e.from}`);
            write(b, a, 'depends');
        }
        else
            write(a, b, 'assoc');
    }
    if (enlarged)
        notes.approximated(enlarged, 'Boxes smaller than DDN\'s box needs for a label are enlarged around the same centre');
    if (rowsCut)
        notes.approximated(rowsCut, `Only the first ${MAX_ROWS} data values of a node are written to its table`);
    if (shapeLine)
        report('approximated', 'shape', shapeLine, 'Node shapes (ellipse, diamond, …) are drawn as plain boxes; in a generic diagram a shape is only drawing');
    if (useBounds) {
        const missing = [...shown.values()].filter(n => !n.bounds);
        if (missing.length)
            notes.approximated(missing[0].line, `${missing.length} node${missing.length === 1 ? ' has' : 's have'} no position in the file; DDN places ${missing.length === 1 ? 'it' : 'them'} itself while the others keep their pinned positions`);
    }
    if ([...keys.values()].some(k => k.yfiles) || nodes.size && [...nodes.values()].some(n => n.bounds))
        report('dropped', 'style', top.line, 'Colours, fonts, line styles and other drawing styles are not carried (DDN styles by diagram type and your own settings)');
    return { ddn: out.toString(), diagram: 'graphml', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=graphml.js.map