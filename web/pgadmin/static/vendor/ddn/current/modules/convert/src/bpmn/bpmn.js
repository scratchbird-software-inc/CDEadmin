// BPMN 2.0 XML (.bpmn: Camunda, Bizagi, bpmn.io, Signavio, draw.io exports) → DDN. A process or collaboration becomes
// bpmn.process@1, a choreography bpmn.choreography@1, a conversation bpmn.conversation@1. Meaning is carried; styling and
// vendor extensions are reported; positions from the diagram interchange (BPMNShape bounds) are kept as pinned.
import { Names, Notes, q, Writer } from '../common.js';
import { attr, kid, kids, parseXml, textOf } from './xml.js';
const PROFILES = { process: 'bpmn.process@1', collaboration: 'bpmn.process@1', choreography: 'bpmn.choreography@1', conversation: 'bpmn.conversation@1' };
const TASKS = table({ task: '', userTask: 'User task', serviceTask: 'Service task', scriptTask: 'Script task', businessRuleTask: 'Business rule task', sendTask: 'Send task', receiveTask: 'Receive task', manualTask: 'Manual task', callActivity: '' });
const SUBPROCESSES = new Set(['subProcess', 'adHocSubProcess', 'transaction']);
const EVENTS = new Set(['startEvent', 'endEvent', 'intermediateCatchEvent', 'intermediateThrowEvent', 'boundaryEvent', 'implicitThrowEvent']);
const GATEWAYS = table({ exclusiveGateway: 'exclusive', inclusiveGateway: 'inclusive', parallelGateway: 'parallel', complexGateway: 'complex', eventBasedGateway: 'event_exclusive' });
const TRIGGERS = table({ messageEventDefinition: 'message', timerEventDefinition: 'timer', errorEventDefinition: 'error', escalationEventDefinition: 'escalation', signalEventDefinition: 'signal', conditionalEventDefinition: 'conditional', linkEventDefinition: 'link', compensateEventDefinition: 'compensation', cancelEventDefinition: 'cancel', terminateEventDefinition: 'terminate' });
const STANDARD_PREFIXES = new Set(['xml', 'xmlns', 'xsi', 'xs', 'xsd']);
const NO_START = new Set(['terminate', 'cancel', 'error', 'compensation']);
const NO_END = new Set(['timer', 'conditional', 'link', 'parallel_multiple']);
/** Top-level declarations that are not diagrams and are not drawn. */
const DECLARATIONS = new Set(['message', 'itemDefinition', 'error', 'escalation', 'signal', 'dataStore', 'category', 'resource', 'import', 'extension', 'endPoint', 'interface', 'partnerRole', 'partnerEntity', 'expression', 'correlationProperty', 'relationship', 'extensionElements', 'documentation', 'BPMNDiagram', 'messageEventDefinition', 'timerEventDefinition', 'errorEventDefinition', 'escalationEventDefinition', 'signalEventDefinition', 'conditionalEventDefinition', 'linkEventDefinition', 'compensateEventDefinition', 'cancelEventDefinition', 'terminateEventDefinition', 'eventDefinition', 'process', 'collaboration', 'choreography', 'globalConversation']);
/** DDN's own sizes for symbols whose label sits outside the shape (presentation/src/node-dimensions.ts). */
const DEFAULT_SIZE = { 'flow.start': { width: 54, height: 54 }, 'flow.end': { width: 54, height: 54 }, 'flow.intermediate': { width: 54, height: 54 }, 'flow.gateway': { width: 88, height: 80 } };
const DATA_ROLES = new Set(['flow.dataobject', 'flow.datainput', 'flow.dataoutput', 'flow.datastore']);
const round = (value) => Math.round(value * 100) / 100;
/** A lookup table without inherited names: element and attribute names come from the file, and "constructor" is a name. */
function table(entries) { return Object.assign(Object.create(null), entries); }
const num = (value) => { if (value === undefined || value.trim() === '')
    return undefined; const v = Number(value); return Number.isFinite(v) ? Math.round(v * 100) / 100 : undefined; };
/** Names and text: control characters removed, white space collapsed, and capped (a runaway value is not copied whole). */
const MAX_TEXT = 2000;
let capped = false;
const clean = (value) => {
    // eslint-disable-next-line no-control-regex
    const text = (value ?? '').replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/g, '').replace(/\s+/g, ' ').trim();
    if (text.length <= MAX_TEXT)
        return text;
    capped = true;
    return text.slice(0, MAX_TEXT);
};
const failure = (note, line = 1) => ({ ddn: '', diagram: 'bpmn', report: [{ line, kind: 'unsupported', message: note }] });
/** Convert BPMN 2.0 XML to DDN. Never throws; what cannot be converted is in the report. */
export function fromBpmn(text, options = {}) {
    try {
        return convert(String(text ?? ''), options);
    }
    catch (error) {
        return failure('The file could not be converted: ' + (error instanceof Error ? error.message : String(error)));
    }
}
function convert(text, options) {
    capped = false;
    const notes = new Notes();
    const onceKeys = new Set();
    const once = (kind, key, line, message) => {
        if (onceKeys.has(key))
            return;
        onceKeys.add(key);
        notes[kind](line, message);
    };
    // ----- Read the XML -----
    const xml = parseXml(text);
    for (const p of xml.problems) {
        if (/^A DOCTYPE/.test(p.message))
            notes.dropped(p.line, p.message);
        else
            notes.unsupported(p.line, p.message);
    }
    const root = xml.root;
    if (!root)
        return { ddn: '', diagram: 'bpmn', report: [...notes.list, ...(text.trim() ? [] : [{ line: 1, kind: 'unsupported', message: 'The file is empty' }]), ...(text.trim() && !notes.list.length ? [{ line: 1, kind: 'unsupported', message: 'No XML element was found' }] : [])] };
    if (root.local !== 'definitions')
        return { ddn: '', diagram: 'bpmn', report: [...notes.list, { line: root.line, kind: 'unsupported', message: `Not a BPMN 2.0 file: the root element is <${root.name}>, not <definitions>` }] };
    // ----- Index ids, diagram interchange, styling and vendor extensions -----
    const byId = new Map();
    const shapes = new Map(), edgeShapes = new Map();
    const namespaces = new Map();
    let waypointLine = 0, planeOf = new Map();
    const walk = (node, plane) => {
        if (node.attrs.id !== undefined && !node.attrs.id.trim())
            delete node.attrs.id; // an empty id names nothing
        const id = attr(node, 'id');
        if (id !== undefined && !byId.has(id))
            byId.set(id, node);
        for (const [key, value] of Object.entries(node.attrs)) {
            if (key.startsWith('xmlns:')) {
                if (!namespaces.has(key.slice(6)))
                    namespaces.set(key.slice(6), value);
                continue;
            }
        }
        for (const key of Object.keys(node.attrs)) {
            const colon = key.indexOf(':');
            if (colon < 0 || key.startsWith('xmlns'))
                continue;
            const prefix = key.slice(0, colon), uri = namespaces.get(prefix) ?? '';
            if (STANDARD_PREFIXES.has(prefix))
                continue;
            if (prefix === 'bioc' || prefix === 'color' || /biocolor|\/color\//i.test(uri))
                once('dropped', 'style:colour', node.line, 'Colours (' + prefix + ': attributes) are not carried; DDN themes its own colours');
            else if (!/omg\.org|w3\.org/i.test(uri) || /camunda|zeebe|signavio|modeler/i.test(prefix))
                once('dropped', 'vendor:' + prefix, node.line, `Vendor attributes (${prefix}:) are not carried`);
        }
        if (node.local === 'extensionElements')
            once('dropped', 'extensionElements', node.line, 'Extension elements (vendor content such as listeners, forms, properties, input/output mappings) are not carried');
        if (node.local === 'BPMNLabel' || node.local === 'BPMNLabelStyle')
            once('dropped', 'labelstyle', node.line, 'Label positions and fonts are not carried; DDN places and styles its own labels');
        if (node.local === 'BPMNPlane')
            plane = attr(node, 'bpmnElement') ?? '';
        if (node.local === 'BPMNShape') {
            const ref = attr(node, 'bpmnElement'), box = kid(node, 'Bounds');
            if (ref !== undefined) {
                const x = num(attr(box ?? node, 'x')), y = num(attr(box ?? node, 'y')), w = num(attr(box ?? node, 'width')), h = num(attr(box ?? node, 'height'));
                const shape = { line: node.line };
                if (box && x !== undefined && y !== undefined && w !== undefined && h !== undefined && w > 0 && h > 0)
                    shape.bounds = { x, y, width: w, height: h };
                const expanded = attr(node, 'isExpanded');
                if (expanded !== undefined)
                    shape.expanded = expanded === 'true';
                const key = (plane ?? '') + '\u0000' + ref;
                shapes.set(key, shape);
                planeOf.set(key, plane ?? '');
            }
        }
        if (node.local === 'BPMNEdge') {
            const ref = attr(node, 'bpmnElement');
            if (ref !== undefined)
                edgeShapes.set(ref, node.line);
            if (!waypointLine && kids(node, 'waypoint').length)
                waypointLine = node.line;
        }
        for (const child of node.children)
            walk(child, plane);
    };
    walk(root, undefined);
    const referenced = new Set();
    for (const collab of kids(root, 'collaboration'))
        for (const part of kids(collab, 'participant')) {
            const ref = attr(part, 'processRef');
            if (ref)
                referenced.add(ref);
        }
    const diagrams = [];
    for (const child of root.children) {
        const id = attr(child, 'id') ?? '';
        if (child.local === 'collaboration') {
            const parts = kids(child, 'participant');
            const processes = parts.map(p => attr(p, 'processRef')).filter((r) => !!r).map(r => byId.get(r)).filter((e) => !!e && e.local === 'process');
            const conversations = child.children.filter(c => ['conversation', 'subConversation', 'callConversation'].includes(c.local));
            const kind = conversations.length && !parts.some(p => attr(p, 'processRef')) ? 'conversation' : 'collaboration';
            diagrams.push({ kind, el: child, id, title: clean(attr(child, 'name')), processes });
        }
        else if (child.local === 'choreography')
            diagrams.push({ kind: 'choreography', el: child, id, title: clean(attr(child, 'name')), processes: [] });
        else if (child.local === 'process' && !referenced.has(id))
            diagrams.push({ kind: 'process', el: child, id, title: clean(attr(child, 'name')), processes: [child] });
        else if (child.local === 'globalConversation')
            once('unsupported', 'globalConversation', child.line, 'A globalConversation is not converted');
        else if (!DECLARATIONS.has(child.local) && !['globalTask', 'globalUserTask', 'globalScriptTask', 'globalManualTask', 'globalBusinessRuleTask', 'globalChoreographyTask', 'callableElement'].includes(child.local))
            once('unsupported', 'top:' + child.local, child.line, `Top-level element <${child.name}> is not understood and was ignored`);
    }
    if (!diagrams.length)
        return { ddn: '', diagram: 'bpmn', report: [...notes.list, { line: root.line, kind: 'unsupported', message: 'The file has no process, collaboration, choreography or conversation to convert' }] };
    let chosen = 0;
    const want = options.diagram;
    if (typeof want === 'number')
        chosen = Number.isInteger(want) ? want - 1 : -1;
    else if (typeof want === 'string' && want !== '') {
        const byIdIndex = diagrams.findIndex(d => d.id === want);
        chosen = byIdIndex >= 0 ? byIdIndex : /^\d+$/.test(want) ? Number(want) - 1 : -1;
    }
    const diagram = diagrams[chosen];
    if (!diagram)
        return { ddn: '', diagram: 'bpmn', report: [...notes.list, { line: root.line, kind: 'unsupported', message: `Diagram ${String(want)} does not exist; the file has ${diagrams.length}: ${diagrams.map((d, i) => `${i + 1} = ${d.kind} ${d.id || '(no id)'}`).join(', ')}` }] };
    diagrams.forEach((d, i) => { if (i !== chosen)
        notes.dropped(d.el.line, `The ${d.kind} ${d.title ? `"${d.title}" ` : ''}${d.id ? `(${d.id}) ` : ''}was not converted; choose it with the diagram option (${i + 1})`); });
    // Shapes of the chosen diagram: planes naming the diagram or one of its processes. Planes of collapsed sub-processes
    // use their own coordinates and are not mixed in.
    const planeIds = new Set([diagram.id, ...diagram.processes.map(p => attr(p, 'id') ?? '')]);
    const shapeOf = (id) => { for (const plane of planeIds) {
        const s = shapes.get(plane + '\u0000' + id);
        if (s)
            return s;
    } return undefined; };
    const subPlanes = [...new Set([...planeOf.values()].filter(p => p !== '' && !planeIds.has(p) && byId.get(p) && SUBPROCESSES.has(byId.get(p).local)))];
    for (const plane of subPlanes) {
        const owner = byId.get(plane);
        if (isInside(owner, diagram.el))
            once('approximated', 'subplane', owner.line, 'A sub-process with its own diagram page is drawn expanded in place; its inner positions (a separate coordinate system) are not used');
    }
    // ----- Build the model -----
    const names = new Names();
    const nodes = new Map(), order = [];
    const regions = new Map();
    const edges = [];
    const flows = [], associations = [], dataAssociations = [];
    const laneOf = new Map();
    let positioned = 0, throwLine = 0;
    const documentation = (el) => kids(el, 'documentation').map(d => clean(d.text)).filter(Boolean).join(' ');
    const addNode = (el, role, title, region, extra = {}) => {
        const key = attr(el, 'id') ?? `@line${el.line}:${order.length}`;
        if (nodes.has(key)) {
            notes.unsupported(el.line, `Element id "${key}" is used twice; the second <${el.name}> was ignored`);
            return undefined;
        }
        const doc = documentation(el);
        const node = { key, line: el.line, role, dn: names.fresh(title || key || 'item'), meta: {}, sourceTag: el.local, ...extra };
        if (title)
            node.title = title;
        const description = [extra.description, doc].filter(Boolean).join('. ');
        if (description)
            node.description = description;
        else
            delete node.description;
        if (region)
            node.region = region;
        const shape = shapeOf(key);
        if (shape?.bounds) {
            node.bounds = shape.bounds;
            positioned++;
        }
        nodes.set(key, node);
        order.push(node);
        return node;
    };
    const addRegion = (el, parent, suffix, keyOverride) => {
        const key = keyOverride ?? attr(el, 'id') ?? `@region${el.line}:${regions.size}`;
        const name = clean(attr(el, 'name')) || undefined;
        const region = { key, id: names.fresh((name ?? key) + suffix), line: el.line };
        if (name)
            region.name = name;
        if (parent)
            region.parent = parent;
        const bounds = shapeOf(attr(el, 'id') ?? '')?.bounds;
        if (bounds)
            region.bounds = bounds;
        regions.set(key, region);
        if (documentation(el))
            once('dropped', 'doc:region', el.line, 'Documentation on pools, lanes and processes is not carried');
        return region;
    };
    /** The frame holding the content of an expanded sub-process; it sits inside the region of the sub-process itself. */
    const addInnerRegion = (el, node, parent) => {
        const region = { key: 'sub:' + node.key, id: names.fresh((node.title ?? node.key) + ' contents'), line: el.line };
        if (node.title)
            region.name = node.title;
        if (parent)
            region.parent = parent;
        region.parentNode = node.key;
        regions.set(region.key, region);
        return region;
    };
    const loopMarkers = (el) => {
        const marks = [];
        const loop = kid(el, 'standardLoopCharacteristics'), multi = kid(el, 'multiInstanceLoopCharacteristics');
        if (loop)
            marks.push('loop');
        if (multi)
            marks.push(attr(multi, 'isSequential') === 'true' ? 'sequential' : 'parallel');
        if (loop || multi) {
            if (kid(loop ?? multi, 'loopCondition') || kid(multi ?? loop, 'loopCardinality') || kid(multi ?? loop, 'completionCondition'))
                once('dropped', 'loopexpr', (loop ?? multi).line, 'Loop conditions, cardinalities and completion conditions are not carried (only the marker is)');
        }
        if (attr(el, 'isForCompensation') === 'true')
            marks.push('compensation');
        return marks;
    };
    const activityMeta = (el, extra = {}) => {
        const markers = loopMarkers(el);
        const out = { ...extra };
        if (markers.length)
            out.markers = markers.slice(0, 4);
        return Object.keys(out).length ? { x_activity: out } : {};
    };
    const eventInfo = (el) => {
        const defs = [];
        for (const child of el.children) {
            if (child.local === 'eventDefinitionRef') {
                const target = byId.get(textOf(child));
                const type = target ? TRIGGERS[target.local] : undefined;
                if (target && type)
                    defs.push({ el: target, type });
                else
                    notes.unsupported(child.line, `Event definition "${textOf(child)}" was not found; ignored`);
            }
            else if (child.local.endsWith('EventDefinition')) {
                const type = TRIGGERS[child.local];
                if (type)
                    defs.push({ el: child, type });
                else
                    notes.unsupported(child.line, `Event definition <${child.name}> is not understood; ignored`);
            }
        }
        const lookup = (def, ref) => { const id = attr(def, ref); return id ? byId.get(id) : undefined; };
        const detail = (def, type) => {
            switch (type) {
                case 'message': return clean(attr(lookup(def, 'messageRef') ?? def, 'name'));
                case 'signal': return clean(attr(lookup(def, 'signalRef') ?? def, 'name'));
                case 'error': {
                    const e = lookup(def, 'errorRef');
                    return [clean(attr(e ?? def, 'name')), clean(attr(e ?? def, 'errorCode'))].filter(Boolean).join(' / ');
                }
                case 'escalation': {
                    const e = lookup(def, 'escalationRef');
                    return [clean(attr(e ?? def, 'name')), clean(attr(e ?? def, 'escalationCode'))].filter(Boolean).join(' / ');
                }
                case 'timer':
                    for (const k of ['timeDate', 'timeDuration', 'timeCycle']) {
                        const v = kid(def, k);
                        if (v)
                            return `${k.slice(4).toLowerCase()} ${textOf(v)}`;
                    }
                    return '';
                case 'conditional': return textOf(kid(def, 'condition'));
                case 'link': return clean(attr(def, 'name'));
                default: return '';
            }
        };
        const label = { message: 'Message', timer: 'Timer', error: 'Error', escalation: 'Escalation', signal: 'Signal', conditional: 'Condition', link: 'Link', compensation: 'Compensation', cancel: 'Cancel', terminate: 'Terminate' };
        if (!defs.length)
            return { type: 'none' };
        if (defs.length > 1) {
            const parallel = attr(el, 'parallelMultiple') === 'true';
            return { type: parallel ? 'parallel_multiple' : 'multiple', description: (parallel ? 'Parallel multiple: ' : 'Multiple: ') + defs.map(d => [label[d.type], detail(d.el, d.type)].filter(Boolean).join(' ')).join('; ') };
        }
        const d = defs[0], extra = detail(d.el, d.type);
        return { type: d.type, ...(extra ? { description: `${label[d.type]}: ${extra}` } : {}) };
    };
    /** Read the flow elements of a process, sub-process or choreography. */
    const readFlowElements = (container, region) => {
        for (const el of container.children) {
            const local = el.local, title = clean(attr(el, 'name')) || undefined;
            if (local === 'sequenceFlow') {
                flows.push({ el, scope: container });
                continue;
            }
            if (local === 'association') {
                associations.push({ el, scope: container });
                continue;
            }
            if (Object.hasOwn(TASKS, local)) {
                const node = addNode(el, 'flow.process', title, region, TASKS[local] ? { description: TASKS[local] } : {});
                if (!node)
                    continue;
                node.meta = activityMeta(el, local === 'callActivity' ? { call: true } : {});
                if (kid(el, 'script'))
                    once('dropped', 'script', el.line, 'Script bodies are not carried');
                if (kids(el, 'resourceRole').length || kids(el, 'performer').length || kids(el, 'humanPerformer').length || kids(el, 'potentialOwner').length)
                    once('dropped', 'resources', el.line, 'Resource assignments (performers, potential owners) are not carried');
                collectDataAssociations(el, node.key);
            }
            else if (SUBPROCESSES.has(local)) {
                const shape = shapeOf(attr(el, 'id') ?? '');
                const hasChildren = el.children.some(c => Object.hasOwn(TASKS, c.local) || SUBPROCESSES.has(c.local) || EVENTS.has(c.local) || Object.hasOwn(GATEWAYS, c.local));
                const node = addNode(el, 'flow.subprocess', title, region);
                if (!node)
                    continue;
                node.meta = activityMeta(el, { ...(local === 'transaction' ? { transaction: true } : {}), ...(local === 'adHocSubProcess' ? { adhoc: true } : {}), ...(attr(el, 'triggeredByEvent') === 'true' ? { event_subprocess: true } : {}), ...(shape?.expanded === false && !hasChildren ? { collapsed: true } : {}) });
                if (shape?.expanded === false && hasChildren)
                    once('approximated', 'collapsedwithchildren', el.line, `Sub-process "${title ?? node.key}" is collapsed in the source but has content; it is drawn expanded`);
                collectDataAssociations(el, node.key);
                if (hasChildren)
                    readFlowElements(el, addInnerRegion(el, node, region).key);
            }
            else if (EVENTS.has(local))
                readEvent(el, region, title);
            else if (Object.hasOwn(GATEWAYS, local) || local === 'complexGateway') {
                let type = GATEWAYS[local];
                if (local === 'eventBasedGateway') {
                    if (attr(el, 'eventGatewayType') === 'Parallel')
                        type = 'event';
                    if (attr(el, 'instantiate') === 'true')
                        once('approximated', 'instantiate', el.line, 'The "instantiate" flag of event-based gateways is not carried');
                }
                if (local === 'complexGateway' && kid(el, 'activationCondition'))
                    once('dropped', 'activation', el.line, 'Complex gateway activation conditions are not carried');
                const node = addNode(el, 'flow.gateway', title, region);
                if (node) {
                    node.meta = { x_gateway: { type } };
                    node.type = type;
                    if (attr(el, 'default'))
                        defaults.set(attr(el, 'default'), node.key);
                }
            }
            else if (local === 'choreographyTask' || local === 'subChoreography' || local === 'callChoreography')
                readChoreographyTask(el, region, title);
            else if (local === 'dataObjectReference' || local === 'dataObject') {
                const target = local === 'dataObjectReference' ? byId.get(attr(el, 'dataObjectRef') ?? '') : el;
                if (local === 'dataObject' && !shapeOf(attr(el, 'id') ?? '')) {
                    dataObjects.set(attr(el, 'id') ?? '', { el, region });
                    continue;
                }
                const name = title ?? (clean(attr(target ?? el, 'name')) || undefined);
                const state = clean(attr(kid(el, 'dataState') ?? el, 'name')), collection = attr(target ?? el, 'isCollection') === 'true';
                const node = addNode(el, 'flow.dataobject', name, region, state && kid(el, 'dataState') ? { description: 'State: ' + state } : {});
                if (node && collection)
                    once('approximated', 'collection', el.line, 'The collection marker of data objects is not carried');
            }
            else if (local === 'dataStoreReference') {
                const target = byId.get(attr(el, 'dataStoreRef') ?? '');
                addNode(el, 'flow.datastore', title ?? (clean(attr(target ?? el, 'name')) || undefined), region);
            }
            else if (local === 'textAnnotation')
                addNode(el, 'flow.annotation', clean(textOf(kid(el, 'text'))) || undefined, region);
            else if (local === 'group') {
                const value = byId.get(attr(el, 'categoryValueRef') ?? '');
                addNode(el, 'flow.group', clean(attr(value ?? el, 'value')) || undefined, region);
            }
            else if (local === 'laneSet' || local === 'documentation' || local === 'extensionElements' || local === 'ioSpecification' || local === 'property' || local === 'auditing' || local === 'monitoring' || local === 'resourceRole' || local === 'performer' || local === 'humanPerformer' || local === 'potentialOwner' || local === 'correlationSubscription' || local === 'supportedInterfaceRef' || local === 'standardLoopCharacteristics' || local === 'multiInstanceLoopCharacteristics' || local === 'participant' || local === 'messageFlow' || local === 'script' || local === 'incoming' || local === 'outgoing' || local === 'dataInputAssociation' || local === 'dataOutputAssociation' || local === 'dataInput' || local === 'dataOutput' || local === 'participantAssociation' || local === 'messageFlowAssociation' || local === 'conversationAssociation') {
                if (local === 'ioSpecification' && container.local === 'process')
                    for (const io of [...kids(el, 'dataInput'), ...kids(el, 'dataOutput')]) {
                        const sh = shapeOf(attr(io, 'id') ?? '');
                        if (sh?.bounds) {
                            const n = addNode(io, io.local === 'dataInput' ? 'flow.datainput' : 'flow.dataoutput', clean(attr(io, 'name')) || undefined, region);
                            if (n)
                                n.meta = {};
                        }
                    }
            }
            else if (['conversation', 'subConversation', 'callConversation', 'conversationLink'].includes(local) && container.local !== 'collaboration')
                once('unsupported', 'conv:' + local, el.line, `<${el.name}> is not understood here and was ignored`);
            else
                once('unsupported', 'el:' + local, el.line, `<${el.name}> is not understood and was ignored`);
        }
    };
    const defaults = new Map();
    const dataObjects = new Map();
    const collectDataAssociations = (el, owner) => {
        for (const a of kids(el, 'dataInputAssociation'))
            dataAssociations.push({ el: a, owner, input: true });
        for (const a of kids(el, 'dataOutputAssociation'))
            dataAssociations.push({ el: a, owner, input: false });
    };
    const readEvent = (el, region, title) => {
        const local = el.local;
        const info = eventInfo(el);
        const role = local === 'startEvent' ? 'flow.start' : local === 'endEvent' ? 'flow.end' : 'flow.intermediate';
        let type = info.type, description = info.description;
        const node = addNode(el, role, title, region, {});
        if (!node)
            return;
        const position = local === 'boundaryEvent' ? 'boundary' : local === 'startEvent' ? 'start' : local === 'endEvent' ? 'end' : 'intermediate';
        // BPMN allows error and compensation start events inside an event subprocess, and DDN accepts them there (the region that holds the subprocess's contents is scoped to it).
        const host = region ? regions.get(region)?.parentNode : undefined;
        const inEventSubprocess = !!host && nodes.get(host)?.meta?.x_activity?.event_subprocess === true;
        if (position === 'start' && NO_START.has(type) && !(inEventSubprocess && (type === 'error' || type === 'compensation')) || position === 'end' && NO_END.has(type)) {
            notes.approximated(el.line, `${titleOf(node)}: DDN does not allow a ${type} trigger on a ${position} event; the event is drawn without its trigger and the trigger is named in its description`);
            description = (description ?? type[0].toUpperCase() + type.slice(1)) + ` (${position} event trigger not drawn)`;
            type = 'none';
        }
        if (description)
            node.description = [description, node.description].filter(Boolean).join('. ');
        node.type = type;
        node.position = position;
        const event = {};
        if (type !== 'none' || position === 'boundary')
            event.type = type;
        if (position === 'boundary') {
            event.position = 'boundary';
            if (attr(el, 'cancelActivity') === 'false')
                event.interrupting = false;
            const host = attr(el, 'attachedToRef');
            if (host)
                node.host = host;
        }
        else if (position === 'start' && attr(el, 'isInterrupting') === 'false') {
            event.interrupting = false;
            event.type = type;
        }
        if (Object.keys(event).length)
            node.meta = { x_event: event };
        if (local === 'intermediateThrowEvent' && info.type !== 'none' && !throwLine) {
            throwLine = el.line;
        }
        for (const a of kids(el, 'dataOutputAssociation'))
            dataAssociations.push({ el: a, owner: node.key, input: false });
        for (const a of kids(el, 'dataInputAssociation'))
            dataAssociations.push({ el: a, owner: node.key, input: true });
    };
    const titleOf = (node) => node.title ?? node.key;
    const participantName = (id) => { const part = byId.get(id); return part ? clean(attr(part, 'name')) || undefined : undefined; };
    let choreoNotes = false;
    const readChoreographyTask = (el, region, title) => {
        const refs = kids(el, 'participantRef').map(r => textOf(r)).filter(Boolean);
        const bands = [], used = new Set();
        for (const ref of refs) {
            let band = participantName(ref);
            if (!band) {
                band = ref;
                once('approximated', 'unnamedparticipant', el.line, `A participant without a name is shown by its id ("${ref}")`);
            }
            let candidate = band, i = 2;
            while (used.has(candidate))
                candidate = `${band} (${i++})`;
            used.add(candidate);
            bands.push(candidate);
        }
        if (bands.length > 6) {
            notes.approximated(el.line, `Choreography task "${title ?? el.local}" has ${bands.length} participants; DDN allows six, the rest were left out`);
            bands.length = 6;
        }
        const node = addNode(el, 'flow.choreotask', title, region);
        if (!node)
            return;
        node.meta = { x_bands: bands, ...activityMeta(attr(el, 'loopType') ? loopTypeEl(el) : el, el.local === 'callChoreography' ? { call: true } : el.local === 'subChoreography' ? { collapsed: !el.children.some(c => Object.hasOwn(TASKS, c.local) || c.local === 'choreographyTask') } : {}) };
        if (!choreoNotes && (attr(el, 'initiatingParticipantRef') || kids(el, 'messageFlowRef').length)) {
            choreoNotes = true;
            notes.approximated(el.line, 'The initiating participant and the message flows of choreography tasks are not marked; only the participant bands are carried');
        }
        if (bands.length < 2) { /* the verifier flags it at review: handled in the repair pass */ }
        if (el.local === 'subChoreography' && el.children.some(c => c.local === 'choreographyTask' || EVENTS.has(c.local))) {
            readFlowElements(el, addInnerRegion(el, node, region).key);
        }
    };
    const loopTypeEl = (el) => {
        const type = attr(el, 'loopType');
        const fake = (local, extra = {}) => ({ name: local, local, attrs: extra, children: [], text: '', line: el.line });
        const holder = { name: 'x', local: 'x', attrs: {}, children: [], text: '', line: el.line };
        if (type === 'Standard')
            holder.children.push(fake('standardLoopCharacteristics'));
        else if (type === 'MultiInstanceSequential')
            holder.children.push(fake('multiInstanceLoopCharacteristics', { isSequential: 'true' }));
        else if (type === 'MultiInstanceParallel')
            holder.children.push(fake('multiInstanceLoopCharacteristics'));
        return holder;
    };
    // ----- Lanes -----
    const readLanes = (laneSet, parent) => {
        for (const lane of kids(laneSet, 'lane')) {
            const region = addRegion(lane, parent, ' lane');
            for (const ref of kids(lane, 'flowNodeRef')) {
                const id = textOf(ref);
                if (id)
                    laneOf.set(id, region.key);
            }
            for (const child of kids(lane, 'childLaneSet'))
                readLanes(child, region.key);
        }
    };
    // ----- Participants, processes, choreography, conversation -----
    const placeholders = new Map(); // participant id → placeholder node key
    const poolOfParticipant = new Map(); // participant id → pool region key
    const participantEls = new Map();
    const messageFlows = [];
    const readProcess = (process, pool) => {
        let wrapper = pool;
        const laneSets = kids(process, 'laneSet');
        const hasLanes = laneSets.some(l => kids(l, 'lane').length);
        if (!wrapper && hasLanes) {
            wrapper = addRegion(process, undefined, ' pool', 'pool:' + (attr(process, 'id') ?? process.line));
            notes.approximated(process.line, 'This process has lanes but no pool; its lanes are drawn inside a pool frame (DDN checks that flows do not cross pools)');
        }
        const startAt = order.length;
        readFlowElements(process, wrapper?.key);
        if (hasLanes && wrapper)
            for (const set of laneSets)
                readLanes(set, wrapper.key);
        // Lane membership applies to the process's own elements (not to the content of sub-processes).
        for (let i = startAt; i < order.length; i++) {
            const node = order[i];
            const lane = laneOf.get(node.key);
            if (lane && regions.get(node.region ?? '')?.parentNode === undefined)
                node.region = lane;
        }
    };
    const messageFlowTitle = (el) => clean(attr(el, 'name')) || clean(attr(byId.get(attr(el, 'messageRef') ?? '') ?? el, 'name')) || undefined;
    if (diagram.kind === 'process')
        readProcess(diagram.el, undefined);
    else if (diagram.kind === 'collaboration') {
        for (const part of kids(diagram.el, 'participant')) {
            const id = attr(part, 'id') ?? '';
            participantEls.set(id, part);
            const pool = addRegion(part, undefined, ' pool');
            poolOfParticipant.set(id, pool.key);
            const ref = attr(part, 'processRef');
            const process = ref ? byId.get(ref) : undefined;
            if (kid(part, 'participantMultiplicity'))
                once('approximated', 'multiplicity', part.line, 'Participant multiplicity (several instances of a pool) is not carried');
            if (ref && (!process || process.local !== 'process'))
                notes.unsupported(part.line, `Pool "${pool.name ?? id}" refers to the process "${ref}", which is not in the file; it is drawn empty`);
            else if (process)
                readProcess(process, pool);
        }
        messageFlows.push(...kids(diagram.el, 'messageFlow'));
        for (const art of diagram.el.children) {
            if (['textAnnotation', 'group', 'association', 'dataStoreReference'].includes(art.local))
                readFlowElements({ ...diagram.el, children: [art] }, undefined);
            else if (['conversation', 'subConversation', 'callConversation', 'conversationLink'].includes(art.local))
                once('unsupported', 'conv', art.line, 'Conversation nodes in a collaboration that also has processes are not carried');
        }
    }
    else if (diagram.kind === 'choreography') {
        readFlowElements(diagram.el, undefined);
        for (const part of kids(diagram.el, 'participant'))
            participantEls.set(attr(part, 'id') ?? '', part);
        if (kids(diagram.el, 'messageFlow').length)
            once('approximated', 'choreomf', kids(diagram.el, 'messageFlow')[0].line, 'The message flows of the choreography are not drawn as lines; choreography tasks show their participants');
    }
    else {
        for (const part of kids(diagram.el, 'participant')) {
            const id = attr(part, 'id') ?? '';
            const node = addNode(part, 'uml.actor', clean(attr(part, 'name')) || undefined, undefined);
            if (node)
                participantEls.set(id, part);
        }
        for (const c of diagram.el.children) {
            const local = c.local;
            if (local === 'conversation' || local === 'subConversation' || local === 'callConversation')
                addNode(c, local === 'conversation' ? 'flow.conversation' : local === 'subConversation' ? 'flow.subconversation' : 'flow.callconversation', clean(attr(c, 'name')) || undefined, undefined);
            else if (local === 'conversationLink')
                associations.push({ el: c, scope: diagram.el });
        }
        if (kids(diagram.el, 'messageFlow').length)
            once('unsupported', 'convmf', kids(diagram.el, 'messageFlow')[0].line, 'Message flows in a conversation diagram are not carried (conversation links are)');
    }
    for (const [key, { el, region }] of dataObjects)
        if (!dataAssociations.some(a => [attr(a.el, 'targetRef'), ...kids(a.el, 'sourceRef').map(textOf)].includes(key)) && !associations.some(a => [attr(a.el, 'sourceRef'), attr(a.el, 'targetRef')].includes(key)))
            continue;
        else
            addNode(el, 'flow.dataobject', clean(attr(el, 'name')) || undefined, region);
    // ----- Region membership and pools -----
    const poolOf = (node) => {
        let key = node?.region;
        const seen = new Set();
        while (key !== undefined && !seen.has(key)) {
            seen.add(key);
            const region = regions.get(key);
            if (!region)
                return undefined;
            if (!region.parent)
                return region.key;
            key = region.parent;
        }
        return undefined;
    };
    // ----- Edges -----
    const roleOf = (key) => nodes.get(key)?.role;
    const SEQ_OK = new Set(['flow.choreotask', 'flow.end', 'flow.gateway', 'flow.intermediate', 'flow.process', 'flow.start', 'flow.subprocess']);
    const MSG_OK = new Set(['flow.end', 'flow.gateway', 'flow.intermediate', 'flow.process', 'flow.start', 'flow.subprocess']);
    const ASSOC_OK = new Set(['flow.annotation', 'flow.choreotask', 'flow.datainput', 'flow.dataobject', 'flow.dataoutput', 'flow.datastore', 'flow.end', 'flow.gateway', 'flow.intermediate', 'flow.process', 'flow.start', 'flow.subprocess']);
    const describeRole = (role) => role === 'flow.intermediate' ? 'an intermediate event' : role === 'flow.annotation' ? 'an annotation' : role === 'flow.dataobject' ? 'a data object' : role === 'flow.datastore' ? 'a data store' : role === 'flow.group' ? 'a group' : role === 'flow.process' || role === 'flow.subprocess' ? 'an activity' : role === 'flow.gateway' ? 'a gateway' : role === 'flow.start' || role === 'flow.end' ? 'an event' : role ?? 'an unknown element';
    const idOf = (key) => nodes.get(key)?.title ?? key;
    let expressionLabelLine = 0, expressionDroppedLine = 0;
    for (const { el } of flows) {
        const from = attr(el, 'sourceRef') ?? '', to = attr(el, 'targetRef') ?? '', id = attr(el, 'id') ?? '';
        if (!nodes.has(from) || !nodes.has(to)) {
            notes.unsupported(el.line, `Sequence flow "${id}" refers to ${!nodes.has(from) ? `a missing source "${from}"` : `a missing target "${to}"`}; not drawn`);
            continue;
        }
        if (!SEQ_OK.has(roleOf(from)) || !SEQ_OK.has(roleOf(to))) {
            notes.unsupported(el.line, `Sequence flow "${id}" connects ${describeRole(roleOf(from))} and ${describeRole(roleOf(to))}, which DDN does not allow; not drawn`);
            continue;
        }
        if (from === to) {
            notes.unsupported(el.line, `Sequence flow "${id}" leads from "${idOf(from)}" to itself; not drawn`);
            continue;
        }
        const pa = poolOf(nodes.get(from)), pb = poolOf(nodes.get(to));
        if (pa && pb && pa !== pb) {
            notes.unsupported(el.line, `Sequence flow "${id}" crosses from the pool of "${idOf(from)}" to another pool; sequence flow cannot cross pools, not drawn`);
            continue;
        }
        const name = clean(attr(el, 'name')), condition = textOf(kid(el, 'conditionExpression'));
        const edge = { role: 'uml.flow', from, to, line: el.line };
        if (name)
            edge.title = name;
        if (condition) {
            edge.description = 'Condition: ' + condition;
            if (!name) {
                edge.title = condition;
                if (!expressionLabelLine)
                    expressionLabelLine = el.line;
            }
            else if (!expressionDroppedLine)
                expressionDroppedLine = el.line;
        }
        const documentationText = documentation(el);
        if (documentationText)
            edge.description = [edge.description, documentationText].filter(Boolean).join('. ');
        if (defaults.get(id) === from)
            edge.mark = 'slash';
        else if (condition && ['flow.process', 'flow.subprocess'].includes(roleOf(from)))
            edge.mark = 'diamond';
        edges.push(edge);
    }
    if (expressionLabelLine)
        notes.approximated(expressionLabelLine, 'A condition expression on a flow without a name is shown as the flow label (and kept as its description)');
    if (expressionDroppedLine)
        notes.approximated(expressionDroppedLine, 'Condition expressions on named flows are kept in the flow description, not drawn');
    // Participants referenced by message flows need an element to connect to.
    const endpointFor = (ref, line) => {
        if (nodes.has(ref))
            return ref;
        const part = participantEls.get(ref);
        if (!part)
            return undefined;
        const known = placeholders.get(ref);
        if (known)
            return known;
        const pool = regions.get(poolOfParticipant.get(ref) ?? '');
        if (!pool)
            return undefined;
        const bounds = pool.bounds;
        // A BPMN view puts pool and lane titles in a rotated band on the left; a collapsed pool is a short bar, so its title stays on top.
        pool.titleTop = true;
        const node = addNode(part, 'flow.process', pool.name, pool.key, bounds ? { bounds } : {});
        if (!node)
            return undefined;
        placeholders.set(ref, node.key);
        notes.approximated(line, `Collapsed pool "${pool.name ?? ref}" is drawn as a pool holding one box, so that its message flows can connect`);
        return node.key;
    };
    for (const el of messageFlows) {
        const sref = attr(el, 'sourceRef') ?? '', tref = attr(el, 'targetRef') ?? '', id = attr(el, 'id') ?? '';
        const from = endpointFor(sref, el.line), to = endpointFor(tref, el.line);
        if (!from || !to) {
            notes.unsupported(el.line, `Message flow "${id}" refers to ${!from ? `a missing source "${sref}"` : `a missing target "${tref}"`}; not drawn`);
            continue;
        }
        if (!MSG_OK.has(roleOf(from)) || !MSG_OK.has(roleOf(to))) {
            notes.unsupported(el.line, `Message flow "${id}" connects ${describeRole(roleOf(from))} "${idOf(from)}" and ${describeRole(roleOf(to))} "${idOf(to)}"; DDN message flows end only at events, activities and gateways, so it is not drawn`);
            continue;
        }
        const pa = poolOf(nodes.get(from)), pb = poolOf(nodes.get(to));
        if (pa && pa === pb) {
            notes.unsupported(el.line, `Message flow "${id}" stays inside one pool; DDN message flows must cross pools, not drawn`);
            continue;
        }
        const edge = { role: 'bpmn.messageflow', from, to, line: el.line };
        const title = messageFlowTitle(el);
        if (title)
            edge.title = title;
        edges.push(edge);
    }
    let associationDirectionLine = 0;
    for (const { el } of associations) {
        const sref = attr(el, 'sourceRef') ?? '', tref = attr(el, 'targetRef') ?? '', id = attr(el, 'id') ?? '';
        if (el.local === 'conversationLink') {
            const a = nodes.get(sref), b = nodes.get(tref);
            if (!a || !b) {
                notes.unsupported(el.line, `Conversation link "${id}" refers to a missing element; not drawn`);
                continue;
            }
            const [from, to] = a.role === 'uml.actor' ? [a, b] : [b, a];
            if (from.role !== 'uml.actor' || !to.role.endsWith('conversation')) {
                notes.unsupported(el.line, `Conversation link "${id}" does not join a participant and a conversation; not drawn`);
                continue;
            }
            const edge = { role: 'bpmn.conversationlink', from: from.key, to: to.key, line: el.line };
            if (clean(attr(el, 'name')))
                edge.title = clean(attr(el, 'name'));
            edges.push(edge);
            continue;
        }
        const a = nodes.get(sref), b = nodes.get(tref);
        if (!a || !b) {
            notes.unsupported(el.line, `Association "${id}" refers to a missing element; not drawn`);
            continue;
        }
        if (!ASSOC_OK.has(a.role) || !ASSOC_OK.has(b.role)) {
            notes.dropped(el.line, `The association line between ${describeRole(a.role)} "${idOf(a.key)}" and ${describeRole(b.role)} "${idOf(b.key)}" is not drawn (DDN associations do not end at groups); the elements stay where they are`);
            continue;
        }
        if (a.key === b.key)
            continue;
        if (attr(el, 'associationDirection') && attr(el, 'associationDirection') !== 'None' && !associationDirectionLine)
            associationDirectionLine = el.line;
        edges.push({ role: 'bpmn.association', from: a.key, to: b.key, line: el.line });
    }
    if (associationDirectionLine)
        notes.approximated(associationDirectionLine, 'The direction arrows of associations are not carried');
    for (const { el, owner, input } of dataAssociations) {
        const sources = kids(el, 'sourceRef').map(textOf), target = textOf(kid(el, 'targetRef'));
        const [other] = input ? sources : [target];
        const data = other ? nodes.get(other) : undefined;
        if (!data || !['flow.dataobject', 'flow.datastore', 'flow.datainput', 'flow.dataoutput'].includes(data.role)) {
            if (other && !nodes.has(other))
                once('unsupported', 'dataassoc', el.line, `A data association refers to "${other}", which is not a drawn data object or store; not drawn`);
            continue;
        }
        edges.push(input ? { role: 'bpmn.association', from: data.key, to: owner, line: el.line } : { role: 'bpmn.association', from: owner, to: data.key, line: el.line });
    }
    // ----- Make it verify: repair or omit what the DDN rules forbid -----
    const omitNode = (node, why, kind = 'unsupported') => {
        notes[kind](node.line, `${titleOf(node)}: ${why}`);
        nodes.delete(node.key);
        const at = order.indexOf(node);
        if (at >= 0)
            order.splice(at, 1);
        for (let i = edges.length - 1; i >= 0; i--)
            if (edges[i].from === node.key || edges[i].to === node.key) {
                notes.unsupported(edges[i].line, `A ${edges[i].role === 'bpmn.messageflow' ? 'message' : edges[i].role === 'uml.flow' ? 'sequence' : ''} flow from or to "${titleOf(node)}" is not drawn because that element was left out`.replace('A  flow', 'A flow'));
                edges.splice(i, 1);
            }
    };
    // Boundary events need a host activity that is in the diagram.
    for (const node of [...order]) {
        if (node.position !== 'boundary')
            continue;
        const host = node.host ? nodes.get(node.host) : undefined;
        if (!host || !/process|activity|task/.test(host.role))
            omitNode(node, host ? `a boundary event must be attached to an activity, not ${describeRole(host.role)}; left out` : `the activity it is attached to ("${node.host ?? 'none given'}") is not in the diagram; left out`);
    }
    // Gateways need a split or join shape; event-based gateways need one incoming and two or more outgoing flows.
    for (let again = true; again;) {
        again = false;
        for (const node of [...order]) {
            if (node.role !== 'flow.gateway')
                continue;
            const ins = edges.filter(e => e.to === node.key && e.role === 'uml.flow'), outs = edges.filter(e => e.from === node.key && e.role === 'uml.flow');
            const eventBased = node.type === 'event' || node.type === 'event_exclusive';
            if (ins.length === 1 && outs.length === 1) {
                const [a] = ins, [b] = outs;
                const joined = { role: 'uml.flow', from: a.from, to: b.to, line: b.line };
                const title = b.title ?? a.title;
                if (title)
                    joined.title = title;
                if (b.mark ?? a.mark)
                    joined.mark = (b.mark ?? a.mark);
                if (a.description || b.description)
                    joined.description = [a.description, b.description].filter(Boolean).join('. ');
                if (a.from === b.to) {
                    omitNode(node, 'a gateway with one flow in and one out that loops back on itself; left out');
                    again = true;
                    break;
                }
                notes.approximated(node.line, `${titleOf(node)}: this ${node.type} gateway has one flow in and one out, so it neither splits nor joins; it was removed and its two flows joined into one`);
                edges.splice(edges.indexOf(a), 1);
                edges.splice(edges.indexOf(b), 1, joined);
                nodes.delete(node.key);
                order.splice(order.indexOf(node), 1);
                again = true;
                break;
            }
            if (!ins.length || !outs.length) {
                omitNode(node, `a gateway needs flow coming in and going out to split or join; this one has ${ins.length} in and ${outs.length} out, so it is left out`);
                again = true;
                break;
            }
            if (eventBased && (ins.length > 1 || outs.length < 2)) {
                omitNode(node, `DDN requires an event-based gateway to have one incoming and at least two outgoing flows; this one has ${ins.length} and ${outs.length}, so it is left out`);
                again = true;
                break;
            }
        }
    }
    for (const node of [...order])
        if (node.role === 'flow.choreotask') {
            const bands = node.meta.x_bands ?? [];
            if (bands.length < 2) {
                omitNode(node, `a choreography task needs at least two participants; this one has ${bands.length}, so it is left out`);
            }
        }
    if (throwLine)
        notes.approximated(throwLine, 'Intermediate throw events with a trigger are drawn like catching events (DDN has no filled glyph for them)');
    // ----- Write DDN -----
    const out = new Writer();
    const title = diagram.title || { process: 'Process', collaboration: 'Collaboration', choreography: 'Choreography', conversation: 'Conversation' }[diagram.kind];
    const viewName = names.fresh(title);
    const finalNodes = order.filter(n => nodes.has(n.key));
    const usePositions = finalNodes.some(n => n.bounds) || [...regions.values()].some(r => r.bounds);
    const usedRegions = [...regions.values()];
    const memberOf = new Map();
    for (const n of finalNodes)
        if (n.region && regions.has(n.region))
            memberOf.set(n.region, [...memberOf.get(n.region) ?? [], n.dn]);
    // A region with nothing in it and no position would be drawn as a default box on top of other things.
    const regionList = usedRegions.filter(r => (memberOf.get(r.key)?.length ?? 0) > 0 || r.bounds || usedRegions.some(c => c.parent === r.key));
    for (const r of usedRegions)
        if (!regionList.includes(r) && r.name)
            notes.dropped(r.line, `"${r.name}" has no elements and no position; it is not drawn`);
    const regionById = (key) => key === undefined ? undefined : regions.get(key);
    const resolveParent = (r) => {
        if (r.parentNode) {
            const host = nodes.get(r.parentNode);
            return host?.region ? regionById(host.region)?.id : undefined;
        }
        return r.parent ? regionById(r.parent)?.id : undefined;
    };
    // The contents of an event subprocess sit in a region scoped to it, which is what makes an error or compensation start legal there.
    const eventSubprocessHost = (r) => { const host = r.parentNode ? nodes.get(r.parentNode) : undefined; return host && host.meta?.x_activity?.event_subprocess === true ? host.dn : undefined; };
    out.line(0, `view ${q(viewName)} as ${PROFILES[diagram.kind]}`);
    if (usePositions || regionList.length) {
        out.line(1, 'with');
        if (usePositions)
            out.block(2, { layout: { algorithm: 'manual', routing: 'orthogonal' } });
        if (regionList.length)
            out.block(2, {
                regions: regionList.map(r => ({
                    id: r.id, ...(r.name ? { name: r.name } : {}), ...(resolveParent(r) ? { parent: resolveParent(r) } : {}),
                    // BPMN views default group titles to the left (pools and lanes); the contents of a sub-process and a collapsed pool keep theirs on top.
                    ...(r.parentNode || r.titleTop ? { title: { side: 'top' } } : {}),
                    ...(eventSubprocessHost(r) ? { scope: { id: eventSubprocessHost(r) } } : {}),
                    ...(r.bounds ? { bounds: { x: r.bounds.x, y: r.bounds.y, width: r.bounds.width, height: r.bounds.height } } : {}),
                    ...(memberOf.get(r.key)?.length ? { members: memberOf.get(r.key).map(id => ({ id })) } : {}),
                })),
            });
    }
    let widened = 0;
    for (const node of finalNodes) {
        out.line(1, `element ${q(node.dn)} as ${node.role}` + (node.title && node.title !== node.dn ? ' : ' + q(node.title) : node.title ? '' : ' : " "'));
        out.line(2, 'with');
        const body = { id: node.dn };
        if (node.description)
            body.description = node.description;
        const meta = { ...node.meta };
        if (node.position === 'boundary' && node.host && nodes.get(node.host))
            meta.x_event.on = { id: nodes.get(node.host).dn };
        if (Object.keys(meta).length)
            body.metadata = meta;
        // Position, size and pinned written on the element itself belong to its one appearance in this view; a separate `use`
        // would add a second occurrence next to the automatically placed one.
        if (usePositions && node.bounds) {
            // DDN clips the label of a pinned event or gateway to the pinned size (the label sits outside the shape), so these keep
            // their centre and take DDN's own size; every other element keeps its exact position and size.
            const own = DEFAULT_SIZE[node.role];
            const b = node.bounds;
            if (own)
                Object.assign(body, { position: { x: round(b.x + (b.width - own.width) / 2), y: round(b.y + (b.height - own.height) / 2) }, pinned: true });
            else if (DATA_ROLES.has(node.role) && node.title) {
                // The label of a data object is drawn inside its (narrow) shape and clipped at the pinned width: widen to fit the longest word.
                const longest = Math.max(...node.title.split(' ').map(w => w.length));
                const width = Math.max(b.width, Math.ceil(longest * 9.5) + 14);
                if (width > b.width)
                    widened = widened || node.line;
                Object.assign(body, { position: { x: round(b.x - (width - b.width) / 2), y: b.y }, size: { width, height: b.height }, pinned: true });
            }
            else
                Object.assign(body, { position: { x: b.x, y: b.y }, size: { width: b.width, height: b.height }, pinned: true });
        }
        out.block(3, body);
    }
    const dnOf = (key) => nodes.get(key).dn;
    for (const edge of edges) {
        out.line(1, `connect ${q(dnOf(edge.from))} to ${q(dnOf(edge.to))} as ${edge.role}` + (edge.title ? ' : ' + q(edge.title) : ''));
        if (edge.mark || edge.description) {
            out.line(2, 'with');
            out.block(3, { ...(edge.description ? { description: edge.description } : {}), ...(edge.mark ? { qualifiers: { source: { mark: edge.mark } } } : {}) });
        }
    }
    if (usePositions) {
        if (widened)
            notes.approximated(widened, 'Data objects and stores are widened (same centre) where their name would be clipped at the pinned width');
        const resized = finalNodes.find(n => n.bounds && DEFAULT_SIZE[n.role] && (n.bounds.width !== DEFAULT_SIZE[n.role].width || n.bounds.height !== DEFAULT_SIZE[n.role].height));
        if (resized)
            notes.approximated(resized.line, 'Events and gateways are drawn at DDN\'s own size, centred where the source has them (a pinned size would clip their labels); all other elements keep their exact position and size');
        const missing = finalNodes.filter(n => !n.bounds).length;
        if (positioned && missing)
            notes.approximated(finalNodes.find(n => !n.bounds).line, `${missing} element${missing === 1 ? ' has' : 's have'} no position in the file; DDN places ${missing === 1 ? 'it' : 'them'} itself while the others keep their pinned positions (the automatic placement does not know the pinned layout and can overlap it)`);
        if (waypointLine)
            notes.approximated(waypointLine, 'Connection routes (waypoints) are not carried; DDN routes connections itself');
    }
    else if (waypointLine)
        notes.approximated(waypointLine, 'Connection routes (waypoints) are not carried; DDN routes connections itself');
    if (capped)
        notes.approximated(diagram.el.line, `Names and text longer than ${MAX_TEXT} characters were shortened`);
    if (!finalNodes.length)
        return { ddn: '', diagram: diagram.kind, report: [...notes.list, { line: diagram.el.line, kind: 'unsupported', message: 'The diagram has no elements that could be converted' }] };
    return { ddn: out.toString(), diagram: diagram.kind, profile: PROFILES[diagram.kind], report: notes.list };
}
function isInside(node, ancestor) {
    for (let n = node; n; n = n.parent)
        if (n === ancestor)
            return true;
    return false;
}
//# sourceMappingURL=bpmn.js.map