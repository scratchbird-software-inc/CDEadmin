// draw.io (diagrams.net) → SBN. A page of a draw.io file becomes a generic SBN diagram (sbn@1): every shape is a box, a connector
// with an arrowhead a dependency arrow and one without a plain association line; containers and swimlanes are groups (regions)
// and their shapes are the members. Positions and sizes are kept as pinned (draw.io coordinates are absolute for top-level shapes
// and relative to the container inside one; they are made absolute here). Styling (colours, fonts, shapes) is not carried.
// Pages may be stored compressed (base64 of raw DEFLATE of the URL-encoded XML): that is read here, with a size cap.
import { Names, Notes, Writer, q } from '../common.js';
import { attr, kid, kids, parseXml } from '../bpmn/xml.js';
import { decodeBase64, inflateRaw } from './inflate.js';
const PROFILE = 'sbn@1';
const MAX_CELLS = 5000, MAX_ROWS = 40, MAX_COLS = 12, MAX_TEXT = 2000, MAX_DEPTH = 60, MAX_BASE64 = 30_000_000;
const PLAIN_SHAPES = new Set(['', 'rectangle', 'rect', 'label', 'swimlane', 'group', 'table', 'tablerow', 'partialrectangle', 'process', 'container']);
const WRAPPER_ATTRS = new Set(['label', 'id', 'placeholders', 'link', 'tooltip', 'value']);
// Style keys that carry structure and are read; every other key is drawing style.
const READ_KEYS = new Set(['shape', 'html', 'swimlane', 'container', 'group', 'startarrow', 'endarrow', 'image', 'collapsed', 'childlayout', 'startsize', 'horizontal']);
const ROUTE_KEYS = /^(edgestyle|curved|jettysize|orthogonalloop|entryx|entryy|exitx|exity|entrydx|entrydy|exitdx|exitdy|entryperimeter|exitperimeter|waypoints|elbow|noedgestyle|segment)$/;
const num = (value) => { const n = value === undefined || value.trim() === '' ? NaN : Number(value); return Number.isFinite(n) ? n : undefined; };
const clip = (value) => value.length > MAX_TEXT ? value.slice(0, MAX_TEXT) : value;
const round = (n) => Math.round(n * 100) / 100;
const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', ndash: '–', mdash: '—', hellip: '…', copy: '©', reg: '®', trade: '™', rarr: '→', larr: '←', laquo: '«', raquo: '»', bull: '•', middot: '·', euro: '€', deg: '°' };
const htmlDecode = (text) => text.replace(/&(#x[0-9A-Fa-f]+|#[0-9]+|[A-Za-z][A-Za-z0-9]*);/g, (whole, body) => {
    if (body[0] === '#') {
        const code = body[1] === 'x' || body[1] === 'X' ? parseInt(body.slice(2), 16) : parseInt(body.slice(1), 10);
        return Number.isFinite(code) && code > 0 && code <= 0x10ffff && !(code >= 0xd800 && code <= 0xdfff) ? String.fromCodePoint(code) : whole;
    }
    return Object.hasOwn(ENTITIES, body) ? ENTITIES[body] : whole;
});
/** Plain text of a label: for an HTML label, tags go (block tags and line breaks become a space), entities are decoded. */
function flatten(raw, html) {
    if (!html)
        return { text: clip(raw.replace(/\s+/g, ' ').trim()), rich: false };
    const noBlocks = raw.replace(/<(style|script)\b[\s\S]*?<\/\1\s*>/gi, ' ');
    const rich = /<\/?[A-Za-z][^>]*>/.test(noBlocks);
    const stripped = noBlocks.replace(/<\/?(br|div|p|li|ul|ol|tr|td|th|table|tbody|h[1-6]|blockquote|pre|hr)\b[^>]*>/gi, ' ').replace(/<\/?[A-Za-z!][^>]*>/g, '');
    return { text: clip(htmlDecode(stripped).replace(/\s+/g, ' ').trim()), rich };
}
function parseStyle(style) {
    const map = new Map();
    let lead = '';
    for (const part of (style ?? '').split(';')) {
        const p = part.trim();
        if (!p)
            continue;
        const eq = p.indexOf('=');
        if (eq < 0) {
            map.set(p.toLowerCase(), '');
            if (!lead)
                lead = p.toLowerCase();
        }
        else
            map.set(p.slice(0, eq).trim().toLowerCase(), p.slice(eq + 1).trim());
    }
    return { map, lead };
}
const bad = (message) => ({ sbn: '', diagram: 'drawio', report: [{ line: 0, kind: 'unsupported', message }] });
/** Convert one page of a draw.io file to SBN. Never throws. */
export function fromDrawio(source, options = {}) {
    const notes = new Notes();
    const empty = (message, line = 0) => ({ sbn: '', diagram: 'drawio', report: [...notes.list, { line, kind: 'unsupported', message }] });
    try {
        const text = String(source ?? '');
        if (!text.trim())
            return bad('No draw.io diagram found');
        const xml = parseXml(text);
        for (const p of xml.problems)
            notes.unsupported(p.line, p.message);
        const root = xml.root;
        if (!root)
            return empty('No draw.io diagram found');
        let pages;
        if (root.local === 'mxfile') {
            pages = kids(root, 'diagram').map((d, i) => ({ name: attr(d, 'name') ?? `Page-${i + 1}`, id: attr(d, 'id') ?? '', node: d, compressed: false }));
            if (!pages.length) {
                const inline = kid(root, 'mxGraphModel');
                if (inline)
                    pages = [{ name: 'Page-1', id: '', node: root, compressed: false }];
            }
            if (!pages.length)
                return empty('The file has no <diagram> page', root.line);
        }
        else if (root.local === 'mxGraphModel')
            pages = [{ name: 'Page-1', id: '', node: root, compressed: false }];
        else
            return empty(`The file is "${root.name}", not draw.io (<mxfile> or <mxGraphModel>)`, root.line);
        const wanted = options.diagram ?? 1;
        let index = typeof wanted === 'number' ? wanted - 1 : pages.findIndex(p => p.name === wanted || p.id === wanted);
        if (typeof wanted === 'string' && index < 0 && /^\d+$/.test(wanted))
            index = Number(wanted) - 1;
        const page = pages[index];
        if (!page)
            return empty(`The file has ${pages.length} page${pages.length === 1 ? '' : 's'}; there is no page ${String(wanted)}`, root.line);
        pages.forEach((p, i) => { if (p !== page)
            notes.unsupported(p.node.line, `Page ${i + 1} ("${p.name}") is not converted: one page is converted at a time (this one is page ${index + 1})`); });
        const model = modelOf(page, notes);
        if (!model)
            return empty(`Page ${index + 1} ("${page.name}") has no drawing that could be read`, page.node.line);
        return convert(model.root, model.fixedLine, page.name, notes);
    }
    catch (error) {
        return empty('The file could not be read: ' + (error instanceof Error ? error.message : String(error)));
    }
}
/** The <mxGraphModel> of a page: inline, or unpacked from its compressed text. `fixedLine` is set when lines would mean nothing. */
function modelOf(page, notes) {
    const direct = page.node.local === 'mxGraphModel' ? page.node : kid(page.node, 'mxGraphModel');
    if (direct)
        return { root: direct };
    const payload = page.node.text.replace(/\s+/g, '');
    if (!payload)
        return undefined;
    const line = page.node.line;
    let xmlText;
    if (page.node.text.trim().startsWith('<'))
        xmlText = page.node.text;
    else {
        if (payload.length > MAX_BASE64) {
            notes.unsupported(line, 'The compressed page is too large to read');
            return undefined;
        }
        const raw = decodeBase64(payload);
        if (!raw) {
            notes.unsupported(line, 'The page is compressed text that is not valid base64; it is not read');
            return undefined;
        }
        const inflated = inflateRaw(raw);
        if (inflated.error) {
            notes.unsupported(line, `The compressed page could not be read: ${inflated.error}`);
            return undefined;
        }
        let latin = '';
        for (let k = 0; k < inflated.bytes.length; k += 8192)
            latin += String.fromCharCode(...inflated.bytes.subarray(k, k + 8192));
        try {
            xmlText = decodeURIComponent(latin);
        }
        catch {
            if (latin.trimStart().startsWith('<'))
                xmlText = latin;
            else {
                notes.unsupported(line, 'The compressed page is not URL-encoded XML; it is not read');
                return undefined;
            }
        }
    }
    const inner = parseXml(xmlText);
    for (const p of inner.problems)
        notes.unsupported(line, `In the compressed page: ${p.message}`);
    const r = inner.root;
    if (!r || r.local !== 'mxGraphModel') {
        notes.unsupported(line, 'The compressed page does not hold an <mxGraphModel>');
        return undefined;
    }
    return { root: r, fixedLine: line };
}
function convert(model, fixedLine, pageName, notes) {
    const once = new Set();
    const lineOf = (n) => fixedLine ?? n.line;
    const report = (kind, key, line, message) => { if (once.has(key))
        return; once.add(key); notes[kind](line, message); };
    const none = (message) => ({ sbn: '', diagram: 'drawio', report: [...notes.list, { line: lineOf(model), kind: 'unsupported', message }] });
    // ---- reading the cells
    const rootEl = kid(model, 'root');
    if (!rootEl)
        return none('The drawing has no <root>');
    const cells = new Map(), list = [];
    let order = 0, rich = 0, richLine = 0;
    const readCell = (wrapper, el) => {
        const holder = wrapper ?? el;
        const id = attr(holder, 'id') ?? attr(el, 'id');
        if (!id) {
            notes.unsupported(lineOf(holder), 'A cell without an id is ignored');
            return;
        }
        if (cells.has(id)) {
            notes.unsupported(lineOf(holder), `Cell "${id}" is defined twice; the later definition is ignored`);
            return;
        }
        if (list.length >= MAX_CELLS) {
            report('unsupported', 'cap', lineOf(holder), `The page has more than ${MAX_CELLS} cells; only the first ${MAX_CELLS} are converted`);
            return;
        }
        const { map, lead } = parseStyle(attr(el, 'style'));
        const html = map.get('html') === '1';
        const props = Object.create(null);
        let rawLabel = wrapper ? (attr(wrapper, 'label') ?? attr(wrapper, 'value') ?? '') : (attr(el, 'value') ?? '');
        const rows = [];
        if (wrapper)
            for (const [k, v] of Object.entries(wrapper.attrs)) {
                if (!WRAPPER_ATTRS.has(k)) {
                    props[k] = v;
                    if (v.trim() !== '')
                        rows.push([k, clip(v.replace(/\s+/g, ' ').trim())]);
                }
            }
        const placeholders = !!wrapper && attr(wrapper, 'placeholders') === '1';
        if (placeholders)
            rawLabel = rawLabel.replace(/%([^%\s]+)%/g, (whole, key) => key === 'id' ? id : Object.hasOwn(props, key) ? props[key] : whole);
        const flat = flatten(rawLabel, html || (wrapper !== undefined && /<\/?[a-z][^>]*>/i.test(rawLabel) && map.get('html') !== '0'));
        if (flat.rich) {
            rich++;
            richLine = richLine || lineOf(holder);
        }
        const g = kid(el, 'mxGeometry');
        let geo;
        if (g) {
            const arr = kids(g, 'Array').find(a => attr(a, 'as') === 'points');
            geo = { x: num(attr(g, 'x')) ?? 0, y: num(attr(g, 'y')) ?? 0, width: num(attr(g, 'width')) ?? 0, height: num(attr(g, 'height')) ?? 0, bends: !!arr && arr.children.length > 0 };
        }
        const cell = {
            id, line: lineOf(holder), order: order++, label: flat.text, html, style: map, lead, parent: attr(el, 'parent'), vertex: attr(el, 'vertex') === '1', edge: attr(el, 'edge') === '1',
            source: attr(el, 'source') || undefined, target: attr(el, 'target') || undefined, hidden: attr(el, 'visible') === '0' || attr(holder, 'visible') === '0',
            collapsed: attr(el, 'collapsed') === '1', geo, rows, links: !!wrapper && (!!attr(wrapper, 'link') || !!attr(wrapper, 'tooltip')), placeholders,
        };
        cells.set(id, cell);
        list.push(cell);
    };
    for (const el of rootEl.children) {
        if (el.local === 'mxCell')
            readCell(undefined, el);
        else if (el.local === 'object' || el.local === 'UserObject' || el.local === 'Object') {
            const inner = kid(el, 'mxCell');
            if (inner)
                readCell(el, inner);
            else
                notes.unsupported(lineOf(el), `<${el.name}> has no <mxCell>; it is ignored`);
        }
    }
    if (!list.length)
        return none('The drawing has no cells');
    if (rich)
        notes.approximated(richLine, 'Rich text (bold, line breaks, colours) in labels is flattened to plain text on one line');
    // ---- layers, hidden cells, parents
    const rootCell = list.find(c => !c.parent) ?? cells.get('0');
    const rootId = rootCell?.id ?? '0';
    const layers = new Map(list.filter(c => c.parent === rootId && !c.vertex && !c.edge && c !== rootCell).map(c => [c.id, c]));
    if ([...layers.values()].filter(l => !l.hidden).length > 1)
        report('approximated', 'layers', [...layers.values()][1].line, 'Layers are not carried; the shapes of all visible layers are drawn together');
    let hiddenCount = 0, hiddenLine = 0;
    const hiddenLayers = [];
    const chains = new Map();
    const chainOf = (cell) => {
        const known = chains.get(cell);
        if (known)
            return known;
        const up = [], seen = new Set([cell.id]);
        let hidden = cell.hidden, at = cell, orphan = false;
        for (let depth = 0;; depth++) {
            const pid = at.parent;
            if (pid === undefined || pid === rootId)
                break;
            const layer = layers.get(pid);
            if (layer) {
                if (layer.hidden) {
                    hidden = true;
                    if (!hiddenLayers.includes(layer.label || layer.id))
                        hiddenLayers.push(layer.label || layer.id);
                }
                break;
            }
            const p = cells.get(pid);
            if (!p || seen.has(pid) || depth > MAX_DEPTH) {
                if (!p)
                    report('approximated', 'orphan', cell.line, `Cell "${cell.id}" names a parent that does not exist; it is drawn at the top level`);
                else
                    report('unsupported', 'cycle', cell.line, `Cell "${cell.id}" has a parent that leads back to itself or is nested too deep; it is drawn at the top level`);
                orphan = true;
                break;
            }
            seen.add(pid);
            up.push(p);
            if (p.hidden)
                hidden = true;
            at = p;
        }
        const result = { up: orphan ? [] : up, hidden };
        chains.set(cell, result);
        return result;
    };
    const body = list.filter(c => c !== rootCell && !layers.has(c.id) && (c.vertex || c.edge));
    for (const c of list)
        if (c !== rootCell && !layers.has(c.id) && !c.vertex && !c.edge)
            report('dropped', 'plain-cell', c.line, `Cell "${c.id}" is neither a shape nor a connector; it is ignored`);
    const visible = body.filter(c => { if (chainOf(c).hidden) {
        hiddenCount++;
        hiddenLine = hiddenLine || c.line;
        return false;
    } return true; });
    const visibleSet = new Set(visible);
    if (hiddenCount)
        notes.dropped(hiddenLine, `${hiddenCount} hidden shape${hiddenCount === 1 ? '' : 's'} or connector${hiddenCount === 1 ? '' : 's'}${hiddenLayers.length ? ` (layer${hiddenLayers.length === 1 ? '' : 's'} ${hiddenLayers.map(n => `"${n}"`).join(', ')} hidden)` : ''} are not drawn`);
    // ---- shapes, containers, edges
    const isRow = (c) => c.style.get('shape') === 'tableRow' || c.lead === 'tablerow';
    const isEdgeLabel = (c) => c.vertex && !c.edge && c.parent !== undefined && cells.get(c.parent)?.edge === true;
    const edgeCells = visible.filter(c => c.edge);
    const vertices = visible.filter(c => c.vertex && !c.edge && !isEdgeLabel(c));
    const labelsOf = new Map();
    for (const c of visible)
        if (isEdgeLabel(c))
            labelsOf.set(c.parent, [...(labelsOf.get(c.parent) ?? []), c]);
    const children = new Map();
    for (const c of vertices) {
        const p = chainOf(c).up[0];
        if (p && p.vertex && !p.edge && visibleSet.has(p))
            children.set(p.id, [...(children.get(p.id) ?? []), c]);
    }
    // A table (shape=table, or a container of table rows) is ONE box whose rows are an SBN data table; its rows and cells are not drawn.
    const isTable = (c) => (children.get(c.id) ?? []).some(isRow);
    const tableOf = (c) => chainOf(c).up.find(a => a.vertex && isTable(a));
    const drawnKids = (c) => isTable(c) ? [] : (children.get(c.id) ?? []);
    const tables = vertices.filter(isTable);
    if (tables.length)
        report('approximated', 'table', tables[0].line, 'Tables are drawn as one box with a data table (a header line of column names, then one line per row); merged cells, row heights and cell styling are not carried');
    const tableData = new Map();
    for (const t of tables) {
        const rows = (children.get(t.id) ?? []).filter(isRow).map(r => ({ row: r, cells: (children.get(r.id) ?? []).slice().sort((x, y) => (x.geo?.x ?? 0) - (y.geo?.x ?? 0)) }));
        const bold = (c) => ((num(c.style.get('fontstyle')) ?? 0) & 1) === 1;
        let cols = Math.max(1, ...rows.map(r => r.cells.length));
        if (cols > MAX_COLS) {
            report('approximated', 'table-cut', t.line, `Only the first ${MAX_ROWS} rows and ${MAX_COLS} columns of a table are written`);
            cols = MAX_COLS;
        }
        const grid = rows.map(r => Array.from({ length: cols }, (_, i) => r.cells[i]?.label ?? ''));
        let header;
        const first = rows[0];
        if (!t.label && first && first.cells.length && (bold(first.row) || first.cells.every(bold)) && grid[0].some(Boolean)) {
            const used = new Set();
            header = grid.shift().map((h, i) => { let n = h.replace(/[^A-Za-z0-9_]+/g, '_').replace(/^_+|_+$/g, '') || `column${i + 1}`, k = 2; const base = n; while (used.has(n.toLowerCase()))
                n = `${base}_${k++}`; used.add(n.toLowerCase()); return n; });
        }
        const body = grid.filter(r => r.some(Boolean));
        if (body.length > MAX_ROWS)
            report('approximated', 'table-cut', t.line, `Only the first ${MAX_ROWS} rows and ${MAX_COLS} columns of a table are written`);
        tableData.set(t.id, { header: header ?? Array.from({ length: cols }, (_, i) => `column${i + 1}`), rows: body.slice(0, MAX_ROWS) });
        if (t.rows.length)
            report('dropped', 'table-props', t.line, 'Custom properties of a table shape are not carried');
    }
    const boxes = [], groups = [], groupOf = new Map();
    const drawn = vertices.filter(c => !tableOf(c));
    for (const c of drawn)
        (drawnKids(c).length ? groups : boxes).push(c);
    const isGroup = new Set(groups.map(g => g.id));
    for (const c of drawn) {
        let owner;
        for (const a of chainOf(c).up)
            if (isGroup.has(a.id)) {
                owner = a;
                break;
            }
        groupOf.set(c.id, owner);
    }
    const vertical = groups.find(g => g.style.get('horizontal') === '0');
    if (vertical)
        report('approximated', 'vertical', vertical.line, 'Vertical swimlane headers (horizontal=0) are not carried; a group\'s name is its title at the top');
    if (groups.some(g => g.collapsed))
        report('approximated', 'collapsed', groups.find(g => g.collapsed).line, 'Collapsed containers are drawn as ordinary groups with their contents shown');
    // absolute geometry: a shape inside a container is relative to the container's top-left
    const absolute = (c) => {
        if (!c.geo)
            return undefined;
        let x = c.geo.x, y = c.geo.y;
        for (const a of chainOf(c).up)
            if (a.vertex && a.geo) {
                x += a.geo.x;
                y += a.geo.y;
            }
        return { ...c.geo, x, y };
    };
    // ---- style, shapes, images (reported once)
    const shapeNames = new Set();
    let shapeLine = 0;
    const imageNote = { line: 0, data: false, any: false }, styleLine = { v: 0 };
    let textLine = 0;
    for (const c of drawn) {
        const shape = (c.style.get('shape') ?? (c.lead && !c.lead.includes('=') && c.style.get(c.lead) === '' ? c.lead : '')).toLowerCase();
        const image = c.style.get('image') ?? '';
        if (shape.startsWith('image') || image || shape.startsWith('mxgraph') || shape.startsWith('stencil')) {
            imageNote.any = true;
            imageNote.line = imageNote.line || c.line;
            if (/^data:/i.test(image))
                imageNote.data = true;
        }
        else if (shape === 'text' || c.lead === 'text')
            textLine = textLine || c.line;
        else if (!PLAIN_SHAPES.has(shape) && !isGroup.has(c.id)) {
            shapeLine = shapeLine || c.line;
            if (shapeNames.size < 8)
                shapeNames.add(shape);
        }
        for (const k of c.style.keys())
            if (!READ_KEYS.has(k) && k !== c.lead && k !== 'text' && k !== 'swimlane' && k !== 'tablerow')
                styleLine.v = styleLine.v || c.line;
        if (c.links)
            report('dropped', 'links', c.line, 'Links and tooltips of shapes are not carried');
    }
    if (shapeNames.size)
        notes.approximated(shapeLine, `Shapes (${[...shapeNames].join(', ')}) are drawn as plain boxes; in a generic diagram a shape is only drawing`);
    if (imageNote.any)
        notes.approximated(imageNote.line, `Images and stencil shapes are drawn as plain boxes with their label; image data, image links and stencil artwork are not carried${imageNote.data ? ' (embedded image data is never read or written)' : ''}`);
    if (textLine)
        notes.approximated(textLine, 'Text-only shapes are drawn as boxes with the text as the title (SBN has no borderless text)');
    const good = [];
    const shown = new Map(boxes.map(b => [b.id, b]));
    for (const e of edgeCells) {
        for (const k of e.style.keys())
            if (ROUTE_KEYS.test(k))
                report('approximated', 'routes', e.line, 'Edge routes (bends, curves and anchor points) are not carried; SBN routes connections itself');
        if (e.geo?.bends)
            report('approximated', 'routes', e.line, 'Edge routes (bends, curves and anchor points) are not carried; SBN routes connections itself');
        for (const k of e.style.keys())
            if (!READ_KEYS.has(k) && !ROUTE_KEYS.test(k))
                styleLine.v = styleLine.v || e.line;
        if (e.links)
            report('dropped', 'links', e.line, 'Links and tooltips of shapes are not carried');
        if (!e.source || !e.target) {
            notes.unsupported(e.line, `Connector "${e.id}" has an end that is not attached to a shape; it is left out`);
            continue;
        }
        const through = (c) => {
            const t = c && visibleSet.has(c) ? tableOf(c) : undefined;
            if (!t)
                return c;
            report('approximated', 'row-edge', e.line, 'SBN connectors end at the table, not at a row or cell; a connector that ends inside a table is drawn to the table');
            return t;
        };
        const a = through(cells.get(e.source)), b = through(cells.get(e.target));
        const end = (c, id) => !c || !visibleSet.has(c) ? `"${id}" is not a shape that is drawn (missing or hidden)` : isGroup.has(c.id) ? undefined : shown.has(c.id) ? undefined : `"${id}" is ${'not a shape that is drawn'}`;
        const sa = end(a, e.source), sb = end(b, e.target);
        if (a && isGroup.has(a.id) || b && isGroup.has(b.id)) {
            notes.unsupported(e.line, `Connector "${e.id}" ends at a group (container), which SBN cannot connect to; it is left out`);
            continue;
        }
        if (sa || sb) {
            notes.unsupported(e.line, `Connector "${e.id}": ${sa ?? sb}; it is left out`);
            continue;
        }
        if (a === b) {
            notes.unsupported(e.line, `Connector "${e.id}" from a shape to itself cannot be drawn in SBN; it is left out`);
            continue;
        }
        const arrow = (key, def) => { const v = e.style.get(key); return (v === undefined ? def : v) !== 'none' && (v === undefined ? def : v) !== ''; };
        const texts = [e.label, ...(labelsOf.get(e.id) ?? []).map(l => l.label)].filter(Boolean);
        if (texts.length > 1)
            notes.dropped(e.line, `Connector "${e.id}" has ${texts.length} labels; only the first is kept ("${texts.slice(1).join('", "')}" dropped)`);
        for (const l of labelsOf.get(e.id) ?? [])
            for (const k of l.style.keys())
                if (!READ_KEYS.has(k) && k !== 'edgelabel')
                    styleLine.v = styleLine.v || l.line;
        good.push({ cell: e, from: a, to: b, label: texts[0] ?? '', to_arrow: arrow('endarrow', 'classic'), from_arrow: arrow('startarrow', 'none'), description: e.rows.map(([k, v]) => `${k}: ${v}`).join('; ') });
    }
    if (!boxes.length)
        return none('The page has no shapes that can be drawn');
    // ---- writing
    const names = new Names(), out = new Writer();
    const viewName = names.fresh(pageName || 'Diagram');
    const ids = new Map(boxes.map(b => [b.id, names.name(b.id)]));
    const regionId = new Map();
    for (const g of groups)
        regionId.set(g.id, names.fresh((g.label || g.id) + ' group'));
    const boundsOf = new Map();
    let positioned = 0;
    for (const c of [...boxes, ...groups]) {
        const g = absolute(c);
        if (g) {
            boundsOf.set(c.id, g);
            if (!isGroup.has(c.id))
                positioned++;
        }
    }
    const groupBounds = (g) => { const b = boundsOf.get(g.id); return b && b.width > 0 && b.height > 0 ? b : undefined; };
    const useBounds = positioned > 0 || groups.some(g => groupBounds(g));
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    if (useBounds || groups.length) {
        out.line(1, 'with');
        if (useBounds)
            out.block(2, { layout: { algorithm: 'manual', routing: 'orthogonal' } });
        if (groups.length)
            out.block(2, {
                regions: groups.map(g => {
                    const parent = groupOf.get(g.id), bounds = groupBounds(g);
                    const members = drawn.filter(c => groupOf.get(c.id)?.id === g.id && !isGroup.has(c.id));
                    return {
                        id: regionId.get(g.id), ...(g.label ? { name: g.label } : {}), ...(parent ? { parent: regionId.get(parent.id) } : {}),
                        ...(useBounds && bounds ? { bounds: { x: round(bounds.x), y: round(bounds.y), width: round(bounds.width), height: round(bounds.height) } } : {}),
                        ...(members.length ? { members: members.map(m => ({ id: ids.get(m.id) })) } : {}),
                    };
                }),
            });
    }
    let rowsCut = 0, enlarged = 0;
    for (const b of boxes) {
        const name = ids.get(b.id);
        out.line(1, `element ${q(name)} as object` + (b.label && b.label !== name ? ' : ' + q(b.label) : b.label ? '' : ' : " "')); // an unlabelled box (a spacer) shows no text, not draw.io's random id
        const props = {};
        if (groupOf.get(b.id))
            props.id = name;
        const geo = boundsOf.get(b.id);
        if (useBounds && geo) {
            // SBN's box needs room for its label and badges: a pinned box that is smaller is enlarged around the same centre.
            const td0 = tableData.get(b.id);
            // A table box also needs room for its title and every row of its data table (the same centre is kept).
            const width = Math.max(geo.width, 150, Math.ceil((b.label || name).length * 9) + 60, td0 ? td0.header.length * 120 : 0), height = Math.max(geo.height, 60, td0 ? 70 + 30 * (td0.rows.length + 1) : 0);
            if (width > geo.width || height > geo.height)
                enlarged = enlarged || b.line;
            Object.assign(props, { position: { x: round(geo.x - (width - geo.width) / 2), y: round(geo.y - (height - geo.height) / 2) }, size: { width: round(width), height: round(height) }, pinned: true });
        }
        const td = tableData.get(b.id), rows = td ? [] : b.rows.slice(0, MAX_ROWS);
        if (!td && b.rows.length > MAX_ROWS)
            rowsCut = rowsCut || b.line;
        // A table: the header line of column names, then one line per row; cells are quoted and joined by dots, an empty cell is empty.
        if (td) {
            out.line(2, 'data').line(3, td.header.join('.'));
            for (const r of td.rows)
                out.line(3, r.map(v => v ? q(v) : '').join('.'));
        }
        if (rows.length) {
            out.line(2, 'data').line(3, 'key.type.value');
            for (const [k, v] of rows)
                out.line(3, [q(k), 'string', q(v)].join('.'));
        }
        if (Object.keys(props).length) {
            out.line(2, 'with');
            out.block(3, props);
        }
    }
    const relation = new Set();
    for (const e of good) {
        const a = ids.get(e.from.id), b = ids.get(e.to.id), text = e.label ? ' : ' + q(e.label) : '';
        const write = (x, y, kind) => {
            out.line(1, `connect ${q(x)} to ${q(y)} as ${kind}${text}`);
            if (e.description)
                out.line(2, 'with').block(3, { description: e.description });
            if (!relation.has(kind)) {
                relation.add(kind);
                notes.approximated(e.cell.line, kind === 'depends' ? 'A draw.io connector carries no meaning beyond its arrowheads, so an arrow is drawn as a dependency arrow (source depends on target)' : 'A draw.io connector without arrowheads carries no meaning, so it is drawn as an "associated" line');
            }
        };
        if (e.to_arrow && e.from_arrow) {
            notes.approximated(e.cell.line, `${e.from.id} <-> ${e.to.id}: arrowheads at both ends are drawn as two arrows, one each way`);
            write(a, b, 'depends');
            write(b, a, 'depends');
        }
        else if (e.to_arrow)
            write(a, b, 'depends');
        else if (e.from_arrow) {
            notes.approximated(e.cell.line, `${e.from.id} -> ${e.to.id} has its arrowhead at the source end; it is drawn from ${e.to.id} to ${e.from.id}`);
            write(b, a, 'depends');
        }
        else
            write(a, b, 'assoc');
    }
    if (enlarged)
        notes.approximated(enlarged, 'Boxes smaller than SBN\'s box needs for a label are enlarged around the same centre');
    if (rowsCut)
        notes.approximated(rowsCut, `Only the first ${MAX_ROWS} properties of a shape are written to its table`);
    if (useBounds) {
        const missing = boxes.filter(b => !boundsOf.has(b.id));
        if (missing.length)
            notes.approximated(missing[0].line, `${missing.length} shape${missing.length === 1 ? ' has' : 's have'} no position in the file; SBN places ${missing.length === 1 ? 'it' : 'them'} itself while the others keep their pinned positions`);
    }
    if (styleLine.v)
        notes.dropped(styleLine.v, 'Colours, fonts, line styles, rotation and other drawing styles are not carried (SBN styles by diagram type and your own settings)');
    return { sbn: out.toString(), diagram: 'drawio', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=drawio.js.map