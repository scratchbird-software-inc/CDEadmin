import { graphNodeDimensions } from './node-dimensions.js';
import { prepareRelationPresentation, relationCaption } from './relation-presentation.js';
import { center, identity, finiteBounds, changed, mark, memberRecords, endEntry, resolvedText, provisionalNodes, styled, edgeLabel, graphLabelBounds, decorateEdge, planRoutes, routingScore, boundaryPoint, layoutNative, regionFrames, graphAdornments, inlineInteractions } from './graph-common.js';
import { projectNativeGraph } from './graph-native.js';
import { roleDescriptor } from '../../profiles/src/core.js';
import { parseRailroad } from '../../profiles/src/railroad.js';
import { array, object, str, num, pathValue, records, resolveRecord, refKey, titleOf } from './model.js';
import { graphLayout } from './graph-layouts.js';
import { wrapCell } from './table.js';
import { graphCatalogue } from './graph-catalogue.js';
import { nodeGlyph, coreCardText, metadata, arrowMarker, sketchPrimitive, shadowPrimitive, line, label, box, oval, path, polygon, rounded } from './graph-glyphs.js';
// Chen-style projection profiles (chen.*, chebotko.conceptual@1) share one renderer.
const isChenFamily = (id) => graphCatalogue[id]?.projection === 'chen';
export const graphProfileIds = Object.freeze(Object.keys(graphCatalogue));
function dimensions(entry, profile) {
    return graphNodeDimensions(str(entry.definition.record.role), profile, entry.item.bounds, entry.definition.record, typeof entry.appearance?.record.size === 'object');
}
/** A dimension's hierarchy: `part` connectors between two of its own fields, fine to coarse.
 * `ok` is false when the levels form a cycle; they are then drawn as ordinary arrows. */
export function dimensionLevels(entry, all) {
    const own = refKey(entry.definition.ref), links = [], depth = new Map();
    for (const r of all) {
        if (r.record.role !== 'part')
            continue;
        const ends = array(r.record.endpoints).map(object), members = ends.map(e => resolveRecord(all, e.member, r.file));
        if (ends.length === 2 && ends.every(e => resolveRecord(all, e.definition ?? e.target ?? e.ref, r.file) && refKey(resolveRecord(all, e.definition ?? e.target ?? e.ref, r.file).ref) === own) && members[0] && members[1] && members[0] !== members[1])
            links.push([refKey(members[0].ref), refKey(members[1].ref)]);
    }
    const nodes = new Set(links.flat());
    nodes.forEach(k => depth.set(k, 0));
    for (let i = 0; i <= nodes.size; i++)
        for (const [a, b] of links)
            if (depth.get(b) < depth.get(a) + 1) {
                if (i === nodes.size)
                    return { links, depth, ok: false };
                depth.set(b, depth.get(a) + 1);
            }
    return { links, depth, ok: true };
}
function compartmentRows(entry, all, profile) {
    const result = [];
    const record = entry.definition.record, requirement = object(metadata(record, 'x_requirement')), diagram = object(metadata(record, 'x_diagram'));
    if (isChenFamily(profile))
        return [];
    if (profile === 'chebotko.logical@1') {
        // Chebotko table card: one two-cell row per column, `name: type` and the K / C↑ / C↓ / S marker.
        for (const member of memberRecords(entry, all)) {
            const props = object(member.record.properties), meta = object(metadata(member.record, 'x_member')), content = object(member.record.content);
            const marker = props.key === 'partition' ? 'K' : props.key === 'clustering' ? 'C' + (props.sort === 'desc' ? '↓' : '↑') : meta.static ? 'S' : '';
            const type = str(content.datatype) || str(props.datatype), shape = str(props.shape);
            const kind = ['set', 'array', 'map'].includes(shape) ? { set: 'set', array: 'list', map: 'map' }[shape] : '';
            const detail = kind && type && !type.includes('<') ? kind + '<' + type + '>' : type || kind;
            const label = titleOf(member.record) + (detail ? ': ' + detail : '');
            result.push({ group: 'columns', label, style: {}, source: member, cells: [label, marker] });
        }
        return result;
    }
    if (profile === 'dimensional.star@1') {
        // Fact: grain, measures, keys. Dimension: keys, levels (fine to coarse), attributes.
        const dim = object(metadata(record, 'x_dim')), fact = record.role === 'fact', levels = dimensionLevels(entry, all), order = ['measures', 'keys', 'levels', 'attributes'];
        if (dim.grain)
            result.push({ group: 'grain', label: 'grain: ' + str(dim.grain), style: { 'font-style': 'italic' } });
        const rows = memberRecords(entry, all).map((member, i) => {
            const d = object(metadata(member.record, 'x_dim')), c = object(member.record.content), depth = levels.depth.get(refKey(member.ref)), type = str(c.datatype, str(c.type));
            const kind = str(d.kind, depth !== undefined ? 'level' : c.key ?? pathValue(member.record, 'properties.key') ? 'key' : fact ? 'measure' : 'attribute');
            const tags = [d.additivity === 'semi' || d.additivity === 'non' ? str(d.additivity) : '', kind === 'degenerate' ? 'DD' : '', d.scd !== undefined ? 'SCD' + String(d.scd) : ''].filter(Boolean).join(', ');
            return { group: kind === 'measure' ? 'measures' : kind === 'key' || kind === 'degenerate' ? 'keys' : kind === 'level' ? 'levels' : 'attributes', label: titleOf(member.record) + (type ? ': ' + type : '') + (tags ? ' [' + tags + ']' : ''), style: {}, source: member, rank: (depth ?? 0) * 1e4 + i };
        });
        rows.sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group) || a.rank - b.rank);
        return [...result, ...rows.map(({ rank, ...row }) => row)];
    }
    if (['req.requirement', 'sysml.requirement'].includes(str(record.role))) {
        for (const key of ['code', 'text'])
            if (diagram[key])
                result.push({ group: 'requirement', label: String(diagram[key]), style: {} });
    }
    for (const key of ['id', 'owner', 'acceptance', 'state'])
        if (requirement[key])
            result.push({ group: 'requirement', label: `${key} = ${typeof requirement[key] === 'string' ? requirement[key] : JSON.stringify(requirement[key])}`, style: {} });
    const recordMeta = object(metadata(record, 'x_record'));
    if (recordMeta.reference)
        result.push({ group: 'reference', label: str(recordMeta.reference), style: {} });
    const state = object(metadata(record, 'x_state'));
    for (const key of ['entry', 'do', 'exit'])
        if (state[key])
            result.push({ group: 'behavior', label: `${key} / ${str(state[key])}`, style: {} });
    for (const item of array(state.internal))
        result.push({ group: 'internal', label: str(item), style: {} });
    const members = memberRecords(entry, all);
    for (const member of members) {
        const meta = object(metadata(member.record, 'x_member')), content = object(member.record.content), block = object(metadata(member.record, 'x_block'));
        if (str(member.record.role).toLowerCase().includes('port') || str(member.record.role) === 'ui.region' || metadata(member.record, 'x_pin') || profile === 'orm.basic@1' && record.role === 'orm.facttype')
            continue;
        const kind = str(meta.kind, 'attribute');
        const visibility = { public: '+', private: '-', protected: '#', package: '~' }[str(meta.visibility)] ?? '';
        const part = object(metadata(member.record, 'x_part')), flow = object(metadata(member.record, 'x_flow'));
        const classifier = resolveRecord(all, part.classifier, member.file) ?? (part.classifier ? all.find(candidate => candidate.file === member.file && (candidate.ref.id === part.classifier || candidate.record.name === part.classifier)) : undefined);
        const suffix = str(content.type) || str(content.datatype) || (classifier ? titleOf(classifier.record) : str(part.classifier).replace(/^declared-classifier:/, '')), multiplicity = str(meta.multiplicity, str(part.multiplicity)), modifiers = array(meta.modifiers).map(String);
        const value = content.value, unit = object(metadata(member.record, 'x_unit'));
        const text = `${flow.direction ? str(flow.direction) + ' ' : ''}${visibility}${meta.derived ? '/' : ''}${titleOf(member.record)}${kind === 'operation' && !titleOf(member.record).includes('(') ? '()' : ''}${suffix ? ': ' + suffix : ''}${multiplicity ? ' [' + multiplicity + ']' : ''}${value !== undefined ? ' = ' + String(value) : ''}${modifiers.length ? ' {' + modifiers.join(', ') + '}' : ''}${unit.unit ? ' [' + str(unit.unit) + (unit.quantity ? '; ' + str(unit.quantity) : '') + ']' : ''}`;
        result.push({ group: str(block.compartment, kind === 'operation' ? 'operations' : kind === 'literal' ? 'literals' : 'attributes'), label: text, style: { ...(meta.static ? { 'text-decoration': 'underline' } : {}), ...(meta.abstract ? { 'font-style': 'italic' } : {}) }, source: member });
    }
    const vsm = object(metadata(record, 'x_vsm'));
    for (const key of ['va', 'nva'])
        if (vsm[key] !== undefined)
            result.push({ group: 'process data', label: `${key.toUpperCase()}: ${String(vsm[key])} ${str(vsm.unit)}`, style: {} });
    const rawValues = metadata(record, 'x_values'), values = array(Array.isArray(rawValues) ? rawValues : object(rawValues).values);
    if (values.length)
        result.push({ group: 'value constraints', label: '{' + values.map(String).join(', ') + '}', style: {} });
    const derive = metadata(record, 'x_derive');
    if (derive)
        result.push({ group: 'derivation', label: typeof derive === 'string' ? derive : str(object(derive).text), style: {} });
    if (profile === 'family.tree@1') {
        const birth = metadata(record, 'x_birth'), death = metadata(record, 'x_death');
        if (birth !== undefined || death !== undefined)
            result.push({ group: 'dates', label: `${birth ?? '?'} – ${death ?? ''}`, style: {} });
    }
    const instance = object(metadata(record, 'x_instance')), classifier = resolveRecord(all, instance.classifier, entry.definition.file);
    if (classifier)
        result.push({ group: 'instance', label: ': ' + titleOf(classifier.record), style: {} });
    for (const [name, value] of Object.entries(object(instance.slots)))
        result.push({ group: 'slots', label: `${name} = ${typeof value === 'string' ? value : JSON.stringify(value)}`, style: {} });
    for (const extension of array(object(metadata(record, 'x_usecase')).extension_points))
        result.push({ group: 'extension points', label: str(extension), style: {} });
    if ((profile === 'erd.crowfoot@1' || profile === 'cube.dimensional@1' || profile === 'bi.analytics@1') && !members.length && entry.appearance?.record.body !== 'title') {
        let data = object(record.data);
        const source = resolveRecord(all, data.source, entry.definition.file);
        if (source?.owner === 'data')
            data = source.record;
        if (!Array.isArray(data.rows))
            data = object(data.snapshot);
        const columns = array(data.columns).map(object), visibility = { ...object(record.column_visibility), ...object(entry.appearance?.record.column_visibility) };
        for (const row of array(data.rows))
            result.push({ group: 'fields', label: array(row).filter((_, index) => visibility[str(columns[index]?.id)] !== 'hidden').map(value => value === null ? '' : String(value)).join('  '), style: {} });
    }
    const boxed = object(metadata(record, 'x_boxed'));
    if (boxed.form === 'literal' || boxed.form === 'invocation')
        result.push({ group: 'boxed ' + str(boxed.form), label: str(boxed.text), style: {} });
    if (boxed.form === 'context' || boxed.form === 'relation')
        for (const entry of array(boxed.entries).map(object))
            result.push({ group: 'boxed ' + str(boxed.form), label: `${str(entry.name)}: ${str(entry.text)}`, style: {}, cells: [str(entry.name), str(entry.text)] });
    const pack = object(metadata(record, 'x_pack')), ownerPackage = resolveRecord(all, pack.package, entry.definition.file);
    if (pack.visibility || ownerPackage)
        result.push({ group: 'package', label: [pack.visibility, ownerPackage ? 'package ' + titleOf(ownerPackage.record) : ''].filter(Boolean).join(' · '), style: {} });
    const evidence = object(metadata(record, 'x_evidence'));
    if (evidence.result)
        result.push({ group: 'evidence', label: `${str(evidence.result)} · ${str(evidence.observed_at)}`, style: {} });
    const choreography = resolveRecord(all, object(metadata(record, 'x_contract')).choreography, entry.definition.file);
    if (choreography)
        result.push({ group: 'service contract', label: 'choreography: ' + titleOf(choreography.record), style: {} });
    const continuation = object(metadata(record, 'x_continuation'));
    if (continuation.key)
        result.push({ group: 'continuation', label: `${str(continuation.side)} ${str(continuation.key)}${recordMeta.continuation_page ? ' · page ' + String(recordMeta.continuation_page) : ''}`.trim(), style: {} });
    const jump = resolveRecord(all, object(metadata(record, 'x_jump')).target, entry.definition.file);
    if (jump)
        result.push({ group: 'control', label: 'jump ' + titleOf(jump.record), style: {} });
    const c4 = array(object(metadata(record, 'x_c4tag')).tags);
    if (c4.length)
        result.push({ group: 'tags', label: c4.map(String).join(', '), style: {} });
    const interfaces = object(metadata(record, 'x_interfaces'));
    for (const key of ['provides', 'requires']) {
        const names = array(interfaces[key]).map(ref => resolveRecord(all, ref, entry.definition.file)).filter((record) => !!record).map(record => titleOf(record.record));
        if (names.length)
            result.push({ group: 'interfaces', label: key + ': ' + names.join(', '), style: {} });
    }
    const sentry = object(metadata(record, 'x_sentry'));
    if (sentry.if_part)
        result.push({ group: 'criterion', label: '[' + str(sentry.if_part) + ']', style: {} });
    if (state.submachine) {
        const view = resolveRecord(all, state.submachine, entry.definition.file);
        if (view)
            result.push({ group: 'behavior', label: 'ref ' + titleOf(view.record), style: {} });
    }
    for (const constraint of array(metadata(record, 'x_timeconstraint')))
        result.push({ group: 'time constraints', label: str(constraint), style: {} });
    return result.flatMap(row => { if (row.cells)
        return [row]; const words = row.label.split(/\s+/), lines = []; for (const word of words) {
        const last = lines.at(-1);
        if (last && last.length + word.length < 65)
            lines[lines.length - 1] = last + ' ' + word;
        else
            lines.push(word);
    } return lines.map(label => ({ ...row, label })); });
}
function glyphStyle(entry, profile) {
    const render = roleDescriptor(str(entry.definition.record.role))?.render ?? {}, borderWidth = num(styled(entry, 'border.width', 0));
    return { fill: str(styled(entry, 'background.color', styled(entry, 'symbol.fill', render.fill)), profile.startsWith('wireframe.') ? '#f8fafc' : '#fff'), stroke: str(styled(entry, borderWidth > 0 ? 'border.color' : 'symbol.color', render.colour), '#475569'), width: borderWidth > 0 ? borderWidth : num(styled(entry, 'symbol.width', 1.5), 1.5), look: str(pathValue(entry.effective, 'style.look')), seed: num(pathValue(entry.effective, 'style.seed'), 42), roughness: num(pathValue(entry.effective, 'style.roughness'), 1) };
}
function decorateNode(entry, all, profile, preserveBounds = false) {
    if (entry.standalone)
        return entry;
    const record = entry.definition.record, role = str(record.role), effective = entry.effective;
    // Crow's-foot changes relation notation; its progressive entity body keeps
    // the same measured columns/draft editor presentation as native DDN.
    if ((profile === 'erd.crowfoot@1' || profile === 'cube.dimensional@1' || profile === 'bi.analytics@1') && entry.item.primitives.length && ['columns', 'draft', 'notes'].includes(str(entry.appearance?.record.body, str(effective.body))))
        return entry;
    let bounds = preserveBounds ? entry.item.bounds : dimensions(entry, profile);
    const rows = compartmentRows(entry, all, profile), { fill, stroke, width } = glyphStyle(entry, profile), textScale = num(pathValue(effective, 'style.font_size'), 16) / 16;
    const nativeCard = !role.includes('.') && !!roleDescriptor(role), title = typeof entry.appearance?.record.title === 'string' ? entry.appearance.record.title : titleOf(record), decorated = rows.length > 0 && !role.startsWith('ladder.');
    if (nativeCard && !isChenFamily(profile)) {
        const header = coreCardText(role, title, bounds.width, textScale);
        if (!preserveBounds && pathValue(effective, 'size.height') === undefined)
            bounds = { ...bounds, height: Math.max(bounds.height, header.height) };
    }
    if (role === 'orm.facttype')
        bounds = { ...bounds, height: Math.max(bounds.height, 112 + rows.length * 24) };
    const levels = profile === 'dimensional.star@1' ? dimensionLevels(entry, all) : undefined, lanes = levels?.ok ? levels.links.length * 8 : 0;
    if (decorated)
        bounds = { ...bounds, height: Math.max(bounds.height, (58 + rows.length * 23 + new Set(rows.map(r => r.group)).size * 18) * Math.max(1, textScale) + (nativeCard ? coreCardText(role, title, bounds.width, textScale).height : 0)), width: Math.max(bounds.width, ...rows.map(r => Math.min(520, r.label.length * 7 * textScale + 24 + lanes))) };
    const typed = role.startsWith('uaf.') || role.startsWith('req.') || role.startsWith('sysml.') || role.startsWith('soaml.') || ['uml.class', 'uml.device', 'uml.executionenv', 'uml.artifact', 'uml.interface', 'uml.enumeration', 'uml.stereotype', 'uml.metaclass', 'c4.component', 'c4.deploymentnode', 'sdl.signalset', 'sdl.procedure', 'flow.offpage', 'idef0.activity'].includes(role);
    const actorType = roleDescriptor(role)?.render.silhouette === 'actor';
    const typeName = str(roleDescriptor(role)?.render.text_label, role.slice(role.indexOf('.') + 1));
    const typeLines = typed ? wrapCell(`«${typeName}»`, Math.max(8, bounds.width - 24), value => value.length * 11 * textScale * .6, 64).lines : [];
    const titleLines = wrapCell(title, Math.max(8, bounds.width - 24), value => value.length * 15 * textScale * .6, 64).lines;
    const typeHeight = typeLines.length * 13 * textScale;
    const header = nativeCard ? coreCardText(role, title, bounds.width, textScale) : undefined;
    const headingHeight = header?.height ?? (12 + typeHeight + titleLines.length * 18 * textScale + 10);
    if (!preserveBounds && pathValue(effective, 'size.height') === undefined && (decorated || typed && !actorType))
        bounds = { ...bounds, height: Math.max(bounds.height, headingHeight + (decorated ? (rows.length * 23 + new Set(rows.map(row => row.group)).size * 18 + 8) * Math.max(1, textScale) : 0)) };
    let primitives = nodeGlyph(role, record, bounds, { profile, title: decorated || typed && !actorType ? '' : title, textScale, ...glyphStyle(entry, profile) });
    if (role === 'ui.image')
        for (const member of memberRecords(entry, all)) {
            const area = object(object(metadata(member.record, 'x_ui')).bounds);
            if (str(member.record.role) !== 'ui.region' || area.width === undefined)
                continue;
            primitives.push(...nodeGlyph('ui.region', member.record, { x: bounds.x + num(area.x) * bounds.width, y: bounds.y + num(area.y) * bounds.height, width: num(area.width) * bounds.width, height: num(area.height) * bounds.height }, { profile, title: titleOf(member.record) }));
        }
    if (typed)
        for (const [i, value] of typeLines.entries())
            primitives.push(label(value, bounds.x + bounds.width / 2, actorType ? bounds.y - 8 - (typeLines.length - 1 - i) * 13 * textScale : bounds.y + 16 * textScale + i * 13 * textScale, 11, stroke, { 'text-anchor': 'middle' }));
    if (decorated || typed && !actorType) {
        const lines = header?.titleLines ?? titleLines, titleX = header ? bounds.x + header.titleOffset + header.titleWidth / 2 : bounds.x + bounds.width / 2;
        const firstY = decorated ? bounds.y + (header ? 20 * textScale : 12 + typeHeight + 15 * textScale) : bounds.y + Math.max(12 + typeHeight + 15 * textScale, typeHeight + (bounds.height - typeHeight) / 2 - (lines.length - 1) * 9 * textScale + 5 * textScale);
        for (const [i, value] of lines.entries())
            primitives.push(label(value, titleX, firstY + i * 18 * textScale, 15, '#1e293b', { 'text-anchor': 'middle', 'font-weight': 600, ...(profile.startsWith('uml.object') ? { 'text-decoration': 'underline' } : {}) }));
    }
    const rowY = new Map();
    if (decorated) {
        let y = bounds.y + headingHeight, group = '';
        for (const row of rows) {
            if (group !== row.group) {
                if (levels)
                    y += 6;
                // The previous row's text sits on its baseline at y; leave room for its descenders before the next separator.
                if (group)
                    y += 7 * Math.max(1, textScale);
                primitives.push(line([bounds.x, y], [bounds.x + bounds.width, y], stroke, .8));
                if (profile.startsWith('sysml.') || profile.startsWith('soaml.') || profile.startsWith('uml.') || profile === 'orm.basic@1' || levels) {
                    y += 14 * Math.max(1, textScale);
                    primitives.push(label(row.group.toUpperCase(), bounds.x + 8, y, 10, '#64748b'));
                }
                group = row.group;
            }
            y += 22 * Math.max(1, textScale);
            if (row.cells) {
                const split = bounds.x + bounds.width * .35;
                primitives.push(box({ x: bounds.x, y: y - 17, width: bounds.width, height: 22 }, 'none', stroke, .7), line([split, y - 17], [split, y + 5], stroke, .7), label(row.cells[0] ?? '', bounds.x + 8, y, 12), label(row.cells[1] ?? '', split + 8, y, 12));
            }
            else
                primitives.push(label(row.label, bounds.x + 10, y, 13, '#1e293b', row.style));
            if (row.source)
                rowY.set(refKey(row.source.ref), y - 4);
        }
        // The level tree: each part connector runs in its own lane at the right edge, fine to coarse.
        if (levels?.ok)
            levels.links.forEach(([a, b], k) => {
                const ya = rowY.get(a), yb = rowY.get(b), right = bounds.x + bounds.width - 6, x = right - 8 - k * 8;
                if (ya !== undefined && yb !== undefined)
                    primitives.push(path(`M${right},${ya}H${x}V${yb}H${right}`, 'none', stroke, 1), polygon([[right, yb], [right - 5, yb - 3], [right - 5, yb + 3]], stroke, stroke, 1));
            });
    }
    const template = metadata(record, 'x_template');
    if (template) {
        const parameters = typeof template === 'string' ? [template] : array(object(template).parameters).map(value => typeof value === 'string' ? value : [object(value).name, object(value).type ? ': ' + str(object(value).type) : '', object(value).default ? ' = ' + String(object(value).default) : ''].join(''));
        const values = parameters.length ? parameters : ['template'], height = values.length * 14 + 10, top = bounds.y - height + 8, width = Math.max(80, Math.min(bounds.width, Math.max(...values.map(value => value.length)) * 6 + 12)), left = bounds.x + bounds.width - width + 10;
        primitives.push(box({ x: left, y: top, width, height }, '#fff', stroke, 1, '4 3'), ...values.map((value, i) => label(value, left + 6, top + 14 + i * 14, 10)));
    }
    if (role === 'orm.facttype') {
        const roles = memberRecords(entry, all), cellWidth = Math.min(80, (bounds.width - 24) / Math.max(2, roles.length));
        roles.forEach((member, i) => {
            const flags = object(metadata(member.record, 'x_role'));
            primitives.push(label(titleOf(member.record), bounds.x + 12 + (i + .5) * cellWidth, bounds.y + bounds.height - 14, 12, stroke, { 'text-anchor': 'middle' }));
            if (flags.uniqueness)
                primitives.push(line([bounds.x + 12 + i * cellWidth + 3, bounds.y + bounds.height - 34], [bounds.x + 12 + (i + 1) * cellWidth - 3, bounds.y + bounds.height - 34], '#475569', 2));
            if (flags.mandatory)
                primitives.push(oval({ x: bounds.x + 12 + (i + .5) * cellWidth - 3, y: bounds.y + bounds.height - 4, width: 6, height: 6 }, '#334155', '#334155'));
        });
        const objectified = object(metadata(record, 'x_objectified'));
        if (objectified.name)
            primitives.push(box({ x: bounds.x - 12, y: bounds.y - 20, width: bounds.width + 24, height: bounds.height + 32 }, 'none', '#475569', 1, '5 3'), label(str(objectified.name), bounds.x + 3, bounds.y - 6, 12));
    }
    const subdiagram = metadata(record, 'x_subdiagram');
    if (subdiagram) {
        const raw = object(subdiagram).view, target = resolveRecord(all, raw, entry.definition.file) ?? all.find(item => item.file === entry.definition.file && (item.ref.id === raw || item.record.name === raw));
        primitives.push(label('ref ' + (target ? titleOf(target.record) : str(raw)), bounds.x + 7, bounds.y + bounds.height - 6, 11, stroke));
    }
    const use = object(metadata(record, 'x_use'));
    if (use.arguments)
        primitives.push(label('(' + array(use.arguments).map(String).join(', ') + ')', bounds.x + 8, bounds.y + bounds.height + 16, 11, stroke));
    if (use.gates)
        array(use.gates).forEach((gate, i) => primitives.push(box({ x: bounds.x - 4, y: bounds.y + 18 + i * 18, width: 8, height: 8 }, '#fff', stroke), label(str(gate), bounds.x + 9, bounds.y + 25 + i * 18, 10)));
    const ports = memberRecords(entry, all).filter(member => /port/i.test(str(member.record.role)) || metadata(member.record, 'x_port') || metadata(member.record, 'x_fbd') || metadata(member.record, 'x_icom') || metadata(member.record, 'x_pin'));
    ports.forEach((port, i) => {
        const content = object(port.record.content), p = object(metadata(port.record, 'x_port')), fbd = object(metadata(port.record, 'x_fbd')), icom = object(metadata(port.record, 'x_icom'));
        const side = str(content.side, str(pathValue(port.record, 'properties.side'), str(icom.type, str(content.direction) === 'output' ? 'east' : 'west')));
        const fraction = num(content.fraction, num(pathValue(port.record, 'properties.fraction'), (i + 1) / (ports.length + 1)));
        const x = side === 'north' || side === 'control' || side === 'south' || side === 'mechanism' ? bounds.x + bounds.width * fraction : side === 'east' || side === 'output' ? bounds.x + bounds.width : bounds.x;
        const y = side === 'north' || side === 'control' ? bounds.y : side === 'south' || side === 'mechanism' ? bounds.y + bounds.height : bounds.y + bounds.height * fraction;
        const pb = { x: x - 6, y: y - 6, width: 12, height: 12 };
        primitives.push(box(pb, p.type === 'full' ? '#cbd5e1' : '#fff', stroke), label(`${p.type ? '«' + str(p.type) + '» ' : ''}${p.conjugated ? '~' : ''}${titleOf(port.record)}${p.multiplicity ? ' [' + str(p.multiplicity) + ']' : ''}${fbd.type ? ': ' + str(fbd.type) : ''}`, ...portLabelAt(side, x, y), 10, stroke, portLabelAnchor(side)));
        if (fbd.negated)
            primitives.push(oval({ x: x - 4, y: y - 4, width: 8, height: 8 }, '#fff', stroke));
        const service = object(metadata(port.record, 'x_service'));
        if (service.kind)
            primitives.push(label(service.kind === 'request' ? '«Request»' : '«Service»', x + 8, y + 16, 9, stroke));
        if (object(metadata(port.record, 'x_pin')).streaming)
            primitives.push(label('≫', x - 5, y + 4, 10, stroke));
        array(p.nested).forEach((nested, index) => { primitives.push(box({ x: x + index * 11 - 4, y: y + 12, width: 9, height: 9 }, '#fff', stroke), label(str(object(nested).name), x + index * 11, y + 31, 8)); });
    });
    if (role === 'ladder.jump') {
        const target = resolveRecord(all, object(metadata(record, 'x_jump')).target, entry.definition.file);
        if (target)
            primitives.push(label('→ ' + titleOf(target.record), bounds.x + 4, bounds.y + bounds.height + 16, 11, stroke));
    }
    const status = str(pathValue(record, 'design.state'), 'draft');
    primitives.push({ kind: 'ellipse', bounds: { x: bounds.x + bounds.width - 10, y: bounds.y - 4, width: 8, height: 8 }, paint: { fill: status === 'accepted' ? '#15803d' : status === 'in-review' ? '#7c3aed' : status === 'in-progress' ? '#2563eb' : '#d97706', stroke: '#fff', 'stroke-width': 1, 'ddn-design-status': status } });
    const imageRef = pathValue(effective, 'background.image'), asset = imageRef ? resolveRecord(all, imageRef, entry.definition.file) : undefined;
    if (asset)
        primitives.push({ kind: 'image', assetId: refKey(asset.ref), bounds: { x: bounds.x + 8, y: bounds.y + 8, width: 24, height: 24 } });
    const look = str(pathValue(effective, 'style.look'));
    if (look === 'neo' && primitives[0]) {
        const shadow = shadowPrimitive(primitives[0]);
        if (shadow)
            primitives.unshift(shadow);
    }
    return changed(entry, bounds, primitives, `${profile}; ${role}; ${status}`);
}
function chen(entries, all, profile, diagnostics, unavailable, view, frame, effective) {
    const direct = (owner) => memberRecords(owner, all).filter(member => { const parent = resolveRecord(all, member.record.parent ?? pathValue(member.record, 'content.parent'), member.file); return !parent || refKey(parent.ref) === refKey(owner.definition.ref); });
    const span = (owner, level = 0, trail = new Set()) => { const key = refKey(owner.definition.ref); if (level > 8 || trail.has(key))
        return 155; const next = new Set(trail); next.add(key); const children = direct(owner); return Math.max(155, children.reduce((sum, member) => sum + span({ ...owner, definition: member }, level + 1, next), 0)); };
    const originals = entries.filter(e => e.definition.record.category !== 'relation'), attributeWidth = Math.max(240, ...originals.map(node => span(node))), edges = entries.filter(e => e.definition.record.category === 'relation'), nodes = layoutGraph(originals, edges, all, profile, frame, view, { ...effective, layout: { ...object(effective?.layout ?? view.record.layout), gap: attributeWidth + 80, row_gap: 360 } });
    const result = nodes.map(node => decorateNode(node, all, profile, true));
    for (const node of [...result]) {
        const b = node.item.bounds, weak = object(metadata(node.definition.record, 'x_chen')).weak;
        if (weak && !node.standalone)
            result[result.indexOf(node)] = changed(node, b, [...node.item.primitives, box({ x: b.x + 5, y: b.y + 5, width: b.width - 10, height: b.height - 10 }, 'none')]);
        const visit = (parent, parentBounds, members, level, trail) => {
            const spans = members.map(member => span({ ...node, definition: member }, level, trail)), total = spans.reduce((sum, value) => sum + value, 0);
            let cursor = parentBounds.x + parentBounds.width / 2 - total / 2;
            members.forEach((member, i) => {
                const key = refKey(member.ref);
                if (trail.has(key) || level > 8) {
                    diagnostics.push({ code: 'chen-attribute-depth', severity: 'warning', message: 'Attribute expansion is cyclic or exceeds eight nested levels.', target: member.ref });
                    unavailable.push('chen-attributes:' + key);
                    return;
                }
                const next = new Set(trail);
                next.add(key);
                const meta = object(metadata(member.record, 'x_chen')), bounds = { x: cursor + (spans[i] - 135) / 2, y: parentBounds.y + parentBounds.height + 70, width: 135, height: 48 };
                cursor += spans[i];
                const ps = [line(boundaryPoint(parentBounds, center(bounds)), boundaryPoint(bounds, center(parentBounds))), oval(bounds, '#fff', '#64748b', 1.3, meta.derived ? '5 3' : undefined)];
                if (meta.multivalued)
                    ps.push(oval({ x: bounds.x + 4, y: bounds.y + 4, width: bounds.width - 8, height: bounds.height - 8 }, 'none', '#64748b'));
                ps.push(label(titleOf(member.record), bounds.x + bounds.width / 2, bounds.y + 29, 13, '#1e293b', { 'text-anchor': 'middle', ...(meta.key || pathValue(member.record, 'content.key') === 'primary' ? { 'text-decoration': 'underline' } : {}) }));
                if (meta.partial_key)
                    ps.push(line([bounds.x + 18, bounds.y + 34], [bounds.x + bounds.width - 18, bounds.y + 34], '#475569', 1, '4 3'));
                result.push(mark(node, member, 'attribute:' + key, bounds, ps, `Generated Chen attribute of ${titleOf(parent.record)}; source field identity`));
                const childEntry = { ...node, definition: member };
                visit(member, bounds, direct(childEntry), level + 1, next);
            });
        };
        visit(node.definition, b, direct(node), 0, new Set([refKey(node.definition.ref)]));
    }
    for (const edge of edges) {
        const participants = [endEntry(edge, 0, nodes, all), endEntry(edge, 1, nodes, all)].filter((v) => !!v);
        for (const end of array(object(metadata(edge.definition.record, 'x_nary')).ends)) {
            const target = resolveRecord(all, object(end).element, edge.definition.file);
            const node = target && nodes.find(n => refKey(n.definition.ref) === refKey(target.ref));
            if (node && !participants.includes(node))
                participants.push(node);
        }
        if (participants.length < 2)
            continue;
        const centers = participants.map(n => center(n.item.bounds)), x = centers.reduce((sum, p) => sum + p[0], 0) / centers.length, y = centers.reduce((sum, p) => sum + p[1], 0) / centers.length;
        const b = { x: x - 58, y: y - 32, width: 116, height: 64 }, ps = [];
        const meta = object(metadata(edge.definition.record, 'x_chen'));
        participants.forEach((node, i) => {
            const p = center(node.item.bounds);
            ps.push(line(boundaryPoint(b, p), boundaryPoint(node.item.bounds, [x, y])));
            const cardinality = object(meta[i === 0 ? 'from' : 'to']);
            const extra = object(array(object(metadata(edge.definition.record, 'x_nary')).ends)[i - 2]);
            const annotation = i > 1 ? [extra.role, extra.multiplicity].filter(Boolean).join(' ') : cardinality.min !== undefined || cardinality.max !== undefined ? `(${cardinality.min ?? '?'},${cardinality.max ?? '?'})` : '';
            if (annotation)
                ps.push(label(annotation, (x + p[0]) / 2, (y + p[1]) / 2 - 5, 11));
        });
        ps.push(polygon([[x, b.y], [b.x + b.width, y], [x, b.y + b.height], [b.x, y]]));
        if (meta.identifying)
            ps.push(polygon([[x, b.y + 5], [b.x + b.width - 8, y], [x, b.y + b.height - 5], [b.x + 8, y]], 'none'));
        const caption = relationCaption(edge, edgeLabel(edge, all), effective);
        if (caption)
            ps.push(label(caption, x, y + 4, 11, '#1e293b', { 'text-anchor': 'middle' }));
        const edgeBounds = finiteBounds([Math.min(b.x, ...centers.map(p => p[0])), Math.min(b.y, ...centers.map(p => p[1]))], [Math.max(b.x + b.width, ...centers.map(p => p[0])), Math.max(b.y + b.height, ...centers.map(p => p[1]))], 12);
        result.push(changed(edge, edgeBounds, ps, `Chen relationship; ${participants.length} participants`));
    }
    const shift = Math.max(0, frame.x + 32 - Math.min(...result.map(entry => entry.item.bounds.x)));
    return result.map(entry => ({ ...entry, item: { ...entry.item, bounds: { ...entry.item.bounds, x: entry.item.bounds.x + shift }, transform: [entry.item.transform[0], entry.item.transform[1], entry.item.transform[2], entry.item.transform[3], entry.item.transform[4] + shift, entry.item.transform[5]], hitTargets: entry.item.hitTargets.map(hit => ({ ...hit, bounds: { ...hit.bounds, x: hit.bounds.x + shift } })) } }));
}
function sequence(entries, all, profile, frame, diagnostics, unavailable, viewProperties) {
    const participants = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation'), result = [];
    const messageY = new Map();
    edges.forEach((edge, i) => messageY.set(refKey(edge.definition.ref), frame.y + 170 + i * 65));
    const positions = new Map();
    const yEnd = frame.y + 210 + Math.max(1, edges.length) * 65;
    participants.forEach((entry, i) => {
        if (entry.definition.record.role === 'msc.hmscref') {
            const b = { x: frame.x + 45 + participants.filter(p => p.definition.record.role === 'msc.hmscref').indexOf(entry) * 380, y: yEnd + 30, width: 350, height: 95 }, sub = object(metadata(entry.definition.record, 'x_subdiagram')), params = array(object(metadata(entry.definition.record, 'x_hmscref')).params);
            result.push(changed(entry, b, [box(b, '#fff', '#475569'), path(`M${b.x},${b.y + 25}H${b.x + 40}L${b.x + 50},${b.y + 15}V${b.y}`, 'none'), label('ref', b.x + 8, b.y + 17, 11), label(titleOf(entry.definition.record), b.x + 15, b.y + 48, 14), label(params.length ? '(' + params.map(String).join(', ') + ')' : '', b.x + 15, b.y + 73, 12)], 'HMSC reference with declared actual parameters'));
            return;
        }
        const b = { x: frame.x + 45 + participants.filter(p => p.definition.record.role !== 'msc.hmscref').indexOf(entry) * 245, y: frame.y + 60, width: 180, height: 60 }, x = b.x + b.width / 2;
        positions.set(refKey(entry.definition.ref), b);
        const creation = edges.find(edge => object(metadata(edge.definition.record, 'x_message')).sort === 'create' && endEntry(edge, 1, participants, all) === entry);
        if (creation)
            b.y = (messageY.get(refKey(creation.definition.ref)) ?? b.y) - b.height / 2;
        const deletion = edges.find(edge => object(metadata(edge.definition.record, 'x_message')).sort === 'delete' && endEntry(edge, 1, participants, all) === entry), end = deletion ? messageY.get(refKey(deletion.definition.ref)) ?? yEnd : yEnd;
        const ps = nodeGlyph(str(entry.definition.record.role), entry.definition.record, b, { title: titleOf(entry.definition.record), profile, ...glyphStyle(entry, profile) });
        for (const [index, constraint] of array(metadata(entry.definition.record, 'x_timeconstraint')).entries())
            ps.push(label(str(constraint), b.x + 4, b.y + b.height + 15 + index * 14, 10, '#475569'));
        ps.push(line([x, b.y + b.height], [x, end], '#64748b', 1, '6 5'));
        if (deletion)
            ps.push(line([x - 9, end - 9], [x + 9, end + 9], '#334155', 2), line([x + 9, end - 9], [x - 9, end + 9], '#334155', 2));
        const activations = array(metadata(entry.definition.record, 'x_activation'));
        if (activations.length)
            activations.forEach((value, index) => {
                const activation = object(value), from = resolveRecord(all, activation.from, entry.definition.file), to = resolveRecord(all, activation.to, entry.definition.file);
                const start = from && messageY.get(refKey(from.ref)), stop = to && messageY.get(refKey(to.ref));
                if (start !== undefined && stop !== undefined)
                    ps.push(box({ x: x - 6 + index * 3, y: Math.min(start, stop), width: 12, height: Math.max(15, Math.abs(stop - start)) }, '#e2e8f0', '#475569'));
            });
        else {
            const calls = edges.filter(edge => endEntry(edge, 1, participants, all) === entry && !['reply', 'delete', 'create', 'lost'].includes(str(object(metadata(edge.definition.record, 'x_message')).sort)));
            for (const edge of calls) {
                const start = messageY.get(refKey(edge.definition.ref)), caller = endEntry(edge, 0, participants, all);
                const reply = edges.find(candidate => messageY.get(refKey(candidate.definition.ref)) > start && endEntry(candidate, 0, participants, all) === entry && endEntry(candidate, 1, participants, all) === caller && (object(metadata(candidate.definition.record, 'x_message')).sort === 'reply' || metadata(candidate.definition.record, 'x_return') === true));
                const stop = reply ? messageY.get(refKey(reply.definition.ref)) : Math.max(start + 32, ...edges.filter(candidate => endEntry(candidate, 0, participants, all) === entry).map(candidate => messageY.get(refKey(candidate.definition.ref))));
                ps.push(box({ x: x - 6, y: start, width: 12, height: Math.max(24, stop - start) }, '#e2e8f0', '#475569'));
            }
        }
        for (const value of array(metadata(entry.definition.record, 'x_invariant'))) {
            const invariant = object(value), after = resolveRecord(all, invariant.after, entry.definition.file), yy = (after && messageY.get(refKey(after.ref)) || b.y + b.height) + 20;
            if (invariant.role)
                ps.push(label(str(invariant.role), x - 70, yy - 3, 9, '#64748b'));
            ps.push(polygon([[x - 70, yy], [x + 70, yy], [x + 80, yy + 12], [x + 70, yy + 24], [x - 70, yy + 24], [x - 80, yy + 12]], '#fff'), label(str(invariant.label), x, yy + 16, 11, '#334155', { 'text-anchor': 'middle' }));
        }
        result.push(changed(entry, { ...b, height: end - b.y + 10 }, ps, `Participant lifeline; ${profile}`));
    });
    for (const edge of edges) {
        const a = endEntry(edge, 0, participants, all), b = endEntry(edge, 1, participants, all);
        if (!a || !b)
            continue;
        const ab = positions.get(refKey(a.definition.ref)), bb = positions.get(refKey(b.definition.ref)), y = messageY.get(refKey(edge.definition.ref));
        if (!ab || !bb) {
            diagnostics.push({ code: 'sequence-participant-required', severity: 'error', message: 'Messages require participant lifelines, not reference boxes.', target: edge.definition.ref });
            unavailable.push('sequence-message:' + refKey(edge.definition.ref));
            continue;
        }
        const message = object(metadata(edge.definition.record, 'x_message')), sort = str(message.sort, metadata(edge.definition.record, 'x_return') ? 'reply' : 'synch');
        let x1 = ab.x + ab.width / 2, x2 = bb.x + bb.width / 2;
        if (sort === 'create')
            x2 = bb.x;
        if (sort === 'lost')
            x2 = x1 + (x2 >= x1 ? 110 : -110);
        if (sort === 'found')
            x1 = x2 + (x1 > x2 ? 110 : -110);
        const ps = [], self = a === b && !['lost', 'found'].includes(sort);
        if (self)
            ps.push(path(`M${x1},${y}H${x1 + 70}V${y + 25}H${x1}`, 'none', '#475569', 1.5, sort === 'reply' ? '6 4' : undefined), ...arrowMarker([x1, y + 25], [x1 + 70, y + 25], sort === 'synch' ? 'filled' : 'open'));
        else
            ps.push(line([x1, y], [x2, y], '#475569', 1.5, sort === 'reply' ? '6 4' : undefined), ...arrowMarker([x2, y], [x1, y], sort === 'synch' ? 'filled' : 'open'));
        if (sort === 'lost' || sort === 'found') {
            const x = sort === 'lost' ? x2 : x1;
            ps.push(oval({ x: x - 5, y: y - 5, width: 10, height: 10 }, '#334155', '#334155'));
        }
        const caption = relationCaption(edge, (message.seq ? '' : String(edges.indexOf(edge) + 1) + ': ') + edgeLabel(edge, all), viewProperties);
        if (caption)
            ps.push(label(caption, (x1 + x2) / 2 + (self ? 35 : 0), y - 8, 12, '#334155', { 'text-anchor': 'middle' }));
        const bounds = finiteBounds([x1, y], [x2 + (self ? 70 : 0), y + 25], 12);
        result.push(changed(edge, bounds, ps, `Message ${sort}; declaration order ${edges.indexOf(edge) + 1}`));
        const fragment = object(metadata(edge.definition.record, 'x_fragment'));
        const drawFragment = (data, level) => {
            if (level > 12) {
                diagnostics.push({ code: 'sequence-fragment-depth', severity: 'warning', message: 'Fragment projection exceeds twelve nested levels.', target: edge.definition.ref });
                unavailable.push('sequence-fragment:' + refKey(edge.definition.ref));
                return;
            }
            const ys = array(data.operands).flatMap(value => array(object(value).messages).map(reference => resolveRecord(all, reference, edge.definition.file)).filter((r) => !!r).map(r => messageY.get(refKey(r.ref))).filter((v) => v !== undefined));
            if (!ys.length)
                return;
            const fb = { x: frame.x + 18 + level * 8, y: Math.min(...ys) - 27, width: Math.max(260, participants.length * 245 - 8 - level * 16), height: Math.max(...ys) - Math.min(...ys) + 65 }, fps = [box(fb, 'none', '#64748b'), polygon([[fb.x, fb.y], [fb.x + 70, fb.y], [fb.x + 70, fb.y + 14], [fb.x + 60, fb.y + 24], [fb.x, fb.y + 24]], '#f8fafc', '#64748b'), label(str(data.operator), fb.x + 6, fb.y + 16, 11)];
            array(data.operands).forEach((value, index) => {
                const operand = object(value), referenced = array(operand.messages).map(ref => resolveRecord(all, ref, edge.definition.file)).filter((r) => !!r), points = referenced.map(r => messageY.get(refKey(r.ref))).filter((v) => v !== undefined), yy = points.length ? Math.min(...points) - 24 : fb.y;
                if (index)
                    fps.push(line([fb.x, yy], [fb.x + fb.width, yy], '#64748b', 1, '5 4'));
                if (operand.guard)
                    fps.push(label('[' + str(operand.guard) + ']', fb.x + 80, yy + 16, 11));
                for (const nested of array(operand.fragments))
                    drawFragment(object(nested), level + 1);
            });
            result.push(mark(edge, edge.definition, `fragment:${level}:${result.length}`, fb, fps, `Combined fragment ${str(data.operator)}`));
        };
        if (fragment.operator)
            drawFragment(fragment, 0);
    }
    return result;
}
function timing(entries, all, profile, frame, diagnostics, unavailable, viewProperties) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const parsed = nodes.map(node => ({ node, states: array(metadata(node.definition.record, 'x_states')).map((value) => Array.isArray(value) ? { at: value[0], state: value[1] } : object(value)).map(value => ({ at: num(value.at, num(value.time, NaN)), state: str(value.state, str(value.value)), duration: str(value.duration), slew: str(value.slew) })) }));
    const times = parsed.flatMap(row => [...row.states.map(state => state.at), ...row.states.flatMap(state => (state.duration.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number)), ...array(metadata(row.node.definition.record, 'x_timeconstraint')).flatMap(value => (String(value).match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number))]).filter(Number.isFinite), min = Math.min(0, ...times), max = Math.max(1, ...times), plotX = frame.x + 170, plotW = Math.max(600, frame.width - 210), result = [];
    const sx = (time) => plotX + (time - min) / (max - min) * plotW;
    parsed.forEach(({ node, states }, row) => {
        const b = { x: frame.x + 25, y: frame.y + 65 + row * 165, width: plotW + 150, height: 145 }, labels = [...new Set(states.map(v => v.state))];
        if (!states.length || states.some((state, i) => !Number.isFinite(state.at) || !state.state || i > 0 && state.at <= states[i - 1].at)) {
            diagnostics.push({ code: 'timing-states-invalid', severity: 'error', target: node.definition.ref, message: 'Timing states require named values at finite, strictly increasing declared times.' });
            unavailable.push('timing:' + refKey(node.definition.ref));
            result.push(changed(node, b, [label(titleOf(node.definition.record), b.x, b.y + 20), label('Incomplete timing states', plotX, b.y + 60, 13, '#9f1239')]));
            return;
        }
        const sy = (state) => b.y + 32 + labels.indexOf(state) * 70 / Math.max(1, labels.length - 1), ps = [label(titleOf(node.definition.record), b.x, b.y + 16, 14), line([plotX, b.y + 118], [plotX + plotW, b.y + 118], '#94a3b8')];
        labels.forEach(state => ps.push(label(state, plotX - 10, sy(state) + 4, 11, '#64748b', { 'text-anchor': 'end' })));
        let d = `M${sx(states[0].at)},${sy(states[0].state)}`;
        states.forEach((state, i) => {
            if (i)
                d += `H${sx(state.at)}V${sy(state.state)}`;
            if (state.duration)
                ps.push(label(state.duration, sx(state.at) + 10, sy(state.state) - 23, 11, '#475569'));
            if (state.slew)
                ps.push(label(state.slew, sx(state.at) + 10, sy(state.state) + 20, 10, '#475569'));
            const until = states[i + 1]?.at ?? max;
            if (until > state.at)
                ps.push(label(state.state, (sx(state.at) + sx(until)) / 2, sy(state.state) - 8, 11, '#334155', { 'text-anchor': 'middle' }));
            ps.push(line([sx(state.at), b.y + 115], [sx(state.at), b.y + 122], '#64748b'), label(String(state.at), sx(state.at), b.y + 138, 10, '#475569', { 'text-anchor': 'middle' }));
        });
        d += `H${plotX + plotW}`;
        ps.push(path(d, 'none', glyphStyle(node, profile).stroke, 2));
        const constraint = metadata(node.definition.record, 'x_timeconstraint');
        if (constraint)
            ps.push(label(typeof constraint === 'string' ? constraint : Array.isArray(constraint) ? constraint.map(String).join('; ') : str(object(constraint).text, str(object(constraint).label)), plotX, b.y + 155, 10, '#475569'));
        for (const value of array(metadata(node.definition.record, 'x_duration'))) {
            const span = object(value), from = num(span.from), to = num(span.to);
            const yy = b.y + 12;
            ps.push(line([sx(from), yy], [sx(to), yy]), line([sx(from), yy - 4], [sx(from), yy + 4]), line([sx(to), yy - 4], [sx(to), yy + 4]), label(str(span.label, `{${from}..${to}}`), (sx(from) + sx(to)) / 2, yy - 7, 11, '#475569', { 'text-anchor': 'middle' }));
        }
        result.push(changed(node, b, ps, `Timing band; ${states.length} state changes; ${profile}`));
    });
    for (const edge of edges) {
        const a = endEntry(edge, 0, nodes, all), b = endEntry(edge, 1, nodes, all), at = num(object(metadata(edge.definition.record, 'x_message')).at, NaN);
        if (!a || !b || !Number.isFinite(at))
            continue;
        const y1 = frame.y + 115 + nodes.indexOf(a) * 165, y2 = frame.y + 115 + nodes.indexOf(b) * 165, x = sx(at);
        result.push(changed(edge, finiteBounds([x, y1], [x, y2], 15), [line([x, y1], [x, y2]), ...arrowMarker([x, y2], [x, y1]), ...(relationCaption(edge, edgeLabel(edge, all), viewProperties) ? [label(relationCaption(edge, edgeLabel(edge, all), viewProperties), x + 8, (y1 + y2) / 2, 11)] : [])], 'Timestamp-anchored lifeline message'));
    }
    return result;
}
/**
 * quadrant.chart@1 (item 1.12a): a square plot split by two axes into four named quadrants;
 * items are dots at x_quadrant.x / x_quadrant.y (0-1, y upward). Items without both scores are
 * listed under the plot; notes stand to the right. assoc connectors are ordinary arrows.
 */
function quadrant(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const size = 520, left = frame.x + 90, top = frame.y + 80, mid = size / 2, ink = '#334155', rule = '#94a3b8';
    const score = (e, axis) => { const v = object(metadata(e.definition.record, 'x_quadrant'))[axis]; return typeof v === 'number' && v >= 0 && v <= 1 ? v : undefined; };
    const placed = [], unplaced = [], notes = [];
    for (const node of nodes) {
        if (node.definition.record.role === 'note') {
            notes.push(node);
            continue;
        }
        const x = score(node, 'x'), y = score(node, 'y');
        if (x === undefined || y === undefined) {
            unplaced.push(node);
            continue;
        }
        const cx = left + x * size, cy = top + (1 - y) * size, title = titleOf(node.definition.record), width = graphLabelBounds(title, 0, 0, 13).width;
        const bounds = { x: cx - 7, y: cy - 9, width: width + 22, height: 18 };
        placed.push(changed(node, bounds, [oval({ x: cx - 6, y: cy - 6, width: 12, height: 12 }, '#2563eb', '#1e3a8a', 1.2), label(title, cx + 11, cy + 4, 13, ink)], title));
    }
    unplaced.forEach((node, i) => {
        const title = titleOf(node.definition.record), y = top + size + 64 + i * 22;
        placed.push(changed(node, { x: left, y: y - 14, width: graphLabelBounds(title, 0, 0, 13).width + 22, height: 18 }, [oval({ x: left, y: y - 10, width: 10, height: 10 }, 'none', rule, 1.2), label(title + ' (no position)', left + 16, y, 13, ink)], title));
    });
    let noteY = top;
    for (const note of notes) {
        const b = { x: left + size + 60, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    const text = (k) => str(options[k]);
    const plot = [
        box({ x: left, y: top, width: size, height: size }, '#f8fafc', rule, 1),
        line([left, top + mid], [left + size, top + mid], rule, 1.5), line([left + mid, top], [left + mid, top + size], rule, 1.5),
        ...[['q2', left + 12, top + 24, 'start'], ['q1', left + size - 12, top + 24, 'end'], ['q3', left + 12, top + size - 14, 'start'], ['q4', left + size - 12, top + size - 14, 'end']]
            .filter(([k]) => text(k)).map(([k, x, y, anchor]) => label(text(k), x, y, 15, '#475569', { 'text-anchor': anchor, 'font-weight': 600 })),
        ...(text('x_low') ? [label(text('x_low'), left, top + size + 22, 12, ink, { 'text-anchor': 'start' })] : []),
        ...(text('x_high') ? [label(text('x_high'), left + size, top + size + 22, 12, ink, { 'text-anchor': 'end' })] : []),
        ...(text('y_low') ? [label(text('y_low'), left - 10, top + size, 12, ink, { 'text-anchor': 'end' })] : []),
        ...(text('y_high') ? [label(text('y_high'), left - 10, top + 12, 12, ink, { 'text-anchor': 'end' })] : []),
    ];
    const owner = placed[0] ?? nodes[0];
    const background = owner ? [mark(owner, view, 'quadrant-plot', { x: left - 90, y: top - 10, width: size + 100, height: size + 40 }, plot, 'Quadrant plot: axes and quadrant names')] : [];
    // Connectors run from dot to dot; the profile's default routing is straight.
    const anchors = placed.map(p => { const d = p.item.primitives.find(q => q.kind === 'ellipse'); return d?.bounds ? { ...p, item: { ...p.item, bounds: d.bounds, hitTargets: p.item.hitTargets.map(h => ({ ...h, bounds: d.bounds })) } } : p; });
    // placeGraphLabel keeps captions below obstacles[0], so the band above the plot comes first.
    const obstacles = [{ x: left, y: frame.y, width: size, height: top - frame.y - 10 }, ...placed.map(p => p.item.bounds)], reserved = [], routes = [];
    const routed = edges.map(edge => decorateEdge(withArrowhead(edge), anchors, all, 'quadrant.chart@1', frame, obstacles, reserved, routes, 'gap', viewProperties));
    return [...background, ...routed, ...placed];
}
/**
 * cynefin.domains@1 (item 1.12b): the Cynefin framework in its standard arrangement: complex top left,
 * complicated top right, chaotic bottom left, clear bottom right, confusion in the centre, with the
 * cliff between clear and chaotic. Items are chips placed in the domain named by x_cynefin.domain,
 * stacked from the domain's outer edge in source order. Items without a domain are listed under the
 * canvas; notes stand to the right. assoc connectors run straight between chips by default.
 */
function cynefin(entries, all, frame, viewProperties, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const width = 800, height = 600, left = frame.x + 20, top = frame.y + 40, midX = left + width / 2, midY = top + height / 2, rx = 120, ry = 80;
    const ink = '#334155', rule = '#94a3b8';
    const domains = {
        complex: { name: 'Complex', pattern: 'probe – sense – respond', fill: '#eef6ff', x: left, y: top, right: false, bottom: false },
        complicated: { name: 'Complicated', pattern: 'sense – analyse – respond', fill: '#f0fdf4', x: midX, y: top, right: true, bottom: false },
        chaotic: { name: 'Chaotic', pattern: 'act – sense – respond', fill: '#fef2f2', x: left, y: midY, right: false, bottom: true },
        clear: { name: 'Clear', pattern: 'sense – categorise – respond', fill: '#fefce8', x: midX, y: midY, right: true, bottom: true },
        confusion: { name: 'Confusion', pattern: '', fill: '#f8fafc', x: midX - rx, y: midY - ry, right: false, bottom: false },
    };
    const domainOf = (e) => { const d = object(metadata(e.definition.record, 'x_cynefin')).domain; return typeof d === 'string' && d in domains ? d : undefined; };
    const placed = [], unplaced = [], notes = [];
    const count = { complex: 0, complicated: 0, chaotic: 0, clear: 0, confusion: 0 };
    const chip = (node, x, y, suffix = '') => {
        const title = titleOf(node.definition.record), text = title + suffix, w = graphLabelBounds(text, 0, 0, 12).width + 18, b = { x, y, width: w, height: 22 };
        return changed(node, b, [box(b, '#ffffff', suffix ? rule : ink, 1), label(text, x + 9, y + 15, 12, ink)], title);
    };
    for (const node of nodes) {
        if (node.definition.record.role === 'note') {
            notes.push(node);
            continue;
        }
        const d = domainOf(node);
        if (!d) {
            unplaced.push(node);
            continue;
        }
        const spec = domains[d], i = count[d]++, title = titleOf(node.definition.record), w = graphLabelBounds(title, 0, 0, 12).width + 18;
        if (d === 'confusion') {
            placed.push(chip(node, midX - w / 2, midY + 4 + i * 28));
            continue;
        }
        // Stack from the outer edge, below the name on top domains and above it on bottom domains, away from the centre.
        const column = Math.floor(i / 6), row = i % 6, step = 28;
        const x = spec.right ? spec.x + width / 2 - 20 - w - column * 170 : spec.x + 20 + column * 170;
        const y = spec.bottom ? spec.y + height / 2 - 70 - row * step : spec.y + 60 + row * step;
        placed.push(chip(node, x, y));
    }
    unplaced.forEach((node, i) => placed.push(chip(node, left, top + height + 34 + i * 28, ' (no domain)')));
    let noteY = top;
    for (const note of notes) {
        const b = { x: left + width + 40, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    const caption = (d) => {
        const s = domains[d];
        if (d === 'confusion')
            return [label(s.name, midX, midY - 14, 15, '#475569', { 'text-anchor': 'middle', 'font-weight': 600 })];
        const x = s.right ? s.x + width / 2 - 16 : s.x + 16, anchor = s.right ? 'end' : 'start', y = s.bottom ? s.y + height / 2 - 30 : s.y + 26;
        return [label(s.name, x, y, 16, '#475569', { 'text-anchor': anchor, 'font-weight': 600 }), label(s.pattern, x, y + 18, 11, '#64748b', { 'text-anchor': anchor, 'font-style': 'italic' })];
    };
    const half = { width: width / 2, height: height / 2 };
    const canvas = [
        ...['complex', 'complicated', 'chaotic', 'clear'].map(d => box({ x: domains[d].x, y: domains[d].y, ...half }, domains[d].fill, rule, 1)),
        oval({ x: midX - rx, y: midY - ry, width: rx * 2, height: ry * 2 }, domains.confusion.fill, rule, 1.2),
        // The cliff: the clear/chaotic boundary, drawn heavier with a fold at the bottom edge.
        line([midX, midY + ry], [midX, top + height - 24], '#1f2937', 4), line([midX, top + height - 24], [midX - 14, top + height], '#1f2937', 4), line([midX, top + height - 24], [midX + 14, top + height], '#1f2937', 4),
        ...['complex', 'complicated', 'chaotic', 'clear', 'confusion'].flatMap(caption),
    ];
    const owner = placed[0] ?? nodes[0];
    const background = owner ? [mark(owner, view, 'cynefin-canvas', { x: left, y: top, width, height }, canvas, 'Cynefin canvas: domains, response patterns and the cliff')] : [];
    // placeGraphLabel keeps captions below obstacles[0], so the band above the canvas comes first; the band to its left keeps captions on the page.
    const obstacles = [{ x: left, y: frame.y, width, height: top - frame.y }, { x: left - 400, y: frame.y, width: 400, height: height + 200 }, ...placed.map(p => p.item.bounds)], reserved = [], routes = [];
    const routed = edges.map(edge => decorateEdge(withArrowhead(edge), placed, all, 'cynefin.domains@1', frame, obstacles, reserved, routes, 'gap', viewProperties));
    return [...background, ...routed, ...placed];
}
/**
 * Profiles whose own drawing makes assoc connectors directional (items 1.12a, b, d): the target end gets an
 * open arrowhead unless the author set stroke.target_mark on the connector's appearance. assoc stays the role,
 * so the connector is valid wherever ddn@1 allows assoc.
 */
function withArrowhead(edge) {
    const record = object(edge.appearance?.record);
    if (pathValue(record, 'stroke.target_mark') !== undefined)
        return edge;
    return { ...edge, appearance: { ...(edge.appearance ?? {}), record: { ...record, stroke: { ...object(record.stroke), target_mark: 'open' } } } };
}
/**
 * packet.layout@1 (item 1.12c): each record is a packet. Its data table gives the fields: a field
 * column (name), an integer bits column (width), optional start (bit position) and variable (boolean).
 * Fields are drawn as boxes on rows of row_bits bits under a bit ruler; bit_origin sets the side of
 * bit 0. Each box targets the field element derived from its row (or the packet), so it can be selected.
 */
function packetFields(record) {
    const data = object(record.data), columns = array(data.columns).map(c => str(object(c).id)), at = (name) => columns.indexOf(name);
    const nameAt = at('field') >= 0 ? at('field') : 0, bitsAt = at('bits'), startAt = at('start'), variableAt = at('variable');
    const result = [];
    let next = 0;
    array(data.rows).forEach((row, i) => {
        const cells = array(row), bits = bitsAt >= 0 ? cells[bitsAt] : undefined, start = startAt >= 0 ? cells[startAt] : undefined;
        const width = typeof bits === 'number' && Number.isInteger(bits) && bits > 0 ? bits : 0, from = typeof start === 'number' && Number.isInteger(start) && start >= 0 ? start : next;
        result.push({ name: String(cells[nameAt] ?? ''), start: from, bits: width, variable: variableAt >= 0 && cells[variableAt] === true, row: i });
        next = Math.max(next, from + width);
    });
    return result;
}
function packet(entries, all, frame, viewProperties) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const rowBits = typeof options.row_bits === 'number' && options.row_bits >= 1 ? Math.floor(options.row_bits) : 32, fromRight = options.bit_origin === 'right';
    const cell = Math.max(6, Math.min(24, 768 / rowBits)), rowHeight = 34, left = frame.x + 20, ink = '#1e293b', rule = '#94a3b8';
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const records = nodes.filter(e => e.definition.record.role === 'record'), notes = nodes.filter(e => e.definition.record.role === 'note');
    const byRef = new Map(nodes.map(e => [refKey(e.definition.ref), e])), used = new Set();
    const output = [];
    const column = (bit, bits) => fromRight ? rowBits - bit - bits : bit;
    let y = frame.y + 50;
    for (const rec of records) {
        const fields = packetFields(rec.definition.record), members = memberRecords(rec, all);
        const end = Math.max(rowBits, ...fields.map(f => f.start + Math.max(f.bits, 1))), rows = Math.ceil(end / rowBits), title = titleOf(rec.definition.record);
        const top = y + 46, frameBounds = { x: left, y, width: rowBits * cell, height: 46 + rows * rowHeight };
        // Title and ruler: every bit numbered when there is room, otherwise every fourth.
        const step = cell >= 16 ? 1 : cell >= 8 ? 4 : 8, ruler = [label(title, left, y + 14, 15, ink, { 'font-weight': 600 })];
        for (let bit = 0; bit < rowBits; bit++) {
            const x = left + column(bit, 1) * cell;
            ruler.push(line([x, top - 6], [x, top], rule, .7));
            if (bit % step === 0)
                ruler.push(label(String(bit), x + cell / 2, top - 10, cell >= 16 ? 10 : 9, '#64748b', { 'text-anchor': 'middle' }));
        }
        // Uncovered bits before the end of the last field are drawn as hatched gap boxes.
        const covered = new Array(end).fill(false);
        for (const f of fields)
            for (let b = f.start; b < f.start + f.bits && b < end; b++)
                covered[b] = true;
        for (let b = 0; b < end; b++)
            if (!covered[b] && b < Math.max(...fields.map(f => f.start + f.bits), 0)) {
                const r = Math.floor(b / rowBits), x = left + column(b % rowBits, 1) * cell;
                ruler.push(box({ x, y: top + r * rowHeight, width: cell, height: rowHeight }, '#e2e8f0', rule, 1, '3 2'));
            }
        output.push(changed(rec, frameBounds, ruler, title));
        fields.forEach(f => {
            const member = members[f.row], entry = member ? byRef.get(refKey(member.ref)) : undefined;
            const parts = [], spans = [];
            for (let b = f.start, first = true; b < f.start + Math.max(f.bits, 1); first = false) {
                const r = Math.floor(b / rowBits), within = b % rowBits, count = Math.min(rowBits - within, f.start + Math.max(f.bits, 1) - b);
                const bounds = { x: left + column(within, count) * cell, y: top + r * rowHeight, width: count * cell, height: rowHeight };
                spans.push(bounds);
                parts.push(box(bounds, f.bits ? '#ffffff' : '#fee2e2', ink, 1, f.variable ? '5 3' : undefined));
                const text = (first ? f.name : f.name + ' (cont.)') + (f.variable && first ? ' …' : ''), room = bounds.width - 6;
                let size = 12;
                while (size > 8 && graphLabelBounds(text, 0, 0, size).width > room)
                    size--;
                let shown = text;
                while (shown.length > 1 && graphLabelBounds(shown, 0, 0, size).width > room)
                    shown = shown.slice(0, -2) + '…';
                parts.push(label(shown, bounds.x + bounds.width / 2, bounds.y + rowHeight / 2 + size / 3, size, ink, { 'text-anchor': 'middle' }));
                b += count;
            }
            const span = spans.reduce((a, s) => ({ x: Math.min(a.x, s.x), y: Math.min(a.y, s.y), width: Math.max(a.x + a.width, s.x + s.width) - Math.min(a.x, s.x), height: Math.max(a.y + a.height, s.y + s.height) - Math.min(a.y, s.y) }));
            if (entry) {
                used.add(refKey(entry.definition.ref));
                output.push(changed(entry, span, parts, f.name));
            }
            else
                output.push(mark(rec, member ?? rec.definition, `packet-field-${f.row}`, span, parts, f.name));
        });
        y += frameBounds.height + 40;
    }
    let noteY = frame.y + 50;
    for (const note of notes) {
        const b = { x: left + rowBits * cell + 40, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        output.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    // Anything else (a field shown without its record) is drawn as before.
    const drawn = new Set([...records, ...notes].map(e => refKey(e.definition.ref)));
    return [...output, ...nodes.filter(e => !drawn.has(refKey(e.definition.ref)) && !used.has(refKey(e.definition.ref)))];
}
/**
 * block.grid@1 (item 1.12d): blocks fill a grid of layout.columns columns in source order and wrap
 * to new rows; x_grid.span widens a block; a group block (container) draws its members inside a
 * titled frame on its own grid (x_grid.columns, default its member count up to 3). Each row is as
 * tall as its tallest block, so nested groups are laid out while their row is placed.
 */
function blockGrid(entries, all, frame, viewProperties) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const byRef = new Map(nodes.map(e => [refKey(e.definition.ref), e])), parentOf = new Map();
    const childrenOf = (group) => memberRecords(group, all).map(m => byRef.get(refKey(m.ref))).filter((e) => !!e && e.definition.record.role !== 'note');
    for (const group of nodes.filter(n => n.definition.record.role === 'container'))
        for (const child of childrenOf(group))
            if (!parentOf.has(refKey(child.definition.ref)))
                parentOf.set(refKey(child.definition.ref), refKey(group.definition.ref));
    const columns = Math.max(1, Math.floor(num(pathValue(viewProperties, 'layout.columns'), 3))), cell = 180, gap = 32, pad = 20, head = 30, blockHeight = 56;
    const placed = [], depth = new Map();
    const setting = (e, key) => { const v = object(metadata(e.definition.record, 'x_grid'))[key]; return typeof v === 'number' && Number.isInteger(v) && v >= 1 ? v : undefined; };
    const layout = (items, x, y, width, count, level) => {
        const colWidth = (width - (count - 1) * gap) / count;
        let col = 0, rowY = y, rowHeight = 0;
        for (const item of items) {
            const span = Math.min(setting(item, 'span') ?? 1, count);
            if (col + span > count) {
                rowY += rowHeight + gap;
                col = 0;
                rowHeight = 0;
            }
            const bx = x + col * (colWidth + gap), w = span * colWidth + (span - 1) * gap, title = titleOf(item.definition.record);
            depth.set(refKey(item.definition.ref), level);
            let h = blockHeight;
            if (item.definition.record.role === 'container') {
                const kids = childrenOf(item).filter(k => parentOf.get(refKey(k.definition.ref)) === refKey(item.definition.ref));
                const inner = Math.max(1, setting(item, 'columns') ?? Math.min(3, kids.length || 1));
                const innerHeight = kids.length ? layout(kids, bx + pad, rowY + head, w - 2 * pad, inner, level + 1) : 0;
                h = head + innerHeight + pad;
                const b = { x: bx, y: rowY, width: w, height: h };
                placed.push(changed(item, b, [box(b, level % 2 ? '#ffffff' : '#f1f5f9', '#64748b', 1.2), label(title, bx + 10, rowY + 20, 13, '#1e293b', { 'font-weight': 600 })], title));
            }
            else {
                const b = { x: bx, y: rowY, width: w, height: h };
                placed.push(changed(item, b, [box(b, '#ffffff', '#334155', 1.4), label(title, bx + w / 2, rowY + h / 2 + 5, 13, '#1e293b', { 'text-anchor': 'middle' })], title));
            }
            rowHeight = Math.max(rowHeight, h);
            col += span;
        }
        return items.length ? rowY + rowHeight - y : 0;
    };
    const left = frame.x + 20, top = frame.y + 50, width = columns * cell + (columns - 1) * gap;
    const roots = nodes.filter(n => n.definition.record.role !== 'note' && !parentOf.has(refKey(n.definition.ref)));
    layout(roots, left, top, width, columns, 0);
    let noteY = top;
    for (const note of nodes.filter(n => n.definition.record.role === 'note')) {
        const b = { x: left + width + 40, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    // Groups are drawn before their members; an arrow is not blocked by the groups that contain its ends.
    placed.sort((a, b) => (depth.get(refKey(a.definition.ref)) ?? 0) - (depth.get(refKey(b.definition.ref)) ?? 0));
    const byKey = new Map(placed.map(p => [refKey(p.definition.ref), p])), blocks = placed.filter(p => p.definition.record.role !== 'note');
    const between = (a, b) => {
        const y = (Math.max(a.y, b.y) + Math.min(a.y + a.height, b.y + b.height)) / 2, x0 = Math.min(a.x + a.width, b.x + b.width), x1 = Math.max(a.x, b.x);
        return blocks.some(p => { const r = p.item.bounds; return p.definition.record.role !== 'container' && r.x < x1 && r.x + r.width > x0 && r.y < y && r.y + r.height > y; });
    };
    const plans = edges.map(edge => {
        const ends = array(edge.definition.record.endpoints).map(e => { const d = object(object(e).definition); return refKey({ file: str(d.file, edge.definition.file), id: str(d.id) }); });
        const from = byKey.get(ends[0] ?? ''), to = byKey.get(ends[1] ?? '');
        if (!from || !to || from === to)
            return { edge, ends };
        const a = from.item.bounds, b = to.item.bounds, sameRow = a.y < b.y + b.height && b.y < a.y + a.height;
        const kind = sameRow ? (between(a, b) ? 'under' : 'across') : b.y >= a.y ? 'down' : 'up';
        const sides = kind === 'across' ? (b.x >= a.x ? ['east', 'west'] : ['west', 'east']) : kind === 'under' ? ['south', 'south'] : kind === 'down' ? ['south', 'north'] : ['north', 'south'];
        const lane = kind === 'across' ? undefined : kind === 'under' ? Math.max(a.y + a.height, b.y + b.height) : kind === 'down' ? a.y + a.height : b.y + b.height;
        return { edge, ends, from, to, sides, lane };
    });
    const point = (b, side, t) => side === 'north' ? [b.x + b.width * t, b.y] : side === 'south' ? [b.x + b.width * t, b.y + b.height] : side === 'east' ? [b.x + b.width, b.y + b.height * t] : [b.x, b.y + b.height * t];
    const header = { x: left, y: frame.y, width, height: top - frame.y - 10 }, reserved = [], routes = [];
    // Drawing fix item 4a: the order of the slots along each side, and of the lanes in each gap, is chosen to give the
    // fewest crossings (declaration order wins ties). Slot entries are plan index * 2 + end.
    const sideGroups = new Map(), laneGroups = new Map();
    plans.forEach((p, i) => {
        if (!p.sides)
            return;
        for (const e of [0, 1]) {
            const id = p.ends[e] + p.sides[e];
            sideGroups.set(id, [...sideGroups.get(id) ?? [], i * 2 + e]);
        }
        if (p.lane !== undefined) {
            const key = Math.round(p.lane);
            laneGroups.set(key, [...laneGroups.get(key) ?? [], i]);
        }
    });
    const slotOf = new Map(), laneOf = new Map();
    const assign = () => { for (const [id, order] of sideGroups)
        order.forEach((slot, k) => slotOf.set(slot, [id, k])); for (const [, order] of laneGroups)
        order.forEach((plan, k) => laneOf.set(plan, k)); };
    const geometry = (i) => {
        const p = plans[i];
        if (!p.from || !p.to || !p.sides)
            return undefined;
        const end = (e, box) => { const [id, k] = slotOf.get(i * 2 + e); return point(box, p.sides[e], (k + 1) / (sideGroups.get(id).length + 1)); };
        const source = end(0, p.from.item.bounds), target = end(1, p.to.item.bounds);
        let via = [];
        if (p.lane !== undefined) {
            const y = p.lane + 8 + 7 * (laneOf.get(i) ?? 0);
            via = [[source[0], y], [target[0], y]];
        }
        else if (source[1] !== target[1]) {
            const x = (source[0] + target[0]) / 2;
            via = [[x, source[1]], [x, target[1]]];
        }
        return { source, target, via };
    };
    const crossings = () => {
        const lines = plans.map((_, i) => geometry(i)).filter(Boolean).map(g => [g.source, ...g.via, g.target]);
        let count = 0;
        for (let a = 0; a < lines.length; a++)
            for (let b = a + 1; b < lines.length; b++)
                for (let i = 1; i < lines[a].length; i++)
                    for (let k = 1; k < lines[b].length; k++)
                        if (segmentsCross(lines[a][i - 1], lines[a][i], lines[b][k - 1], lines[b][k]))
                            count++;
        return count;
    };
    assign();
    const groups = [...sideGroups.values(), ...laneGroups.values()].filter(order => order.length > 1);
    let best = groups.length ? crossings() : 0;
    for (let pass = 0; pass < 2 && best > 0; pass++)
        for (const order of groups) {
            const original = [...order];
            for (const candidate of order.length <= 4 ? permutations(original) : neighbourSwaps(original)) {
                order.splice(0, order.length, ...candidate);
                assign();
                const count = crossings();
                if (count < best) {
                    best = count;
                    original.splice(0, original.length, ...candidate);
                }
            }
            order.splice(0, order.length, ...original);
            assign();
        }
    const routed = plans.map(({ edge, from, to, sides }, i) => {
        if (!from || !to || !sides)
            return decorateEdge(withArrowhead(edge), blocks, all, 'block.grid@1', frame, [header, ...blocks.map(p => p.item.bounds)], reserved, routes, 'gap', viewProperties);
        const { source, target, via } = geometry(i);
        const arrow = withArrowhead(edge), record = object(arrow.appearance?.record), routedEdge = { ...arrow, appearance: { ...(arrow.appearance ?? {}), record: { ...record, route: { ...object(record.route), via: via.map(([x, y]) => ({ x: x - frame.x, y: y - frame.y })) } } } };
        return decorateEdge(routedEdge, blocks, all, 'block.grid@1', frame, [header, ...blocks.map(p => p.item.bounds)], reserved, routes, 'gap', viewProperties, { source, target });
    });
    return [...placed, ...routed];
}
/**
 * git.history@1 (item 1.12e): one lane per branch (first appearance, main first), commits in source
 * order left to right, each joined to the previous commit on its branch. Columns are as wide as their
 * commit's title so titles never overlap. assoc connectors are branch-off and merge arrows routed with
 * route.via: into the first commit of a branch down then along its lane (empty before that commit);
 * otherwise along the source lane then across.
 */
function gitHistory(entries, all, frame, viewProperties) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const main = str(object(pathValue(viewProperties, 'projection.options')).main_branch, 'main');
    const commits = nodes.filter(n => n.definition.record.role !== 'note'), notes = nodes.filter(n => n.definition.record.role === 'note');
    const branchOf = (e) => { const b = object(metadata(e.definition.record, 'x_git')).branch; return typeof b === 'string' && b ? b : main; };
    const lanes = [main, ...new Set(commits.map(branchOf).filter(b => b !== main))];
    const colours = ['#2563eb', '#16a34a', '#d97706', '#9333ea', '#dc2626', '#0891b2'], colourOf = (b) => colours[lanes.indexOf(b) % colours.length];
    const labelWidth = Math.max(60, ...lanes.map(b => graphLabelBounds(b, 0, 0, 12).width)) + 16, left = frame.x + 20 + labelWidth, top = frame.y + 70, laneGap = 64, r = 7;
    const laneY = (b) => top + lanes.indexOf(b) * laneGap;
    const placed = [], centre = new Map(), firstOf = new Map(), lastOn = new Map(), joins = [];
    for (const c of commits)
        if (!firstOf.has(branchOf(c)))
            firstOf.set(branchOf(c), refKey(c.definition.ref));
    // A commit whose arrow leaves or arrives below its dot has its title to the right of that line, not under the dot.
    const laneOf = new Map(commits.map(c => [refKey(c.definition.ref), lanes.indexOf(branchOf(c))])), sideTitle = new Set();
    for (const edge of edges) {
        const [s, t] = array(edge.definition.record.endpoints).map(e => { const d = object(object(e).definition); return refKey({ file: str(d.file, edge.definition.file), id: str(d.id) }); });
        const ls = laneOf.get(s ?? ''), lt = laneOf.get(t ?? '');
        if (ls === undefined || lt === undefined || ls === lt)
            continue;
        if ([...firstOf.values()].includes(t)) {
            if (lt > ls)
                sideTitle.add(s);
        }
        else if (ls > lt)
            sideTitle.add(t);
    }
    let x = left + 30;
    for (const c of commits) {
        const title = titleOf(c.definition.record), width = graphLabelBounds(title, 0, 0, 11).width, branch = branchOf(c), y = laneY(branch), k = refKey(c.definition.ref), side = sideTitle.has(k);
        x += side ? 24 : Math.max(24, width / 2);
        const tag = str(object(metadata(c.definition.record, 'x_git')).tag), tagWidth = tag ? graphLabelBounds(tag, 0, 0, 10).width + 8 : 0;
        const prims = [oval({ x: x - r, y: y - r, width: 2 * r, height: 2 * r }, '#ffffff', colourOf(branch), 2.5), side ? label(title, x + 10, y + r + 15, 11, '#1e293b', { 'text-anchor': 'start' }) : label(title, x, y + r + 15, 11, '#1e293b', { 'text-anchor': 'middle' })];
        if (tag)
            prims.push(box({ x: x - tagWidth / 2, y: y - r - 24, width: tagWidth, height: 16 }, '#fef3c7', '#b45309', 1), label(tag, x, y - r - 12, 10, '#78350f', { 'text-anchor': 'middle' }));
        const bounds = side ? { x: x - r, y: y - r - (tag ? 24 : 0), width: width + r + 10, height: 2 * r + (tag ? 24 : 0) + 20 } : { x: x - Math.max(r, width / 2), y: y - r - (tag ? 24 : 0), width: Math.max(2 * r, width), height: 2 * r + (tag ? 24 : 0) + 20 };
        placed.push(changed(c, bounds, prims, title));
        centre.set(k, [x, y]);
        const previous = lastOn.get(branch);
        if (previous)
            joins.push(line([previous[0] + r, y], [x - r, y], colourOf(branch), 2.5));
        lastOn.set(branch, [x, y]);
        x += (side ? width + 10 : Math.max(24, width / 2)) + 14;
    }
    const right = x + 10, owner = placed[0] ?? nodes[0];
    const background = lanes.flatMap(b => [line([left, laneY(b)], [right, laneY(b)], '#e2e8f0', 1), label(b, left - 12, laneY(b) + 4, 12, colourOf(b), { 'text-anchor': 'end', 'font-weight': 600 })]);
    const graph = owner ? [mark(owner, owner.definition, 'git-lanes', { x: frame.x + 20, y: top - 40, width: right - frame.x - 20, height: lanes.length * laneGap + 40 }, [...background, ...joins], 'Branch lanes and history lines')] : [];
    let noteY = top - 30;
    for (const note of notes) {
        const b = { x: right + 30, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    const dots = placed.map(p => { const c = centre.get(refKey(p.definition.ref)); return c ? { ...p, item: { ...p.item, bounds: { x: c[0] - r, y: c[1] - r, width: 2 * r, height: 2 * r }, hitTargets: p.item.hitTargets.map(h => ({ ...h, bounds: { x: c[0] - r, y: c[1] - r, width: 2 * r, height: 2 * r } })) } } : p; });
    const header = { x: frame.x, y: frame.y, width: right - frame.x, height: top - 40 - frame.y }, reserved = [], routes = [];
    const routed = edges.map(edge => {
        const ends = array(edge.definition.record.endpoints).map(e => { const d = object(object(e).definition); return refKey({ file: str(d.file, edge.definition.file), id: str(d.id) }); });
        const a = centre.get(ends[0] ?? ''), b = centre.get(ends[1] ?? '');
        const arrow = withArrowhead(edge);
        if (!a || !b || a[1] === b[1])
            return decorateEdge(arrow, dots, all, 'git.history@1', frame, [header, ...placed.map(p => p.item.bounds)], reserved, routes, 'gap', viewProperties);
        const branchOff = [...firstOf.values()].includes(ends[1]), down = Math.sign(b[1] - a[1]);
        const corner = branchOff ? [a[0], b[1]] : [b[0], a[1]];
        const source = branchOff ? [a[0], a[1] + down * r] : [a[0] + r, a[1]], target = branchOff ? [b[0] - r, b[1]] : [b[0], b[1] - down * r];
        const record = object(arrow.appearance?.record), routedEdge = { ...arrow, appearance: { ...(arrow.appearance ?? {}), record: { ...record, route: { ...object(record.route), via: [{ x: corner[0] - frame.x, y: corner[1] - frame.y }] } } } };
        return decorateEdge(routedEdge, dots, all, 'git.history@1', frame, [header, ...placed.map(p => p.item.bounds)], reserved, routes, 'gap', viewProperties, { source, target });
    });
    return [...graph, ...routed, ...placed];
}
/**
 * agent.flow@1 (item 1.12f): steps (start, agent, human, decision, end) in columns by longest path along
 * agent.flow and agent.handoff, each on its first predecessor's row when free; tools, models and memory
 * directly below the agent that first calls them. Arrows are routed through the gaps (route.via): calls
 * straight down; flows to the next column in a lane of the gap between; longer flows straight when their
 * row is clear, otherwise over a channel above the steps; same-column or backward flows in a lane to the
 * right of the source column. Each lane is used by one arrow.
 */
function agentFlow(entries, all, frame, viewProperties) {
    const profile = 'agent.flow@1', role = (e) => str(e.definition.record.role);
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const isResource = (e) => ['agent.tool', 'agent.model', 'agent.memory'].includes(role(e));
    const steps = nodes.filter(n => role(n) !== 'note' && !isResource(n)), resources = nodes.filter(isResource), notes = nodes.filter(n => role(n) === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(nodes.map(n => [key(n), n]));
    const endsOf = (edge) => array(edge.definition.record.endpoints).map(e => { const d = object(object(e).definition); return refKey({ file: str(d.file, edge.definition.file), id: str(d.id) }); });
    const flows = edges.filter(e => ['agent.flow', 'agent.handoff'].includes(role(e))), calls = edges.filter(e => role(e) === 'agent.call');
    const size = (e) => {
        const r = role(e), w = Math.max(120, graphLabelBounds(titleOf(e.definition.record), 0, 0, 13).width + 30);
        return r === 'agent.start' || r === 'agent.end' ? { width: Math.max(130, w), height: 44 } : r === 'flow.decision' ? { width: 120, height: 76 } : r === 'agent.human' ? { width: Math.max(110, w), height: 86 } : { width: Math.max(150, w), height: 56 };
    };
    // Columns: longest path from the sources along flows (edges that would close a cycle are ignored).
    const out = new Map(), indegree = new Map(steps.map(s => [key(s), 0]));
    for (const f of flows) {
        const [a, b] = endsOf(f);
        if (a && b && indegree.has(a) && indegree.has(b) && a !== b) {
            out.set(a, [...(out.get(a) ?? []), b]);
            indegree.set(b, indegree.get(b) + 1);
        }
    }
    const column = new Map(), order = [], queue = steps.map(key).filter(k => !indegree.get(k));
    for (const k of queue)
        column.set(k, 0);
    while (queue.length) {
        const k = queue.shift();
        order.push(k);
        for (const t of out.get(k) ?? []) {
            column.set(t, Math.max(column.get(t) ?? 0, column.get(k) + 1));
            indegree.set(t, indegree.get(t) - 1);
            if (!indegree.get(t))
                queue.push(t);
        }
    }
    for (const s of steps.map(key))
        if (!order.includes(s)) {
            column.set(s, Math.max(0, ...[...column.values()].map(v => v + 1)));
            order.push(s);
        }
    // Rows: a step takes its first placed predecessor's row when that cell is free.
    const row = new Map(), taken = new Set(), firstPred = new Map();
    for (const f of flows) {
        const [a, b] = endsOf(f);
        if (a && b && !firstPred.has(b) && a !== b)
            firstPred.set(b, a);
    }
    for (const k of order) {
        let r = row.get(firstPred.get(k) ?? '') ?? 0;
        while (taken.has(column.get(k) + ':' + r))
            r++;
        row.set(k, r);
        taken.add(column.get(k) + ':' + r);
    }
    // Resources go under the step that first calls them.
    const owner = new Map(), underneath = new Map();
    for (const c of calls) {
        const [a, b] = endsOf(c);
        if (a && b && row.has(a) && byKey.has(b) && !owner.has(b)) {
            owner.set(b, a);
            underneath.set(a, [...(underneath.get(a) ?? []), byKey.get(b)]);
        }
    }
    const loose = resources.filter(r => !owner.has(key(r)));
    const colCount = Math.max(1, ...[...column.values()].map(v => v + 1)), rowCount = Math.max(1, ...[...row.values()].map(v => v + 1)), gap = 104, resGap = 16;
    const colWidth = Array.from({ length: colCount }, (_, c) => Math.max(0, ...steps.filter(s => column.get(key(s)) === c).map(s => Math.max(size(s).width, (underneath.get(key(s)) ?? []).reduce((w, r) => w + size(r).width + resGap, -resGap)))));
    const stepHeight = Array.from({ length: rowCount }, (_, r) => Math.max(44, ...steps.filter(s => row.get(key(s)) === r).map(s => size(s).height)));
    const resHeight = Array.from({ length: rowCount }, (_, r) => steps.some(s => row.get(key(s)) === r && underneath.has(key(s))) ? 56 + 56 : 0);
    const left = frame.x + 30, channel = frame.y + 70, top = channel + 30;
    const colX = [];
    colWidth.reduce((x, w, i) => { colX[i] = x; return x + w + gap; }, left);
    const rowY = [];
    stepHeight.reduce((y, h, i) => { rowY[i] = y; return y + h + resHeight[i] + 40; }, top);
    const placed = [], areas = new Map();
    const draw = (e, b) => { areas.set(key(e), b); placed.push(changed(e, b, nodeGlyph(role(e), e.definition.record, b, { title: titleOf(e.definition.record), profile, ...glyphStyle(e, profile) }), titleOf(e.definition.record))); };
    for (const s of steps) {
        const c = column.get(key(s)), r = row.get(key(s)), { width, height } = size(s);
        draw(s, { x: colX[c] + (colWidth[c] - width) / 2, y: rowY[r] + (stepHeight[r] - height) / 2, width, height });
        const below = underneath.get(key(s)) ?? [], total = below.reduce((w, x) => w + size(x).width + resGap, -resGap);
        let x = colX[c] + (colWidth[c] - total) / 2;
        for (const res of below) {
            const z = size(res);
            draw(res, { x, y: rowY[r] + stepHeight[r] + 56, width: z.width, height: z.height });
            x += z.width + resGap;
        }
    }
    const right = colX[colCount - 1] + colWidth[colCount - 1], bottom = Math.max(top, ...[...areas.values()].map(b => b.y + b.height));
    let lx = left;
    for (const res of loose) {
        const z = size(res);
        draw(res, { x: lx, y: bottom + 40, width: z.width, height: z.height });
        lx += z.width + resGap;
    }
    let noteY = top;
    for (const note of notes) {
        const b = { x: right + 40, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    // Routing.
    const lanes = new Map(), lane = (id, start, step) => { const k = lanes.get(id) ?? 0; lanes.set(id, k + 1); return start + step * k; };
    const sideSlots = new Map(), sideSeen = new Map();
    const plans = edges.map(edge => {
        // A human is drawn as a figure narrower than its title, so arrows attach to the figure's body.
        const body = (k) => { const r = areas.get(k ?? ''); return r && role(byKey.get(k)) === 'agent.human' ? { x: r.x + r.width / 2 - 20, y: r.y, width: 40, height: r.height - 24 } : r; };
        const [s, t] = endsOf(edge), a = body(s), b = body(t);
        if (!a || !b || s === t)
            return { edge };
        if (role(edge) === 'agent.call')
            return { edge, s, t, a, b, sides: ['south', 'north'] };
        const cs = column.get(s) ?? -1, ct = column.get(t) ?? -1;
        return { edge, s, t, a, b, sides: (ct > cs ? ['east', 'west'] : ['east', 'east']) };
    });
    for (const p of plans)
        if (p.sides)
            for (const [i, k] of [p.s, p.t].entries())
                sideSlots.set(k + p.sides[i], (sideSlots.get(k + p.sides[i]) ?? 0) + 1);
    const at = (k, b, side) => {
        const id = k + side, i = (sideSeen.get(id) ?? 0) + 1, n = sideSlots.get(id) ?? 1;
        sideSeen.set(id, i);
        const t = i / (n + 1);
        return side === 'east' ? [b.x + b.width, b.y + b.height * t] : side === 'west' ? [b.x, b.y + b.height * t] : side === 'south' ? [b.x + b.width * t, b.y + b.height] : [b.x + b.width * t, b.y];
    };
    const blockers = (y, x0, x1, skip) => [...areas.entries()].some(([k, r]) => !skip.includes(k) && r.x < Math.max(x0, x1) && r.x + r.width > Math.min(x0, x1) && r.y < y && r.y + r.height > y);
    const header = { x: frame.x, y: frame.y, width: right - frame.x, height: channel - 20 - frame.y }, reserved = [], routes = [];
    // Captioned arrows are routed last, so their captions can avoid the arrows already drawn.
    const routeBounds = () => routes.flatMap(r => r.slice(1).map((q, i) => { const p = r[i]; return { x: Math.min(p[0], q[0]) - 3, y: Math.min(p[1], q[1]) - 3, width: Math.abs(q[0] - p[0]) + 6, height: Math.abs(q[1] - p[1]) + 6 }; }));
    const captioned = (e) => !!titleOf(e.definition.record) && e.definition.record.title !== undefined;
    const routedPlans = [...plans.filter(p => !captioned(p.edge)), ...plans.filter(p => captioned(p.edge))];
    const routed = routedPlans.map(({ edge, s, t, a, b, sides }) => {
        if (!a || !b || !sides)
            return decorateEdge(edge, placed, all, profile, frame, [header, ...placed.map(p => p.item.bounds), ...routeBounds()], reserved, routes, 'gap', viewProperties);
        const source = at(s, a, sides[0]), target = at(t, b, sides[1]);
        let via = [];
        // An explicit route even when straight: without one the port router adds end stubs that can loop.
        if (sides[0] === 'south') {
            const y = lane('call:' + s, source[1] + 18, 6);
            via = [[source[0], y], [target[0], y]];
        }
        else if (sides[1] === 'west') {
            const cs = column.get(s), ct = column.get(t), gapX = (c) => colX[c] + colWidth[c];
            if (ct === cs + 1) {
                const x = lane('gap:' + cs, gapX(cs) + 18, 9);
                via = [[x, source[1]], [x, target[1]]];
            }
            else if (!blockers(target[1], gapX(cs), target[0], [s, t])) {
                const x = lane('gap:' + cs, gapX(cs) + 18, 9);
                via = [[x, source[1]], [x, target[1]]];
            }
            else {
                const x0 = lane('gap:' + cs, gapX(cs) + 18, 9), x1 = lane('gap:' + (ct - 1), gapX(ct - 1) + 18, 9), y = lane('channel', channel, -8);
                via = [[x0, source[1]], [x0, y], [x1, y], [x1, target[1]]];
            }
        }
        else {
            const x = lane('right:' + column.get(s), Math.max(a.x + a.width, b.x + b.width) + 18, 9);
            via = [[x, source[1]], [x, target[1]]];
        }
        const record = object(edge.appearance?.record), routedEdge = { ...edge, appearance: { ...(edge.appearance ?? {}), record: { ...record, route: { ...object(record.route), via: via.map(([x, y]) => ({ x: x - frame.x, y: y - frame.y })) } } } };
        return decorateEdge(routedEdge, placed, all, profile, frame, [header, ...placed.map(p => p.item.bounds), ...routeBounds()], reserved, routes, 'gap', viewProperties, { source, target });
    });
    return [...routed, ...placed];
}
/**
 * event.model@1 (item 1.12g): Event Modeling bands, top to bottom: interaction lanes (screens and
 * automations, by x_em.lane), one lane for commands and read models, then event-stream lanes. Time runs
 * left to right in source order; an element joins the column of the element that flows into it when its
 * lane is free there, so a screen, its command and its event form one vertical slice. Arrows: within a
 * column straight up or down; forward through the gap before the target column in its own lane (over a
 * channel above the bands when the target row is blocked); backward in a lane right of the source.
 */
function eventModel(entries, all, frame, viewProperties) {
    const profile = 'event.model@1', role = (e) => str(e.definition.record.role), key = (e) => refKey(e.definition.ref);
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const items = nodes.filter(n => role(n).startsWith('em.')), notes = nodes.filter(n => !role(n).startsWith('em.'));
    const endsOf = (edge) => array(edge.definition.record.endpoints).map(e => { const d = object(object(e).definition); return refKey({ file: str(d.file, edge.definition.file), id: str(d.id) }); });
    const laneName = (e) => {
        const l = object(metadata(e.definition.record, 'x_em')).lane;
        const r = role(e);
        return typeof l === 'string' && l ? l : r === 'em.screen' ? 'User' : r === 'em.automation' ? 'Automation' : r === 'em.event' ? 'Events' : 'Commands and read models';
    };
    const band = (e) => role(e) === 'em.screen' || role(e) === 'em.automation' ? 0 : role(e) === 'em.event' ? 2 : 1;
    const lanesIn = (b) => [...new Set(items.filter(i => band(i) === b).map(laneName))];
    const lanes = [...lanesIn(0), ...(items.some(i => band(i) === 1) ? ['Commands and read models'] : []), ...lanesIn(2)];
    const laneOf = (e) => band(e) === 1 ? lanes.indexOf('Commands and read models') : lanes.indexOf(laneName(e));
    // Columns: join the column of the element flowing in when this lane is free there.
    const pred = new Map();
    for (const edge of edges) {
        const [a, b] = endsOf(edge);
        if (a && b && !pred.has(b))
            pred.set(b, a);
    }
    const column = new Map(), used = new Set();
    let next = 0;
    for (const item of items) {
        const p = column.get(pred.get(key(item)) ?? ''), lane = laneOf(item);
        const c = p !== undefined && !used.has(p + ':' + lane) ? p : next;
        column.set(key(item), c);
        used.add(c + ':' + lane);
        next = Math.max(next, c + 1);
    }
    // Automations are wider so the centred title clears the gear mark in the corner.
    const size = (e) => ({ width: Math.max(130, graphLabelBounds(titleOf(e.definition.record), 0, 0, 13).width + 30) + (role(e) === 'em.automation' ? 36 : 0), height: role(e) === 'em.screen' ? 70 : 52 });
    const colCount = Math.max(1, next), gap = 64, laneGap = 34, labelWidth = Math.max(90, ...lanes.map(l => graphLabelBounds(l, 0, 0, 12).width + 16));
    const colWidth = Array.from({ length: colCount }, (_, c) => Math.max(130, ...items.filter(i => column.get(key(i)) === c).map(i => size(i).width)));
    const laneHeight = lanes.map((_, l) => Math.max(52, ...items.filter(i => laneOf(i) === l).map(i => size(i).height)));
    const left = frame.x + 20 + labelWidth, channel = frame.y + 70, top = channel + 30;
    const colX = [];
    colWidth.reduce((x, w, i) => { colX[i] = x; return x + w + gap; }, left + 20);
    const laneY = [];
    laneHeight.reduce((y, h, i) => { laneY[i] = y; return y + h + laneGap; }, top);
    const right = colX[colCount - 1] + colWidth[colCount - 1] + 20;
    const placed = [], areas = new Map();
    for (const item of items) {
        const c = column.get(key(item)), l = laneOf(item), z = size(item), b = { x: colX[c] + (colWidth[c] - z.width) / 2, y: laneY[l] + (laneHeight[l] - z.height) / 2, ...z };
        const ps = nodeGlyph(role(item), item.definition.record, b, { title: titleOf(item.definition.record), profile, ...glyphStyle(item, profile) });
        if (role(item) === 'em.screen')
            ps.push(line([b.x, b.y + 14], [b.x + b.width, b.y + 14], '#94a3b8', 1));
        if (role(item) === 'em.automation')
            ps.push(label('⚙', b.x + 8, b.y + 19, 13, '#4b5563'));
        areas.set(key(item), b);
        placed.push(changed(item, b, ps, titleOf(item.definition.record)));
    }
    // Lane rules and names behind everything; band separators between interaction, commands and events.
    const owner = placed[0] ?? nodes[0], bandOf = (l) => l < lanesIn(0).length ? 0 : lanes[l] === 'Commands and read models' ? 1 : 2;
    const backdrop = lanes.flatMap((name, l) => [box({ x: left, y: laneY[l] - laneGap / 2 + 2, width: right - left, height: laneHeight[l] + laneGap - 4 }, ['#f8fafc', '#eff6ff', '#fff7ed'][bandOf(l)], '#e2e8f0', 1), label(name, left - 10, laneY[l] + laneHeight[l] / 2 + 4, 12, '#334155', { 'text-anchor': 'end', 'font-weight': 600 })]);
    const background = owner ? [mark(owner, owner.definition, 'em-lanes', { x: frame.x + 20, y: top - laneGap / 2, width: right - frame.x - 20, height: laneY[lanes.length - 1] + laneHeight[lanes.length - 1] + laneGap / 2 - top + laneGap / 2 }, backdrop, 'Event Modeling bands and lanes')] : [];
    let noteY = top;
    for (const note of notes) {
        const b = { x: right + 30, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    const lanesUsed = new Map(), lane = (id, start, step) => { const k = lanesUsed.get(id) ?? 0; lanesUsed.set(id, k + 1); return start + step * k; };
    const plans = edges.map(edge => {
        const [s, t] = endsOf(edge), a = areas.get(s ?? ''), b = areas.get(t ?? '');
        if (!a || !b || s === t)
            return { edge };
        const cs = column.get(s), ct = column.get(t);
        const sides = cs === ct ? (b.y > a.y ? ['south', 'north'] : ['north', 'south']) : ct > cs ? ['east', 'west'] : ['east', 'east'];
        return { edge, s, t, a, b, cs, ct, sides };
    });
    const slots = new Map(), seen = new Map();
    for (const p of plans)
        if (p.sides)
            for (const [i, k] of [p.s, p.t].entries())
                slots.set(k + p.sides[i], (slots.get(k + p.sides[i]) ?? 0) + 1);
    const at = (k, b, side) => {
        const id = k + side, i = (seen.get(id) ?? 0) + 1, n = slots.get(id) ?? 1;
        seen.set(id, i);
        const f = i / (n + 1);
        return side === 'east' ? [b.x + b.width, b.y + b.height * f] : side === 'west' ? [b.x, b.y + b.height * f] : side === 'south' ? [b.x + b.width * f, b.y + b.height] : [b.x + b.width * f, b.y];
    };
    const blocked = (y, x0, x1, skip) => [...areas.entries()].some(([k, r]) => !skip.includes(k) && r.x < Math.max(x0, x1) && r.x + r.width > Math.min(x0, x1) && r.y < y && r.y + r.height > y);
    const header = { x: frame.x, y: frame.y, width: right - frame.x, height: channel - 20 - frame.y }, reserved = [], routes = [];
    const routeBounds = () => routes.flatMap(r => r.slice(1).map((q, i) => { const p = r[i]; return { x: Math.min(p[0], q[0]) - 3, y: Math.min(p[1], q[1]) - 3, width: Math.abs(q[0] - p[0]) + 6, height: Math.abs(q[1] - p[1]) + 6 }; }));
    const captioned = (e) => e.definition.record.title !== undefined;
    const ordered = [...plans.filter(p => !captioned(p.edge)), ...plans.filter(p => captioned(p.edge))];
    const routed = ordered.map(({ edge, s, t, a, b, cs, ct, sides }) => {
        if (!a || !b || !sides)
            return decorateEdge(edge, placed, all, profile, frame, [header, ...placed.map(p => p.item.bounds), ...routeBounds()], reserved, routes, 'gap', viewProperties);
        const source = at(s, a, sides[0]), target = at(t, b, sides[1]), gapX = (c) => colX[c] + colWidth[c];
        let via = [];
        // An explicit route even when straight: without one the port router adds end stubs that loop.
        if (cs === ct) {
            const y = (source[1] + target[1]) / 2;
            via = [[source[0], y], [target[0], y]];
        }
        else if (ct > cs) {
            const x = lane('gap:' + (ct - 1), gapX(ct - 1) + 14, 8);
            if (ct === cs + 1 || !blocked(source[1], gapX(cs), x, [s, t]))
                via = [[x, source[1]], [x, target[1]]];
            else {
                const x0 = lane('gap:' + cs, gapX(cs) + 14, 8), y = lane('channel', channel, -8);
                via = [[x0, source[1]], [x0, y], [x, y], [x, target[1]]];
            }
        }
        else {
            const x = lane('right:' + cs, gapX(cs) + 14, 8);
            via = [[x, source[1]], [x, target[1]]];
        }
        const record = object(edge.appearance?.record), routedEdge = { ...edge, appearance: { ...(edge.appearance ?? {}), record: { ...record, route: { ...object(record.route), via: via.map(([x, y]) => ({ x: x - frame.x, y: y - frame.y })) } } } };
        return decorateEdge(routedEdge, placed, all, profile, frame, [header, ...placed.map(p => p.item.bounds), ...routeBounds()], reserved, routes, 'gap', viewProperties, { source, target });
    });
    return [...background, ...routed, ...placed];
}
function railSize(node) {
    const pad = 20, box = (text) => ({ width: graphLabelBounds(text, 0, 0, 12).width + 16, up: 12, down: 12 });
    switch (node.kind) {
        case 'terminal': return box(node.text);
        case 'rule': return box(node.name);
        case 'sequence': {
            const s = node.items.map(railSize);
            return s.length ? { width: s.reduce((w, x) => w + x.width, 0) + (s.length - 1) * 14, up: Math.max(...s.map(x => x.up)), down: Math.max(...s.map(x => x.down)) } : { width: 14, up: 0, down: 0 };
        }
        case 'choice': {
            const s = node.items.map(railSize);
            return { width: Math.max(...s.map(x => x.width)) + 2 * pad, up: s[0].up, down: s[0].down + s.slice(1).reduce((h, x) => h + x.up + x.down + 12, 0) };
        }
        case 'optional': {
            const s = railSize(node.item);
            return { width: s.width + 2 * pad, up: s.up + 12, down: s.down };
        }
        case 'zeroOrMore': {
            const s = railSize(node.item);
            return { width: s.width + 2 * pad, up: s.up + 12, down: s.down + 12 };
        }
        case 'oneOrMore': {
            const s = railSize(node.item);
            return { width: s.width + 2 * pad, up: s.up, down: s.down + 12 };
        }
    }
}
function railDraw(node, x, y, ink, out) {
    const pad = 20, size = railSize(node), seg = (a, b) => out.push(line(a, b, ink, 1.5));
    const mark = (at, left) => out.push(path(`M${at[0] + (left ? 4 : -4)},${at[1] - 4}L${at[0]},${at[1]}L${at[0] + (left ? 4 : -4)},${at[1] + 4}`, 'none', ink, 1.5));
    switch (node.kind) {
        case 'terminal':
        case 'rule': {
            const text = node.kind === 'terminal' ? node.text : node.name, b = { x, y: y - 12, width: size.width, height: 24 };
            out.push(node.kind === 'terminal' ? rounded(b, '#ecfdf5', '#047857', 12, 1.5) : box(b, '#eff6ff', '#1d4ed8', 1.5), label(text, x + size.width / 2, y + 4, 12, node.kind === 'terminal' ? '#065f46' : '#1e3a8a', { 'text-anchor': 'middle', ...(node.kind === 'terminal' ? { 'font-family': 'monospace' } : {}) }));
            return;
        }
        case 'sequence': {
            if (!node.items.length) {
                seg([x, y], [x + size.width, y]);
                return;
            }
            let cx = x;
            node.items.forEach((item, i) => { if (i) {
                seg([cx, y], [cx + 14, y]);
                cx += 14;
            } railDraw(item, cx, y, ink, out); cx += railSize(item).width; });
            return;
        }
        case 'choice': {
            let by = y;
            const right = x + size.width;
            node.items.forEach((item, i) => {
                const s = railSize(item);
                if (i)
                    by += railSize(node.items[i - 1]).down + 12 + s.up;
                if (i) {
                    seg([x + pad / 2, y], [x + pad / 2, by]);
                    seg([right - pad / 2, by], [right - pad / 2, y]);
                }
                seg([i ? x + pad / 2 : x, by], [x + pad, by]);
                railDraw(item, x + pad, by, ink, out);
                seg([x + pad + s.width, by], [i ? right - pad / 2 : right, by]);
            });
            return;
        }
        default: {
            const s = railSize(node.item), right = x + size.width;
            seg([x, y], [x + pad, y]);
            railDraw(node.item, x + pad, y, ink, out);
            seg([x + pad + s.width, y], [right, y]);
            if (node.kind !== 'oneOrMore') {
                const top = y - s.up - 12;
                seg([x + pad / 2, y], [x + pad / 2, top]);
                seg([x + pad / 2, top], [right - pad / 2, top]);
                seg([right - pad / 2, top], [right - pad / 2, y]);
            }
            if (node.kind !== 'optional') {
                const low = y + s.down + 12;
                seg([right - pad / 2, y], [right - pad / 2, low]);
                seg([right - pad / 2, low], [x + pad / 2, low]);
                seg([x + pad / 2, low], [x + pad / 2, y]);
                mark([x + size.width / 2, low], true);
            }
        }
    }
}
function railroadSyntax(entries, frame) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const rules = nodes.filter(n => n.definition.record.role === 'rr.rule'), others = nodes.filter(n => n.definition.record.role !== 'rr.rule');
    const nameWidth = Math.max(80, ...rules.map(r => graphLabelBounds(titleOf(r.definition.record), 0, 0, 14).width + 12));
    const left = frame.x + 24, start = left + nameWidth, ink = '#334155', placed = [];
    let y = frame.y + 64, right = start;
    for (const rule of rules) {
        const title = titleOf(rule.definition.record), syntax = str(pathValue(rule.definition.record, 'properties.syntax')), parsed = syntax ? parseRailroad(syntax) : undefined;
        const node = parsed?.ok ? parsed.node : { kind: 'sequence', items: [] }, size = railSize(node), base = y + size.up + 6;
        const ps = [label(title, left, base + 5, 14, '#0f172a', { 'font-weight': 600 })];
        // Entry and exit: a double bar at each end of the track.
        ps.push(line([start, base - 8], [start, base + 8], ink, 2), line([start + 5, base - 8], [start + 5, base + 8], ink, 2), line([start + 5, base], [start + 20, base], ink, 1.5));
        railDraw(node, start + 20, base, ink, ps);
        const end = start + 20 + size.width;
        ps.push(line([end, base], [end + 15, base], ink, 1.5), line([end + 15, base - 8], [end + 15, base + 8], ink, 2), line([end + 20, base - 8], [end + 20, base + 8], ink, 2));
        if (parsed && !parsed.ok)
            ps.push(label('syntax error: ' + parsed.error, start + 30, base + 26, 11, '#b91c1c'));
        const bounds = { x: left, y, width: end + 20 - left, height: size.up + size.down + 12 + (parsed && !parsed.ok ? 20 : 0) };
        placed.push(changed(rule, bounds, ps, title));
        right = Math.max(right, end + 20);
        y += bounds.height + 28;
    }
    let noteY = frame.y + 64;
    for (const note of others) {
        const b = { x: right + 40, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        placed.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
        noteY += b.height + 20;
    }
    return placed;
}
function fishbone(entries, all, frame, diagnostics, unavailable, viewProperties) {
    const profile = 'fishbone.basic@1', nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation'), effect = nodes.find(n => n.definition.record.role === 'quality.effect');
    if (!effect) {
        diagnostics.push({ code: 'fishbone-effect-missing', severity: 'error', message: 'Fishbone needs a selected effect.' });
        unavailable.push('fishbone:effect');
        return [...entries];
    }
    const incoming = new Map();
    for (const edge of edges) {
        const node = endEntry(edge, 0, nodes, all), parent = endEntry(edge, 1, nodes, all);
        if (!node || !parent)
            continue;
        const key = refKey(parent.definition.ref), list = incoming.get(key) ?? [];
        list.push({ node, edge });
        incoming.set(key, list);
    }
    let occurrence = 0, limited = false;
    const expand = (node, edge, level, ancestors) => {
        const key = refKey(node.definition.ref);
        if (ancestors.has(key) || level > 4 || occurrence >= 250) {
            limited = true;
            return;
        }
        const id = occurrence++, next = new Set([...ancestors, key]);
        const children = (incoming.get(key) ?? []).flatMap(pair => { const branch = expand(pair.node, pair.edge, level + 1, next); return branch ? [branch] : []; });
        return { node, edge, children, level, rows: 1 + children.reduce((sum, child) => sum + child.rows, 0), row: 0, y: 0, width: 0, occurrence: id };
    };
    const categories = (incoming.get(refKey(effect.definition.ref)) ?? []).flatMap(pair => { const branch = expand(pair.node, pair.edge, 0, new Set([refKey(effect.definition.ref)])); return branch ? [branch] : []; });
    if (limited) {
        unavailable.push('fishbone:bounded-traversal');
        diagnostics.push({ code: 'fishbone-bounded-traversal', severity: 'error', message: 'Fishbone requires acyclic cause branches within four cause levels and 250 occurrences.' });
    }
    const fontScale = (entry) => Math.max(.25, num(pathValue(entry.effective, 'style.font_size'), 16) / 16);
    const textWidth = (branch) => graphLabelBounds(titleOf(branch.node.definition.record), 0, 0, (branch.level ? 14 : 17) * fontScale(branch.node)).width;
    const maxRows = Math.max(1, ...categories.map(category => category.rows - 1)), rowHeight = Math.max(44, ...nodes.map(node => 30 * fontScale(node))), halfHeight = Math.max(260, (maxRows + 1) * rowHeight);
    const top = frame.y + Math.max(100, ...categories.map(category => 17 * fontScale(category.node) + 76)), spineY = top + halfHeight, slope = .5, indent = 28;
    // Each subtree owns consecutive rows. Above the spine the parent precedes
    // its children; below it the children precede the parent. Nested branches
    // therefore grow towards the spine without crossing a sibling's row band.
    categories.forEach((category, index) => {
        const above = index % 2 === 0, step = halfHeight / Math.max(2, category.rows), first = above ? top : spineY;
        let row = 1;
        const assign = (branch) => {
            if (above)
                branch.row = row++;
            (above ? branch.children : [...branch.children].reverse()).forEach(assign);
            if (!above)
                branch.row = row++;
            branch.y = first + branch.row * step;
        };
        (above ? category.children : [...category.children].reverse()).forEach(assign);
        const measure = (branch) => {
            const childWidth = Math.max(0, ...branch.children.map(measure)), distance = Math.max(0, ...branch.children.map(child => Math.abs(child.y - branch.y)));
            return branch.width = Math.max(textWidth(branch) + 12, branch.children.length ? indent + childWidth + distance * slope + 16 : 0);
        };
        category.children.forEach(measure);
        category.width = Math.max(220, textWidth(category) / 2 + 24, ...category.children.map(child => child.width + 32));
    });
    const columnMargins = Array.from({ length: Math.ceil(categories.length / 2) }, (_, i) => Math.max(44, ...categories.slice(i * 2, i * 2 + 2).map(category => textWidth(category) / 2 + 24 - halfHeight * slope)));
    const columnWidths = columnMargins.map((margin, i) => Math.max(categories[i * 2].width, categories[i * 2 + 1]?.width ?? 0) + halfHeight * slope + margin);
    const effectBounds = { x: frame.x + 40 + columnWidths.reduce((sum, width) => sum + width, 0) + 48, y: spineY - 50, width: 240, height: 100 };
    const effectStyle = glyphStyle(effect, profile), result = [changed(effect, effectBounds, nodeGlyph('quality.effect', effect.definition.record, effectBounds, { title: titleOf(effect.definition.record), profile, ...effectStyle }))];
    const spineStart = [frame.x + 40, spineY], spineEnd = [effectBounds.x, spineY];
    const spineStyle = categories[0]?.edge ?? effect, relationColour = (entry) => str(styled(entry, 'stroke.color', roleDescriptor('quality.cause', 'relation')?.render.colour), '#2563eb');
    const weight = (entry, fallback) => num(styled(entry, 'stroke.weight', styled(entry, 'stroke.width', fallback)), fallback);
    const spinePaint = relationColour(spineStyle);
    const spine = mark(effect, effect.definition, 'spine', finiteBounds(spineStart, spineEnd, 8), [line(spineStart, spineEnd, spinePaint, weight(spineStyle, 2.4)), ...arrowMarker(spineEnd, spineStart, 'filled', spinePaint)], 'Fishbone main spine to the selected effect');
    result.push({ ...spine, item: { ...spine.item, layer: 'relations' } });
    const addLabel = (branch, x, y, category = false) => {
        const size = category ? 17 : 14, align = category ? 'middle' : 'start', bounds = graphLabelBounds(titleOf(branch.node.definition.record), x, y, size * fontScale(branch.node), align);
        result.push(mark(branch.node, branch.node.definition, `cause:${branch.occurrence}`, bounds, [label(titleOf(branch.node.definition.record), x, y, size, '#1e293b', { 'text-anchor': align, ...(category ? { 'font-weight': 700 } : {}) })], `Fishbone level ${branch.level}; source identity retained`));
    };
    const addBone = (branch, points) => {
        const xs = points.map(point => point[0]), ys = points.map(point => point[1]), bounds = { x: Math.min(...xs) - 4, y: Math.min(...ys) - 4, width: Math.max(...xs) - Math.min(...xs) + 8, height: Math.max(...ys) - Math.min(...ys) + 8 };
        const dash = styled(branch.edge, 'stroke.dash', 'solid'), dashPattern = Array.isArray(dash) ? dash.join(' ') : dash === 'dashed' ? '6 4' : dash === 'dotted' ? '2 3' : typeof dash === 'string' && dash !== 'solid' ? dash : undefined;
        const primitives = [path('M' + points.map(point => point.join(',')).join('L'), 'none', relationColour(branch.edge), weight(branch.edge, branch.level === 0 ? 1.8 : 1.2), dashPattern)];
        const caption = relationCaption(branch.edge, edgeLabel(branch.edge, all), viewProperties);
        if (caption) {
            const first = points[0], last = points.at(-1), x = (first[0] + last[0]) / 2, y = (first[1] + last[1]) / 2 + 17;
            const textBounds = graphLabelBounds(caption, x, y, 11, 'middle');
            primitives.push(box(textBounds, str(pathValue(viewProperties, 'background.color'), '#fff'), 'none', 0), label(caption, x, y, 11, '#334155', { 'text-anchor': 'middle' }));
            const right = Math.max(bounds.x + bounds.width, textBounds.x + textBounds.width), bottom = Math.max(bounds.y + bounds.height, textBounds.y + textBounds.height);
            bounds.x = Math.min(bounds.x, textBounds.x);
            bounds.y = Math.min(bounds.y, textBounds.y);
            bounds.width = right - bounds.x;
            bounds.height = bottom - bounds.y;
        }
        result.push(mark(branch.edge, branch.edge.definition, `cause-edge:${branch.occurrence}`, bounds, primitives, 'Fishbone cause relationship; original relation identity'));
    };
    let columnLeft = frame.x + 40;
    categories.forEach((category, index) => {
        if (index && index % 2 === 0)
            columnLeft += columnWidths[index / 2 - 1];
        const above = index % 2 === 0, width = columnWidths[Math.floor(index / 2)], joint = [columnLeft + width - columnMargins[Math.floor(index / 2)], spineY], tip = [joint[0] - halfHeight * slope, above ? top : spineY + halfHeight];
        addLabel(category, tip[0], tip[1] + (above ? -28 : 34), true);
        addBone(category, [tip, joint]);
        const draw = (branch, left, end, span = branch.width) => {
            const start = [left, branch.y], elbow = [left + span, branch.y];
            addLabel(branch, left, branch.y - 8);
            addBone(branch, branch.level === 1 ? [start, end] : [start, elbow, end]);
            const childSpan = Math.max(0, ...branch.children.map(child => child.width));
            for (const child of branch.children) {
                const childLeft = left + indent, attach = [childLeft + childSpan + Math.abs(child.y - branch.y) * slope, branch.y];
                draw(child, childLeft, attach, childSpan);
            }
        };
        for (const branch of category.children) {
            const fraction = (branch.y - tip[1]) / (joint[1] - tip[1]);
            draw(branch, columnLeft, [tip[0] + (joint[0] - tip[0]) * fraction, branch.y]);
        }
    });
    return result.map(entry => ({ ...entry, item: { ...entry.item, primitives: entry.item.primitives.map((primitive, i) => primitive.kind === 'path' && str(pathValue(entry.effective, 'style.look')) === 'handdrawn' ? sketchPrimitive(primitive, num(pathValue(entry.effective, 'style.seed'), 42) + i, num(pathValue(entry.effective, 'style.roughness'), 1)) : primitive) } }));
}
/** Method layouts may place an item in a smaller slot after the common graph
 * pass. Built-in glyphs are redrawn there; standalone artwork already exists,
 * so its paint and routing body must move/scale together without distortion. */
function specializedBounds(entry, slot) {
    if (!entry.standalone)
        return { ...entry, item: { ...entry.item, bounds: slot } };
    const original = entry.item.bounds, matrix = entry.item.transform;
    const scale = Math.min(slot.width / Math.max(1, original.width), slot.height / Math.max(1, original.height));
    const x = slot.x + (slot.width - original.width * scale) / 2, y = slot.y + (slot.height - original.height * scale) / 2;
    const bounds = (b) => ({ x: x + (b.x - original.x) * scale, y: y + (b.y - original.y) * scale, width: b.width * scale, height: b.height * scale });
    return { ...entry, item: { ...entry.item, bounds: bounds(original),
            transform: [matrix[0] * scale, matrix[1] * scale, matrix[2] * scale, matrix[3] * scale, x + (matrix[4] - original.x) * scale, y + (matrix[5] - original.y) * scale],
            ...(entry.item.clip ? { clip: bounds(entry.item.clip) } : {}),
            hitTargets: entry.item.hitTargets.map(hit => ({ ...hit, bounds: bounds(hit.bounds) })),
        } };
}
function screenFrames(view, nodes, all) {
    const { regions, regionBox } = regionFrames(view, nodes, all), { appearance: _appearance, standalone: _standalone, ...base } = nodes[0];
    return regions.flatMap(region => {
        const scope = resolveRecord(all, region.scope, view.file);
        if (!scope || str(scope.record.role) !== 'ui.frame')
            return [];
        const screen = { ...base, definition: scope, effective: scope.record, item: { ...base.item, occurrence: 'screen:' + str(region.id), target: scope.ref, bounds: regionBox(region), hitTargets: [], primitives: [] } };
        return [screen];
    });
}
/** Drawing fix item 4a: do two segments cross at a point inside both (touching ends do not count)? */
function segmentsCross(a, b, c, d) {
    const turn = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
    return turn(a, b, c) * turn(a, b, d) < 0 && turn(c, d, a) * turn(c, d, b) < 0;
}
function permutations(items) {
    if (items.length <= 1)
        return [[...items]];
    return items.flatMap((item, i) => permutations([...items.slice(0, i), ...items.slice(i + 1)]).map(rest => [item, ...rest]));
}
function neighbourSwaps(items) {
    return items.slice(1).map((_, i) => { const next = [...items]; [next[i], next[i + 1]] = [next[i + 1], next[i]]; return next; });
}
/**
 * A port's name sits outside its box, beside the port, so it never covers compartment headings or rows inside the
 * box (UML convention): left of a port on the left side, right of one on the right, above a top port, below a bottom one.
 */
function portLabelAt(side, x, y) {
    if (side === 'west' || side === 'input')
        return [x - 10, y - 6];
    if (side === 'north' || side === 'control')
        return [x + 8, y - 10];
    if (side === 'south' || side === 'mechanism')
        return [x + 8, y + 18];
    return [x + 10, y - 6];
}
const portLabelAnchor = (side) => side === 'west' || side === 'input' ? { 'text-anchor': 'end' } : {};
function layoutGraph(nodes, edges, all, profile, frame, view, effective) {
    // Measure compartments before placement: a large class cannot grow through
    // the next rank after the layout has reserved only its title rectangle.
    let positioned = nodes.map(node => decorateNode(node, all, profile));
    const declared = object(effective?.layout ?? view.record.layout), hierarchical = /^(org|wbs|family|fault|event)\./.test(profile);
    let algorithm = str(declared.algorithm, hierarchical ? 'tree' : 'layered');
    if (algorithm === 'auto')
        algorithm = hierarchical ? 'tree' : 'layered';
    const direction = str(declared.direction, hierarchical ? 'down' : 'right');
    const regions = array(view.record.regions).map(object), key = (entry) => refKey(entry.definition.ref);
    const regionMembers = (region) => new Set(array(region.members).map(ref => resolveRecord(all, ref, view.file)).filter((r) => !!r).map(r => refKey(r.ref)));
    const groups = new Map();
    for (const node of positioned) {
        if (node.definition.record.role === 'uml.subject' && positioned.some(child => array(object(metadata(child.definition.record, 'x_usecase')).subjects).some(ref => refKey(resolveRecord(all, ref, child.definition.file)?.ref ?? { file: '', id: '' }) === key(node))))
            continue;
        const subject = array(object(metadata(node.definition.record, 'x_usecase')).subjects)[0], owner = resolveRecord(all, subject, node.definition.file);
        const matching = regions.filter(region => regionMembers(region).has(key(node)) || refKey(resolveRecord(all, region.scope, view.file)?.ref ?? { file: '', id: '' }) === key(node)).sort((a, b) => array(a.members).length - array(b.members).length);
        const group = owner ? 'subject:' + refKey(owner.ref) : str(matching[0]?.id, str(object(metadata(node.definition.record, 'x_partition')).lane, 'outside'));
        const bucket = groups.get(group) ?? [];
        bucket.push(node);
        groups.set(group, bucket);
    }
    const links = edges.flatMap(edge => { const a = endEntry(edge, 0, positioned, all), b = endEntry(edge, 1, positioned, all); return a && b ? [{ from: a.item.occurrence, to: b.item.occurrence }] : []; });
    const root = resolveRecord(all, declared.root, view.file), settings = { algorithm, direction, gap: num(declared.gap, 88), row_gap: num(declared.row_gap, 76), columns: num(declared.columns, 3), width: frame.width, height: frame.height, ...(root ? { root: positioned.find(n => key(n) === refKey(root.ref))?.item.occurrence ?? '' } : {}), hubs: positioned.filter(n => n.definition.record.role === 'fact').map(n => n.item.occurrence) };
    let offset = 0;
    const locations = new Map();
    const ancestry = (id, trail = new Set()) => { const region = regions.find(r => r.id === id); if (!region || trail.has(id))
        return '0000/' + id; const next = new Set(trail); next.add(id); const rank = String(regions.indexOf(region) + 1).padStart(4, '0'); return region.parent ? ancestry(str(region.parent), next) + '/' + rank : rank; };
    const groupOrder = [...groups].sort(([a], [b]) => ancestry(a).localeCompare(ancestry(b)));
    if (algorithm === 'layered' && groups.size > 1) {
        // One layout over the whole graph (compound layered): a flow keeps its direction through the groups, and each
        // group takes its own band across the flow (layout specification, compound layout).
        const positions = graphLayout(groupOrder.flatMap(([id, group]) => group.map(node => ({ id: node.item.occurrence, group: id, bounds: { ...node.item.bounds, x: node.item.bounds.x - frame.x, y: node.item.bounds.y - frame.y }, pinned: typeof node.appearance?.record.position === 'object' && node.appearance.record.pinned !== false }))), links, { ...settings, compound: true });
        for (const [occurrence, pos] of positions)
            locations.set(occurrence, { ...pos, x: frame.x + pos.x, y: frame.y + pos.y });
    }
    else
        for (const [, group] of groupOrder) {
            const positions = graphLayout(group.map(node => ({ id: node.item.occurrence, bounds: { ...node.item.bounds, x: node.item.bounds.x - frame.x, y: node.item.bounds.y - frame.y }, pinned: typeof node.appearance?.record.position === 'object' && node.appearance.record.pinned !== false })), links, settings);
            let extent = 0;
            for (const node of group) {
                const pos = positions.get(node.item.occurrence);
                const vertical = ['down', 'up'].includes(direction);
                const pin = typeof node.appearance?.record.position === 'object' && node.appearance.record.pinned !== false;
                locations.set(node.item.occurrence, { ...pos, x: frame.x + pos.x + (!pin && vertical ? offset : 0), y: frame.y + pos.y + (!pin && !vertical ? offset : 0) });
                extent = Math.max(extent, vertical ? pos.x + pos.width : pos.y + pos.height);
            }
            offset += extent + 100;
        }
    positioned = positioned.map(node => { const bounds = locations.get(node.item.occurrence) ?? node.item.bounds, m = node.item.transform, dx = bounds.x - node.item.bounds.x, dy = bounds.y - node.item.bounds.y; return { ...node, item: { ...node.item, bounds, transform: [m[0], m[1], m[2], m[3], m[4] + dx, m[5] + dy], hitTargets: node.item.hitTargets.map(hit => ({ ...hit, bounds: { ...hit.bounds, x: hit.bounds.x + dx, y: hit.bounds.y + dy } })) } }; });
    if (profile === 'ladder.basic@1') {
        const incoming = new Set(edges.map(edge => endEntry(edge, 1, positioned, all)).filter(Boolean).map(node => refKey(node.definition.ref))), roots = positioned.filter(node => !incoming.has(refKey(node.definition.ref)));
        const rung = new Map(), level = new Map();
        roots.forEach((root, ri) => {
            const visit = (node, depth, trail) => {
                const key = refKey(node.definition.ref);
                if (trail.has(key) || depth > 64)
                    return;
                const next = new Set(trail);
                next.add(key);
                rung.set(key, ri);
                level.set(key, Math.max(depth, level.get(key) ?? 0));
                for (const edge of edges)
                    if (endEntry(edge, 0, positioned, all) === node) {
                        const to = endEntry(edge, 1, positioned, all);
                        if (to)
                            visit(to, depth + 1, next);
                    }
            };
            visit(root, 0, new Set());
        });
        const counts = new Map();
        positioned = positioned.map(node => { const key = refKey(node.definition.ref), ri = rung.get(key) ?? 0, depth = level.get(key) ?? 0, bucket = ri + ':' + depth, branch = counts.get(bucket) ?? 0; counts.set(bucket, branch + 1); return specializedBounds(node, { ...node.item.bounds, x: frame.x + (node.definition.record.role === 'ladder.coil' ? Math.max(760, frame.width - 150) : 70 + depth * 175), y: frame.y + 100 + ri * 210 + branch * 75 }); });
    }
    if (profile === 'network.rack@1') {
        const racks = positioned.filter(n => n.definition.record.role === 'network.rack');
        positioned = positioned.map(node => {
            if (node.definition.record.role === 'network.rack')
                return node;
            const region = array(node.view.record.regions).map(object).find(region => array(region.members).some(member => refKey(resolveRecord(all, member, node.view.file)?.ref ?? { file: '', id: '' }) === refKey(node.definition.ref))), scope = region && resolveRecord(all, region.scope, node.view.file);
            const rack = racks.find(r => scope && refKey(r.definition.ref) === refKey(scope.ref)) ?? racks.find(r => memberRecords(r, all).some(member => refKey(member.ref) === refKey(node.definition.ref)));
            const unit = num(object(metadata(node.definition.record, 'x_rack')).unit);
            if (!rack || !unit)
                return node;
            const units = num(object(metadata(rack.definition.record, 'x_rack')).units, 42), rb = rack.item.bounds, h = (rb.height - 30) / units;
            return specializedBounds(node, { x: rb.x + 32, y: rb.y + rb.height - h * unit, width: rb.width - 45, height: Math.max(8, h) });
        });
    }
    positioned = positioned.map(node => {
        const event = object(metadata(node.definition.record, 'x_event')), sentry = object(metadata(node.definition.record, 'x_sentry')), attached = resolveRecord(all, event.position === 'boundary' ? event.on : sentry.attach, node.definition.file), owner = attached && positioned.find(entry => refKey(entry.definition.ref) === refKey(attached.ref));
        if (owner) {
            const size = sentry.attach ? 22 : 40, b = owner.item.bounds;
            return specializedBounds(node, { x: b.x + b.width - size * 1.5, y: b.y + b.height - size / 2, width: size, height: size });
        }
        if (node.definition.record.role === 'uml.subject') {
            const contained = positioned.filter(entry => array(object(metadata(entry.definition.record, 'x_usecase')).subjects).some(ref => refKey(resolveRecord(all, ref, entry.definition.file)?.ref ?? { file: '', id: '' }) === refKey(node.definition.ref)));
            if (contained.length) {
                const minX = Math.min(...contained.map(e => e.item.bounds.x)), minY = Math.min(...contained.map(e => e.item.bounds.y)), maxX = Math.max(...contained.map(e => e.item.bounds.x + e.item.bounds.width)), maxY = Math.max(...contained.map(e => e.item.bounds.y + e.item.bounds.height));
                return specializedBounds(node, { x: minX - 25, y: minY - 40, width: maxX - minX + 50, height: maxY - minY + 65 });
            }
        }
        return node;
    });
    return positioned;
}
function cpm(entries, nodes, edges, all, diagnostics, unavailable) {
    const invalid = nodes.filter(node => { const duration = metadata(node.definition.record, 'x_estimate'); return typeof duration !== 'number' || !Number.isFinite(duration) || duration < 0; });
    if (invalid.length) {
        for (const node of invalid)
            diagnostics.push({ code: 'cpm-duration-incomplete', severity: 'warning', target: node.definition.ref, message: 'Critical-path analysis requires a supplied finite, nonnegative day estimate.' });
        unavailable.push('analysis:cpm:durations');
        return [...entries];
    }
    const keys = nodes.map(n => refKey(n.definition.ref)), duration = new Map(nodes.map(n => [refKey(n.definition.ref), num(metadata(n.definition.record, 'x_estimate'))])), parents = new Map(keys.map(k => [k, []])), children = new Map(keys.map(k => [k, []]));
    for (const edge of edges) {
        const a = endEntry(edge, 0, nodes, all), b = endEntry(edge, 1, nodes, all);
        if (a && b) {
            parents.get(refKey(b.definition.ref)).push(refKey(a.definition.ref));
            children.get(refKey(a.definition.ref)).push(refKey(b.definition.ref));
        }
    }
    const order = [], remaining = new Set(keys);
    while (remaining.size) {
        const ready = [...remaining].filter(k => parents.get(k).every(p => !remaining.has(p)));
        if (!ready.length) {
            diagnostics.push({ code: 'cpm-cycle', severity: 'error', message: 'Critical-path analysis is unavailable for cyclic precedence.' });
            unavailable.push('analysis:cpm:cycle');
            return [...entries];
        }
        for (const k of ready) {
            order.push(k);
            remaining.delete(k);
        }
    }
    const es = new Map(), ef = new Map(), ls = new Map(), lf = new Map();
    for (const k of order) {
        es.set(k, Math.max(0, ...parents.get(k).map(p => ef.get(p))));
        ef.set(k, es.get(k) + duration.get(k));
    }
    const finish = Math.max(0, ...ef.values());
    for (const k of [...order].reverse()) {
        lf.set(k, children.get(k).length ? Math.min(...children.get(k).map(p => ls.get(p))) : finish);
        ls.set(k, lf.get(k) - duration.get(k));
    }
    return entries.map(entry => {
        const k = refKey(entry.definition.ref);
        if (!es.has(k)) {
            const a = endEntry(entry, 0, nodes, all), b = endEntry(entry, 1, nodes, all), ak = a && refKey(a.definition.ref), bk = b && refKey(b.definition.ref);
            if (ak && bk && ls.get(ak) === es.get(ak) && ls.get(bk) === es.get(bk) && ef.get(ak) === es.get(bk))
                return changed(entry, entry.item.bounds, entry.item.primitives.map(p => 'paint' in p ? { ...p, paint: { ...p.paint, stroke: '#2563eb', 'stroke-width': 2.5 } } : p), 'Critical precedence edge');
            return entry;
        }
        const b = entry.item.bounds, slack = ls.get(k) - es.get(k);
        return changed(entry, { ...b, height: b.height + 62 }, [...entry.item.primitives, box({ x: b.x, y: b.y + b.height, width: b.width, height: 62 }, '#fff', slack === 0 ? '#2563eb' : '#94a3b8'), label(`Duration ${duration.get(k)} d`, b.x + 6, b.y + b.height + 17, 11), label(`ES ${es.get(k)}  EF ${ef.get(k)}  LS ${ls.get(k)}  LF ${lf.get(k)}`, b.x + 6, b.y + b.height + 36, 11), label(`Slack ${slack} d${slack === 0 ? ' · critical' : ''}`, b.x + 6, b.y + b.height + 53, 11, slack === 0 ? '#2563eb' : '#475569')], 'Deterministic CPM over declared day estimates');
    });
}
function methodCaption(entries, view, text) {
    if (!entries.length)
        return [...entries];
    const left = Math.min(...entries.map(e => e.item.bounds.x)), right = Math.max(...entries.map(e => e.item.bounds.x + e.item.bounds.width)), top = Math.max(...entries.map(e => e.item.bounds.y + e.item.bounds.height)) + 28, width = Math.max(480, right - left), limit = Math.max(35, Math.floor(width / 6.4)), lines = [];
    for (const word of text.split(/\s+/)) {
        const previous = lines.at(-1);
        if (previous && previous.length + word.length + 1 <= limit)
            lines[lines.length - 1] = previous + ' ' + word;
        else
            lines.push(word);
    }
    const bounds = { x: left, y: top, width, height: lines.length * 17 + 8 };
    const caption = mark(entries[0], view, 'method-caption', bounds, lines.map((lineText, i) => label(lineText, left, top + 13 + i * 17, 12, str(pathValue(entries[0].effective, 'text.color'), '#64748b'))), 'Interpretation of the supplied method data');
    return [...entries, { ...caption, item: { ...caption.item, layer: 'annotations' } }];
}
export function projectGraphProfile(snapshot, view, entries, options = {}) {
    const profile = str(view.record.profile), native = ['ddn@1', 'mindmap.basic@1', 'concept.map@1'].includes(profile);
    if (native)
        return projectNativeGraph(snapshot, view, entries, options, projectGraphProfile, id => !!graphCatalogue[id]);
    const contract = graphCatalogue[profile], diagnostics = [], unavailable = [];
    if (!contract)
        return { entries, diagnostics, unavailable };
    const frame = options.bounds ?? { x: 0, y: 0, width: 960, height: 680 }, all = records(snapshot);
    entries = prepareRelationPresentation(entries, all, options.viewProperties ?? view.record);
    const pending = provisionalNodes(entries, all);
    if (pending.length) {
        // Sequence, fishbone, rack and other specialized layouts also wait
        // until a dropped element joins the diagram through a relationship.
        const waiting = new Set(pending);
        const connected = entries.filter(entry => !waiting.has(entry));
        const result = connected.length ? projectGraphProfile(snapshot, view, connected, options) : { entries: [], diagnostics: [], unavailable: [] };
        return { ...result, entries: [...result.entries, ...resolvedText(pending.map(node => decorateNode(node, all, profile)), profile)] };
    }
    if (contract.projection === 'chen')
        return { entries: resolvedText(chen(entries, all, profile, diagnostics, unavailable, view, frame, options.viewProperties), profile), diagnostics, unavailable };
    if (contract.projection === 'sequence')
        return { entries: methodCaption(inlineInteractions(snapshot, view, resolvedText(sequence(entries, all, profile, frame, diagnostics, unavailable, options.viewProperties), profile), all, options, diagnostics, unavailable, projectGraphProfile, id => !!graphCatalogue[id]), view, `Declaration order, not a verified protocol · ${entries.filter(e => e.definition.record.category !== 'relation' && e.definition.record.role !== 'msc.hmscref').length} participants · ${entries.filter(e => e.definition.record.category === 'relation').length} messages · dashed arrows are returns · bars are receiver activations.`), diagnostics, unavailable };
    if (contract.projection === 'timing')
        return { entries: methodCaption(resolvedText(timing(entries, all, profile, frame, diagnostics, unavailable, options.viewProperties), profile), view, `Supplied time points, not a simulation · ${entries.filter(e => e.definition.record.category !== 'relation').length} participants · abstract numeric time axis in the author's unit.`), diagnostics, unavailable };
    if (contract.projection === 'fishbone')
        return { entries: methodCaption(resolvedText(fishbone(entries, all, frame, diagnostics, unavailable, options.viewProperties), profile), view, 'Possible causes, not proven causality · branches are source relationships · repeated appearances retain one identity.'), diagnostics, unavailable };
    if (profile === 'quadrant.chart@1')
        return { entries: resolvedText(quadrant(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'railroad.syntax@1')
        return { entries: resolvedText(railroadSyntax(entries, frame), profile), diagnostics, unavailable };
    if (profile === 'event.model@1')
        return { entries: resolvedText(eventModel(entries, all, frame, options.viewProperties ?? view.record), profile), diagnostics, unavailable };
    if (profile === 'agent.flow@1')
        return { entries: resolvedText(agentFlow(entries, all, frame, options.viewProperties ?? view.record), profile), diagnostics, unavailable };
    if (profile === 'git.history@1')
        return { entries: resolvedText(gitHistory(entries, all, frame, options.viewProperties ?? view.record), profile), diagnostics, unavailable };
    if (profile === 'block.grid@1')
        return { entries: resolvedText(blockGrid(entries, all, frame, options.viewProperties ?? view.record), profile), diagnostics, unavailable };
    if (profile === 'packet.layout@1')
        return { entries: resolvedText(packet(entries, all, frame, options.viewProperties ?? view.record), profile), diagnostics, unavailable };
    if (profile === 'cynefin.domains@1')
        return { entries: resolvedText(cynefin(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    const originalNodes = entries.filter(e => e.definition.record.category !== 'relation');
    // A dimension's acyclic level connectors are drawn inside its box, not as arrows.
    const internal = profile === 'dimensional.star@1' ? new Set(originalNodes.filter(n => dimensionLevels(n, all).ok).map(n => refKey(n.definition.ref))) : undefined;
    const originalEdges = entries.filter(e => e.definition.record.category === 'relation' && !(internal && e.definition.record.role === 'part' && (() => { const a = endEntry(e, 0, originalNodes, all), b = endEntry(e, 1, originalNodes, all); return !!a && a === b && internal.has(refKey(a.definition.ref)) && array(e.definition.record.endpoints).every(end => object(end).member); })()));
    const nodes = layoutGraph(originalNodes, originalEdges, all, profile, frame, view, options.viewProperties).map(node => decorateNode(node, all, profile, true));
    const reservedLabels = [], labelObstacles = [{ x: frame.x, y: frame.y, width: frame.width, height: 45 }, ...nodes.flatMap(node => [...(node.definition.record.role === 'uml.subject' ? [] : [node.item.bounds]), ...node.item.primitives.flatMap(primitive => primitive.kind === 'text' ? primitive.runs.map(run => graphLabelBounds(run.text, run.x, run.y, num(run.style['font-size'], 14) * num(pathValue(node.effective, 'style.font_size'), 16) / 16, str(run.style['text-anchor'], 'start'))) : [])])];
    const priorRoutes = [];
    // A screen flow's arrows end on screens, which are drawn as scoped region frames rather than nodes.
    const ends = profile === 'wireframe.flow@1' && nodes.length ? [...nodes, ...screenFrames(view, nodes, all)] : nodes;
    // Connector router, with its safety net: keep its drawing only when it scores no worse than before.
    const plan = planRoutes(originalEdges, ends, all, profile, options.viewProperties ?? view.record), crossingStyle = str(pathValue(options.viewProperties ?? view.record, 'layout.crossings'), 'gap');
    const draw = (use) => { const labels = [...reservedLabels], routes = []; return { edges: originalEdges.map(edge => decorateEdge(edge, ends, all, profile, frame, labelObstacles, labels, routes, crossingStyle, options.viewProperties, undefined, use ? plan.get(edge) : undefined, use ? [...plan.entries()].filter(([other]) => other !== edge).map(([, route]) => route) : undefined)), labels, routes }; };
    const before = draw(false), after = plan.size ? draw(true) : undefined, chosen = after && routingScore(after.edges, ends) <= routingScore(before.edges, ends) ? after : before;
    reservedLabels.push(...chosen.labels.slice(reservedLabels.length));
    priorRoutes.push(...chosen.routes);
    let output = [...chosen.edges, ...nodes];
    if (profile === 'pert.cpm@1')
        output = cpm(output, nodes, originalEdges, all, diagnostics, unavailable);
    if (profile === 'ladder.basic@1' && nodes.length) {
        const y1 = frame.y + 70, y2 = Math.max(...nodes.map(n => n.item.bounds.y + n.item.bounds.height)) + 40, left = frame.x + 35, right = frame.x + Math.max(900, frame.width - 20);
        const rail = nodes[0];
        output.unshift(mark(rail, view, 'power-rails', { x: left, y: y1, width: right - left, height: y2 - y1 }, [line([left, y1], [left, y2], '#334155', 3), line([right, y1], [right, y2], '#334155', 3)], 'Ladder power rails'));
        for (const node of nodes) {
            const hasParent = originalEdges.some(edge => endEntry(edge, 1, nodes, all) === node);
            if (!hasParent)
                output.push(mark(node, node.definition, 'rail-feed', finiteBounds([left, center(node.item.bounds)[1]], [node.item.bounds.x, center(node.item.bounds)[1]]), [line([left, center(node.item.bounds)[1]], [node.item.bounds.x, center(node.item.bounds)[1]])], 'Ladder rung feed'));
            if (node.definition.record.role === 'ladder.coil')
                output.push(mark(node, node.definition, 'rail-return', finiteBounds([node.item.bounds.x + node.item.bounds.width, center(node.item.bounds)[1]], [right, center(node.item.bounds)[1]]), [line([node.item.bounds.x + node.item.bounds.width, center(node.item.bounds)[1]], [right, center(node.item.bounds)[1]])], 'Ladder rung return'));
        }
    }
    if (profile === 'vsm.basic@1') {
        const processes = nodes.filter(node => node.definition.record.role === 'vsm.process');
        if (processes.length) {
            const y = Math.max(...nodes.map(n => n.item.bounds.y + n.item.bounds.height)) + 50, ps = [];
            let x = frame.x + 30;
            for (const node of processes) {
                const values = object(metadata(node.definition.record, 'x_vsm'));
                ps.push(path(`M${x},${y}H${x + 70}V${y + 25}H${x + 140}V${y}`, 'none'), label(`${num(values.nva)} ${str(values.unit)}`, x + 3, y - 8, 11), label(`${num(values.va)} ${str(values.unit)}`, x + 75, y + 43, 11));
                x += 140;
            }
            ps.push(label('VA / NVA timeline · Σ ' + processes.reduce((sum, node) => { const values = object(metadata(node.definition.record, 'x_vsm')); return sum + num(values.va) + num(values.nva); }, 0), frame.x + 30, y + 70, 12));
            output.push(mark(processes[0], view, 'vsm-timeline', { x: frame.x + 30, y: y - 15, width: x - frame.x, height: 90 }, ps, 'Declared non-value-added and value-added timeline ladder'));
        }
    }
    return { entries: inlineInteractions(snapshot, view, resolvedText(graphAdornments(output, view, all, profile, options.viewProperties), profile), all, options, diagnostics, unavailable, projectGraphProfile, id => !!graphCatalogue[id]), diagnostics, unavailable };
}
//# sourceMappingURL=graph-profiles.js.map