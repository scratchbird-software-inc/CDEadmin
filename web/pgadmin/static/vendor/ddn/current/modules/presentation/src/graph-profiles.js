import { graphNodeDimensions } from './node-dimensions.js';
import { prepareRelationPresentation, relationCaption } from './relation-presentation.js';
import { center, identity, finiteBounds, changed, mark, memberRecords, endEntry, resolvedText, provisionalNodes, styled, edgeLabel, graphLabelBounds, decorateEdge, planRoutes, routingScore, boundaryPoint, layoutNative, regionFrames, graphAdornments, inlineInteractions } from './graph-common.js';
import { projectNativeGraph } from './graph-native.js';
import { roleDescriptor } from '../../profiles/src/core.js';
import { parseRailroad } from '../../profiles/src/railroad.js';
import { computeFlow, formatDay } from '../../profiles/src/flow-metrics.js';
import { computeLoad, formatUnits } from '../../profiles/src/resource-load.js';
import { lineageKind, LINEAGE_DASH } from '../../profiles/src/lineage.js';
import { computeIncident } from '../../profiles/src/incident.js';
import { computeSipoc } from '../../profiles/src/sipoc.js';
import { computePdca, pdcaStageTitle, pdcaFigure, PDCA_DECISIONS } from '../../profiles/src/pdca.js';
import { computeDmaic, dmaicPhaseTitle, dmaicMeasureText, DMAIC_PHASES } from '../../profiles/src/dmaic.js';
import { computeEightd, eightdName, eightdDescription, eightdDoneText, eightdCauseText, EIGHTD_DISCIPLINES } from '../../profiles/src/eightd.js';
import { computeWhys, whysCaption } from '../../profiles/src/whys.js';
import { computePdpc, pdpcCaption, pdpcFailureText } from '../../profiles/src/pdpc.js';
import { computeDd, ddCaption, ddPhaseName, ddKindName } from '../../profiles/src/dd.js';
import { computeSmap, smapCaption, SMAP_NOTE, SMAP_PER_ROW } from '../../profiles/src/smap.js';
import { computeScen, scenCaption } from '../../profiles/src/scen.js';
import { computeExp, expCaption, expKindName, expOwnerText, expMethodText, expStatusText, expDateText, expSourceText, expReasonText, expDecisionText } from '../../profiles/src/exp.js';
import { computeImpact, impactCaption, impactKindName, impactOwnerText, impactMeasureText, impactStatusText, impactEvidenceText, IMPACT_LEVELS } from '../../profiles/src/impact.js';
import { computeOst, ostCaption, ostKindName, ostOwnerText, ostSourceText, ostEvidenceText, ostStatusText, ostResultText } from '../../profiles/src/ost.js';
import { computeOkr, okrCaption, okrPeriodText, okrOwnerText, okrStatusText, okrProgressText } from '../../profiles/src/okr.js';
import { computeBacklog, backlogCount } from '../../profiles/src/backlog.js';
import { computeDaily, dailyCount, dailyCaption } from '../../profiles/src/daily.js';
import { computeReview, reviewCount, reviewCaption, REVIEW_LINKS } from '../../profiles/src/review.js';
import { computeRetro, retroCount, retroCaption, RETRO_LINKS } from '../../profiles/src/retro.js';
import { computeDod, dodCount, dodCaption, DOD_LINKS } from '../../profiles/src/dod.js';
import { computeBurndown, burndownCaption } from '../../profiles/src/burndown.js';
import { numberLabel, pointsPath, colors } from './data-common.js';
import { computeIrel, irelCaption, irelRadius, irelCentre } from '../../profiles/src/irel.js';
import { computeForce, forceName, forceCountText, forceWeight, FORCE_SIDES } from '../../profiles/src/force.js';
import { computeA3, a3Name, a3Description, a3OwnerText, a3MeasureText, a3CountsActions, A3_SECTIONS } from '../../profiles/src/a3.js';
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
 * sipoc.table@1 (catalogue C078): a one-page SIPOC table, five fixed columns left to right (Suppliers, Inputs, Process, Outputs, Customers).
 * The placing comes from computeSipoc (the rules are in SIPOC-RULES.md): a column is a container with x_sipoc.column, its entries are the objects
 * indented under it, in the order written. The Process column is a chain of numbered down-pointing chevrons; the other columns are stacked boxes.
 * The view options starts_when and ends_when are small captions above and below the chain. A link (assoc) between entries of adjacent columns is a
 * thin line across the gap. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the formulas are in rendering-sipoc.md. Entries in no column are listed under the table; notes stand to the right.
 */
function sipoc(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation' && e.definition.record.role === 'assoc');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(objects.map(n => [refKey(n.definition.ref), n])), containerByKey = new Map(containers.map(c => [refKey(c.definition.ref), c]));
    const setting = (e) => object(metadata(e.definition.record, 'x_sipoc'));
    const result = computeSipoc(containers.map(c => ({ key: refKey(c.definition.ref), title: titleOf(c.definition.record), column: setting(c).column, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => ({ key: refKey(n.definition.ref), title: titleOf(n.definition.record), note: setting(n).note })), edges.flatMap(e => { const a = endEntry(e, 0, nodes, all), b = endEntry(e, 1, nodes, all); return a && b ? [{ key: refKey(e.definition.ref), from: refKey(a.definition.ref), to: refKey(b.definition.ref) }] : []; }));
    const W = 180, GAP = 44, PAD = 10, HEAD = 54, BOX_GAP = 10, LINE = 17, NOTE_LINE = 14, MIN = 36, NOTCH = 12, CHAIN_GAP = 4, NUM = 24;
    const ink = '#1e293b', rule = '#cbd5e1', slate = '#64748b', blue = '#3b82f6', pale = '#f1f5f9', paleBlue = '#eff6ff';
    const HEADINGS = { supplier: ['Suppliers', 'Who gives us what we need'], input: ['Inputs', 'What we need to start'], process: ['Process', 'The main steps, in order'], output: ['Outputs', 'What the process produces'], customer: ['Customers', 'Who receives the outputs'] };
    const left = frame.x + 20, top = frame.y + 64;
    const wrap = (text, limit, size) => {
        const lines = [];
        let line = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (line && graphLabelBounds(line + ' ' + word, 0, 0, size).width > limit) {
                lines.push(line);
                line = word;
            }
            else
                line = line ? line + ' ' + word : word;
        }
        if (line)
            lines.push(line);
        return lines.length ? lines : [''];
    };
    const caption = (name, prefix) => { const value = typeof options[name] === 'string' ? options[name].trim() : ''; return value ? wrap(prefix + value, W, 11) : []; };
    const starts = caption('starts_when', 'Starts when: '), ends = caption('ends_when', 'Ends when: ');
    const startsH = starts.length ? 14 * starts.length + 6 : 0;
    const y0 = top + HEAD + 10 + startsH;
    const out = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    const boxes = new Map();
    const claimed = new Map();
    for (const c of containers) {
        const column = typeof setting(c).column === 'string' ? setting(c).column.trim() : '';
        if (column && !claimed.has(column) && HEADINGS[column])
            claimed.set(column, refKey(c.definition.ref));
    }
    let bottom = y0;
    result.columns.forEach((col, index) => {
        const x = left + index * (W + GAP), chain = col.column === 'process', [heading, description] = HEADINGS[col.column];
        const headBounds = { x, y: top, width: W, height: HEAD };
        const headPrims = [box(headBounds, pale, rule, 1), label(heading, x + W / 2, top + 22, 14, ink, { 'text-anchor': 'middle', 'font-weight': 600 }), label(description, x + W / 2, top + 40, 11, ink, { 'text-anchor': 'middle', opacity: .7 })];
        const containerKey = claimed.get(col.column), container = containerKey ? containerByKey.get(containerKey) : undefined;
        if (container)
            out.push(changed(container, headBounds, headPrims, `${heading}: ${col.entries.length} ${col.entries.length === 1 ? 'entry' : 'entries'}`));
        else if (owner)
            out.push(mark(owner, view, 'sipoc-heading-' + col.column, headBounds, headPrims, `${heading}: no entries`));
        let y = y0;
        if (!col.entries.length) {
            const b = { x, y, width: W, height: MIN };
            if (owner)
                out.push(mark(owner, view, 'sipoc-none-' + col.column, b, [rounded(b, 'none', '#94a3b8', 4, 1, '4 3'), label('None written', x + W / 2, y + 23, 12, ink, { 'text-anchor': 'middle', opacity: .7 })], `${heading}: no entries`));
            y += MIN;
        }
        col.entries.forEach((e, i) => {
            const entry = byKey.get(e.key);
            if (!entry)
                return;
            const limit = chain ? W - NUM - PAD - 10 : W - 2 * PAD, titleLines = wrap(e.title, limit, 13), noteLines = e.note ? wrap(e.note, limit, 11) : [];
            const text = LINE * titleLines.length + (noteLines.length ? 4 + NOTE_LINE * noteLines.length : 0);
            const prims = [];
            let b;
            if (chain) {
                const h = 2 * NOTCH + 10 + text;
                b = { x, y, width: W, height: h };
                prims.push(polygon([[x, y], [x + W / 2, y + NOTCH], [x + W, y], [x + W, y + h - NOTCH], [x + W / 2, y + h], [x, y + h - NOTCH]], paleBlue, blue, 1.2));
                const cy = y + NOTCH + 15;
                prims.push(oval({ x: x + PAD, y: cy - 9, width: 18, height: 18 }, '#ffffff', blue, 1.2), label(String(i + 1), x + PAD + 9, cy + 4, 11, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
                titleLines.forEach((t, k) => { if (t)
                    prims.push(label(t, x + PAD + NUM, y + NOTCH + 19 + LINE * k, 13, ink)); });
                noteLines.forEach((t, k) => prims.push(label(t, x + PAD + NUM, y + NOTCH + 6 + LINE * titleLines.length + 4 + 11 + NOTE_LINE * k, 11, ink, { opacity: .7 })));
                y += h - NOTCH + CHAIN_GAP;
            }
            else {
                const h = Math.max(MIN, 2 * PAD + text);
                b = { x, y, width: W, height: h };
                prims.push(box(b, '#ffffff', '#94a3b8', 1));
                titleLines.forEach((t, k) => { if (t)
                    prims.push(label(t, x + PAD, y + 23 + LINE * k, 13, ink)); });
                noteLines.forEach((t, k) => prims.push(label(t, x + PAD, y + PAD + LINE * titleLines.length + 4 + 11 + NOTE_LINE * k, 11, ink, { opacity: .7 })));
                y += h + BOX_GAP;
            }
            boxes.set(e.key, { ...b, chain });
            out.push(changed(entry, b, prims, e.title + (e.note ? ': ' + e.note : '')));
        });
        // The end of the stack: the last gap is not part of the column.
        const end = col.entries.length ? (chain ? y - CHAIN_GAP + NOTCH : y - BOX_GAP) : y;
        if (chain) {
            if (owner && starts.length)
                out.push(mark(owner, view, 'sipoc-starts', { x, y: top + HEAD + 10, width: W, height: startsH }, starts.map((t, i) => label(t, x + W / 2, top + HEAD + 10 + 11 + 14 * i, 11, ink, { 'text-anchor': 'middle', opacity: .8 })), starts.join(' ')));
            if (owner && ends.length)
                out.push(mark(owner, view, 'sipoc-ends', { x, y: end + 6, width: W, height: 14 * ends.length }, ends.map((t, i) => label(t, x + W / 2, end + 6 + 11 + 14 * i, 11, ink, { 'text-anchor': 'middle', opacity: .8 })), ends.join(' ')));
            bottom = Math.max(bottom, end + (ends.length ? 6 + 14 * ends.length : 0));
        }
        else
            bottom = Math.max(bottom, end);
    });
    // Links join adjacent columns only: a thin line from the right side of the left entry to the left side of the right entry, across the gap.
    const anchor = (key, side) => { const b = boxes.get(key); return [side === 'left' ? b.x : b.x + b.width, b.y + (b.chain ? (b.height - NOTCH) / 2 : b.height / 2)]; };
    for (const link of result.links) {
        const edge = edges.find(e => refKey(e.definition.ref) === link.key);
        if (!edge || !boxes.has(link.from) || !boxes.has(link.to))
            continue;
        const forward = columnIndex(link.fromColumn) < columnIndex(link.toColumn), a = anchor(link.from, forward ? 'right' : 'left'), z = anchor(link.to, forward ? 'left' : 'right');
        const b = finiteBounds(a, z);
        out.push(changed(edge, b, [line(a, z, slate, 1), oval({ x: a[0] - 2.5, y: a[1] - 2.5, width: 5, height: 5 }, slate, slate, 1), oval({ x: z[0] - 2.5, y: z[1] - 2.5, width: 5, height: 5 }, slate, slate, 1)], `Link from ${byKey.get(link.from) ? titleOf(byKey.get(link.from).definition.record) : ''} to ${byKey.get(link.to) ? titleOf(byKey.get(link.to).definition.record) : ''}`));
    }
    // Entries in no column are listed under the table.
    result.unplaced.forEach((e, i) => {
        const entry = byKey.get(e.key);
        if (!entry)
            return;
        const y = bottom + 28 + i * 22, text = e.title + ' (no column)';
        out.push(changed(entry, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#94a3b8', 1.2), label(text, left + 16, y, 13, ink)], e.title));
    });
    // A container that names no column, an unknown one or a second one for a column is not a column: it is listed at the foot of the table (its entries are drawn in the column when it names a known one).
    containers.filter(c => !Array.from(claimed.values()).includes(refKey(c.definition.ref))).forEach((c, i) => {
        const written = typeof setting(c).column === 'string' ? setting(c).column.trim() : '';
        const y = bottom + 28 + (result.unplaced.length + i) * 22, text = titleOf(c.definition.record) + (!written ? ' (no column set)' : HEADINGS[written] ? ' (a second ' + written + ' column)' : ' (not a SIPOC column)');
        out.push(changed(c, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#dc2626', 1.2), label(text, left + 16, y, 13, ink)], titleOf(c.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + 5 * W + 4 * GAP + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
const columnIndex = (column) => ['supplier', 'input', 'process', 'output', 'customer'].indexOf(column);
/**
 * pdca.cycle@1 (catalogue C059): one turn of a PDCA or PDSA cycle as four stage boxes in a loop, Plan top left, Do top right, Check (or Study) bottom
 * right, Act bottom left, with four clockwise arrows, the last of them (Act back to Plan) dashed and labelled "next cycle". The placing and the one derived
 * mark (met or not met) come from computePdca (the rules are in PDCA-RULES.md). A stage is a container with x_pdca.stage, its entries are the objects
 * indented under it, in the order written. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the
 * same picture: the formulas are in rendering-pdca.md. Entries in no stage are listed under the picture; notes stand to the right.
 */
function pdcaCycle(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const variant = typeof options.variant === 'string' && options.variant.trim() === 'pdsa' ? 'pdsa' : 'pdca';
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(objects.map(n => [refKey(n.definition.ref), n])), containerByKey = new Map(containers.map(c => [refKey(c.definition.ref), c]));
    const setting = (e) => object(metadata(e.definition.record, 'x_pdca'));
    const result = computePdca(containers.map(c => ({ key: refKey(c.definition.ref), title: titleOf(c.definition.record), stage: setting(c).stage, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => { const x = setting(n); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), note: x.note, measure: x.measure, target: x.target, observed: x.observed, direction: x.direction, decision: x.decision }; }));
    const W = 320, GAP_X = 80, GAP_Y = 70, PAD = 12, HEAD = 44, ENTRY_GAP = 8, ENTRY_PAD = 10, LINE = 17, SMALL = 14, MIN_ENTRY = 36, MIN_ROW = 120, CHIP_H = 18, ROW_GAP = 6, HEAD_LEN = 10, HEAD_HALF = 5;
    const ENTRY_W = W - 2 * PAD, LIMIT = ENTRY_W - 2 * ENTRY_PAD;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8';
    const COLOURS = { plan: ['#eff6ff', '#3b82f6'], do: ['#fffbeb', '#d97706'], check: ['#f5f3ff', '#7c3aed'], act: ['#f0fdfa', '#0d9488'] };
    const left = frame.x + 20, top = frame.y + 64;
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const chipWidth = (word) => graphLabelBounds(word, 0, 0, 11).width + 12;
    const placedByStage = new Map();
    for (const { stage, entries: list } of result.stages) {
        placedByStage.set(stage, list.map(e => {
            const titleLines = wrap(e.title, LIMIT, 13), noteLines = e.note ? wrap(e.note, LIMIT, 11) : [], measureLines = stage === 'check' && e.measure ? wrap(e.measure, LIMIT, 11) : [];
            const figures = stage === 'check' ? [e.target !== undefined ? 'Target ' + pdcaFigure(e.target) : '', e.observed !== undefined ? (e.target !== undefined ? 'observed ' : 'Observed ') + pdcaFigure(e.observed) : ''].filter(Boolean).join(', ') + ((e.target !== undefined || e.observed !== undefined) && e.direction === 'lower' ? ' (lower is better)' : '') : '';
            const chip = stage === 'check' ? e.verdict : undefined, pill = stage === 'act' && e.decision ? e.decision : undefined;
            const figureWidth = LIMIT - (chip ? chipWidth(chip) + 8 : 0), figureLines = figures ? wrap(figures, figureWidth, 11) : [];
            let c = ENTRY_PAD + LINE * titleLines.length;
            if (noteLines.length)
                c += 4 + SMALL * noteLines.length;
            if (measureLines.length)
                c += 4 + SMALL * measureLines.length;
            if (figureLines.length)
                c += ROW_GAP + Math.max(CHIP_H, SMALL * figureLines.length + 4);
            if (pill)
                c += ROW_GAP + CHIP_H;
            return { entry: e, titleLines, noteLines, measureLines, figureLines, figureWidth, ...(chip ? { chip } : {}), ...(pill ? { pill } : {}), height: Math.max(MIN_ENTRY, c + ENTRY_PAD) };
        }));
    }
    const natural = (stage) => { const list = placedByStage.get(stage); return HEAD + (list.length ? list.reduce((s, p) => s + p.height, 0) + ENTRY_GAP * (list.length - 1) : MIN_ENTRY) + PAD; };
    const row1 = Math.max(MIN_ROW, natural('plan'), natural('do')), row2 = Math.max(MIN_ROW, natural('check'), natural('act'));
    const xL = left, xR = left + W + GAP_X, yTop = top, yBottom = top + row1 + GAP_Y;
    const spot = { plan: { x: xL, y: yTop, height: row1, n: 1 }, do: { x: xR, y: yTop, height: row1, n: 2 }, check: { x: xR, y: yBottom, height: row2, n: 3 }, act: { x: xL, y: yBottom, height: row2, n: 4 } };
    const out = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    const claimed = new Map();
    for (const c of containers) {
        const stage = typeof setting(c).stage === 'string' ? setting(c).stage.trim() : '';
        if (stage && !claimed.has(stage) && stage in spot)
            claimed.set(stage, refKey(c.definition.ref));
    }
    for (const { stage } of result.stages) {
        const s = spot[stage], [pale, strong] = COLOURS[stage], title = pdcaStageTitle(stage, variant), list = placedByStage.get(stage);
        const bounds = { x: s.x, y: s.y, width: W, height: s.height };
        const prims = [rounded(bounds, pale, strong, 8, 1.5), oval({ x: s.x + 12, y: s.y + 10, width: 24, height: 24 }, '#ffffff', strong, 1.5), label(String(s.n), s.x + 24, s.y + 27, 13, ink, { 'text-anchor': 'middle', 'font-weight': 700 }), label(title, s.x + 46, s.y + 28, 16, ink, { 'font-weight': 600 })];
        const containerKey = claimed.get(stage), container = containerKey ? containerByKey.get(containerKey) : undefined;
        const description = `${s.n}. ${title}: ${list.length} ${list.length === 1 ? 'entry' : 'entries'}`;
        if (container)
            out.push(changed(container, bounds, prims, description));
        else if (owner)
            out.push(mark(owner, view, 'pdca-stage-' + stage, bounds, prims, description));
        let y = s.y + HEAD;
        if (!list.length) {
            const b = { x: s.x + PAD, y, width: ENTRY_W, height: MIN_ENTRY };
            if (owner)
                out.push(mark(owner, view, 'pdca-none-' + stage, b, [rounded(b, 'none', line_, 4, 1, '4 3'), label('None written', s.x + W / 2, y + 23, 12, ink, { 'text-anchor': 'middle', opacity: .7 })], `${title}: no entries`));
        }
        for (const p of list) {
            const e = p.entry, node = byKey.get(e.key);
            if (!node)
                continue;
            const x0 = s.x + PAD + ENTRY_PAD, b = { x: s.x + PAD, y, width: ENTRY_W, height: p.height }, ps = [box(b, '#ffffff', line_, 1)];
            let c = y + ENTRY_PAD;
            p.titleLines.forEach((l, k) => { if (l)
                ps.push(label(l, x0, c + 13 + LINE * k, 13, ink)); });
            c += LINE * p.titleLines.length;
            if (p.noteLines.length) {
                p.noteLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { opacity: .7 })));
                c += 4 + SMALL * p.noteLines.length;
            }
            if (p.measureLines.length) {
                p.measureLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { 'font-weight': 600, opacity: .85 })));
                c += 4 + SMALL * p.measureLines.length;
            }
            if (p.figureLines.length) {
                const fy = c + ROW_GAP, cw = p.chip ? chipWidth(p.chip) : 0;
                if (p.chip) {
                    const met = p.chip === 'met';
                    ps.push(rounded({ x: x0, y: fy, width: cw, height: CHIP_H }, met ? '#dcfce7' : '#fef2f2', met ? '#15803d' : '#b91c1c', 9, 1), label(p.chip, x0 + cw / 2, fy + 13, 11, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
                }
                p.figureLines.forEach((l, k) => ps.push(label(l, x0 + (p.chip ? cw + 8 : 0), fy + 13 + SMALL * k, 11, ink, { opacity: .85 })));
                c = fy + Math.max(CHIP_H, SMALL * p.figureLines.length + 4);
            }
            if (p.pill) {
                const fy = c + ROW_GAP, cw = chipWidth(p.pill), good = PDCA_DECISIONS.includes(p.pill);
                ps.push(rounded({ x: x0, y: fy, width: cw, height: CHIP_H }, '#f1f5f9', good ? '#475569' : '#b45309', 9, 1, good ? undefined : '4 3'), label(p.pill, x0 + cw / 2, fy + 13, 11, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
            }
            out.push(changed(node, b, ps, e.title + (e.note ? ': ' + e.note : '') + (p.chip ? ', ' + p.chip : '') + (p.pill ? ', ' + p.pill : '')));
            y += p.height + ENTRY_GAP;
        }
    }
    // The four arrows, clockwise. The tip is at the edge of the next box; the head is a filled triangle 10 long and 10 wide.
    const arrow = (suffix, a, z, text, dash, caption) => {
        if (!owner)
            return;
        const dx = Math.sign(z[0] - a[0]), dy = Math.sign(z[1] - a[1]);
        const base = [z[0] - dx * HEAD_LEN, z[1] - dy * HEAD_LEN];
        const wing = dx ? [[base[0], z[1] - HEAD_HALF], [base[0], z[1] + HEAD_HALF]] : [[z[0] - HEAD_HALF, base[1]], [z[0] + HEAD_HALF, base[1]]];
        const prims = [line(a, base, slate, 2, dash), polygon([z, wing[0], wing[1]], slate, slate, 1)];
        let b = dx ? { x: Math.min(a[0], z[0]), y: z[1] - HEAD_HALF, width: Math.abs(z[0] - a[0]), height: 2 * HEAD_HALF } : { x: z[0] - HEAD_HALF, y: Math.min(a[1], z[1]), width: 2 * HEAD_HALF, height: Math.abs(z[1] - a[1]) };
        if (caption) {
            const w = graphLabelBounds(caption, 0, 0, 12).width;
            prims.push(label(caption, a[0] + 10, (a[1] + z[1]) / 2 + 4, 12, ink, { opacity: .8 }));
            b = { ...b, width: b.width + 5 + w };
        }
        out.push(mark(owner, view, 'pdca-arrow-' + suffix, b, prims, text));
    };
    arrow('plan-do', [xL + W, yTop + row1 / 2], [xR, yTop + row1 / 2], 'From Plan to Do');
    arrow('do-check', [xR + W / 2, yTop + row1], [xR + W / 2, yBottom], 'From Do to ' + pdcaStageTitle('check', variant));
    arrow('check-act', [xR, yBottom + row2 / 2], [xL + W, yBottom + row2 / 2], 'From ' + pdcaStageTitle('check', variant) + ' to Act');
    arrow('act-plan', [xL + W / 2, yBottom], [xL + W / 2, yTop + row1], 'From Act back to Plan: next cycle', '6 4', 'next cycle');
    const bottom = yBottom + row2;
    // Entries in no stage are listed under the picture.
    result.unplaced.forEach((e, i) => {
        const entry = byKey.get(e.key);
        if (!entry)
            return;
        const y = bottom + 28 + i * 22, text = e.title + ' (no stage)';
        out.push(changed(entry, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', line_, 1.2), label(text, left + 16, y, 13, ink)], e.title));
    });
    // A container that names no stage, an unknown one or a second one for a stage is not a stage: it is listed at the foot of the picture.
    containers.filter(c => !Array.from(claimed.values()).includes(refKey(c.definition.ref))).forEach((c, i) => {
        const written = typeof setting(c).stage === 'string' ? setting(c).stage.trim() : '';
        const y = bottom + 28 + (result.unplaced.length + i) * 22, text = titleOf(c.definition.record) + (!written ? ' (no stage set)' : written in spot ? ' (a second ' + written + ' stage)' : ' (not a PDCA stage)');
        out.push(changed(c, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#dc2626', 1.2), label(text, left + 16, y, 13, ink)], titleOf(c.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + 2 * W + GAP_X + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * dmaic.project@1 (catalogue C060): one DMAIC project as five chevrons left to right (Define, Measure, Analyze, Improve, Control), each over a column that lists
 * what the team wrote, with a review gate drawn in the gap after each of the first four phases. The placing comes from computeDmaic (the rules are in
 * DMAIC-RULES.md). A phase is a container with x_dmaic.phase, its entries are the objects indented under it, in the order written. Nothing is calculated: a
 * measure entry shows its baseline and target as written. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can
 * compute the same picture: the formulas are in rendering-dmaic.md. Entries in no phase are listed under the picture; notes stand to the right.
 */
function dmaicProject(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(objects.map(n => [refKey(n.definition.ref), n])), containerByKey = new Map(containers.map(c => [refKey(c.definition.ref), c]));
    const setting = (e) => object(metadata(e.definition.record, 'x_dmaic'));
    const result = computeDmaic(containers.map(c => ({ key: refKey(c.definition.ref), title: titleOf(c.definition.record), phase: setting(c).phase, gate: setting(c).gate, gateNote: setting(c).gate_note, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => { const x = setting(n); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), note: x.note, kind: x.kind, baseline: x.baseline, target: x.target, unit: x.unit }; }));
    const COL = 220, GAP = 96, CHEV_H = 56, TIP = 20, COL_GAP = 10, PAD = 8, ENTRY_GAP = 8, ENTRY_PAD = 10, LINE = 17, SMALL = 14, MIN_ENTRY = 36, MIN_COL = 120, BADGE_H = 16, ROW_GAP = 6, GATE_R = 11;
    const ENTRY_W = COL - 2 * PAD, LIMIT = ENTRY_W - 2 * ENTRY_PAD, GATE_LIMIT = GAP - 8;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8';
    const COLOURS = { define: ['#eff6ff', '#3b82f6'], measure: ['#fffbeb', '#d97706'], analyze: ['#f5f3ff', '#7c3aed'], improve: ['#f0fdfa', '#0d9488'], control: ['#fdf2f8', '#db2777'] };
    const KIND_COLOURS = { artifact: ['#f1f5f9', '#475569'], measure: ['#fffbeb', '#b45309'], analysis: ['#f5f3ff', '#6d28d9'], action: ['#f0fdfa', '#0f766e'], evidence: ['#fef9c3', '#a16207'] };
    const left = frame.x + 20, top = frame.y + 64, colTop = top + CHEV_H + COL_GAP;
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const chipWidth = (word, size) => graphLabelBounds(word, 0, 0, size).width + (size === 10 ? 10 : 12);
    const placedByPhase = new Map();
    for (const { phase, entries: list } of result.phases) {
        placedByPhase.set(phase, list.map(e => {
            const titleLines = wrap(e.title, LIMIT, 13), noteLines = e.note ? wrap(e.note, LIMIT, 11) : [], figures = dmaicMeasureText(e), figureLines = figures ? wrap(figures, LIMIT, 12) : [];
            const badge = e.kind ? chipWidth(e.kind, 10) : 0;
            let c = ENTRY_PAD;
            if (e.kind)
                c += BADGE_H + 4;
            c += LINE * titleLines.length;
            if (noteLines.length)
                c += 4 + SMALL * noteLines.length;
            if (figureLines.length)
                c += ROW_GAP + SMALL * figureLines.length + 4;
            return { entry: e, badge, titleLines, noteLines, figureLines, height: Math.max(MIN_ENTRY, c + ENTRY_PAD) };
        }));
    }
    const natural = (phase) => { const list = placedByPhase.get(phase); return PAD + (list.length ? list.reduce((s, p) => s + p.height, 0) + ENTRY_GAP * (list.length - 1) : MIN_ENTRY) + PAD; };
    const colH = Math.max(MIN_COL, ...DMAIC_PHASES.map(natural));
    const xOf = (i) => left + i * (COL + GAP);
    const out = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    const claimed = new Map();
    for (const c of containers) {
        const phase = typeof setting(c).phase === 'string' ? setting(c).phase.trim() : '';
        if (phase && !claimed.has(phase) && DMAIC_PHASES.includes(phase))
            claimed.set(phase, refKey(c.definition.ref));
    }
    let bottom = colTop + colH;
    result.phases.forEach(({ phase, gate, gateNote }, i) => {
        const x = xOf(i), [pale, strong] = COLOURS[phase], title = dmaicPhaseTitle(phase), list = placedByPhase.get(phase);
        const bounds = { x, y: top, width: COL, height: colTop + colH - top };
        const prims = [polygon([[x, top], [x + COL - TIP, top], [x + COL, top + CHEV_H / 2], [x + COL - TIP, top + CHEV_H], [x, top + CHEV_H]], pale, strong, 1.5), label(title, x + (COL - TIP) / 2, top + CHEV_H / 2 + 6, 16, ink, { 'text-anchor': 'middle', 'font-weight': 600 }), rounded({ x, y: colTop, width: COL, height: colH }, pale, strong, 8, 1.5)];
        const containerKey = claimed.get(phase), container = containerKey ? containerByKey.get(containerKey) : undefined;
        const description = `${i + 1}. ${title}: ${list.length} ${list.length === 1 ? 'entry' : 'entries'}`;
        if (container)
            out.push(changed(container, bounds, prims, description));
        else if (owner)
            out.push(mark(owner, view, 'dmaic-phase-' + phase, bounds, prims, description));
        let y = colTop + PAD;
        if (!list.length) {
            const b = { x: x + PAD, y, width: ENTRY_W, height: MIN_ENTRY };
            if (owner)
                out.push(mark(owner, view, 'dmaic-none-' + phase, b, [rounded(b, 'none', line_, 4, 1, '4 3'), label('None written', x + COL / 2, y + 23, 12, ink, { 'text-anchor': 'middle', opacity: .7 })], `${title}: no entries`));
        }
        for (const p of list) {
            const e = p.entry, node = byKey.get(e.key);
            if (!node)
                continue;
            const x0 = x + PAD + ENTRY_PAD, b = { x: x + PAD, y, width: ENTRY_W, height: p.height }, ps = [box(b, '#ffffff', line_, 1)];
            let c = y + ENTRY_PAD;
            if (e.kind) {
                const [kindFill, kindStroke] = KIND_COLOURS[e.kind];
                ps.push(rounded({ x: x0, y: c, width: p.badge, height: BADGE_H }, kindFill, kindStroke, 8, 1), label(e.kind, x0 + p.badge / 2, c + 12, 10, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
                if (e.kind === 'evidence') {
                    const ex = x0 + p.badge + 6;
                    ps.push(oval({ x: ex, y: c + 1, width: 10, height: 10 }, kindFill, kindStroke, 1.5), line([ex + 8.5, c + 9.5], [ex + 13, c + 14], kindStroke, 1.5));
                }
                c += BADGE_H + 4;
            }
            p.titleLines.forEach((l, k) => { if (l)
                ps.push(label(l, x0, c + 13 + LINE * k, 13, ink)); });
            c += LINE * p.titleLines.length;
            if (p.noteLines.length) {
                p.noteLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { opacity: .7 })));
                c += 4 + SMALL * p.noteLines.length;
            }
            if (p.figureLines.length) {
                const fy = c + ROW_GAP;
                p.figureLines.forEach((l, k) => ps.push(label(l, x0, fy + 13 + SMALL * k, 12, ink, { 'font-weight': 600, opacity: .9 })));
                c = fy + SMALL * p.figureLines.length + 4;
            }
            out.push(changed(node, b, ps, (e.kind ? e.kind + ': ' : '') + e.title + (e.note ? ': ' + e.note : '') + (p.figureLines.length ? ', ' + dmaicMeasureText(e) : '')));
            y += p.height + ENTRY_GAP;
        }
        // The review gate at the end of the phase, drawn in the gap before the next one (the last phase has none).
        if (i < DMAIC_PHASES.length - 1 && owner) {
            const cx = x + COL + GAP / 2, my = top + CHEV_H / 2, passed = gate === 'passed', noteLines = gateNote ? wrap(gateNote, GATE_LIMIT, 11) : [];
            const prims2 = [oval({ x: cx - GATE_R, y: my - GATE_R, width: 2 * GATE_R, height: 2 * GATE_R }, passed ? '#15803d' : '#ffffff', passed ? '#15803d' : slate, 2)];
            if (passed)
                prims2.push(line([cx - 5, my], [cx - 1.5, my + 4], '#ffffff', 2.5), line([cx - 1.5, my + 4], [cx + 5, my - 4], '#ffffff', 2.5));
            prims2.push(label(passed ? 'passed' : 'open', cx, my + 26, 11, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
            noteLines.forEach((l, k) => prims2.push(label(l, cx, my + 41 + SMALL * k, 11, ink, { 'text-anchor': 'middle', opacity: .8 })));
            const gateBottom = noteLines.length ? my + 41 + SMALL * (noteLines.length - 1) + 4 : my + 30;
            bottom = Math.max(bottom, gateBottom);
            out.push(mark(owner, view, 'dmaic-gate-' + phase, { x: x + COL, y: top, width: GAP, height: gateBottom - top }, prims2, `Gate after ${title}: ${passed ? 'passed' : 'open'}${gateNote ? ', ' + gateNote : ''}`));
        }
    });
    // Entries in no phase are listed under the picture.
    result.unplaced.forEach((e, i) => {
        const entry = byKey.get(e.key);
        if (!entry)
            return;
        const y = bottom + 28 + i * 22, text = e.title + ' (no phase)';
        out.push(changed(entry, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', line_, 1.2), label(text, left + 16, y, 13, ink)], e.title));
    });
    // A container that names no phase, an unknown one or a second one for a phase is not a phase: it is listed at the foot of the picture.
    containers.filter(c => !Array.from(claimed.values()).includes(refKey(c.definition.ref))).forEach((c, i) => {
        const written = typeof setting(c).phase === 'string' ? setting(c).phase.trim() : '';
        const y = bottom + 28 + (result.unplaced.length + i) * 22, text = titleOf(c.definition.record) + (!written ? ' (no phase set)' : DMAIC_PHASES.includes(written) ? ' (a second ' + written + ' phase)' : ' (not a DMAIC phase)');
        out.push(changed(c, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#dc2626', 1.2), label(text, left + 16, y, 13, ink)], titleOf(c.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: xOf(DMAIC_PHASES.length - 1) + COL + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * eightd.report@1 (catalogue C061): one Eight Disciplines report as eight numbered panels in two rows of four (D1 to D8), each with a status marker and the
 * entries the team wrote under it, below a strip that counts the disciplines done. The placing comes from computeEightd (the rules are in EIGHTD-RULES.md).
 * A discipline is a container with x_eightd.discipline, its entries are the objects indented under it, in the order written. Every number is a fixed constant
 * or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in rendering-eight-disciplines.md. Entries in no
 * discipline are listed under the picture; notes stand to the right.
 */
function eightdReport(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(objects.map(n => [refKey(n.definition.ref), n])), containerByKey = new Map(containers.map(c => [refKey(c.definition.ref), c]));
    const setting = (e) => object(metadata(e.definition.record, 'x_eightd'));
    const result = computeEightd(containers.map(c => ({ key: refKey(c.definition.ref), title: titleOf(c.definition.record), discipline: setting(c).discipline, status: setting(c).status, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => { const x = setting(n); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), note: x.note, kind: x.kind, owner: x.owner, verified: x.verified }; }));
    const W = 270, GX = 16, GY = 16, PAD = 10, HEAD = 60, COUNT_H = 22, NUM_W = 36, NUM_H = 24, MARK_R = 9, STRIP_H = 32, STRIP_GAP = 12, MIN_PANEL = 120;
    const ENTRY_GAP = 8, EPAD = 10, LINE = 17, SMALL = 14, MIN_ENTRY = 36, BADGE_H = 16, CAUSE_R = 6;
    const ENTRY_W = W - 2 * PAD, LIMIT = ENTRY_W - 2 * EPAD, STEP = W + GX;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', green = '#15803d';
    const COLOURS = { d1: ['#eff6ff', '#3b82f6'], d2: ['#fef2f2', '#dc2626'], d3: ['#fffbeb', '#d97706'], d4: ['#f5f3ff', '#7c3aed'], d5: ['#f0fdfa', '#0d9488'], d6: ['#ecfeff', '#0891b2'], d7: ['#f7fee7', '#65a30d'], d8: ['#fdf2f8', '#db2777'] };
    const KIND_COLOURS = { member: ['#eff6ff', '#1d4ed8'], fact: ['#f1f5f9', '#475569'], containment: ['#fffbeb', '#b45309'], cause: ['#fef2f2', '#b91c1c'], action: ['#f0fdfa', '#0f766e'], validation: ['#ecfeff', '#0e7490'], prevention: ['#f7fee7', '#4d7c0f'] };
    const left = frame.x + 20, top = frame.y + 64, rowTop = top + STRIP_H + STRIP_GAP;
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const chipWidth = (word, size) => graphLabelBounds(word, 0, 0, size).width + (size === 10 ? 10 : 12);
    const placedBy = new Map();
    for (const { discipline, entries: list } of result.disciplines) {
        placedBy.set(discipline, list.map(e => {
            const titleLines = wrap(e.title, LIMIT, 13), noteLines = e.note ? wrap(e.note, LIMIT, 11) : [], ownerLines = e.owner ? wrap('Owner: ' + e.owner, LIMIT, 11) : [];
            const badge = e.kind ? chipWidth(e.kind, 10) : 0;
            let c = EPAD;
            if (e.kind)
                c += BADGE_H + 4;
            c += LINE * titleLines.length;
            if (noteLines.length)
                c += 4 + SMALL * noteLines.length;
            if (ownerLines.length)
                c += 4 + SMALL * ownerLines.length;
            return { entry: e, badge, titleLines, noteLines, ownerLines, height: Math.max(MIN_ENTRY, c + EPAD) };
        }));
    }
    const headOf = (d) => HEAD + (d === 'd4' && result.causes > 0 ? COUNT_H : 0);
    const natural = (d) => { const list = placedBy.get(d); return headOf(d) + (list.length ? list.reduce((s, p) => s + p.height, 0) + ENTRY_GAP * (list.length - 1) : MIN_ENTRY) + PAD; };
    const rowH = [0, 1].map(r => Math.max(MIN_PANEL, ...EIGHTD_DISCIPLINES.slice(r * 4, r * 4 + 4).map(natural)));
    const out = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    const claimed = new Map();
    for (const c of containers) {
        const d = typeof setting(c).discipline === 'string' ? setting(c).discipline.trim() : '';
        if (d && !claimed.has(d) && EIGHTD_DISCIPLINES.includes(d))
            claimed.set(d, refKey(c.definition.ref));
    }
    // The summary strip.
    const stripText = eightdDoneText(result.done);
    if (owner)
        out.push(mark(owner, view, 'eightd-summary', { x: left, y: top, width: 4 * W + 3 * GX, height: STRIP_H }, [rounded({ x: left, y: top, width: 4 * W + 3 * GX, height: STRIP_H }, '#f8fafc', line_, 6, 1), label(stripText, left + 12, top + 21, 14, ink, { 'font-weight': 600 })], stripText));
    const bottom = rowTop + rowH[0] + GY + rowH[1];
    result.disciplines.forEach(({ discipline, status }, i) => {
        const row = Math.floor(i / 4), x = left + (i % 4) * STEP, y = rowTop + (row === 0 ? 0 : rowH[0] + GY), h = rowH[row], list = placedBy.get(discipline);
        const [pale, strong] = COLOURS[discipline], name = eightdName(discipline), head = headOf(discipline), cx = x + W - PAD - MARK_R, cy = y + PAD + 12;
        const bounds = { x, y, width: W, height: h };
        const prims = [rounded(bounds, pale, strong, 8, 1.5),
            rounded({ x: x + PAD, y: y + PAD, width: NUM_W, height: NUM_H }, '#ffffff', strong, 6, 1.5), label('D' + (i + 1), x + PAD + NUM_W / 2, y + PAD + 17, 14, ink, { 'text-anchor': 'middle', 'font-weight': 700 }),
            label(name, x + PAD + NUM_W + 8, y + PAD + 17, 15, ink, { 'font-weight': 600 }),
            oval({ x: cx - MARK_R, y: cy - MARK_R, width: 2 * MARK_R, height: 2 * MARK_R }, status === 'done' ? green : '#ffffff', status === 'done' ? green : slate, 2)];
        if (status === 'active')
            prims.push(path(`M${cx},${cy - MARK_R}A${MARK_R},${MARK_R} 0 0,0 ${cx},${cy + MARK_R}Z`, slate, slate, 1));
        if (status === 'done')
            prims.push(line([cx - 5, cy], [cx - 1.5, cy + 4], '#ffffff', 2.5), line([cx - 1.5, cy + 4], [cx + 5, cy - 4], '#ffffff', 2.5));
        prims.push(label(eightdDescription(discipline), x + PAD, y + PAD + 40, 11, ink, { opacity: .7 }));
        if (discipline === 'd4' && result.causes > 0)
            prims.push(label(eightdCauseText(result.verifiedCauses, result.causes), x + PAD, y + HEAD + 14, 12, ink, { 'font-weight': 600, opacity: .9 }));
        const containerKey = claimed.get(discipline), container = containerKey ? containerByKey.get(containerKey) : undefined;
        const description = `D${i + 1} ${name}, ${status}: ${list.length} ${list.length === 1 ? 'entry' : 'entries'}`;
        if (container)
            out.push(changed(container, bounds, prims, description));
        else if (owner)
            out.push(mark(owner, view, 'eightd-panel-' + discipline, bounds, prims, description));
        let ey = y + head;
        if (!list.length) {
            const b = { x: x + PAD, y: ey, width: ENTRY_W, height: MIN_ENTRY };
            if (owner)
                out.push(mark(owner, view, 'eightd-none-' + discipline, b, [rounded(b, 'none', line_, 4, 1, '4 3'), label('None written', x + W / 2, ey + 23, 12, ink, { 'text-anchor': 'middle', opacity: .7 })], `${name}: no entries`));
        }
        for (const p of list) {
            const e = p.entry, node = byKey.get(e.key);
            if (!node)
                continue;
            const x0 = x + PAD + EPAD, b = { x: x + PAD, y: ey, width: ENTRY_W, height: p.height }, ps = [box(b, '#ffffff', line_, 1)];
            let c = ey + EPAD;
            if (e.kind) {
                const [kindFill, kindStroke] = KIND_COLOURS[e.kind];
                ps.push(rounded({ x: x0, y: c, width: p.badge, height: BADGE_H }, kindFill, kindStroke, 8, 1), label(e.kind, x0 + p.badge / 2, c + 12, 10, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
                if (e.kind === 'cause') {
                    const mx = x0 + LIMIT - CAUSE_R, my = c + 8;
                    ps.push(oval({ x: mx - CAUSE_R, y: my - CAUSE_R, width: 2 * CAUSE_R, height: 2 * CAUSE_R }, e.verified ? green : '#ffffff', e.verified ? green : slate, 1.5));
                    if (e.verified)
                        ps.push(line([mx - 3, my], [mx - 1, my + 2.5], '#ffffff', 1.8), line([mx - 1, my + 2.5], [mx + 3, my - 2.5], '#ffffff', 1.8));
                    ps.push(label(e.verified ? 'verified' : 'not verified', mx - CAUSE_R - 4, c + 12, 10, ink, { 'text-anchor': 'end', 'font-weight': 600, opacity: .8 }));
                }
                c += BADGE_H + 4;
            }
            p.titleLines.forEach((l, k) => { if (l)
                ps.push(label(l, x0, c + 13 + LINE * k, 13, ink)); });
            c += LINE * p.titleLines.length;
            if (p.noteLines.length) {
                p.noteLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { opacity: .7 })));
                c += 4 + SMALL * p.noteLines.length;
            }
            if (p.ownerLines.length) {
                p.ownerLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { 'font-weight': 600, opacity: .85 })));
                c += 4 + SMALL * p.ownerLines.length;
            }
            out.push(changed(node, b, ps, (e.kind ? e.kind + ': ' : '') + e.title + (e.note ? ': ' + e.note : '') + (e.owner ? ', owner ' + e.owner : '') + (e.kind === 'cause' ? (e.verified ? ', verified' : ', not verified') : '')));
            ey += p.height + ENTRY_GAP;
        }
    });
    // Entries in no discipline are listed under the picture.
    result.unplaced.forEach((e, i) => {
        const entry = byKey.get(e.key);
        if (!entry)
            return;
        const y = bottom + 28 + i * 22, text = e.title + ' (no discipline)';
        out.push(changed(entry, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', line_, 1.2), label(text, left + 16, y, 13, ink)], e.title));
    });
    // A container that names no discipline, an unknown one or a second one for a discipline is not a panel: it is listed at the foot of the picture.
    containers.filter(c => !Array.from(claimed.values()).includes(refKey(c.definition.ref))).forEach((c, i) => {
        const written = typeof setting(c).discipline === 'string' ? setting(c).discipline.trim() : '';
        const y = bottom + 28 + (result.unplaced.length + i) * 22, text = titleOf(c.definition.record) + (!written ? ' (no discipline set)' : EIGHTD_DISCIPLINES.includes(written) ? ' (a second ' + written + ')' : ' (not a discipline)');
        out.push(changed(c, { x: left, y: y - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#dc2626', 1.2), label(text, left + 16, y, 13, ink)], titleOf(c.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + 4 * W + 3 * GX + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * a3.sheet@1 (catalogue C057): one A3 problem-solving sheet: a bordered sheet with an optional header strip (the view options owner and date, as written) and seven
 * numbered sections, the first four down the left column and the last three down the right. A section is a container with x_a3.section, its entries are the
 * objects indented under it, in the order written; each section is as high as its own content and the columns are equally wide. The placing and the checks come from
 * computeA3 (the rules are in A3-RULES.md). Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the formulas are in rendering-a3.md. Entries in no section are listed under the sheet; notes stand to the right.
 */
function a3Sheet(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(objects.map(n => [refKey(n.definition.ref), n])), containerByKey = new Map(containers.map(c => [refKey(c.definition.ref), c]));
    const setting = (e) => object(metadata(e.definition.record, 'x_a3'));
    const result = computeA3(containers.map(c => ({ key: refKey(c.definition.ref), title: titleOf(c.definition.record), section: setting(c).section, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => { const x = setting(n); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), note: x.note, kind: x.kind, owner: x.owner, due: x.due, baseline: x.baseline, target: x.target, unit: x.unit }; }));
    const COL = 390, GX = 16, GY = 16, SP = 12, STRIP_H = 32, STRIP_GAP = 12, PAD = 10, HEAD = 60, COUNT_H = 22, NUM_W = 28, NUM_H = 24;
    const ENTRY_GAP = 8, EPAD = 10, LINE = 17, SMALL = 14, MIN_ENTRY = 36, BADGE_H = 16, ROW_GAP = 6;
    const ENTRY_W = COL - 2 * PAD, LIMIT = ENTRY_W - 2 * EPAD, SHEET_W = 2 * SP + 2 * COL + GX;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8';
    const COLOURS = { background: ['#eff6ff', '#3b82f6'], current: ['#fef2f2', '#dc2626'], target: ['#f0fdfa', '#0d9488'], analysis: ['#f5f3ff', '#7c3aed'], countermeasures: ['#fffbeb', '#d97706'], plan: ['#ecfeff', '#0891b2'], followup: ['#f7fee7', '#65a30d'] };
    const KIND_COLOURS = { fact: ['#f1f5f9', '#475569'], measure: ['#fffbeb', '#b45309'], action: ['#f0fdfa', '#0f766e'], evidence: ['#fef9c3', '#a16207'] };
    const text = (value) => typeof value === 'string' ? value.trim() : '';
    const ownerText = text(options.owner), dateText = text(options.date);
    const left = frame.x + 20, top = frame.y + 64, stripped = !!(ownerText || dateText), colTop = top + SP + (stripped ? STRIP_H + STRIP_GAP : 0);
    const wrap = (value, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of value.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const chipWidth = (word, size) => graphLabelBounds(word, 0, 0, size).width + (size === 10 ? 10 : 12);
    const placedBy = new Map();
    for (const { section, entries: list } of result.sections) {
        placedBy.set(section, list.map(e => {
            const titleLines = wrap(e.title, LIMIT, 13), noteLines = e.note ? wrap(e.note, LIMIT, 11) : [], figures = a3MeasureText(e), figureLines = figures ? wrap(figures, LIMIT, 12) : [];
            const ownerLines = e.owner ? wrap('Owner: ' + e.owner, LIMIT, 11) : [], dueLines = e.due ? wrap('Due: ' + e.due, LIMIT, 11) : [];
            const badge = e.kind ? chipWidth(e.kind, 10) : 0;
            let c = EPAD;
            if (e.kind)
                c += BADGE_H + 4;
            c += LINE * titleLines.length;
            if (noteLines.length)
                c += 4 + SMALL * noteLines.length;
            if (figureLines.length)
                c += ROW_GAP + SMALL * figureLines.length + 4;
            if (ownerLines.length)
                c += 4 + SMALL * ownerLines.length;
            if (dueLines.length)
                c += 4 + SMALL * dueLines.length;
            return { entry: e, badge, titleLines, noteLines, figureLines, ownerLines, dueLines, height: Math.max(MIN_ENTRY, c + EPAD) };
        }));
    }
    const headOf = (s) => HEAD + (a3CountsActions(s) && result.sections[A3_SECTIONS.indexOf(s)].actions > 0 ? COUNT_H : 0);
    const heightOf = (s) => { const list = placedBy.get(s); return headOf(s) + (list.length ? list.reduce((sum, p) => sum + p.height, 0) + ENTRY_GAP * (list.length - 1) : MIN_ENTRY) + PAD; };
    // Left column: sections 1 to 4, right column: sections 5 to 7. Each section is as high as its own content.
    const place = new Map();
    const columnBottom = [0, 1].map(col => {
        let y = colTop;
        A3_SECTIONS.forEach((s, i) => { if ((i < 4 ? 0 : 1) !== col)
            return; const h = heightOf(s); place.set(s, { x: left + SP + col * (COL + GX), y, h }); y += h + GY; });
        return y - GY;
    });
    const sheetBottom = Math.max(...columnBottom) + SP, sheetH = sheetBottom - top;
    const out = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    const claimed = new Map();
    for (const c of containers) {
        const s = text(setting(c).section);
        if (s && !claimed.has(s) && A3_SECTIONS.includes(s))
            claimed.set(s, refKey(c.definition.ref));
    }
    // The sheet, then the header strip.
    if (owner)
        out.push(mark(owner, view, 'a3-sheet', { x: left, y: top, width: SHEET_W, height: sheetH }, [rounded({ x: left, y: top, width: SHEET_W, height: sheetH }, '#ffffff', slate, 10, 2)], 'A3 problem-solving sheet'));
    if (owner && stripped) {
        const b = { x: left + SP, y: top + SP, width: SHEET_W - 2 * SP, height: STRIP_H }, prims = [rounded(b, '#f8fafc', line_, 6, 1)];
        if (ownerText)
            prims.push(label('Owner: ' + ownerText, b.x + 12, b.y + 21, 14, ink, { 'font-weight': 600 }));
        if (dateText)
            prims.push(label('Date: ' + dateText, b.x + b.width - 12, b.y + 21, 14, ink, { 'text-anchor': 'end', 'font-weight': 600 }));
        out.push(mark(owner, view, 'a3-header', b, prims, `A3 header${ownerText ? ', owner ' + ownerText : ''}${dateText ? ', date ' + dateText : ''}`));
    }
    result.sections.forEach(({ section, actions, owned }, i) => {
        const { x, y, h } = place.get(section), list = placedBy.get(section);
        const [pale, strong] = COLOURS[section], name = a3Name(section), head = headOf(section), bounds = { x, y, width: COL, height: h };
        const prims = [rounded(bounds, pale, strong, 8, 1.5),
            rounded({ x: x + PAD, y: y + PAD, width: NUM_W, height: NUM_H }, '#ffffff', strong, 6, 1.5), label(String(i + 1), x + PAD + NUM_W / 2, y + PAD + 17, 14, ink, { 'text-anchor': 'middle', 'font-weight': 700 }),
            label(name, x + PAD + NUM_W + 8, y + PAD + 17, 15, ink, { 'font-weight': 600 }),
            label(a3Description(section), x + PAD, y + PAD + 40, 11, ink, { opacity: .7 })];
        if (head > HEAD)
            prims.push(label(a3OwnerText(owned, actions), x + PAD, y + HEAD + 14, 12, ink, { 'font-weight': 600, opacity: .9 }));
        const containerKey = claimed.get(section), container = containerKey ? containerByKey.get(containerKey) : undefined;
        const description = `${i + 1}. ${name}: ${list.length} ${list.length === 1 ? 'entry' : 'entries'}`;
        if (container)
            out.push(changed(container, bounds, prims, description));
        else if (owner)
            out.push(mark(owner, view, 'a3-section-' + section, bounds, prims, description));
        let ey = y + head;
        if (!list.length) {
            const b = { x: x + PAD, y: ey, width: ENTRY_W, height: MIN_ENTRY };
            if (owner)
                out.push(mark(owner, view, 'a3-none-' + section, b, [rounded(b, 'none', line_, 4, 1, '4 3'), label('None written', x + COL / 2, ey + 23, 12, ink, { 'text-anchor': 'middle', opacity: .7 })], `${name}: no entries`));
        }
        for (const p of list) {
            const e = p.entry, node = byKey.get(e.key);
            if (!node)
                continue;
            const x0 = x + PAD + EPAD, b = { x: x + PAD, y: ey, width: ENTRY_W, height: p.height }, ps = [box(b, '#ffffff', line_, 1)];
            let c = ey + EPAD;
            if (e.kind) {
                const [kindFill, kindStroke] = KIND_COLOURS[e.kind];
                ps.push(rounded({ x: x0, y: c, width: p.badge, height: BADGE_H }, kindFill, kindStroke, 8, 1), label(e.kind, x0 + p.badge / 2, c + 12, 10, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
                c += BADGE_H + 4;
            }
            p.titleLines.forEach((l, k) => { if (l)
                ps.push(label(l, x0, c + 13 + LINE * k, 13, ink)); });
            c += LINE * p.titleLines.length;
            if (p.noteLines.length) {
                p.noteLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { opacity: .7 })));
                c += 4 + SMALL * p.noteLines.length;
            }
            if (p.figureLines.length) {
                const fy = c + ROW_GAP;
                p.figureLines.forEach((l, k) => ps.push(label(l, x0, fy + 13 + SMALL * k, 12, ink, { 'font-weight': 600, opacity: .9 })));
                c = fy + SMALL * p.figureLines.length + 4;
            }
            if (p.ownerLines.length) {
                p.ownerLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { 'font-weight': 600, opacity: .85 })));
                c += 4 + SMALL * p.ownerLines.length;
            }
            if (p.dueLines.length) {
                p.dueLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { 'font-weight': 600, opacity: .85 })));
                c += 4 + SMALL * p.dueLines.length;
            }
            out.push(changed(node, b, ps, (e.kind ? e.kind + ': ' : '') + e.title + (e.note ? ': ' + e.note : '') + (p.figureLines.length ? ', ' + a3MeasureText(e) : '') + (e.owner ? ', owner ' + e.owner : '') + (e.due ? ', due ' + e.due : '')));
            ey += p.height + ENTRY_GAP;
        }
    });
    // Entries in no section are listed under the sheet.
    result.unplaced.forEach((e, i) => {
        const entry = byKey.get(e.key);
        if (!entry)
            return;
        const y = sheetBottom + 28 + i * 22, label_ = e.title + ' (no section)';
        out.push(changed(entry, { x: left, y: y - 14, width: graphLabelBounds(label_, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', line_, 1.2), label(label_, left + 16, y, 13, ink)], e.title));
    });
    // A container that names no section, an unknown one or a second one for a section is not a panel: it is listed at the foot of the sheet.
    containers.filter(c => !Array.from(claimed.values()).includes(refKey(c.definition.ref))).forEach((c, i) => {
        const written = text(setting(c).section);
        const y = sheetBottom + 28 + (result.unplaced.length + i) * 22, label_ = titleOf(c.definition.record) + (!written ? ' (no section set)' : A3_SECTIONS.includes(written) ? ' (a second ' + written + ')' : ' (not a section)');
        out.push(changed(c, { x: left, y: y - 14, width: graphLabelBounds(label_, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#dc2626', 1.2), label(label_, left + 16, y, 13, ink)], titleOf(c.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + SHEET_W + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * force.field@1 (catalogue C069): one force-field picture: a centre box naming the change (the view option change, with the optional goal under it), the
 * driving forces stacked in a panel at the left with an arrow from each into the centre box, and the restraining forces in a panel at the right with an arrow
 * from each into the centre box. A side is a container with x_force.side, its forces are the objects indented under it, in the order written. The three
 * columns are as high as the tallest of them; every arrow is horizontal, at the middle of its force box, with one of five fixed line weights for the score
 * (not a length or an area). The placing and the checks come from computeForce (the rules are in FORCE-RULES.md). The only derived values are the counts
 * of forces; scores are never added. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the formulas are in rendering-force-field.md. Forces on no side are listed under the picture; notes stand to the right.
 */
function forceField(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(objects.map(n => [refKey(n.definition.ref), n])), containerByKey = new Map(containers.map(c => [refKey(c.definition.ref), c]));
    const setting = (e) => object(metadata(e.definition.record, 'x_force'));
    const text = (value) => typeof value === 'string' ? value.trim() : '';
    const changeText = text(options.change), goalText = text(options.goal);
    const result = computeForce(containers.map(c => ({ key: refKey(c.definition.ref), title: titleOf(c.definition.record), side: setting(c).side, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => { const x = setting(n); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), note: x.note, evidence: x.evidence, score: x.score }; }), changeText);
    const PW = 280, GAP = 80, CW = 200, PAD = 10, HEAD = 54, FW = PW - 2 * PAD, FGAP = 12, MIN_FORCE = 44, LINE = 17, SMALL = 14, BADGE_H = 16, EPAD = 10, MIN_H = 120;
    const LIMIT = FW - 2 * EPAD, CLIMIT = CW - 2 * PAD, TOTAL_W = 2 * PW + 2 * GAP + CW;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8';
    const COLOURS = { driving: { pale: '#f0fdf4', strong: '#16a34a', arrow: '#15803d' }, restraining: { pale: '#fef2f2', strong: '#dc2626', arrow: '#b91c1c' } };
    const left = frame.x + 20, top = frame.y + 64;
    const wrap = (value, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of value.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placedBy = new Map();
    for (const { side, forces } of result.sides) {
        placedBy.set(side, forces.map(f => {
            const titleLines = wrap(f.title, LIMIT, 13), noteLines = f.note ? wrap(f.note, LIMIT, 11) : [], evidenceLines = f.evidence ? wrap('Evidence: ' + f.evidence, LIMIT, 11) : [];
            const badge = f.score !== undefined ? graphLabelBounds(`${f.score}/5`, 0, 0, 10).width + 10 : 0;
            let c = EPAD;
            if (f.score !== undefined)
                c += BADGE_H + 4;
            c += LINE * titleLines.length;
            if (noteLines.length)
                c += 4 + SMALL * noteLines.length;
            if (evidenceLines.length)
                c += 4 + SMALL * evidenceLines.length;
            return { force: f, badge, titleLines, noteLines, evidenceLines, height: Math.max(MIN_FORCE, c + EPAD) };
        }));
    }
    const panelNeed = (s) => { const list = placedBy.get(s); return HEAD + (list.length ? list.reduce((sum, p) => sum + p.height, 0) + FGAP * (list.length - 1) : MIN_FORCE) + PAD; };
    // The centre box: a caption, the change (or a words saying there is none), and the goal.
    const changeLines = wrap(changeText || 'No change written', CLIMIT, 15), goalLines = goalText ? wrap('Goal: ' + goalText, CLIMIT, 12) : [];
    const contentH = 20 + 20 * changeLines.length + (goalLines.length ? 8 + 15 * goalLines.length : 0);
    const H = Math.max(panelNeed('driving'), panelNeed('restraining'), contentH + 2 * PAD, MIN_H);
    const cx = left + PW + GAP, rightX = cx + CW + GAP, bottom = top + H;
    const out = [], arrows = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    const claimed = new Map();
    for (const c of containers) {
        const s = text(setting(c).side);
        if (s && !claimed.has(s) && FORCE_SIDES.includes(s))
            claimed.set(s, refKey(c.definition.ref));
    }
    // The centre box.
    if (owner) {
        const b = { x: cx, y: top, width: CW, height: H }, y0 = top + (H - contentH) / 2, mid = cx + CW / 2;
        const prims = [rounded(b, '#ffffff', slate, 10, 2.5), label('Change being considered', mid, y0 + 11, 11, ink, { 'text-anchor': 'middle', opacity: .7 })];
        changeLines.forEach((l, k) => { if (l)
            prims.push(label(l, mid, y0 + 20 + 15 + 20 * k, 15, ink, { 'text-anchor': 'middle', 'font-weight': 700, ...(changeText ? {} : { opacity: .6 }) })); });
        const gy = y0 + 20 + 20 * changeLines.length + 8;
        goalLines.forEach((l, k) => { if (l)
            prims.push(label(l, mid, gy + 12 + 15 * k, 12, ink, { 'text-anchor': 'middle', 'font-weight': 600, opacity: .85 })); });
        out.push(mark(owner, view, 'force-change', b, prims, 'Change being considered: ' + (changeText || 'none written') + (goalText ? ', goal ' + goalText : '')));
    }
    result.sides.forEach(({ side, forces }) => {
        const px = side === 'driving' ? left : rightX, { pale, strong, arrow } = COLOURS[side], list = placedBy.get(side), name = forceName(side), bounds = { x: px, y: top, width: PW, height: H };
        const prims = [rounded(bounds, pale, strong, 8, 1.5), label(name, px + PAD, top + PAD + 17, 15, ink, { 'font-weight': 600 }), label(forceCountText(forces.length), px + PAD, top + PAD + 34, 12, ink, { opacity: .8 })];
        const containerKey = claimed.get(side), container = containerKey ? containerByKey.get(containerKey) : undefined, description = `${name}: ${forceCountText(forces.length)}`;
        if (container)
            out.push(changed(container, bounds, prims, description));
        else if (owner)
            out.push(mark(owner, view, 'force-side-' + side, bounds, prims, description));
        let fy = top + HEAD;
        if (!list.length) {
            const b = { x: px + PAD, y: fy, width: FW, height: MIN_FORCE };
            if (owner)
                out.push(mark(owner, view, 'force-none-' + side, b, [rounded(b, 'none', line_, 4, 1, '4 3'), label('None written', px + PW / 2, fy + 27, 12, ink, { 'text-anchor': 'middle', opacity: .7 })], `${name}: none written`));
        }
        list.forEach((p, i) => {
            const f = p.force, node = byKey.get(f.key);
            if (!node)
                return;
            const x0 = px + PAD + EPAD, b = { x: px + PAD, y: fy, width: FW, height: p.height }, ps = [box(b, '#ffffff', line_, 1)];
            let c = fy + EPAD;
            if (f.score !== undefined) {
                ps.push(rounded({ x: x0, y: c, width: p.badge, height: BADGE_H }, pale, strong, 8, 1), label(`${f.score}/5`, x0 + p.badge / 2, c + 12, 10, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
                c += BADGE_H + 4;
            }
            p.titleLines.forEach((l, k) => { if (l)
                ps.push(label(l, x0, c + 13 + LINE * k, 13, ink)); });
            c += LINE * p.titleLines.length;
            if (p.noteLines.length) {
                p.noteLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { opacity: .7 })));
                c += 4 + SMALL * p.noteLines.length;
            }
            if (p.evidenceLines.length) {
                p.evidenceLines.forEach((l, k) => ps.push(label(l, x0, c + 4 + 11 + SMALL * k, 11, ink, { 'font-weight': 600, opacity: .85 })));
                c += 4 + SMALL * p.evidenceLines.length;
            }
            out.push(changed(node, b, ps, (f.score !== undefined ? `score ${f.score} of 5: ` : '') + f.title + (f.note ? ': ' + f.note : '') + (f.evidence ? ', evidence ' + f.evidence : '')));
            // The arrow: horizontal, at the middle of the force box, from its inner side into the centre box.
            const w = forceWeight(f.score), hl = 6 + 2 * w, hh = 3 + w, y = fy + p.height / 2, dir = side === 'driving' ? 1 : -1;
            const sx = side === 'driving' ? b.x + b.width : b.x, ex = side === 'driving' ? cx : cx + CW;
            if (owner)
                arrows.push(mark(owner, view, `force-arrow-${side}-${i}`, { x: Math.min(sx, ex), y: y - hh, width: Math.abs(ex - sx), height: 2 * hh }, [line([sx, y], [ex - dir * hl, y], arrow, w), polygon([[ex, y], [ex - dir * hl, y - hh], [ex - dir * hl, y + hh]], arrow, arrow, 1)], `Arrow from ${f.title} into the change${f.score !== undefined ? ', score ' + f.score + ' of 5' : ''}`));
            fy += p.height + FGAP;
        });
    });
    // Forces on no side are listed under the picture, then containers that are not a side.
    result.unplaced.forEach((f, i) => {
        const entry = byKey.get(f.key);
        if (!entry)
            return;
        const y = bottom + 28 + i * 22, label_ = f.title + ' (no side)';
        out.push(changed(entry, { x: left, y: y - 14, width: graphLabelBounds(label_, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', line_, 1.2), label(label_, left + 16, y, 13, ink)], f.title));
    });
    containers.filter(c => !Array.from(claimed.values()).includes(refKey(c.definition.ref))).forEach((c, i) => {
        const written = text(setting(c).side);
        const y = bottom + 28 + (result.unplaced.length + i) * 22, label_ = titleOf(c.definition.record) + (!written ? ' (no side set)' : FORCE_SIDES.includes(written) ? ' (a second ' + written + ')' : ' (not a side)');
        out.push(changed(c, { x: left, y: y - 14, width: graphLabelBounds(label_, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#dc2626', 1.2), label(label_, left + 16, y, 13, ink)], titleOf(c.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + TOTAL_W + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...arrows];
}
/**
 * whys.tree@1 (catalogue C062): one why-tree, from the problem at the left to the answers, evidence and actions to its right. The levels, the checks and the
 * figures come from computeWhys (the rules are in WHYS-RULES.md). The nodes are objects with x_whys.kind, status, owner and note; the links are assoc connectors
 * from the node that is explained to the node that answers it. The cells are placed by the tree layout of the standard (rendering-layout.md, section 5: direction
 * right, the node sizes below, gap 56 and row gap 16); each node is then moved to the left side of its cell and each link is drawn as a bar-and-elbow connector.
 * Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in
 * rendering-five-whys.md. Notes stand to the right.
 */
function whysTree(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_whys')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b && a !== b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeWhys(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, status: x.status, owner: x.owner, note: x.note }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []));
    const PAD = 10, GAP = 56, ROW_GAP = 16, NOTE_LINE = 14, ICON_CY = 11;
    const KINDS = {
        problem: { W: 250, size: 14, line: 18, minH: 52, icon: 24, right: 0 }, why: { W: 250, size: 13, line: 17, minH: 52, icon: 24, right: 26 },
        evidence: { W: 190, size: 12, line: 15, minH: 34, icon: 18, right: 0 }, action: { W: 220, size: 13, line: 17, minH: 44, icon: 18, right: 0 }
    };
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', green = '#15803d', red = '#b91c1c', violet = '#6d28d9', teal = '#0f766e';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const k = KINDS[node.kind], limit = k.W - PAD - k.icon - 8 - PAD - k.right;
        const titleLines = wrap(node.title, limit, k.size), noteLines = node.note ? wrap(node.note, limit, 11) : [], ownerLines = node.kind === 'action' && node.owner ? wrap('Owner: ' + node.owner, limit, 11) : [];
        const c = PAD + k.line * titleLines.length + (noteLines.length ? 4 + NOTE_LINE * noteLines.length : 0) + (ownerLines.length ? 4 + NOTE_LINE * ownerLines.length : 0) + PAD;
        return [{ node, entry, titleLines, noteLines, ownerLines, width: k.W, height: Math.max(k.minH, c), limit }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const maxW = Math.max(...placed.map(p => p.width));
    const positions = graphLayout(placed.map(p => ({ id: key(p.entry), bounds: { x: 0, y: 0, width: p.width, height: p.height } })), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []), { algorithm: 'tree', direction: 'right', gap: GAP, row_gap: ROW_GAP });
    // Each node is moved to the left side of its cell.
    const boxes = new Map(placed.map(p => { const at = positions.get(key(p.entry)); return [key(p.entry), { x: frame.x + at.x - (maxW - p.width) / 2, y: frame.y + at.y, width: p.width, height: p.height }]; }));
    const owner = placed[0].entry;
    for (const p of placed) {
        const { node } = p, b = boxes.get(key(p.entry)), k = KINDS[node.kind], tx = b.x + PAD + k.icon + 8, icx = b.x + PAD + k.icon / 2, icy = b.y + PAD + (node.kind === 'evidence' || node.kind === 'action' ? 9 : ICON_CY);
        const stroke = node.kind === 'problem' ? '#dc2626' : node.kind === 'why' ? (node.status === 'supported' ? green : node.status === 'rejected' ? red : slate) : node.kind === 'evidence' ? line_ : teal;
        const fill = node.kind === 'problem' ? '#fef2f2' : node.kind === 'evidence' ? '#f1f5f9' : node.kind === 'action' ? '#f0fdfa' : '#ffffff';
        const prims = [rounded(b, fill, stroke, 8, node.kind === 'problem' ? 2.5 : 1.5)];
        if (node.kind === 'problem')
            prims.push(oval({ x: icx - 12, y: icy - 12, width: 24, height: 24 }, '#ffffff', '#dc2626', 2), label('?', icx, icy + 5, 15, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
        if (node.kind === 'why') {
            prims.push(oval({ x: icx - 11, y: icy - 11, width: 22, height: 22 }, '#ffffff', violet, 1.5), label(node.level ? String(node.level) : '–', icx, icy + 4.5, 12, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
            const mx = b.x + b.width - PAD - 9, my = b.y + PAD + ICON_CY, R = 9;
            prims.push(oval({ x: mx - R, y: my - R, width: 2 * R, height: 2 * R }, node.status === 'supported' ? green : '#ffffff', node.status === 'supported' ? green : node.status === 'rejected' ? red : slate, 2));
            if (node.status === 'supported')
                prims.push(line([mx - 5, my], [mx - 1.5, my + 4], '#ffffff', 2.5), line([mx - 1.5, my + 4], [mx + 5, my - 4], '#ffffff', 2.5));
            if (node.status === 'rejected')
                prims.push(line([mx - 4, my - 4], [mx + 4, my + 4], red, 2), line([mx - 4, my + 4], [mx + 4, my - 4], red, 2));
        }
        if (node.kind === 'evidence') {
            const x0 = icx - 6, y0 = icy - 8;
            prims.push(path(`M${x0},${y0}H${x0 + 8}L${x0 + 12},${y0 + 4}V${y0 + 15}H${x0}Z`, '#ffffff', slate, 1.2), line([x0 + 2, y0 + 8], [x0 + 10, y0 + 8], slate, 1), line([x0 + 2, y0 + 11], [x0 + 10, y0 + 11], slate, 1));
        }
        if (node.kind === 'action')
            prims.push(line([icx - 8, icy], [icx + 4, icy], teal, 2), polygon([[icx + 9, icy], [icx + 3, icy - 4.5], [icx + 3, icy + 4.5]], teal, teal, 1));
        let c = b.y + PAD;
        p.titleLines.forEach((l, i) => {
            const base = c + k.size + k.line * i;
            if (l)
                prims.push(label(l, tx, base, k.size, ink, { 'font-weight': node.kind === 'problem' ? 700 : 400, ...(node.status === 'rejected' ? { opacity: .75, 'text-decoration': 'line-through' } : {}) }));
        });
        c += k.line * p.titleLines.length;
        if (p.noteLines.length) {
            p.noteLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + NOTE_LINE * i, 11, ink, { opacity: .7 })));
            c += 4 + NOTE_LINE * p.noteLines.length;
        }
        if (p.ownerLines.length) {
            p.ownerLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + NOTE_LINE * i, 11, ink, { 'font-weight': 600, opacity: .85 })));
            c += 4 + NOTE_LINE * p.ownerLines.length;
        }
        const description = node.kind === 'problem' ? 'Problem: ' + node.title : node.kind === 'why' ? `Why, level ${node.level || 'unknown'}, ${node.status}: ${node.title}` : (node.kind === 'evidence' ? 'Evidence: ' : 'Action: ') + node.title + (p.ownerLines.length ? ', owner ' + node.owner : '');
        out.push(changed(p.entry, b, prims, description + (node.note ? ': ' + node.note : '')));
    }
    const linkOut = [];
    // Each link: from the right side of the node that is explained, along a bar GAP / 2 left of the column of the answers, into the left side of the answer.
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!a || !z)
            continue;
        const sx = a.x + a.width, sy = a.y + a.height / 2, bar = z.x - GAP / 2, ey = z.y + z.height / 2;
        const bounds = { x: Math.min(sx, bar, z.x), y: Math.min(sy, ey), width: Math.max(sx, bar, z.x) - Math.min(sx, bar, z.x), height: Math.abs(ey - sy) };
        linkOut.push(changed(edge, bounds, [path(`M${sx},${sy}H${bar}V${ey}H${z.x}`, 'none', slate, 1.5)], 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record)));
    }
    const left = Math.min(...[...boxes.values()].map(b => b.x)), right = Math.max(...[...boxes.values()].map(b => b.x + b.width)), top = Math.min(...[...boxes.values()].map(b => b.y)), bottom = Math.max(...[...boxes.values()].map(b => b.y + b.height));
    const caption = whysCaption(result.deepest, result.supported, result.rejected), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'whys-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...out];
}
/**
 * irel.diagram@1 (catalogue C038): the issues (objects) as boxes on a circle in the order written, the first at the top and the others clockwise, and the influences
 * (sysml.trace connectors, written from the issue that influences to the issue that is influenced) as arrows between the box edges. Each box carries the badges
 * "out n" and "in m" (computeIrel); the caption gives the numbers of issues and influences. Nothing is ranked, coloured or marked as a cause. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in rendering-interrelationship.md. Notes stand to the right.
 */
function irelDiagram(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeIrel(objects.map(n => ({ key: key(n), title: titleOf(n.definition.record), note: object(metadata(n.definition.record, 'x_irel')).note })), linkEnds.flatMap(([e, p]) => p ? [{ key: refKey(e.definition.ref), from: key(p[0]), to: key(p[1]), label: typeof e.definition.record.title === 'string' ? e.definition.record.title : '', note: object(metadata(e.definition.record, 'x_irel')).note }] : []));
    const W = 168, PAD = 10, TITLE = 13, TITLE_LINE = 17, NOTE = 11, NOTE_LINE = 14, BADGE_W = 52, BADGE_H = 18, MIN_H = 64, OFFSET = 64, HEAD = 10, HEAD_HALF = 4, LABEL_H = 18;
    const ink = '#1e293b', slate = '#64748b', pale = '#cbd5e1';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const round = (v) => Math.round(v * 100) / 100;
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const titleLines = wrap(node.title, W - 2 * PAD, TITLE), noteLines = node.note ? wrap(node.note, W - 2 * PAD, NOTE) : [];
        const height = Math.max(MIN_H, PAD + TITLE_LINE * titleLines.length + (noteLines.length ? 4 + NOTE_LINE * noteLines.length : 0) + 8 + BADGE_H + PAD);
        return [{ node, entry, titleLines, noteLines, height }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const n = placed.length, maxH = Math.max(...placed.map(p => p.height)), R = irelRadius(n, W, maxH), cx = frame.x + R + W / 2, cy = frame.y + R + maxH / 2;
    const boxes = new Map(placed.map((p, i) => { const c = irelCentre(i, n, R, cx, cy); return [p.node.key, { x: round(c.x - W / 2), y: round(c.y - p.height / 2), width: W, height: p.height }]; }));
    const owner = placed[0].entry;
    for (const p of placed) {
        const { node } = p, b = boxes.get(node.key), prims = [rounded(b, '#ffffff', slate, 8, 1.5)];
        let c = b.y + PAD;
        p.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, b.x + PAD, c + TITLE + TITLE_LINE * i, TITLE, ink)); });
        c += TITLE_LINE * p.titleLines.length;
        if (p.noteLines.length)
            p.noteLines.forEach((l, i) => prims.push(label(l, b.x + PAD, c + 4 + NOTE + NOTE_LINE * i, NOTE, ink, { opacity: .7 })));
        const by = b.y + b.height - PAD - BADGE_H;
        for (const [text, bx] of [[`out ${node.out}`, b.x + PAD], [`in ${node.in}`, b.x + b.width - PAD - BADGE_W]]) {
            prims.push(rounded({ x: bx, y: by, width: BADGE_W, height: BADGE_H }, '#f1f5f9', slate, 9, 1), label(text, bx + BADGE_W / 2, by + 13, NOTE, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
        }
        out.push(changed(p.entry, b, prims, `Issue ${node.index + 1} of ${n}: ${node.title}, ${node.out} influences out, ${node.in} in` + (node.note ? ': ' + node.note : '')));
    }
    // Each influence: along the line between the centres of the two boxes, from the edge of the first to the edge of the second; when the two issues also influence each other, as an arc that bulges to the right of the way it goes.
    const edgePoint = (b, toward) => {
        const mx = b.x + b.width / 2, my = b.y + b.height / 2, dx = toward[0] - mx, dy = toward[1] - my;
        const t = Math.min(dx ? b.width / 2 / Math.abs(dx) : Infinity, dy ? b.height / 2 / Math.abs(dy) : Infinity);
        return [round(mx + dx * t), round(my + dy * t)];
    };
    const centreOf = (b) => [b.x + b.width / 2, b.y + b.height / 2];
    const linkOut = [], drawn = new Set(), byPair = new Map(result.links.map(l => [l.from + '\u0000' + l.to, l]));
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!a || !z || !pair)
            continue;
        const id = key(pair[0]) + '\u0000' + key(pair[1]), link = byPair.get(id);
        if (!link || drawn.has(id))
            continue;
        drawn.add(id);
        const ca = centreOf(a), cz = centreOf(z), len = Math.hypot(cz[0] - ca[0], cz[1] - ca[1]), ux = (cz[0] - ca[0]) / len, uy = (cz[1] - ca[1]) / len;
        let p0, p1, mid, q, d;
        if (link.opposite) {
            q = [round((ca[0] + cz[0]) / 2 - OFFSET * uy), round((ca[1] + cz[1]) / 2 + OFFSET * ux)];
            p0 = edgePoint(a, q);
            p1 = edgePoint(z, q);
            mid = [round(p0[0] / 4 + q[0] / 2 + p1[0] / 4), round(p0[1] / 4 + q[1] / 2 + p1[1] / 4)];
            const l = Math.hypot(p1[0] - q[0], p1[1] - q[1]);
            d = [(p1[0] - q[0]) / l, (p1[1] - q[1]) / l];
        }
        else {
            p0 = edgePoint(a, cz);
            p1 = edgePoint(z, ca);
            mid = [round((p0[0] + p1[0]) / 2), round((p0[1] + p1[1]) / 2)];
            const l = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
            d = [(p1[0] - p0[0]) / l, (p1[1] - p0[1]) / l];
        }
        const base = [p1[0] - HEAD * d[0], p1[1] - HEAD * d[1]];
        const prims = [path(q ? `M${p0[0]},${p0[1]}Q${q[0]},${q[1]} ${p1[0]},${p1[1]}` : `M${p0[0]},${p0[1]}L${p1[0]},${p1[1]}`, 'none', slate, 1.5),
            polygon([p1, [round(base[0] - HEAD_HALF * d[1]), round(base[1] + HEAD_HALF * d[0])], [round(base[0] + HEAD_HALF * d[1]), round(base[1] - HEAD_HALF * d[0])]], slate, slate, 1)];
        const pts = [p0, p1, ...(q ? [q] : [])];
        let left = Math.min(...pts.map(s => s[0])), top = Math.min(...pts.map(s => s[1])), right = Math.max(...pts.map(s => s[0])), bottom = Math.max(...pts.map(s => s[1]));
        if (link.label) {
            const tw = graphLabelBounds(link.label, 0, 0, NOTE).width, pill = { x: round(mid[0] - (tw + 10) / 2), y: round(mid[1] - LABEL_H / 2), width: round(tw + 10), height: LABEL_H };
            prims.push(rounded(pill, '#ffffff', pale, 4, 1), label(link.label, mid[0], mid[1] + 4, NOTE, ink, { 'text-anchor': 'middle' }));
            left = Math.min(left, pill.x);
            top = Math.min(top, pill.y);
            right = Math.max(right, pill.x + pill.width);
            bottom = Math.max(bottom, pill.y + pill.height);
        }
        linkOut.push(changed(edge, { x: left, y: top, width: right - left, height: bottom - top }, prims, `Influence from ${titleOf(pair[0].definition.record)} to ${titleOf(pair[1].definition.record)}` + (link.label ? ', ' + link.label : '') + (link.note ? ': ' + link.note : '')));
    }
    const all_ = [...boxes.values()], left = Math.min(...all_.map(b => b.x)), right = Math.max(...all_.map(b => b.x + b.width)), top = Math.min(...all_.map(b => b.y)), bottom = Math.max(...all_.map(b => b.y + b.height));
    const caption = irelCaption(result.nodes.length, result.links.length), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'irel-summary', strip, [rounded(strip, '#f8fafc', '#94a3b8', 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...out];
}
/**
 * pdpc.chart@1 (catalogue C039): one process decision program chart, from the objective at the top to the steps in a row beneath it, with the failures stacked
 * under their step and the countermeasures under their failure. The kinds, the checks and the counts come from computePdpc (the rules are in PDPC-RULES.md).
 * The nodes are objects with x_pdpc.kind, note and feasible; the links are assoc connectors from the parent to the child. The steps (every node of kind step, in
 * the order written) and the objective are placed by the tree layout of the standard (rendering-layout.md, section 5: direction down, a cell as wide as a step,
 * gap 48); the rows below them are stacked by the arithmetic of rendering-pdpc.md. Every number is a fixed constant or the label estimate (graphLabelBounds), so
 * each program can compute the same picture. Notes stand to the right.
 */
function pdpcChart(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_pdpc')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computePdpc(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, feasible: x.feasible }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []));
    const PAD = 10, COL_W = 232, GAP = 48, ROW_GAP = 56, LEVEL = 56, FIRST = 28, VGAP = 14, NOTE_LINE = 14, MARK = 26, RAIL = 12, ARROW = 8, STEP_MID = 28;
    const KINDS = {
        objective: { W: 300, size: 15, line: 19, minH: 52, indent: 0, right: 0 }, step: { W: 232, size: 14, line: 18, minH: 56, indent: 0, right: 0 },
        failure: { W: 208, size: 13, line: 17, minH: 40, indent: 24, right: 0 }, countermeasure: { W: 184, size: 12, line: 15, minH: 34, indent: 48, right: MARK }
    };
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', green = '#15803d', red = '#b91c1c', blue = '#1d4ed8';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const k = KINDS[node.kind], limit = k.W - 2 * PAD - k.right;
        const titleLines = wrap(node.title, limit, k.size), noteLines = node.note ? wrap(node.note, limit, 11) : [], countText = node.kind === 'step' ? pdpcFailureText(node.failures) : '';
        const c = PAD + k.line * titleLines.length + (noteLines.length ? 4 + NOTE_LINE * noteLines.length : 0) + (countText ? 4 + NOTE_LINE : 0) + PAD;
        return [{ node, entry, titleLines, noteLines, countText, width: k.W, height: Math.max(k.minH, c) }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const byNode = new Map(placed.map(p => [p.node.key, p]));
    const objective = placed.find(p => p.node.kind === 'objective'), steps = placed.filter(p => p.node.kind === 'step');
    // The top row: the tree layout of the standard over the objective and the steps (the objective above its steps, the steps left to right in the order written).
    const spine = [...objective ? [objective] : [], ...steps];
    const positions = graphLayout(spine.map(p => ({ id: p.node.key, bounds: { x: 0, y: 0, width: COL_W, height: 48 } })), objective ? steps.map(s => ({ from: objective.node.key, to: s.node.key })) : [], { algorithm: 'tree', direction: 'down', gap: GAP, row_gap: ROW_GAP });
    const boxes = new Map();
    const top = frame.y + Math.min(...[...positions.values()].map(b => b.y));
    const left = frame.x + Math.min(...[...positions.values()].map(b => b.x));
    if (objective) {
        const at = positions.get(objective.node.key);
        boxes.set(objective.node.key, { x: frame.x + at.x + (COL_W - objective.width) / 2, y: top, width: objective.width, height: objective.height });
    }
    const rowTop = objective ? top + objective.height + LEVEL : top, rowHeight = steps.length ? Math.max(...steps.map(s => s.height)) : 0;
    for (const s of steps) {
        const at = positions.get(s.node.key);
        boxes.set(s.node.key, { x: frame.x + at.x, y: rowTop, width: s.width, height: s.height });
    }
    // The stacks: under each step its failures, each followed by its countermeasures; a node that hangs under nothing right goes in one more column at the right of the steps.
    const parentOf = (p, kind) => p.node.parents.find(k => byNode.get(k)?.node.kind === kind);
    const failuresUnder = (step) => placed.filter(p => p.node.kind === 'failure' && parentOf(p, 'step') === step.node.key);
    const measuresUnder = (failure) => placed.filter(p => p.node.kind === 'countermeasure' && parentOf(p, 'failure') === failure.node.key);
    const stack = (items, x, y0) => { let y = y0; for (const p of items) {
        boxes.set(p.node.key, { x: x + KINDS[p.node.kind].indent, y, width: p.width, height: p.height });
        y += p.height + VGAP;
    } };
    const columnOf = (step) => failuresUnder(step).flatMap(f => [f, ...measuresUnder(f)]);
    for (const s of steps)
        stack(columnOf(s), boxes.get(s.node.key).x, rowTop + rowHeight + FIRST);
    const rightOfSteps = steps.length ? Math.max(...steps.map(s => boxes.get(s.node.key).x + s.width)) + GAP : left;
    const loose = placed.filter(p => !boxes.has(p.node.key) && (p.node.kind === 'objective' || (p.node.kind === 'failure' && !parentOf(p, 'step')) || (p.node.kind === 'countermeasure' && !parentOf(p, 'failure'))));
    stack(loose.flatMap(p => p.node.kind === 'failure' ? [p, ...measuresUnder(p)] : [p]), rightOfSteps, steps.length ? rowTop : top);
    const owner = placed[0].entry;
    const centreOf = (b) => b.x + b.width / 2;
    for (const p of placed) {
        const { node } = p, b = boxes.get(node.key);
        if (!b)
            continue;
        const k = KINDS[node.kind], tx = b.x + PAD;
        const stroke = node.kind === 'objective' ? blue : node.kind === 'failure' ? red : node.kind === 'countermeasure' ? green : slate;
        const fill = node.kind === 'objective' ? '#eff6ff' : node.kind === 'failure' ? '#fef2f2' : node.kind === 'countermeasure' ? '#f0fdf4' : '#ffffff';
        const prims = [rounded(b, fill, stroke, 8, node.kind === 'objective' ? 2.5 : 1.5)];
        if (node.kind === 'countermeasure' && node.feasible) {
            const mx = b.x + b.width - PAD - 9, my = b.y + PAD + 9;
            prims.push(node.feasible === 'yes' ? oval({ x: mx - 8, y: my - 8, width: 16, height: 16 }, 'none', green, 2) : line([mx - 6, my - 6], [mx + 6, my + 6], red, 2), ...node.feasible === 'no' ? [line([mx - 6, my + 6], [mx + 6, my - 6], red, 2)] : []);
        }
        let c = b.y + PAD;
        p.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + k.size + k.line * i, k.size, ink, { 'font-weight': node.kind === 'objective' ? 700 : node.kind === 'step' ? 600 : 400 })); });
        c += k.line * p.titleLines.length;
        if (p.noteLines.length) {
            p.noteLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + NOTE_LINE * i, 11, ink, { opacity: .7 })));
            c += 4 + NOTE_LINE * p.noteLines.length;
        }
        if (p.countText)
            prims.push(label(p.countText, tx, c + 4 + 11, 11, ink, { 'font-weight': 600, opacity: .85 }));
        const description = node.kind === 'objective' ? 'Objective: ' + node.title : node.kind === 'step' ? `Step: ${node.title}, ${node.failures} failure${node.failures === 1 ? '' : 's'} listed` : node.kind === 'failure' ? 'Possible failure: ' + node.title : 'Countermeasure: ' + node.title + (node.feasible ? ', feasible: ' + node.feasible : '');
        out.push(changed(p.entry, b, prims, description + (node.note ? ': ' + node.note : '')));
    }
    // The links: the objective to a step along a bar half a level down; a step to a failure and a failure to a countermeasure along a rail 12 inside the parent's left edge.
    const linkOut = [];
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const from = byNode.get(key(pair[0])).node.kind, to = byNode.get(key(pair[1])).node.kind;
        const description = 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record);
        if (from === 'objective' && to === 'step') {
            const sx = centreOf(a), sy = a.y + a.height, ex = centreOf(z), bar = sy + LEVEL / 2;
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: sy, width: Math.abs(ex - sx), height: z.y - sy }, [path(`M${sx},${sy}V${bar}H${ex}V${z.y}`, 'none', slate, 1.5)], description));
        }
        else if ((from === 'step' && to === 'failure') || (from === 'failure' && to === 'countermeasure')) {
            const sx = a.x + RAIL, sy = a.y + a.height, ey = z.y + z.height / 2;
            linkOut.push(changed(edge, { x: Math.min(sx, z.x), y: Math.min(sy, ey), width: Math.abs(z.x - sx), height: Math.abs(ey - sy) }, [path(`M${sx},${sy}V${ey}H${z.x}`, 'none', slate, 1.5)], description));
        }
        else {
            // A link the rules do not allow (reported as DDN-PDPC-PARENT or DDN-PDPC-CYCLE) is drawn as a dashed red line from the middle of the bottom of its start to the middle of the top of its end.
            const sx = centreOf(a), sy = a.y + a.height, ex = centreOf(z), ey = z.y;
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, ey), width: Math.abs(ex - sx), height: Math.abs(ey - sy) }, [line([sx, sy], [ex, ey], red, 1.5, '4 3')], description));
        }
    }
    // The small sequence arrows between neighbouring steps, in the order written.
    const marks = [];
    steps.slice(1).forEach((s, i) => {
        const a = boxes.get(steps[i].node.key), z = boxes.get(s.node.key), y = rowTop + STEP_MID, x0 = a.x + a.width, x1 = z.x;
        marks.push(mark(owner, view, `pdpc-sequence-${i + 1}`, { x: x0, y: y - ARROW / 2, width: x1 - x0, height: ARROW }, [line([x0, y], [x1 - ARROW, y], slate, 1.5), polygon([[x1, y], [x1 - ARROW, y - ARROW / 2], [x1 - ARROW, y + ARROW / 2]], slate, slate, 1)], `Step ${i + 1} is followed by step ${i + 2}`));
    });
    const everyBox = [...boxes.values()], leftAll = Math.min(...everyBox.map(b => b.x)), rightAll = Math.max(...everyBox.map(b => b.x + b.width)), topAll = Math.min(...everyBox.map(b => b.y)), bottomAll = Math.max(...everyBox.map(b => b.y + b.height));
    const caption = pdpcCaption(result.steps, result.failures, result.countermeasures), strip = { x: leftAll, y: bottomAll + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'pdpc-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = topAll;
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...marks, ...out];
}
/**
 * dd.diamond@1 (catalogue C023): one Double Diamond record. Four phase columns stand left to right in the fixed order discover, define, develop, deliver (a phase that was not written is
 * an empty dashed column), under a strip with two diamond outlines and the phase names. The records (objects) held by a phase are cards stacked in its column in the order written, each
 * with a coloured stripe for its kind. The arrows (sysml.trace connectors, written from the earlier record to the record it led to) are straight, drawn under the cards, each with a small
 * number badge near its start; the reason of each arrow is listed under the picture as "n. why text", so no authored text is ever left out for lack of room. A phase with an unknown or
 * repeated word and the records in no phase stand in dashed extra columns after the four. The columns, the numbers, the checks and the caption come from computeDd (the rules are in
 * DD-RULES.md); nothing says that a phase is ready or finished. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-double-diamond.md. Notes stand to the right.
 */
function ddDiamond(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), phasesIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), phaseByKey = new Map(phasesIn.map(c => [key(c), c]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeDd(phasesIn.map(c => { const x = object(metadata(c.definition.record, 'x_dd')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, phase: x.phase, note: x.note, members: memberRecords(c, all).map(m => refKey(m.ref)) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_dd')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, round: x.round, source: x.source, note: x.note }; }), linkEnds.flatMap(([e, p]) => { if (!p)
        return []; const x = object(metadata(e.definition.record, 'x_dd')); return [{ key: key(e), from: key(p[0]), to: key(p[1]), why: x.why }]; }));
    const COL_W = 208, COL_GAP = 16, COL_PAD = 12, CARD_W = 184, PAD = 10, STRIPE = 5, GAP_Y = 40, MIN_H = 56, MIN_COL = 120, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, NAME = 14, NAME_LINE = 17;
    const DIAMOND_H = 36, STRIP_GAP = 12, BADGE_R = 9, BADGE_AT = 24, BADGE_STEP = 20, HEAD = 10, HEAD_HALF = 4, SHIFT = 6, LIST_LINE = 17, LIST_GAP = 6, LIST_INDENT = 28, LIST_SIZE = 13;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1';
    const stripes = { research: '#3b82f6', problem: '#f59e0b', concept: '#8b5cf6', evidence: '#10b981' };
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const left = frame.x + 32, stripTop = frame.y + 64;
    const owner = objects[0] ?? phasesIn[0] ?? nodes[0];
    if (!owner) {
        for (const e of edges)
            out.push(e);
        return [...out, ...nodes];
    }
    const n = result.columns.length, totalW = n * COL_W + (n - 1) * COL_GAP, right = left + totalW, colX = (i) => left + i * (COL_W + COL_GAP);
    // The strip: the two diamonds on top (36 high), the phase names under them, wrapped inside each column, so no text touches an outline.
    const names = result.columns.slice(0, 4).map(c => wrap(c.title || ddPhaseName(c.phase), COL_W - 32, NAME));
    const stripH = DIAMOND_H + 8 + NAME_LINE * Math.max(...names.map(l => l.length)) + 6;
    const colsTop = stripTop + stripH + STRIP_GAP;
    // The cards.
    const info = new Map(result.records.flatMap(r => {
        const entry = byKey.get(r.key);
        if (!entry)
            return [];
        const titleLines = wrap(r.title, CARD_W - 2 * PAD - STRIPE, TITLE);
        const details = [r.round ? 'Round: ' + r.round : '', r.source ? 'Source: ' + r.source : '', r.note].filter(Boolean).flatMap(d => wrap(d, CARD_W - 2 * PAD - STRIPE, SMALL));
        const head = r.kind ? SMALL_LINE + 2 : 0;
        return [[r.key, { r, entry, titleLines, details, head, height: Math.max(MIN_H, PAD + head + TITLE_LINE * titleLines.length + (details.length ? 4 + SMALL_LINE * details.length : 0) + PAD) }]];
    }));
    // The column headers inside the columns: the note of a written phase; the phase word of one that was not written; the title (or "No phase") and the note of an extra column.
    const heads = result.columns.map(c => {
        const lines = [];
        const add = (text, size, weight, italic) => { for (const l of wrap(text, CARD_W, size))
            lines.push({ text: l, size, weight, italic }); };
        if (c.role === 'fixed') {
            if (!c.written)
                add(c.phase, NAME, 600, false);
            else if (c.note)
                add(c.note, SMALL, 400, true);
        }
        else {
            add(c.role === 'loose' ? 'No phase' : c.title || '-', NAME, 600, false);
            if (c.note)
                add(c.note, SMALL, 400, true);
        }
        const height = lines.reduce((s, l) => s + (l.size === NAME ? NAME_LINE : SMALL_LINE), 0);
        return { lines, height };
    });
    const colInner = result.columns.map((c, i) => 12 + (heads[i].height ? heads[i].height + 8 : 0) + c.records.filter(k => info.has(k)).reduce((s, k, j) => s + (j ? GAP_Y : 0) + info.get(k).height, 0) + 12);
    const colH = Math.max(MIN_COL, ...colInner);
    const boxes = new Map(), colOut = [];
    result.columns.forEach((c, i) => {
        const x = colX(i), b = { x, y: colsTop, width: COL_W, height: colH };
        const prims = [rounded(b, '#f1f5f9', line_, 6, 1, c.role === 'fixed' && c.written ? undefined : '6 4')];
        let y = colsTop + 12;
        for (const l of heads[i].lines) {
            const step = l.size === NAME ? NAME_LINE : SMALL_LINE;
            prims.push(label(l.text, x + COL_PAD, y + l.size, l.size, ink, { ...(l.weight === 600 ? { 'font-weight': 600 } : {}), ...(l.italic ? { 'font-style': 'italic' } : {}) }));
            y += step;
        }
        if (heads[i].height)
            y += 8;
        for (const k of c.records) {
            const card = info.get(k);
            if (!card)
                continue;
            boxes.set(k, { x: x + COL_PAD, y, width: CARD_W, height: card.height });
            y += card.height + GAP_Y;
        }
        const description = c.role === 'fixed' ? `Phase ${i + 1} of 4: ${c.title || ddPhaseName(c.phase)}${c.written ? '' : ' (not written)'}, ${c.records.length} ${c.records.length === 1 ? 'record' : 'records'}`
            : c.role === 'loose' ? 'Records in no phase' : `${c.role === 'repeat' ? 'Phase written twice' : 'Phase with an unknown word'}: ${c.title}, ${c.records.length} ${c.records.length === 1 ? 'record' : 'records'}`;
        const entry = c.key ? phaseByKey.get(c.key) : undefined;
        colOut.push(entry ? changed(entry, b, prims, description) : mark(owner, view, 'dd-column-' + (c.phase ?? (c.role === 'loose' ? 'none' : i)), b, prims, description));
    });
    const colsBottom = colsTop + colH;
    // The strip with its two diamonds and the names.
    const dTop = stripTop, dMid = stripTop + DIAMOND_H / 2, dBottom = stripTop + DIAMOND_H;
    const diamond = (i) => { const x0 = colX(i), x1 = colX(i + 1) + COL_W; return polygon([[x0, dMid], [round((x0 + x1) / 2), dTop], [x1, dMid], [round((x0 + x1) / 2), dBottom]], '#f8fafc', slate, 1.5); };
    const stripPrims = [diamond(0), diamond(2)];
    names.forEach((lines, i) => lines.forEach((l, j) => stripPrims.push(label(l, colX(i) + COL_W / 2, stripTop + DIAMOND_H + 8 + NAME + NAME_LINE * j, NAME, ink, { 'font-weight': 600, 'text-anchor': 'middle' }))));
    out.push(mark(owner, view, 'dd-strip', { x: left, y: stripTop, width: 4 * COL_W + 3 * COL_GAP, height: stripH }, stripPrims, 'Double Diamond: discover and define, then develop and deliver'));
    // The cards.
    const cardOut = [];
    for (const r of result.records) {
        const card = info.get(r.key), b = boxes.get(r.key);
        if (!card || !b)
            continue;
        const known = stripes[r.kind] ?? '#94a3b8', tx = b.x + PAD + STRIPE;
        const prims = [rounded(b, '#ffffff', slate, 8, 1.5), box({ x: b.x + 1, y: b.y + 8, width: STRIPE, height: b.height - 16 }, known, 'none', 0)];
        let c = b.y + PAD;
        if (r.kind) {
            prims.push(label(ddKindName(r.kind), tx, c + SMALL, SMALL, ink, { 'font-weight': 600, opacity: .75 }));
            c += SMALL_LINE + 2;
        }
        card.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + TITLE + TITLE_LINE * i, TITLE, ink, { 'font-weight': 600 })); });
        c += TITLE_LINE * card.titleLines.length;
        card.details.forEach((l, i) => prims.push(label(l, tx, c + 4 + SMALL + SMALL_LINE * i, SMALL, ink, { opacity: .7 })));
        cardOut.push(changed(card.entry, b, prims, `Record: ${r.title}` + (r.kind ? ', ' + r.kind : '') + (r.round ? ', ' + r.round : '') + (r.source ? ', source ' + r.source : '') + (r.note ? ': ' + r.note : '')));
    }
    // The arrows: along the line between the centres of the two cards, from the edge of the first to the edge of the second; two arrows between the same two records (one each way) are each
    // moved 6 to the right of the way they go. The badge stands on the arrow 24 from its start (half the length of a short arrow), moved a further 6 to the right when the arrow has one the other way; when it would touch an earlier badge or a card it is moved 20 at a time along the arrow, first on from the start and then back from the end.
    const edgePoint = (b, toward) => {
        const mx = b.x + b.width / 2, my = b.y + b.height / 2, dx = toward[0] - mx, dy = toward[1] - my;
        const t = Math.min(dx ? b.width / 2 / Math.abs(dx) : Infinity, dy ? b.height / 2 / Math.abs(dy) : Infinity);
        return [round(mx + dx * t), round(my + dy * t)];
    };
    const centreOf = (b) => [b.x + b.width / 2, b.y + b.height / 2];
    const linkOut = [], badgeOut = [], drawn = new Set(), byPair = new Map(result.links.map(l => [l.from + '\u0000' + l.to, l])), badges = [];
    const opposite = (l) => byPair.has(l.to + '\u0000' + l.from);
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!a || !z || !pair)
            continue;
        const id = key(pair[0]) + '\u0000' + key(pair[1]), link = byPair.get(id);
        if (!link || drawn.has(id))
            continue;
        drawn.add(id);
        const ca = centreOf(a), cz = centreOf(z), len = Math.hypot(cz[0] - ca[0], cz[1] - ca[1]), ux = (cz[0] - ca[0]) / len, uy = (cz[1] - ca[1]) / len;
        const sx = opposite(link) ? -SHIFT * uy : 0, sy = opposite(link) ? SHIFT * ux : 0;
        const e0 = edgePoint(a, cz), e1 = edgePoint(z, ca), p0 = [round(e0[0] + sx), round(e0[1] + sy)], p1 = [round(e1[0] + sx), round(e1[1] + sy)];
        const l2 = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), d = [(p1[0] - p0[0]) / l2, (p1[1] - p0[1]) / l2], base = [p1[0] - HEAD * d[0], p1[1] - HEAD * d[1]];
        const prims = [line(p0, p1, slate, 1.5), polygon([p1, [round(base[0] - HEAD_HALF * d[1]), round(base[1] + HEAD_HALF * d[0])], [round(base[0] + HEAD_HALF * d[1]), round(base[1] - HEAD_HALF * d[0])]], slate, slate, 1)];
        const bounds = { x: Math.min(p0[0], p1[0]), y: Math.min(p0[1], p1[1]), width: Math.abs(p1[0] - p0[0]), height: Math.abs(p1[1] - p0[1]) };
        linkOut.push(changed(edge, bounds, prims, `Arrow ${link.number}: ${titleOf(pair[0].definition.record)} led to ${titleOf(pair[1].definition.record)}` + (link.why ? ': ' + link.why : '')));
        const d0 = Math.min(BADGE_AT, l2 / 2), at0 = [round(p0[0] + d[0] * d0 + sx), round(p0[1] + d[1] * d0 + sy)];
        const at = [...Array(4).keys()].flatMap(k => [d0 + BADGE_STEP * k, l2 - d0 - BADGE_STEP * k]).filter(dist => dist > 0 && dist < l2).map((dist) => [round(p0[0] + d[0] * dist + sx), round(p0[1] + d[1] * dist + sy)])
            .find(c => !badges.some(o => Math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2) && ![...boxes.values()].some(r => Math.hypot(c[0] - Math.min(Math.max(c[0], r.x), r.x + r.width), c[1] - Math.min(Math.max(c[1], r.y), r.y + r.height)) < BADGE_R + 2)) ?? at0;
        badges.push(at);
        const text = String(link.number), bb = { x: round(at[0] - BADGE_R), y: round(at[1] - BADGE_R), width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'dd-badge-' + link.number, bb, [oval(bb, '#ffffff', ink, 1.5), label(text, at[0], round(at[1] + 4), SMALL, ink, { 'font-weight': 600, 'text-anchor': 'middle' })], `Arrow ${link.number}`));
    }
    // The caption under the columns, the numbered list under the caption, and the notes to the right.
    const caption = ddCaption(result.records.length, result.links.length, result.rounds), strip = { x: left, y: colsBottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'dd-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = strip.y + strip.height + 20;
    for (const link of result.links) {
        if (!link.why)
            continue;
        const lines = wrap(link.why, totalW - LIST_INDENT, LIST_SIZE), b = { x: left, y, width: totalW, height: LIST_LINE * lines.length };
        out.push(mark(owner, view, 'dd-list-' + link.number, b, [label(`${link.number}.`, left, y + 13, LIST_SIZE, ink, { 'font-weight': 600 }), ...lines.map((l, i) => label(l, left + LIST_INDENT, y + 13 + LIST_LINE * i, LIST_SIZE, ink))], `${link.number}. ${link.why}`));
        y += b.height + LIST_GAP;
    }
    let noteY = colsTop;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...colOut, ...linkOut, ...cardOut, ...badgeOut, ...out];
}
/**
 * smap.map@1 (catalogue C015): one strategy map. The perspectives (containers) are horizontal bands stacked top to bottom in the order written, each labelled on the left;
 * the objectives (objects) held by a perspective stand inside its band, left to right in the order written, four to a row. The hypotheses (sysml.trace connectors, written
 * from the objective believed to help to the objective it helps) are straight arrows between the box edges, drawn under the boxes, each with a small number badge; a numbered list under the caption gives every hypothesis in full ("n. from to to: text (strength)"), so no authored text is hidden. A fixed note under the title says the arrows are the author's hypotheses, not proven causes. The groups, the checks and the
 * caption come from computeSmap (the rules are in SMAP-RULES.md); nothing is measured, scored or coloured by strength. Every number is a fixed constant or the label
 * estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-strategy-map.md. Notes stand to the right.
 */
function smapMap(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), bandsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeSmap(bandsIn.map(c => ({ key: key(c), title: titleOf(c.definition.record), kind: object(metadata(c.definition.record, 'x_smap')).kind, members: memberRecords(c, all).map(m => refKey(m.ref)) })), objects.map(n => { const x = object(metadata(n.definition.record, 'x_smap')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, owner: x.owner, note: x.note }; }), linkEnds.flatMap(([e, p]) => { if (!p)
        return []; const x = object(metadata(e.definition.record, 'x_smap')); return [{ key: key(e), from: key(p[0]), to: key(p[1]), hypothesis: x.hypothesis, strength: x.strength }]; }));
    const W = 184, GAP_X = 48, GAP_Y = 48, PAD = 10, BAND_PAD = 16, LABEL_W = 148, BAND_GAP = 40, MIN_BAND = 72, MIN_H = 56, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14;
    const HEAD = 10, HEAD_HALF = 4, SHIFT = 6, BADGE_R = 9, BADGE_AT = 24, BADGE_STEP = 20, LIST_LINE = 17, LIST_GAP = 6, LIST_INDENT = 28, LIST_SIZE = 13;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const round = (v) => Math.round(v * 100) / 100;
    const boxInfo = new Map(result.objectives.flatMap(o => {
        const entry = byKey.get(o.key);
        if (!entry)
            return [];
        const titleLines = wrap(o.title, W - 2 * PAD, TITLE), details = [o.owner ? 'Owner: ' + o.owner : '', o.note].filter(Boolean).flatMap(d => wrap(d, W - 2 * PAD, SMALL));
        return [[o.key, { o, entry, titleLines, details, height: Math.max(MIN_H, PAD + TITLE_LINE * titleLines.length + (details.length ? 4 + SMALL_LINE * details.length : 0) + PAD) }]];
    }));
    const groups = [...result.bands.map((b, i) => ({ band: b, entry: bandsIn.find(c => key(c) === b.key), title: b.title, keys: b.objectives.filter(k => boxInfo.has(k)), loose: false, index: i })),
        ...(result.loose.some(k => boxInfo.has(k)) ? [{ band: undefined, entry: undefined, title: 'No perspective', keys: result.loose.filter(k => boxInfo.has(k)), loose: true, index: result.bands.length }] : [])];
    const out = [];
    const left = frame.x + 32, noteTop = frame.y + 64, firstTop = noteTop + 20 + 16;
    const owner = objects[0] ?? bandsIn[0] ?? nodes[0];
    if (!groups.length || !owner) {
        for (const e of edges)
            out.push(e);
        return [...out, ...nodes];
    }
    const cols = Math.min(SMAP_PER_ROW, Math.max(1, ...groups.map(g => g.keys.length)));
    const bandW = LABEL_W + BAND_PAD + cols * W + (cols - 1) * GAP_X + BAND_PAD, firstX = left + LABEL_W + BAND_PAD;
    const boxes = new Map(), bandOut = [], labelBoxes = [];
    let top = firstTop;
    for (const g of groups) {
        const labelLines = wrap(g.title, LABEL_W - 24, 14), rows = [];
        for (let i = 0; i < g.keys.length; i += SMAP_PER_ROW)
            rows.push(g.keys.slice(i, i + SMAP_PER_ROW));
        const rowH = rows.map(r => Math.max(...r.map(k => boxInfo.get(k).height)));
        const height = Math.max(MIN_BAND, 24 + 18 * labelLines.length, 2 * BAND_PAD + rowH.reduce((s, h) => s + h, 0) + GAP_Y * Math.max(0, rows.length - 1));
        let y = top + BAND_PAD;
        rows.forEach((r, ri) => { r.forEach((k, ci) => boxes.set(k, { x: firstX + ci * (W + GAP_X), y, width: W, height: rowH[ri] })); y += rowH[ri] + GAP_Y; });
        const b = { x: left, y: top, width: bandW, height }, prims = [rounded(b, g.loose ? '#ffffff' : '#f1f5f9', line_, 6, 1, g.loose ? '6 4' : undefined), line([left + LABEL_W, top], [left + LABEL_W, top + height], pale, 1)];
        labelLines.forEach((l, i) => { if (l) {
            prims.push(label(l, left + 12, top + 24 + 18 * i, 14, ink, { 'font-weight': 600 }));
            labelBoxes.push({ x: left + 12, y: top + 10 + 18 * i, width: graphLabelBounds(l, 0, 0, 14).width, height: 18 });
        } });
        const description = g.loose ? 'Objectives in no perspective' : `Perspective ${g.index + 1} of ${result.bands.length}: ${g.title}, ${g.keys.length} ${g.keys.length === 1 ? 'objective' : 'objectives'}`;
        bandOut.push(g.entry ? changed(g.entry, b, prims, description) : mark(owner, view, 'smap-loose', b, prims, description));
        top += height + BAND_GAP;
    }
    const bottom = top - BAND_GAP, right = left + bandW;
    // The objectives.
    const boxOut = [];
    for (const o of result.objectives) {
        const info = boxInfo.get(o.key), b = boxes.get(o.key);
        if (!info || !b)
            continue;
        const prims = [rounded(b, '#ffffff', slate, 8, 1.5)];
        let c = b.y + PAD;
        info.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, b.x + PAD, c + TITLE + TITLE_LINE * i, TITLE, ink, { 'font-weight': 600 })); });
        c += TITLE_LINE * info.titleLines.length;
        info.details.forEach((l, i) => prims.push(label(l, b.x + PAD, c + 4 + SMALL + SMALL_LINE * i, SMALL, ink, { opacity: .7 })));
        boxOut.push(changed(info.entry, b, prims, `Objective: ${o.title}` + (o.owner ? ', owner ' + o.owner : '') + (o.note ? ': ' + o.note : '')));
    }
    // The hypotheses: along the line between the centres of the two boxes, from the edge of the first to the edge of the second; two hypotheses between the same two objectives
    // (one each way) are each moved 6 to the right of the way they go. Every arrow carries a number badge (the Double Diamond's: 24 from its start, moved along the arrow when it would touch
    // an earlier badge, an objective box or a perspective title), and the whole text of each hypothesis is in the numbered list under the caption, so no authored text is ever left out for lack of room.
    const edgePoint = (b, toward) => {
        const mx = b.x + b.width / 2, my = b.y + b.height / 2, dx = toward[0] - mx, dy = toward[1] - my;
        const t = Math.min(dx ? b.width / 2 / Math.abs(dx) : Infinity, dy ? b.height / 2 / Math.abs(dy) : Infinity);
        return [round(mx + dx * t), round(my + dy * t)];
    };
    const centreOf = (b) => [b.x + b.width / 2, b.y + b.height / 2];
    const nearBox = (c, r) => Math.hypot(c[0] - Math.min(Math.max(c[0], r.x), r.x + r.width), c[1] - Math.min(Math.max(c[1], r.y), r.y + r.height));
    const drawn = new Set(), byPair = new Map(result.links.map(l => [l.from + '\u0000' + l.to, l]));
    const linkOut = [], badgeOut = [], badges = [], listed = [];
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!a || !z || !pair)
            continue;
        const id = key(pair[0]) + '\u0000' + key(pair[1]), link = byPair.get(id);
        if (!link || drawn.has(id))
            continue;
        drawn.add(id);
        const number = result.links.indexOf(link) + 1;
        const ca = centreOf(a), cz = centreOf(z), len = Math.hypot(cz[0] - ca[0], cz[1] - ca[1]), ux = (cz[0] - ca[0]) / len, uy = (cz[1] - ca[1]) / len;
        const sx = link.opposite ? -SHIFT * uy : 0, sy = link.opposite ? SHIFT * ux : 0;
        const e0 = edgePoint(a, cz), e1 = edgePoint(z, ca), p0 = [round(e0[0] + sx), round(e0[1] + sy)], p1 = [round(e1[0] + sx), round(e1[1] + sy)];
        const l2 = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), d = [(p1[0] - p0[0]) / l2, (p1[1] - p0[1]) / l2], base = [p1[0] - HEAD * d[0], p1[1] - HEAD * d[1]];
        const prims = [line(p0, p1, slate, 1.5), polygon([p1, [round(base[0] - HEAD_HALF * d[1]), round(base[1] + HEAD_HALF * d[0])], [round(base[0] + HEAD_HALF * d[1]), round(base[1] - HEAD_HALF * d[0])]], slate, slate, 1)];
        const bounds = { x: Math.min(p0[0], p1[0]), y: Math.min(p0[1], p1[1]), width: Math.abs(p1[0] - p0[0]), height: Math.abs(p1[1] - p0[1]) };
        linkOut.push(changed(edge, bounds, prims, `Hypothesis ${number}: achieving ${titleOf(pair[0].definition.record)} helps achieve ${titleOf(pair[1].definition.record)}` + (link.hypothesis ? ': ' + link.hypothesis : '') + (link.strength ? ', strength ' + link.strength : '')));
        const d0 = Math.min(BADGE_AT, l2 / 2), at0 = [round(p0[0] + d[0] * d0 + sx), round(p0[1] + d[1] * d0 + sy)];
        const at = [...Array(4).keys()].flatMap(k => [d0 + BADGE_STEP * k, l2 - d0 - BADGE_STEP * k]).filter(dist => dist > 0 && dist < l2).map((dist) => [round(p0[0] + d[0] * dist + sx), round(p0[1] + d[1] * dist + sy)])
            .find(c => !badges.some(o => Math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2) && ![...boxes.values(), ...labelBoxes].some(r => nearBox(c, r) < BADGE_R + 2)) ?? at0;
        badges.push(at);
        const bb = { x: round(at[0] - BADGE_R), y: round(at[1] - BADGE_R), width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'smap-badge-' + number, bb, [oval(bb, '#ffffff', ink, 1.5), label(String(number), at[0], round(at[1] + 4), SMALL, ink, { 'font-weight': 600, 'text-anchor': 'middle' })], `Hypothesis ${number}`));
        listed.push({ number, text: `${titleOf(pair[0].definition.record)} to ${titleOf(pair[1].definition.record)}: ${link.hypothesis || '(no hypothesis written)'}${link.strength ? ` (${link.strength})` : ''}` });
    }
    // The fixed note under the title, the caption under the last band, and the notes to the right.
    const noteText = SMAP_NOTE, noteBounds = { x: left, y: noteTop, width: graphLabelBounds(noteText, 0, 0, 13).width, height: 20 };
    out.push(mark(owner, view, 'smap-note', noteBounds, [label(noteText, left, noteTop + 15, 13, ink, { 'font-style': 'italic' })], noteText));
    const caption = smapCaption(result.bands.length, result.objectives.length, result.links.length), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'smap-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The numbered list under the caption: one entry for each hypothesis drawn, in the order written, wrapped; it has no height limit, so the drawing grows to hold every text.
    let listY = strip.y + strip.height + 20;
    for (const entry of listed) {
        const lines = wrap(entry.text, bandW - LIST_INDENT, LIST_SIZE), b = { x: left, y: listY, width: bandW, height: LIST_LINE * lines.length };
        out.push(mark(owner, view, 'smap-list-' + entry.number, b, [label(`${entry.number}.`, left, listY + 13, LIST_SIZE, ink, { 'font-weight': 600 }), ...lines.map((l, i) => label(l, left + LIST_INDENT, listY + 13 + LIST_LINE * i, LIST_SIZE, ink))], `${entry.number}. ${entry.text}`));
        listY += b.height + LIST_GAP;
    }
    let noteY = firstTop;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...bandOut, ...linkOut, ...boxOut, ...badgeOut, ...out];
}
/**
 * scen.board@1 (catalogue C022): one scenario board. The columns (containers of kind baseline or scenario) stand left to right in the order written, each with a header; the entries
 * (objects) held by a column are its assumptions, measures and narratives. Rows are the labels in order of first appearance, in three groups with a heading each (Assumptions, Measures,
 * Narratives; entries of no known kind go in a fourth, Other entries); a cell with no entry shows "-". A measure cell of a scenario shows the plain difference from the baseline's measure
 * on the same row. The rows, the differences, the checks and the caption come from computeScen (the rules are in SCEN-RULES.md). All text is drawn: cells wrap and rows grow. Every number is a
 * fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-scenario.md. Notes stand to the right.
 */
function scenBoard(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), columnsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), columnByKey = new Map(columnsIn.map(c => [key(c), c]));
    const result = computeScen(columnsIn.map(c => { const x = object(metadata(c.definition.record, 'x_scen')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, note: x.note, owner: x.owner, members: memberRecords(c, all).map(m => refKey(m.ref)) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_scen')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, label: x.label, value: x.value, unit: x.unit, text: x.text, note: x.note, owner: x.owner }; }));
    const LEFT = 32, TOP = 64, LABEL_W = 156, COL_W = 216, GAP = 8, PAD = 8, HEAD_MIN = 48, NAME = 14, NAME_LINE = 18, MAIN = 12, MAIN_LINE = 16, SMALL = 11, SMALL_LINE = 14, ROW_MIN = 32, GROUP_H = 26, ROW_GAP = 4, GROUP_GAP = 12, BLOCK_GAP = 6;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const out = [];
    const owner = objects[0] ?? columnsIn[0] ?? nodes[0];
    const left = frame.x + LEFT, top = frame.y + TOP, n = result.columns.length;
    if (!n || !owner) {
        for (const e of edges)
            out.push(e);
        return [...out, ...nodes];
    }
    const colX = (i) => left + LABEL_W + GAP + i * (COL_W + GAP), tableW = LABEL_W + n * (COL_W + GAP), right = left + tableW;
    const limit = COL_W - 2 * PAD;
    // The headers: the title, then the tag, the owner and the note in small type.
    const heads = result.columns.map(c => {
        const titleLines = wrap(c.title, limit, NAME), details = [c.tag, c.owner ? 'Owner: ' + c.owner : '', c.note].filter(Boolean).flatMap(d => wrap(d, limit, SMALL));
        return { c, titleLines, details, height: PAD + NAME_LINE * titleLines.length + (details.length ? 4 + SMALL_LINE * details.length : 0) + PAD };
    });
    const headH = Math.max(HEAD_MIN, ...heads.map(h => h.height));
    const marks = [], headOut = [], entryOut = [];
    heads.forEach((h, i) => {
        const b = { x: colX(i), y: top, width: COL_W, height: headH }, c = h.c;
        const prims = [rounded(b, c.kind === 'baseline' ? '#eff6ff' : c.loose ? '#ffffff' : '#f1f5f9', c.kind === 'baseline' ? slate : line_, 6, c.kind === 'baseline' ? 1.5 : 1, c.loose ? '6 4' : undefined)];
        h.titleLines.forEach((l, j) => { if (l)
            prims.push(label(l, b.x + PAD, top + PAD + NAME + NAME_LINE * j, NAME, ink, { 'font-weight': 600 })); });
        const base = top + PAD + NAME_LINE * h.titleLines.length;
        h.details.forEach((l, j) => prims.push(label(l, b.x + PAD, base + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .7 })));
        const description = c.loose ? 'Entries in no column' : `${c.tag || 'Column'} ${i + 1} of ${n}: ${c.title}`;
        const entry = columnByKey.get(c.key);
        headOut.push(entry ? changed(entry, b, prims, description) : mark(owner, view, 'scen-loose', b, prims, description));
    });
    const blockOf = (entry, diff) => {
        if (!entry)
            return { entry, main: ['-'], diff: undefined, details: [], height: MAIN_LINE };
        const text = [entry.text, entry.group === 'measure' ? entry.unit : ''].filter(Boolean).join(' ') || '-';
        const main = wrap(text, limit, MAIN), details = [entry.owner ? 'Owner: ' + entry.owner : '', entry.note].filter(Boolean).flatMap(d => wrap(d, limit, SMALL));
        return { entry, main, diff, details, height: MAIN_LINE * main.length + (diff ? MAIN_LINE : 0) + (details.length ? 4 + SMALL_LINE * details.length : 0) };
    };
    let y = top + headH + 8, bottom = top + headH;
    for (const g of result.groups) {
        const bar = { x: left, y, width: tableW, height: GROUP_H };
        marks.push(mark(owner, view, 'scen-group-' + g.id, bar, [rounded(bar, '#e2e8f0', line_, 4, 1), label(g.heading, bar.x + PAD, y + 18, 13, ink, { 'font-weight': 600 })], g.heading));
        y += GROUP_H + ROW_GAP;
        const one = g.id === 'other' ? 'Entry' : g.id[0].toUpperCase() + g.id.slice(1);
        g.rows.forEach((row, ri) => {
            const labelLines = wrap(row.label, LABEL_W - 2 * PAD, MAIN);
            const cells = row.cells.map(c => c.entries.length ? c.entries.map(e => blockOf(e, c.difference)) : [blockOf(undefined, undefined)]);
            const heights = cells.map(blocks => 2 * PAD + blocks.reduce((sum, b) => sum + b.height, 0) + BLOCK_GAP * (blocks.length - 1));
            const height = Math.max(ROW_MIN, 2 * PAD + MAIN_LINE * labelLines.length, ...heights);
            const lb = { x: left, y, width: LABEL_W, height };
            marks.push(mark(owner, view, `scen-row-${g.id}-${ri}`, lb, [rounded(lb, '#f8fafc', pale, 4, 1), ...labelLines.map((l, j) => label(l, left + PAD, y + PAD + MAIN + MAIN_LINE * j, MAIN, ink, { 'font-weight': 600 }))], `${one}: ${row.label}`));
            cells.forEach((blocks, ci) => {
                const b = { x: colX(ci), y, width: COL_W, height }, empty = !blocks[0].entry;
                const prims = [rounded(b, '#ffffff', pale, 4, 1)];
                if (empty)
                    prims.push(label('-', b.x + PAD, y + PAD + MAIN, MAIN, ink, { opacity: .7 }));
                marks.push(mark(owner, view, `scen-cell-${g.id}-${ri}-${ci}`, b, prims, empty ? `${row.label}: nothing in ${result.columns[ci].title}` : `${row.label}: ${result.columns[ci].title}`));
                let cy = y + PAD;
                for (const block of blocks) {
                    if (block.entry) {
                        const bp = [];
                        block.main.forEach((l, j) => { if (l)
                            bp.push(label(l, b.x + PAD, cy + MAIN + MAIN_LINE * j, MAIN, ink)); });
                        let c = cy + MAIN_LINE * block.main.length;
                        if (block.diff) {
                            bp.push(label(block.diff, b.x + PAD, c + MAIN, MAIN, ink, { 'font-weight': 600 }));
                            c += MAIN_LINE;
                        }
                        block.details.forEach((l, j) => bp.push(label(l, b.x + PAD, c + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .7 })));
                        const eb = { x: b.x, y: cy, width: COL_W, height: block.height };
                        const e = byKey.get(block.entry.key);
                        const description = `${one}${block.entry.label ? ' ' + block.entry.label : ''}: ${block.main.join(' ')}${block.diff ? ', difference from the baseline ' + block.diff : ''}`;
                        if (e)
                            entryOut.push(changed(e, eb, bp, description));
                    }
                    cy += block.height + BLOCK_GAP;
                }
            });
            y += height + ROW_GAP;
            bottom = y - ROW_GAP;
        });
        y += GROUP_GAP - ROW_GAP;
    }
    const caption = scenCaption(result.scenarios, result.assumptions, result.measures), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'scen-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...headOut, ...marks, ...entryOut, ...out];
}
/**
 * okr.tree@1 (catalogue C014): one OKR tree. A band names the review period; the objectives stand in a row beneath it (placed by the tree layout of the standard,
 * rendering-layout.md section 5), and under each objective its key results and initiatives are stacked in the order written, each key result followed by its
 * initiatives. The kinds, the checks, the progress of each key result (the one linear formula) and the counts come from computeOkr (the rules are in OKR-RULES.md).
 * The nodes are objects with x_okr; the links are assoc connectors from the parent to the child. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-okr.md. Notes stand to the right.
 */
function okrTree(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_okr')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeOkr(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, owner: x.owner, note: x.note, start: x.start, current: x.current, target: x.target, unit: x.unit, status: x.status }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []), options.period);
    const PAD = 10, COL_W = 256, GAP = 48, LEVEL = 28, VGAP = 14, DETAIL = 14, RAIL = 12, BAND_H = 32, BAND_GAP = 12;
    const KINDS = {
        objective: { W: 256, size: 15, line: 19, minH: 52, indent: 0 }, result: { W: 232, size: 14, line: 18, minH: 48, indent: 24 }, initiative: { W: 208, size: 13, line: 17, minH: 40, indent: 48 }
    };
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', green = '#15803d', red = '#b91c1c', blue = '#1d4ed8';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const k = KINDS[node.kind], limit = k.W - 2 * PAD;
        const titleLines = wrap(node.title, limit, k.size);
        const details = [node.owner ? okrOwnerText(node.owner) : '', node.numbers, node.status ? okrStatusText(node.status) : '', node.note].filter(Boolean);
        const detailLines = details.flatMap(d => wrap(d, limit, 11)), progressText = node.progress === undefined ? '' : okrProgressText(node.progress);
        const c = PAD + k.line * titleLines.length + (detailLines.length ? 4 + DETAIL * detailLines.length : 0) + (progressText ? 4 + 16 : 0) + PAD;
        return [{ node, entry, titleLines, detailLines, progressText, width: k.W, height: Math.max(k.minH, c) }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const byNode = new Map(placed.map(p => [p.node.key, p]));
    const objectives = placed.filter(p => p.node.kind === 'objective');
    // The objectives: the row of a forest of trees as the tree layout of the standard places it (rendering-layout.md section 5: cells 256 wide, gap 48, left to right in the order
    // written), starting at x = frame.x + 32. The period band, when there is one, is the first row, at y = frame.y + 64; the objectives follow it 12 below; with no period they start at y = frame.y + 64.
    const boxes = new Map();
    const left = frame.x + 32, bandTop = frame.y + 64, top = result.period ? bandTop + BAND_H + BAND_GAP : bandTop;
    objectives.forEach((o, i) => boxes.set(o.node.key, { x: left + (COL_W + GAP) * i, y: top, width: o.width, height: o.height }));
    const rowHeight = objectives.length ? Math.max(...objectives.map(o => o.height)) : 0;
    // The parent of a key result is the first linked node of kind objective; of an initiative the first linked key result or objective (the order of the links as written).
    const parentOf = (p) => p.node.kind === 'objective' ? undefined : p.node.parents.find(k => { const kind = byNode.get(k)?.node.kind; return kind === 'objective' || (kind === 'result' && p.node.kind === 'initiative'); });
    const kidsOf = (parent) => placed.filter(p => parentOf(p) === parent.node.key);
    const stack = (items, x, y0) => { let y = y0; for (const p of items) {
        boxes.set(p.node.key, { x: x + KINDS[p.node.kind].indent, y, width: p.width, height: p.height });
        y += p.height + VGAP;
    } };
    // Under an objective: its key results and initiatives in the order written, each key result followed by its initiatives.
    const column = (parent) => kidsOf(parent).flatMap(c => c.node.kind === 'result' ? [c, ...kidsOf(c)] : [c]);
    for (const o of objectives)
        stack(column(o), boxes.get(o.node.key).x, top + rowHeight + LEVEL);
    // A key result or initiative that hangs under nothing right goes in one more column at the right of the objectives, in the order written, each key result followed by its initiatives.
    const rightOfObjectives = objectives.length ? Math.max(...objectives.map(o => boxes.get(o.node.key).x + o.width)) + GAP : left;
    const loose = placed.filter(p => !boxes.has(p.node.key) && !parentOf(p));
    stack(loose.flatMap(p => p.node.kind === 'result' ? [p, ...kidsOf(p)] : [p]), rightOfObjectives, top);
    const owner = placed[0].entry;
    const centreOf = (b) => b.x + b.width / 2;
    for (const p of placed) {
        const { node } = p, b = boxes.get(node.key);
        if (!b)
            continue;
        const k = KINDS[node.kind], tx = b.x + PAD;
        const stroke = node.kind === 'objective' ? blue : node.kind === 'initiative' ? green : slate;
        const fill = node.kind === 'objective' ? '#eff6ff' : node.kind === 'initiative' ? '#f0fdf4' : '#ffffff';
        const prims = [rounded(b, fill, stroke, 8, node.kind === 'objective' ? 2.5 : 1.5)];
        let c = b.y + PAD;
        p.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + k.size + k.line * i, k.size, ink, { 'font-weight': node.kind === 'objective' ? 700 : node.kind === 'result' ? 600 : 400 })); });
        c += k.line * p.titleLines.length;
        if (p.detailLines.length) {
            p.detailLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + DETAIL * i, 11, ink, { opacity: .7 })));
            c += 4 + DETAIL * p.detailLines.length;
        }
        if (p.progressText)
            prims.push(label(p.progressText, tx, c + 4 + 12, 12, ink, { 'font-weight': 700 }));
        const description = node.kind === 'objective' ? 'Objective: ' + node.title : node.kind === 'result' ? 'Key result: ' + node.title + (node.progress === undefined ? '' : ', progress ' + node.progress + '%') : 'Initiative: ' + node.title + (node.status ? ', status ' + node.status : '');
        out.push(changed(p.entry, b, prims, description + (node.owner ? ', owner ' + node.owner : '') + (node.note ? ': ' + node.note : '')));
    }
    // The links: a rail 12 inside the parent's left edge, from the parent's bottom down to the middle of the child and across to its left edge. A link the rules do not allow
    // (reported as DDN-OKR-PARENT or DDN-OKR-CYCLE) is drawn as a dashed red line from the middle of the bottom of its start to the middle of the top of its end.
    const linkOut = [];
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const from = byNode.get(key(pair[0])).node.kind, to = byNode.get(key(pair[1])).node.kind;
        const description = 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record);
        if ((from === 'objective' && (to === 'result' || to === 'initiative')) || (from === 'result' && to === 'initiative')) {
            const sx = a.x + RAIL, sy = a.y + a.height, ey = z.y + z.height / 2;
            linkOut.push(changed(edge, { x: Math.min(sx, z.x), y: Math.min(sy, ey), width: Math.abs(z.x - sx), height: Math.abs(ey - sy) }, [path(`M${sx},${sy}V${ey}H${z.x}`, 'none', slate, 1.5)], description));
        }
        else {
            const sx = centreOf(a), sy = a.y + a.height, ex = centreOf(z), ey = z.y;
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, ey), width: Math.abs(ex - sx), height: Math.abs(ey - sy) }, [line([sx, sy], [ex, ey], red, 1.5, '4 3')], description));
        }
    }
    // The period band above the objectives, as wide as the boxes below it (at least as wide as its text).
    const marks = [];
    const everyBox = [...boxes.values()], leftAll = Math.min(...everyBox.map(b => b.x)), topAll = Math.min(...everyBox.map(b => b.y)), bottomAll = Math.max(...everyBox.map(b => b.y + b.height));
    let rightAll = Math.max(...everyBox.map(b => b.x + b.width));
    if (result.period) {
        const text = okrPeriodText(result.period), band = { x: leftAll, y: bandTop, width: Math.max(rightAll - leftAll, graphLabelBounds(text, 0, 0, 14).width + 24), height: BAND_H };
        rightAll = Math.max(rightAll, band.x + band.width);
        marks.push(mark(owner, view, 'okr-period', band, [rounded(band, '#f1f5f9', line_, 6, 1), label(text, band.x + 12, band.y + 21, 14, ink, { 'font-weight': 600 })], text));
    }
    const caption = okrCaption(result.objectives, result.results, result.initiatives), strip = { x: leftAll, y: bottomAll + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'okr-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = result.period ? bandTop : topAll;
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...marks, ...out];
}
/**
 * ost.tree@1 (catalogue C024): one opportunity solution tree, from the outcome at the top to the opportunities beneath it, then under each opportunity its solutions, under each
 * solution its assumptions and under each assumption its tests, one row for each step down. The kinds, the checks, the tree (each node under its first allowed parent) and the
 * counts come from computeOst (the rules are in OST-RULES.md). The nodes are objects with x_ost; the links are assoc connectors from the parent to the child. The places across
 * the page come from the tree layout of the standard (rendering-layout.md, section 5: direction down, a cell as wide as the widest card, gap 24, each parent centred on its
 * children); the rows are stacked by the arithmetic of rendering-opportunity-tree.md. Every authored text is drawn and a card grows to hold it. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture. Notes stand to the right.
 */
function ostTree(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_ost')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeOst(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, owner: x.owner, source: x.source, evidence: x.evidence, status: x.status, result: x.result }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []));
    const PAD = 10, MIN_W = 232, GAP = 24, LEVEL = 48, HEAD = 16, DETAIL = 14, TAG_PAD = 6;
    const KINDS = {
        outcome: { size: 15, line: 19, minH: 56, weight: 700, stroke: '#1d4ed8', fill: '#eff6ff', width: 2.5 }, opportunity: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#6d28d9', fill: '#f5f3ff', width: 1.5 },
        solution: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#0f766e', fill: '#f0fdfa', width: 1.5 }, assumption: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#b45309', fill: '#fffbeb', width: 1.5 },
        test: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#15803d', fill: '#f0fdf4', width: 1.5 }, plain: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#64748b', fill: '#ffffff', width: 1.5 }
    };
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c', tagInk = '#4c1d95';
    const wordsOf = (text) => text.split(/\s+/).filter(Boolean);
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of wordsOf(text)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const style = KINDS[node.kind || 'plain'];
        // The details in a fixed order; an evidence word that is not customer or inferred is written out as a detail, so that no authored text is left out.
        const details = [node.owner ? ostOwnerText(node.owner) : '', node.source ? ostSourceText(node.source) : '', node.evidence && !node.mark ? ostEvidenceText(node.evidence) : '', node.status ? ostStatusText(node.status) : '', node.result ? ostResultText(node.result) : '', node.note].filter(Boolean);
        // The card is MIN_W wide, or wider when one word of its text is wider than the space inside it (a word is never split).
        const widest = Math.max(0, ...wordsOf(node.title).map(w => graphLabelBounds(w, 0, 0, style.size).width), ...details.flatMap(d => wordsOf(d).map(w => graphLabelBounds(w, 0, 0, 11).width)));
        const width = Math.max(MIN_W, Math.ceil(widest) + 2 * PAD), limit = width - 2 * PAD;
        const titleLines = wrap(node.title, limit, style.size), detailLines = details.flatMap(d => wrap(d, limit, 11)), head = node.kind ? HEAD : 0;
        const c = PAD + (head ? head + 2 : 0) + style.line * titleLines.length + (detailLines.length ? 4 + DETAIL * detailLines.length : 0) + PAD;
        return [{ node, entry, style, titleLines, detailLines, head, width, height: Math.max(style.minH, c) }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const byNode = new Map(placed.map(p => [p.node.key, p]));
    const cell = Math.max(...placed.map(p => p.width));
    // The places across the page: the tree layout of the standard over the tree links (each node under its first allowed parent), the children in the order the links are written.
    const treeLinks = [];
    for (const [, pair] of linkEnds) {
        if (!pair)
            continue;
        const a = key(pair[0]), z = key(pair[1]);
        if (byNode.get(z)?.node.parent === a && !treeLinks.some(l => l.from === a && l.to === z))
            treeLinks.push({ from: a, to: z });
    }
    const positions = graphLayout(placed.map(p => ({ id: p.node.key, bounds: { x: 0, y: 0, width: cell, height: 48 } })), treeLinks, { algorithm: 'tree', direction: 'down', gap: GAP, row_gap: 0 });
    // The rows: row r starts LEVEL under the tallest card of row r - 1; the cards of a row are aligned at the top.
    const top = frame.y + 64, rows = Math.max(...placed.map(p => p.node.depth)) + 1;
    const rowHeight = Array.from({ length: rows }, (_, r) => Math.max(0, ...placed.filter(p => p.node.depth === r).map(p => p.height)));
    const rowTop = [];
    rowHeight.forEach((h, r) => rowTop.push(r ? rowTop[r - 1] + rowHeight[r - 1] + LEVEL : top));
    const boxes = new Map();
    for (const p of placed) {
        const at = positions.get(p.node.key);
        boxes.set(p.node.key, { x: frame.x + at.x + (cell - p.width) / 2, y: rowTop[p.node.depth], width: p.width, height: p.height });
    }
    const owner = placed[0].entry;
    const centreOf = (b) => b.x + b.width / 2;
    for (const p of placed) {
        const { node, style } = p, b = boxes.get(node.key), tx = b.x + PAD;
        const prims = [rounded(b, style.fill, style.stroke, 8, style.width, node.mark === 'inferred' ? '6 4' : undefined)];
        let c = b.y + PAD;
        if (p.head) {
            prims.push(label(ostKindName(node.kind), tx, c + 11, 11, ink, { 'font-weight': 600, opacity: .75 }));
            if (node.mark) {
                const pill = { x: 0, y: c - 2, width: Math.ceil(graphLabelBounds(node.mark, 0, 0, 10).width) + 2 * TAG_PAD, height: 16 };
                pill.x = b.x + b.width - PAD - pill.width;
                prims.push(rounded(pill, '#ffffff', style.stroke, 8, 1, node.mark === 'inferred' ? '3 2' : undefined), label(node.mark, pill.x + TAG_PAD, pill.y + 12, 10, tagInk, { 'font-weight': 600 }));
            }
            c += p.head + 2;
        }
        p.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + style.size + style.line * i, style.size, ink, { 'font-weight': style.weight })); });
        c += style.line * p.titleLines.length;
        if (p.detailLines.length)
            p.detailLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + DETAIL * i, 11, ink, { opacity: .7 })));
        const kindName = node.kind ? ostKindName(node.kind) : 'Node';
        const description = `${kindName}: ${node.title}` + (node.mark ? `, ${node.mark} evidence` : '') + (node.source ? `, source ${node.source}` : '') + (node.status ? `, status ${node.status}` : '') + (node.result ? `, result ${node.result}` : '') + (node.owner ? `, owner ${node.owner}` : '') + (node.note ? ': ' + node.note : '');
        out.push(changed(p.entry, b, prims, description));
    }
    // The links: a tree link runs from the middle of the bottom of the parent down to a bar half a level under the tallest card of the parent's row, along the bar to the middle of the child, and down to the top of the child.
    // A link the rules do not allow, a second parent, or one that closes a circle (reported as DDN-OST-PARENT or DDN-OST-CYCLE) is drawn as a dashed red line from the middle of the bottom of its start to the middle of the top of its end.
    const linkOut = [];
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const description = 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record);
        const sx = centreOf(a), sy = a.y + a.height, ex = centreOf(z);
        if (byNode.get(key(pair[1]))?.node.parent === key(pair[0])) {
            const bar = rowTop[byNode.get(key(pair[0])).node.depth] + rowHeight[byNode.get(key(pair[0])).node.depth] + LEVEL / 2;
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: sy, width: Math.abs(ex - sx), height: z.y - sy }, [path(`M${sx},${sy}V${bar}H${ex}V${z.y}`, 'none', slate, 1.5)], description));
        }
        else
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, z.y), width: Math.abs(ex - sx), height: Math.abs(z.y - sy) }, [line([sx, sy], [ex, z.y], red, 1.5, '4 3')], description));
    }
    const everyBox = [...boxes.values()], leftAll = Math.min(...everyBox.map(b => b.x)), rightAll = Math.max(...everyBox.map(b => b.x + b.width)), topAll = Math.min(...everyBox.map(b => b.y)), bottomAll = Math.max(...everyBox.map(b => b.y + b.height));
    const caption = ostCaption(result.opportunities, result.solutions, result.assumptions, result.tests, result.done), strip = { x: leftAll, y: bottomAll + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'ost-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = topAll;
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...out];
}
/**
 * impact.map@1 (catalogue C025): one impact map, from the goal at the top to the actors beneath it, then under each actor its impacts (the changes in behaviour the author intends) and
 * under each impact its deliverables, one row for each step down, with the words Goal, Who, How and What in the margin. The kinds, the checks, the tree (each node under its first allowed parent) and the
 * counts come from computeImpact (the rules are in IMPACT-RULES.md). The nodes are objects with x_impact; the links are assoc connectors from the parent to the child. The places across
 * the page come from the tree layout of the standard (rendering-layout.md, section 5: direction down, a cell as wide as the widest card, gap 24, each parent centred on its
 * children); the rows are stacked by the arithmetic of rendering-impact-map.md. Every authored text is drawn and a card grows to hold it. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture. Notes stand to the right.
 */
function impactMap(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_impact')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeImpact(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, owner: x.owner, measure: x.measure, status: x.status, evidence: x.evidence }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []));
    const PAD = 10, MIN_W = 232, GAP = 24, LEVEL = 48, HEAD = 16, DETAIL = 14, MARGIN = 56;
    const KINDS = {
        goal: { size: 15, line: 19, minH: 56, weight: 700, stroke: '#1d4ed8', fill: '#eff6ff', width: 2.5 }, actor: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#6d28d9', fill: '#f5f3ff', width: 1.5 },
        impact: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#0f766e', fill: '#f0fdfa', width: 1.5 }, deliverable: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#b45309', fill: '#fffbeb', width: 1.5 },
        plain: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#64748b', fill: '#ffffff', width: 1.5 }
    };
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c';
    const wordsOf = (text) => text.split(/\s+/).filter(Boolean);
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of wordsOf(text)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const style = KINDS[node.kind || 'plain'];
        // The details in a fixed order: every authored text is drawn, so that none is left out.
        const details = [node.owner ? impactOwnerText(node.owner) : '', node.measure ? impactMeasureText(node.measure) : '', node.status ? impactStatusText(node.status) : '', node.evidence ? impactEvidenceText(node.evidence) : '', node.note].filter(Boolean);
        // The card is MIN_W wide, or wider when one word of its text is wider than the space inside it (a word is never split).
        const widest = Math.max(0, ...wordsOf(node.title).map(w => graphLabelBounds(w, 0, 0, style.size).width), ...details.flatMap(d => wordsOf(d).map(w => graphLabelBounds(w, 0, 0, 11).width)));
        const width = Math.max(MIN_W, Math.ceil(widest) + 2 * PAD), limit = width - 2 * PAD;
        const titleLines = wrap(node.title, limit, style.size), detailLines = details.flatMap(d => wrap(d, limit, 11)), head = node.kind ? HEAD : 0;
        const c = PAD + (head ? head + 2 : 0) + style.line * titleLines.length + (detailLines.length ? 4 + DETAIL * detailLines.length : 0) + PAD;
        return [{ node, entry, style, titleLines, detailLines, head, width, height: Math.max(style.minH, c) }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const byNode = new Map(placed.map(p => [p.node.key, p]));
    const cell = Math.max(...placed.map(p => p.width));
    // The places across the page: the tree layout of the standard over the tree links (each node under its first allowed parent), the children in the order the links are written.
    const treeLinks = [];
    for (const [, pair] of linkEnds) {
        if (!pair)
            continue;
        const a = key(pair[0]), z = key(pair[1]);
        if (byNode.get(z)?.node.parent === a && !treeLinks.some(l => l.from === a && l.to === z))
            treeLinks.push({ from: a, to: z });
    }
    const positions = graphLayout(placed.map(p => ({ id: p.node.key, bounds: { x: 0, y: 0, width: cell, height: 48 } })), treeLinks, { algorithm: 'tree', direction: 'down', gap: GAP, row_gap: 0 });
    // The rows: row r starts LEVEL under the tallest card of row r - 1; the cards of a row are aligned at the top.
    const top = frame.y + 64, rows = Math.max(...placed.map(p => p.node.depth)) + 1;
    const rowHeight = Array.from({ length: rows }, (_, r) => Math.max(0, ...placed.filter(p => p.node.depth === r).map(p => p.height)));
    const rowTop = [];
    rowHeight.forEach((h, r) => rowTop.push(r ? rowTop[r - 1] + rowHeight[r - 1] + LEVEL : top));
    const boxes = new Map();
    for (const p of placed) {
        const at = positions.get(p.node.key);
        boxes.set(p.node.key, { x: frame.x + MARGIN + at.x + (cell - p.width) / 2, y: rowTop[p.node.depth], width: p.width, height: p.height });
    }
    const owner = placed[0].entry;
    const centreOf = (b) => b.x + b.width / 2;
    for (const p of placed) {
        const { node, style } = p, b = boxes.get(node.key), tx = b.x + PAD;
        const prims = [rounded(b, style.fill, style.stroke, 8, style.width, undefined)];
        let c = b.y + PAD;
        if (p.head) {
            prims.push(label(impactKindName(node.kind), tx, c + 11, 11, ink, { 'font-weight': 600, opacity: .75 }));
            c += p.head + 2;
        }
        p.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + style.size + style.line * i, style.size, ink, { 'font-weight': style.weight })); });
        c += style.line * p.titleLines.length;
        if (p.detailLines.length)
            p.detailLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + DETAIL * i, 11, ink, { opacity: .7 })));
        const kindName = node.kind ? impactKindName(node.kind) : 'Node';
        const description = `${kindName}: ${node.title}` + (node.measure ? `, measure ${node.measure}` : '') + (node.status ? `, status ${node.status}` : '') + (node.evidence ? `, evidence ${node.evidence}` : '') + (node.owner ? `, owner ${node.owner}` : '') + (node.note ? ': ' + node.note : '');
        out.push(changed(p.entry, b, prims, description));
    }
    // The links: a tree link runs from the middle of the bottom of the parent down to a bar half a level under the tallest card of the parent's row, along the bar to the middle of the child, and down to the top of the child.
    // A link the rules do not allow, a second parent, or one that closes a circle (reported as DDN-OST-PARENT or DDN-OST-CYCLE) is drawn as a dashed red line from the middle of the bottom of its start to the middle of the top of its end.
    const linkOut = [];
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const description = 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record);
        const sx = centreOf(a), sy = a.y + a.height, ex = centreOf(z);
        if (byNode.get(key(pair[1]))?.node.parent === key(pair[0])) {
            const bar = rowTop[byNode.get(key(pair[0])).node.depth] + rowHeight[byNode.get(key(pair[0])).node.depth] + LEVEL / 2;
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: sy, width: Math.abs(ex - sx), height: z.y - sy }, [path(`M${sx},${sy}V${bar}H${ex}V${z.y}`, 'none', slate, 1.5)], description));
        }
        else
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, z.y), width: Math.abs(ex - sx), height: Math.abs(z.y - sy) }, [line([sx, sy], [ex, z.y], red, 1.5, '4 3')], description));
    }
    const everyBox = [...boxes.values()], leftAll = Math.min(...everyBox.map(b => b.x)), rightAll = Math.max(...everyBox.map(b => b.x + b.width)), topAll = Math.min(...everyBox.map(b => b.y)), bottomAll = Math.max(...everyBox.map(b => b.y + b.height));
    const caption = impactCaption(result.actors, result.impacts, result.deliverables, result.shipped), strip = { x: leftAll, y: bottomAll + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'impact-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // The words in the margin, one for each row, level with the top of the row.
    const rowsDrawn = Math.max(...placed.map(p => p.node.depth)) + 1, marginBox = { x: frame.x, y: topAll, width: MARGIN - 8, height: bottomAll - topAll };
    out.push(mark(owner, view, 'impact-levels', marginBox, IMPACT_LEVELS.slice(0, rowsDrawn).map((w, r) => label(w, frame.x, rowTop[r] + PAD + 12, 12, slate, { 'font-weight': 700 })), IMPACT_LEVELS.slice(0, rowsDrawn).join(', ')));
    let noteY = topAll;
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...out];
}
/**
 * exp.record@1 (catalogue C028): one experiment record, a tree for each hypothesis: the hypothesis at the top, under it its experiments, and under each experiment its success criteria and
 * its observations, one row for each step down. A decision is a badge on the hypothesis card, with its reason beneath. The kinds, the checks, the trees (each node under its first allowed parent) and the
 * counts come from computeExp (the rules are in EXP-RULES.md). The nodes are objects with x_exp; the links are assoc connectors from the parent to the child. The places across
 * the page come from the tree layout of the standard (rendering-layout.md, section 5: direction down, a cell as wide as the widest card, gap 24, each parent centred on its
 * children); the rows are stacked by the arithmetic of rendering-experiment.md. Every authored text is drawn and a card grows to hold it. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture. Nothing here decides a hypothesis or says whether a criterion was met. Notes stand to the right.
 */
function expRecord(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_exp')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeExp(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, owner: x.owner, decision: x.decision, reason: x.reason, status: x.status, method: x.method, date: x.date, source: x.source }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []));
    const PAD = 10, MIN_W = 232, GAP = 24, LEVEL = 48, HEAD = 16, DETAIL = 14, BADGE_PAD = 6, BADGE_LINE = 14;
    const KINDS = {
        hypothesis: { size: 15, line: 19, minH: 56, weight: 700, stroke: '#1d4ed8', fill: '#eff6ff', width: 2.5 }, experiment: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#6d28d9', fill: '#f5f3ff', width: 1.5 },
        criterion: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#0f766e', fill: '#f0fdfa', width: 1.5 }, observation: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#b45309', fill: '#fffbeb', width: 1.5 },
        plain: { size: 14, line: 18, minH: 52, weight: 600, stroke: '#64748b', fill: '#ffffff', width: 1.5 }
    };
    const BADGES = { accept: { fill: '#dcfce7', stroke: '#15803d' }, reject: { fill: '#fee2e2', stroke: '#b91c1c' }, inconclusive: { fill: '#f1f5f9', stroke: '#64748b' } };
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c';
    const wordsOf = (text) => text.split(/\s+/).filter(Boolean);
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of wordsOf(text)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const placed = result.nodes.flatMap(node => {
        const entry = byKey.get(node.key);
        if (!entry)
            return [];
        const style = KINDS[node.kind || 'plain'];
        // The details in a fixed order: every authored text is drawn, so that none is left out. The decision is a badge, drawn between the title and the details.
        const details = [node.owner ? expOwnerText(node.owner) : '', node.method ? expMethodText(node.method) : '', node.status ? expStatusText(node.status) : '', node.date ? expDateText(node.date) : '', node.source ? expSourceText(node.source) : '', node.reason ? expReasonText(node.reason) : '', node.note].filter(Boolean);
        const badgeText = node.decision ? expDecisionText(node.decision) : '';
        // The card is MIN_W wide, or wider when one word of its text is wider than the space inside it (a word is never split).
        const widest = Math.max(0, ...wordsOf(node.title).map(w => graphLabelBounds(w, 0, 0, style.size).width), ...details.flatMap(d => wordsOf(d).map(w => graphLabelBounds(w, 0, 0, 11).width)), ...wordsOf(badgeText).map(w => graphLabelBounds(w, 0, 0, 11).width + 2 * BADGE_PAD));
        const width = Math.max(MIN_W, Math.ceil(widest) + 2 * PAD), limit = width - 2 * PAD;
        const titleLines = wrap(node.title, limit, style.size), detailLines = details.flatMap(d => wrap(d, limit, 11)), head = node.kind ? HEAD : 0;
        const badgeLines = badgeText ? wrap(badgeText, limit - 2 * BADGE_PAD, 11) : [];
        const c = PAD + (head ? head + 2 : 0) + style.line * titleLines.length + (badgeLines.length ? 4 + 2 * BADGE_PAD + BADGE_LINE * badgeLines.length : 0) + (detailLines.length ? 4 + DETAIL * detailLines.length : 0) + PAD;
        return [{ node, entry, style, titleLines, badgeLines, detailLines, head, width, height: Math.max(style.minH, c) }];
    });
    const out = [];
    if (!placed.length) {
        for (const e of edges)
            out.push(e);
        return [...out, ...notesIn];
    }
    const byNode = new Map(placed.map(p => [p.node.key, p]));
    const cell = Math.max(...placed.map(p => p.width));
    // The places across the page: the tree layout of the standard over the tree links (each node under its first allowed parent), the children in the order the links are written.
    const treeLinks = [];
    for (const [, pair] of linkEnds) {
        if (!pair)
            continue;
        const a = key(pair[0]), z = key(pair[1]);
        if (byNode.get(z)?.node.parent === a && !treeLinks.some(l => l.from === a && l.to === z))
            treeLinks.push({ from: a, to: z });
    }
    const positions = graphLayout(placed.map(p => ({ id: p.node.key, bounds: { x: 0, y: 0, width: cell, height: 48 } })), treeLinks, { algorithm: 'tree', direction: 'down', gap: GAP, row_gap: 0 });
    // The rows: row r starts LEVEL under the tallest card of row r - 1; the cards of a row are aligned at the top.
    const top = frame.y + 64, rows = Math.max(...placed.map(p => p.node.depth)) + 1;
    const rowHeight = Array.from({ length: rows }, (_, r) => Math.max(0, ...placed.filter(p => p.node.depth === r).map(p => p.height)));
    const rowTop = [];
    rowHeight.forEach((h, r) => rowTop.push(r ? rowTop[r - 1] + rowHeight[r - 1] + LEVEL : top));
    const boxes = new Map();
    for (const p of placed) {
        const at = positions.get(p.node.key);
        boxes.set(p.node.key, { x: frame.x + at.x + (cell - p.width) / 2, y: rowTop[p.node.depth], width: p.width, height: p.height });
    }
    const owner = placed[0].entry;
    const centreOf = (b) => b.x + b.width / 2;
    for (const p of placed) {
        const { node, style } = p, b = boxes.get(node.key), tx = b.x + PAD;
        const prims = [rounded(b, style.fill, style.stroke, 8, style.width, undefined)];
        let c = b.y + PAD;
        if (p.head) {
            prims.push(label(expKindName(node.kind), tx, c + 11, 11, ink, { 'font-weight': 600, opacity: .75 }));
            c += p.head + 2;
        }
        p.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + style.size + style.line * i, style.size, ink, { 'font-weight': style.weight })); });
        c += style.line * p.titleLines.length;
        if (p.badgeLines.length) {
            const colours = BADGES[node.decision] ?? { fill: '#ffffff', stroke: '#64748b' }, badge = { x: tx, y: c + 4, width: Math.min(b.width - 2 * PAD, Math.ceil(Math.max(...p.badgeLines.map(l => graphLabelBounds(l, 0, 0, 11).width))) + 2 * BADGE_PAD), height: 2 * BADGE_PAD + BADGE_LINE * p.badgeLines.length };
            prims.push(rounded(badge, colours.fill, colours.stroke, 6, 1, undefined));
            p.badgeLines.forEach((l, i) => prims.push(label(l, badge.x + BADGE_PAD, badge.y + BADGE_PAD + 11 + BADGE_LINE * i, 11, ink, { 'font-weight': 700 })));
            c += 4 + badge.height;
        }
        if (p.detailLines.length)
            p.detailLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + 11 + DETAIL * i, 11, ink, { opacity: .7 })));
        const kindName = node.kind ? expKindName(node.kind) : 'Node';
        const description = `${kindName}: ${node.title}` + (node.decision ? `, decision ${node.decision}` : '') + (node.reason ? `, reason ${node.reason}` : '') + (node.status ? `, status ${node.status}` : '') + (node.method ? `, method ${node.method}` : '') + (node.date ? `, date ${node.date}` : '') + (node.source ? `, source ${node.source}` : '') + (node.owner ? `, owner ${node.owner}` : '') + (node.note ? ': ' + node.note : '');
        out.push(changed(p.entry, b, prims, description));
    }
    // The links: a tree link runs from the middle of the bottom of the parent down to a bar half a level under the tallest card of the parent's row, along the bar to the middle of the child, and down to the top of the child.
    // A link the rules do not allow, a second parent, or one that closes a circle (reported as DDN-EXP-PARENT or DDN-EXP-CYCLE) is drawn as a dashed red line from the middle of the bottom of its start to the middle of the top of its end.
    const linkOut = [];
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const description = 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record);
        const sx = centreOf(a), sy = a.y + a.height, ex = centreOf(z);
        if (byNode.get(key(pair[1]))?.node.parent === key(pair[0])) {
            const bar = rowTop[byNode.get(key(pair[0])).node.depth] + rowHeight[byNode.get(key(pair[0])).node.depth] + LEVEL / 2;
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: sy, width: Math.abs(ex - sx), height: z.y - sy }, [path(`M${sx},${sy}V${bar}H${ex}V${z.y}`, 'none', slate, 1.5)], description));
        }
        else
            linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, z.y), width: Math.abs(ex - sx), height: Math.abs(z.y - sy) }, [line([sx, sy], [ex, z.y], red, 1.5, '4 3')], description));
    }
    const everyBox = [...boxes.values()], leftAll = Math.min(...everyBox.map(b => b.x)), rightAll = Math.max(...everyBox.map(b => b.x + b.width)), topAll = Math.min(...everyBox.map(b => b.y)), bottomAll = Math.max(...everyBox.map(b => b.y + b.height));
    const caption = expCaption(result.hypotheses, result.experiments, result.criteria, result.observations), strip = { x: leftAll, y: bottomAll + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'exp-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = topAll;
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...linkOut, ...out];
}
/**
 * backlog.list@1 (catalogues C040 and C041): one product backlog, a header band with the product goal (and the sprint goal), then the items in the order
 * written, drawn as numbered rows. Items with the same sprint name are drawn together under a heading with that name, the sprints in the order their names
 * first appear, followed by the items with no sprint under "Backlog"; rank numbers are the written positions. The groups, ranks and checks come from
 * computeBacklog (the rules are in BACKLOG-RULES.md); every other number is a fixed constant or the label estimate (graphLabelBounds), so each program can
 * compute the same picture: the formulas are in rendering-backlog.md. Notes stand to the right.
 */
function backlogList(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const itemsIn = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_backlog')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(itemsIn.map(n => [key(n), n]));
    const result = computeBacklog(itemsIn.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), size: x.size, ready: x.ready, sprint: x.sprint, note: x.note, evidence: x.evidence, owner: x.owner }; }), options.product_goal, options.sprint_goal);
    const W = 720, PAD = 10, TX = 44, TL = 360, HEAD = 28, ROW_GAP = 6, GROUP_GAP = 20, MIN_ROW = 40, BADGE_H = 20, BADGE_MAX = 240, BADGE_MIN = 32, MARK_X = 26, HEAD_LIMIT = 580;
    const ink = '#1e293b', rule = '#cbd5e1', slate = '#64748b', line_ = '#94a3b8', green = '#15803d', blue = '#1d4ed8', pale = '#f1f5f9', paleBlue = '#eff6ff';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const left = frame.x + 20, top = frame.y + 64;
    const out = [];
    const owner = itemsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    // The header band: the product goal, then the sprint goal when there is one.
    const goalLines = wrap(result.productGoal || 'No product goal written', W - 2 * PAD, 15), sprintLines = result.sprintGoal ? wrap(result.sprintGoal, W - 2 * PAD, 14) : [];
    const headerHeight = PAD + 15 + 19 * goalLines.length + (sprintLines.length ? 6 + 15 + 18 * sprintLines.length : 0) + PAD;
    const header = { x: left, y: top, width: W, height: headerHeight };
    const headPrims = [rounded(header, paleBlue, blue, 8, 1.5, result.productGoal ? undefined : '4 3'), label('Product goal', left + PAD, top + PAD + 11, 11, ink, { 'font-weight': 600, opacity: .7 })];
    let c = top + PAD + 15;
    goalLines.forEach((l, i) => headPrims.push(label(l, left + PAD, c + 15 + 19 * i, 15, ink, { 'font-weight': result.productGoal ? 700 : 400, ...(result.productGoal ? {} : { opacity: .7 }) })));
    c += 19 * goalLines.length;
    if (sprintLines.length) {
        c += 6;
        headPrims.push(label('Sprint goal', left + PAD, c + 11, 11, ink, { 'font-weight': 600, opacity: .7 }));
        c += 15;
        sprintLines.forEach((l, i) => headPrims.push(label(l, left + PAD, c + 14 + 18 * i, 14, ink, { 'font-weight': 600 })));
    }
    out.push(mark(owner, view, 'backlog-header', header, headPrims, 'Product goal: ' + (result.productGoal || 'none written') + (result.sprintGoal ? '. Sprint goal: ' + result.sprintGoal : '')));
    let y = top + headerHeight + GROUP_GAP;
    if (!result.items.length) {
        const b = { x: left, y, width: W, height: MIN_ROW };
        out.push(mark(owner, view, 'backlog-none', b, [rounded(b, 'none', line_, 6, 1, '4 3'), label('No items written', left + W / 2, y + 25, 13, ink, { 'text-anchor': 'middle', opacity: .7 })], 'No items written'));
        y += MIN_ROW;
    }
    result.groups.forEach((group, index) => {
        const nameLines = wrap(group.heading, HEAD_LIMIT, 13), headHeight = HEAD + 17 * (nameLines.length - 1), head = { x: left, y, width: W, height: headHeight };
        const count = backlogCount(group.items.length);
        out.push(mark(owner, view, 'backlog-group-' + (index + 1), head, [box(head, pale, rule, 1), ...nameLines.map((l, i) => label(l, left + PAD, y + 19 + 17 * i, 13, ink, { 'font-weight': 600 })), label(count, left + W - PAD, y + 19, 12, ink, { 'text-anchor': 'end', opacity: .8 })], `${group.heading}: ${count}`));
        y += headHeight + ROW_GAP;
        for (const item of group.items) {
            const entry = byKey.get(item.key);
            if (!entry)
                continue;
            const titleLines = wrap(titleOf(entry.definition.record), TL, 14);
            const small = [...item.owner ? wrap('Owner: ' + item.owner, TL, 11) : [], ...item.note ? wrap(item.note, TL, 11) : [], ...item.evidence ? wrap('Evidence: ' + item.evidence, TL, 11) : []];
            const height = Math.max(MIN_ROW, PAD + 18 * titleLines.length + (small.length ? 4 + 14 * small.length : 0) + PAD), b = { x: left, y, width: W, height };
            const prims = [rounded(b, '#ffffff', line_, 6, 1), label(String(item.rank), left + 22, y + 24, 13, ink, { 'text-anchor': 'middle', 'font-weight': 700 })];
            titleLines.forEach((l, i) => { if (l)
                prims.push(label(l, left + TX, y + PAD + 14 + 18 * i, 14, ink, { 'font-weight': 600 })); });
            small.forEach((l, i) => prims.push(label(l, left + TX, y + PAD + 18 * titleLines.length + 4 + 11 + 14 * i, 11, ink, { opacity: .7 })));
            if (item.size) {
                let shown = item.size;
                while (shown.length > 1 && graphLabelBounds(shown, 0, 0, 12).width > BADGE_MAX)
                    shown = shown.slice(0, -2) + '…';
                const bw = Math.max(BADGE_MIN, graphLabelBounds(shown, 0, 0, 12).width), bx = left + W - 46 - bw, badge = { x: bx, y: y + PAD, width: bw, height: BADGE_H };
                prims.push(rounded(badge, pale, line_, 10, 1), label(shown, bx + bw / 2, y + PAD + 14, 12, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
            }
            const mx = left + W - MARK_X, my = y + 20;
            if (item.ready === 'yes')
                prims.push(path(`M${mx - 6},${my}L${mx - 2},${my + 4}L${mx + 6},${my - 5}`, 'none', green, 2));
            else if (item.ready === 'no')
                prims.push(oval({ x: mx - 8, y: my - 8, width: 16, height: 16 }, 'none', slate, 2));
            const description = `Item ${item.rank}: ${titleOf(entry.definition.record)}` + (item.size ? `, size ${item.size}` : '') + (item.ready === 'yes' ? ', ready' : item.ready === 'no' ? ', not ready' : '') + (item.owner ? `, owner ${item.owner}` : '') + (item.note ? ': ' + item.note : '');
            out.push(changed(entry, b, prims, description));
            y += height + ROW_GAP;
        }
        y += GROUP_GAP - ROW_GAP;
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + W + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * daily.board@1 (catalogue C042): one daily progress inspection, a header band with the sprint goal (and the day as written), then three columns left to
 * right, "Work in progress", "Impediments" and "Updates", each listing its entries in the order written as cards. An entry with no valid kind stands in a
 * fourth column, "Unsorted". An impediment card shows an open or resolved mark; a link from an impediment to a work item is a plain line between the two
 * cards. The columns, the counts and the checks come from computeDaily (the rules are in DAILY-RULES.md); every other number is a fixed constant or the
 * label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in rendering-daily.md. Notes stand to the right.
 */
function dailyBoard(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_daily')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeDaily(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, state: x.state, owner: x.owner, note: x.note, raised: x.raised, status: x.status }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []), options.sprint_goal, options.day);
    const COL_W = 240, GAP = 24, PAD = 10, CPAD = 8, HEAD = 32, CARD_GAP = 8, MIN_CARD = 44, MARK_W = 22, EMPTY = 40, DAY_MAX = 300, BAND_GAP = 20, CARD_W = COL_W - 2 * CPAD;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c', green = '#15803d', blue = '#1d4ed8', pale = '#f8fafc', rule = '#cbd5e1', paleBlue = '#eff6ff';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const left = frame.x + 20, top = frame.y + 64, W = 3 * COL_W + 2 * GAP;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    // The header band: the sprint goal, with the day at the right of the first line.
    const goalLines = wrap(result.sprintGoal || 'No sprint goal written', W - 2 * PAD, 15);
    const headerHeight = PAD + 15 + 19 * goalLines.length + PAD, header = { x: left, y: top, width: W, height: headerHeight };
    const headPrims = [rounded(header, paleBlue, blue, 8, 1.5, result.sprintGoal ? undefined : '4 3'), label('Sprint goal', left + PAD, top + PAD + 11, 11, ink, { 'font-weight': 600, opacity: .7 })];
    if (result.day) {
        let shown = result.day;
        while (shown.length > 1 && graphLabelBounds(shown, 0, 0, 13).width > DAY_MAX)
            shown = shown.slice(0, -2) + '…';
        headPrims.push(label(shown, left + W - PAD, top + PAD + 12, 13, ink, { 'text-anchor': 'end', 'font-weight': 700 }));
    }
    goalLines.forEach((l, i) => headPrims.push(label(l, left + PAD, top + PAD + 15 + 15 + 19 * i, 15, ink, { 'font-weight': result.sprintGoal ? 700 : 400, ...(result.sprintGoal ? {} : { opacity: .7 }) })));
    out.push(mark(owner, view, 'daily-header', header, headPrims, 'Sprint goal: ' + (result.sprintGoal || 'none written') + (result.day ? '. ' + result.day : '')));
    const cardsOf = (list) => list.flatMap(entry => {
        const node = byKey.get(entry.key);
        if (!node)
            return [];
        const titleLines = wrap(entry.title, CARD_W - 2 * PAD - (entry.kind === 'impediment' ? MARK_W : 0), 14), limit = CARD_W - 2 * PAD;
        const statusWord = entry.status === 'open' ? 'Open' : entry.status === 'resolved' ? 'Resolved' : '';
        const lines = [...entry.kind === 'work' && entry.state ? ['State: ' + entry.state] : [], ...entry.kind === 'impediment' ? [[statusWord, entry.raised ? (statusWord ? 'raised ' : 'Raised ') + entry.raised : ''].filter(Boolean).join(', ')].filter(Boolean) : [],
            ...entry.owner ? ['Owner: ' + entry.owner] : [], ...entry.note ? [entry.note] : []];
        const small = lines.flatMap(l => wrap(l, limit, 11));
        return [{ entry, node, titleLines, small, height: Math.max(MIN_CARD, PAD + 18 * titleLines.length + (small.length ? 4 + 14 * small.length : 0) + PAD) }];
    });
    const columns = result.columns.map(c => ({ column: c, cards: cardsOf(c.entries) }));
    const body = (cards) => cards.length ? cards.reduce((n, c) => n + c.height + CARD_GAP, 0) : EMPTY;
    const columnHeight = HEAD + CARD_GAP + Math.max(...columns.map(c => body(c.cards))), colTop = top + headerHeight + BAND_GAP;
    const boxes = new Map(), cardOut = [], columnOut = [];
    columns.forEach(({ column, cards }, index) => {
        const x = left + index * (COL_W + GAP), b = { x, y: colTop, width: COL_W, height: columnHeight }, count = dailyCount(column.entries.length);
        const prims = [rounded(b, pale, rule, 8, 1, column.kind ? undefined : '4 3'), label(column.heading, x + PAD, colTop + 21, 13, ink, { 'font-weight': 600 }), label(count, x + COL_W - PAD, colTop + 21, 12, ink, { 'text-anchor': 'end', opacity: .8 })];
        if (!cards.length)
            prims.push(label('No entries written', x + COL_W / 2, colTop + HEAD + CARD_GAP + 25, 12, ink, { 'text-anchor': 'middle', opacity: .7 }));
        columnOut.push(mark(owner, view, 'daily-column-' + (index + 1), b, prims, `${column.heading}: ${count}`));
        let y = colTop + HEAD + CARD_GAP;
        for (const card of cards) {
            const { entry } = card, cb = { x: x + CPAD, y, width: CARD_W, height: card.height };
            boxes.set(entry.key, cb);
            const resolved = entry.kind === 'impediment' && entry.status === 'resolved';
            const fill = entry.kind === 'impediment' ? (resolved ? '#f0fdf4' : '#fef2f2') : entry.kind === 'update' ? paleBlue : '#ffffff';
            const stroke = entry.kind === 'impediment' ? (resolved ? green : red) : entry.kind === 'update' ? blue : line_;
            const cp = [rounded(cb, fill, stroke, 6, 1.5, entry.kind ? undefined : '4 3')];
            if (entry.kind === 'impediment' && entry.status) {
                const mx = cb.x + CARD_W - PAD - 6, my = y + PAD + 8;
                cp.push(entry.status === 'open' ? oval({ x: mx - 6, y: my - 6, width: 12, height: 12 }, red, red, 1.5) : path(`M${mx - 6},${my}L${mx - 2},${my + 4}L${mx + 6},${my - 5}`, 'none', green, 2));
            }
            card.titleLines.forEach((l, i) => { if (l)
                cp.push(label(l, cb.x + PAD, y + PAD + 14 + 18 * i, 14, ink, { 'font-weight': 600 })); });
            card.small.forEach((l, i) => cp.push(label(l, cb.x + PAD, y + PAD + 18 * card.titleLines.length + 4 + 11 + 14 * i, 11, ink, { opacity: .7 })));
            const kindWord = entry.kind === 'work' ? 'Work item' : entry.kind === 'impediment' ? 'Impediment' : entry.kind === 'update' ? 'Update' : 'Entry with no valid kind';
            cardOut.push(changed(card.node, cb, cp, `${kindWord}: ${entry.title}` + (entry.state ? ', ' + entry.state : '') + (entry.status ? ', ' + entry.status : '') + (entry.owner ? ', owner ' + entry.owner : '') + (entry.note ? ': ' + entry.note : '')));
            y += card.height + CARD_GAP;
        }
    });
    // The links: a plain line between the facing edges of the two cards (the left edge of the start to the right edge of the end when the start is further right; the right edge of the start to the left edge of the end when it is further left; the two centres when they stand in one column). A link the rules do not allow (DDN-DAILY-LINK) is drawn dashed and red.
    const linkOut = [];
    const kindOfKey = new Map(result.entries.map(e => [e.key, e.kind]));
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const allowed = kindOfKey.get(key(pair[0])) === 'impediment' && kindOfKey.get(key(pair[1])) === 'work';
        const sx = a.x > z.x ? a.x : a.x < z.x ? a.x + a.width : a.x + a.width / 2, ex = a.x > z.x ? z.x + z.width : a.x < z.x ? z.x : z.x + z.width / 2;
        const sy = a.y + a.height / 2, ey = z.y + z.height / 2;
        linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, ey), width: Math.abs(ex - sx), height: Math.abs(ey - sy) }, [line([sx, sy], [ex, ey], allowed ? slate : red, 1.5, allowed ? undefined : '4 3')], 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record)));
    }
    // The caption under the columns.
    const caption = dailyCaption(result.work, result.impediments, result.open, result.updates), strip = { x: left, y: colTop + columnHeight + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'daily-summary', strip, [rounded(strip, pale, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const rightAll = left + columns.length * COL_W + (columns.length - 1) * GAP;
    let noteY = top;
    const noteOut = [];
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...columnOut, ...linkOut, ...cardOut, captionOut, ...noteOut];
}
/**
 * review.sheet@1 (catalogue C043): one sprint review sheet, a header band with the sprint goal (and the sprint label as written), then four columns left to
 * right, "Evidence", "Outcomes", "Feedback" and "Proposed backlog changes", each listing its entries in the order written as cards. An entry with no valid
 * kind stands in a fifth column, "Unsorted". A change card shows its status as written; a link from evidence to an outcome or from feedback to a change is a
 * plain line between the two cards. The columns, the counts and the checks come from computeReview (the rules are in REVIEW-RULES.md); every other number is
 * a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in rendering-review.md. Notes
 * stand to the right.
 */
function reviewSheet(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_review')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeReview(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, source: x.source, status: x.status }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []), options.sprint_goal, options.sprint);
    const COL_W = 224, GAP = 24, PAD = 10, CPAD = 8, HEAD = 46, CARD_GAP = 8, MIN_CARD = 44, EMPTY = 40, SPRINT_MAX = 300, BAND_GAP = 20, CARD_W = COL_W - 2 * CPAD;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c', green = '#15803d', blue = '#1d4ed8', amber = '#b45309', violet = '#7e22ce', pale = '#f8fafc', rule = '#cbd5e1', paleBlue = '#eff6ff';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const left = frame.x + 20, top = frame.y + 64, W = 4 * COL_W + 3 * GAP;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    // The header band: the sprint goal, with the sprint label at the right of the first line. The band is as wide as the four columns.
    const goalLines = wrap(result.sprintGoal || 'No sprint goal written', W - 2 * PAD, 15);
    const headerHeight = PAD + 15 + 19 * goalLines.length + PAD, header = { x: left, y: top, width: W, height: headerHeight };
    const headPrims = [rounded(header, paleBlue, blue, 8, 1.5, result.sprintGoal ? undefined : '4 3'), label('Sprint goal', left + PAD, top + PAD + 11, 11, ink, { 'font-weight': 600, opacity: .7 })];
    if (result.sprint) {
        let shown = result.sprint;
        while (shown.length > 1 && graphLabelBounds(shown, 0, 0, 13).width > SPRINT_MAX)
            shown = shown.slice(0, -2) + '…';
        headPrims.push(label(shown, left + W - PAD, top + PAD + 12, 13, ink, { 'text-anchor': 'end', 'font-weight': 700 }));
    }
    goalLines.forEach((l, i) => headPrims.push(label(l, left + PAD, top + PAD + 15 + 15 + 19 * i, 15, ink, { 'font-weight': result.sprintGoal ? 700 : 400, ...(result.sprintGoal ? {} : { opacity: .7 }) })));
    out.push(mark(owner, view, 'review-header', header, headPrims, 'Sprint goal: ' + (result.sprintGoal || 'none written') + (result.sprint ? '. ' + result.sprint : '')));
    const cardsOf = (list) => list.flatMap(entry => {
        const node = byKey.get(entry.key);
        if (!node)
            return [];
        const titleLines = wrap(entry.title, CARD_W - 2 * PAD, 14), limit = CARD_W - 2 * PAD;
        const lines = [...entry.source ? ['Source: ' + entry.source] : [], ...entry.status ? ['Status: ' + entry.status] : [], ...entry.note ? [entry.note] : []];
        const small = lines.flatMap(l => wrap(l, limit, 11));
        return [{ entry, node, titleLines, small, height: Math.max(MIN_CARD, PAD + 18 * titleLines.length + (small.length ? 4 + 14 * small.length : 0) + PAD) }];
    });
    const columns = result.columns.map(c => ({ column: c, cards: cardsOf(c.entries) }));
    const body = (cards) => cards.length ? cards.reduce((n, c) => n + c.height + CARD_GAP, 0) : EMPTY;
    const columnHeight = HEAD + CARD_GAP + Math.max(...columns.map(c => body(c.cards))), colTop = top + headerHeight + BAND_GAP;
    const boxes = new Map(), cardOut = [], columnOut = [];
    columns.forEach(({ column, cards }, index) => {
        const x = left + index * (COL_W + GAP), b = { x, y: colTop, width: COL_W, height: columnHeight }, count = reviewCount(column.entries.length);
        const prims = [rounded(b, pale, rule, 8, 1, column.kind ? undefined : '4 3'), label(column.heading, x + PAD, colTop + 21, 13, ink, { 'font-weight': 600 }), label(count, x + PAD, colTop + 39, 12, ink, { opacity: .8 })];
        if (!cards.length)
            prims.push(label('No entries written', x + COL_W / 2, colTop + HEAD + CARD_GAP + 25, 12, ink, { 'text-anchor': 'middle', opacity: .7 }));
        columnOut.push(mark(owner, view, 'review-column-' + (index + 1), b, prims, `${column.heading}: ${count}`));
        let y = colTop + HEAD + CARD_GAP;
        for (const card of cards) {
            const { entry } = card, cb = { x: x + CPAD, y, width: CARD_W, height: card.height };
            boxes.set(entry.key, cb);
            const fill = entry.kind === 'outcome' ? paleBlue : entry.kind === 'feedback' ? '#fffbeb' : entry.kind === 'change' ? (entry.status === 'accepted' ? '#f0fdf4' : entry.status === 'declined' ? pale : '#faf5ff') : '#ffffff';
            const stroke = entry.kind === 'outcome' ? blue : entry.kind === 'feedback' ? amber : entry.kind === 'change' ? (entry.status === 'accepted' ? green : entry.status === 'declined' ? slate : violet) : line_;
            const cp = [rounded(cb, fill, stroke, 6, 1.5, entry.kind ? undefined : '4 3')];
            card.titleLines.forEach((l, i) => { if (l)
                cp.push(label(l, cb.x + PAD, y + PAD + 14 + 18 * i, 14, ink, { 'font-weight': 600 })); });
            card.small.forEach((l, i) => cp.push(label(l, cb.x + PAD, y + PAD + 18 * card.titleLines.length + 4 + 11 + 14 * i, 11, ink, { opacity: .7 })));
            const kindWord = entry.kind === 'evidence' ? 'Evidence' : entry.kind === 'outcome' ? 'Outcome' : entry.kind === 'feedback' ? 'Feedback' : entry.kind === 'change' ? 'Proposed backlog change' : 'Entry with no valid kind';
            cardOut.push(changed(card.node, cb, cp, `${kindWord}: ${entry.title}` + (entry.source ? ', source ' + entry.source : '') + (entry.status ? ', ' + entry.status : '') + (entry.note ? ': ' + entry.note : '')));
            y += card.height + CARD_GAP;
        }
    });
    // The links: a plain line between the facing edges of the two cards (the left edge of the start to the right edge of the end when the start is further right; the right edge of the start to the left edge of the end when it is further left; the two centres when they stand in one column). A link the rules do not allow (DDN-REVIEW-LINK) is drawn dashed and red.
    const linkOut = [];
    const kindOfKey = new Map(result.entries.map(e => [e.key, e.kind]));
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const allowed = REVIEW_LINKS.some(([from, to]) => kindOfKey.get(key(pair[0])) === from && kindOfKey.get(key(pair[1])) === to);
        const sx = a.x > z.x ? a.x : a.x < z.x ? a.x + a.width : a.x + a.width / 2, ex = a.x > z.x ? z.x + z.width : a.x < z.x ? z.x : z.x + z.width / 2;
        const sy = a.y + a.height / 2, ey = z.y + z.height / 2;
        linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, ey), width: Math.abs(ex - sx), height: Math.abs(ey - sy) }, [line([sx, sy], [ex, ey], allowed ? slate : red, 1.5, allowed ? undefined : '4 3')], 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record)));
    }
    // The caption under the columns.
    const caption = reviewCaption(result.evidence, result.outcomes, result.feedback, result.changes), strip = { x: left, y: colTop + columnHeight + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'review-summary', strip, [rounded(strip, pale, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const rightAll = left + columns.length * COL_W + (columns.length - 1) * GAP;
    let noteY = top;
    const noteOut = [];
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...columnOut, ...linkOut, ...cardOut, captionOut, ...noteOut];
}
/**
 * retro.board@1 (catalogue C044): one retrospective board, a header band with the sprint label as written, then four columns left to right, "Prompts",
 * "Contributions", "Themes" and "Actions", each listing its entries in the order written as cards. An entry with no valid kind stands in a fifth column,
 * "Unsorted". A contribution card shows its author as written, an action card its status, owner, due text and follow-up as written; a link from a
 * contribution to a prompt or a theme, or from a theme to an action, is a plain line between the two cards. The columns, the counts and the checks come from
 * computeRetro (the rules are in RETRO-RULES.md); every other number is a fixed constant or the label estimate (graphLabelBounds), so each program can
 * compute the same picture: the formulas are in rendering-retro.md. Notes stand to the right.
 */
function retroBoard(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_retro')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeRetro(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, author: x.author, owner: x.owner, due: x.due, status: x.status, followup: x.followup }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []), options.sprint);
    const COL_W = 224, GAP = 24, PAD = 10, CPAD = 8, HEAD = 46, CARD_GAP = 8, MIN_CARD = 44, EMPTY = 40, SPRINT_MAX = 300, BAND_GAP = 20, HEADER_H = 40, CARD_W = COL_W - 2 * CPAD;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c', green = '#15803d', blue = '#1d4ed8', amber = '#b45309', violet = '#7e22ce', pale = '#f8fafc', rule = '#cbd5e1', paleBlue = '#eff6ff';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const left = frame.x + 20, top = frame.y + 64, W = 4 * COL_W + 3 * GAP;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    // The header band: a fixed-height band as wide as the four columns, "Retrospective" at the left and the sprint label (as written) at the right.
    const headerHeight = HEADER_H, header = { x: left, y: top, width: W, height: headerHeight };
    const headPrims = [rounded(header, paleBlue, blue, 8, 1.5), label('Retrospective', left + PAD, top + 25, 15, ink, { 'font-weight': 700 })];
    if (result.sprint) {
        let shown = result.sprint;
        while (shown.length > 1 && graphLabelBounds(shown, 0, 0, 13).width > SPRINT_MAX)
            shown = shown.slice(0, -2) + '…';
        headPrims.push(label(shown, left + W - PAD, top + 25, 13, ink, { 'text-anchor': 'end', 'font-weight': 700 }));
    }
    out.push(mark(owner, view, 'retro-header', header, headPrims, 'Retrospective' + (result.sprint ? ': ' + result.sprint : '')));
    const cardsOf = (list) => list.flatMap(entry => {
        const node = byKey.get(entry.key);
        if (!node)
            return [];
        const titleLines = wrap(entry.title, CARD_W - 2 * PAD, 14), limit = CARD_W - 2 * PAD;
        const lines = [...entry.author ? ['Author: ' + entry.author] : [], ...entry.status ? ['Status: ' + entry.status] : [], ...entry.owner ? ['Owner: ' + entry.owner] : [], ...entry.due ? ['Due: ' + entry.due] : [], ...entry.followup ? ['Follow-up: ' + entry.followup] : [], ...entry.note ? [entry.note] : []];
        const small = lines.flatMap(l => wrap(l, limit, 11));
        return [{ entry, node, titleLines, small, height: Math.max(MIN_CARD, PAD + 18 * titleLines.length + (small.length ? 4 + 14 * small.length : 0) + PAD) }];
    });
    const columns = result.columns.map(c => ({ column: c, cards: cardsOf(c.entries) }));
    const body = (cards) => cards.length ? cards.reduce((n, c) => n + c.height + CARD_GAP, 0) : EMPTY;
    const columnHeight = HEAD + CARD_GAP + Math.max(...columns.map(c => body(c.cards))), colTop = top + headerHeight + BAND_GAP;
    const boxes = new Map(), cardOut = [], columnOut = [];
    columns.forEach(({ column, cards }, index) => {
        const x = left + index * (COL_W + GAP), b = { x, y: colTop, width: COL_W, height: columnHeight }, count = retroCount(column.entries.length);
        const prims = [rounded(b, pale, rule, 8, 1, column.kind ? undefined : '4 3'), label(column.heading, x + PAD, colTop + 21, 13, ink, { 'font-weight': 600 }), label(count, x + PAD, colTop + 39, 12, ink, { opacity: .8 })];
        if (!cards.length)
            prims.push(label('No entries written', x + COL_W / 2, colTop + HEAD + CARD_GAP + 25, 12, ink, { 'text-anchor': 'middle', opacity: .7 }));
        columnOut.push(mark(owner, view, 'retro-column-' + (index + 1), b, prims, `${column.heading}: ${count}`));
        let y = colTop + HEAD + CARD_GAP;
        for (const card of cards) {
            const { entry } = card, cb = { x: x + CPAD, y, width: CARD_W, height: card.height };
            boxes.set(entry.key, cb);
            const fill = entry.kind === 'prompt' ? paleBlue : entry.kind === 'theme' ? '#faf5ff' : entry.kind === 'action' ? (entry.status === 'done' ? '#f0fdf4' : entry.status === 'dropped' ? pale : entry.status === 'open' ? '#fffbeb' : '#ffffff') : '#ffffff';
            const stroke = entry.kind === 'prompt' ? blue : entry.kind === 'theme' ? violet : entry.kind === 'action' ? (entry.status === 'done' ? green : entry.status === 'dropped' ? slate : entry.status === 'open' ? amber : line_) : line_;
            const cp = [rounded(cb, fill, stroke, 6, 1.5, entry.kind ? undefined : '4 3')];
            card.titleLines.forEach((l, i) => { if (l)
                cp.push(label(l, cb.x + PAD, y + PAD + 14 + 18 * i, 14, ink, { 'font-weight': 600 })); });
            card.small.forEach((l, i) => cp.push(label(l, cb.x + PAD, y + PAD + 18 * card.titleLines.length + 4 + 11 + 14 * i, 11, ink, { opacity: .7 })));
            const kindWord = entry.kind === 'prompt' ? 'Prompt' : entry.kind === 'contribution' ? 'Contribution' : entry.kind === 'theme' ? 'Theme' : entry.kind === 'action' ? 'Action' : 'Entry with no valid kind';
            cardOut.push(changed(card.node, cb, cp, `${kindWord}: ${entry.title}` + (entry.author ? ', author ' + entry.author : '') + (entry.status ? ', ' + entry.status : '') + (entry.owner ? ', owner ' + entry.owner : '') + (entry.due ? ', due ' + entry.due : '') + (entry.followup ? ', follow-up ' + entry.followup : '') + (entry.note ? ': ' + entry.note : '')));
            y += card.height + CARD_GAP;
        }
    });
    // The links: a plain line between the facing edges of the two cards (the left edge of the start to the right edge of the end when the start is further right; the right edge of the start to the left edge of the end when it is further left; the two centres when they stand in one column). A link the rules do not allow (DDN-REVIEW-LINK) is drawn dashed and red.
    const linkOut = [];
    const kindOfKey = new Map(result.entries.map(e => [e.key, e.kind]));
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const allowed = RETRO_LINKS.some(([from, to]) => kindOfKey.get(key(pair[0])) === from && kindOfKey.get(key(pair[1])) === to);
        const sx = a.x > z.x ? a.x : a.x < z.x ? a.x + a.width : a.x + a.width / 2, ex = a.x > z.x ? z.x + z.width : a.x < z.x ? z.x : z.x + z.width / 2;
        const sy = a.y + a.height / 2, ey = z.y + z.height / 2;
        linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, ey), width: Math.abs(ex - sx), height: Math.abs(ey - sy) }, [line([sx, sy], [ex, ey], allowed ? slate : red, 1.5, allowed ? undefined : '4 3')], 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record)));
    }
    // The caption under the columns.
    const caption = retroCaption(result.prompts, result.contributions, result.themes, result.actions, result.done), strip = { x: left, y: colTop + columnHeight + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'retro-summary', strip, [rounded(strip, pale, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const rightAll = left + columns.length * COL_W + (columns.length - 1) * GAP;
    let noteY = top;
    const noteOut = [];
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...columnOut, ...linkOut, ...cardOut, captionOut, ...noteOut];
}
/**
 * dod.sheet@1 (catalogue C045): one Definition of Done sheet, a header band with the version and the increment label as written, then three columns left
 * to right, "Scope", "Criteria" and "Evidence", each listing its entries in the order written as cards. An entry with no valid kind stands in a fourth column,
 * "Unsorted". A criterion card shows the author's own claim as an open box or a ticked box; an evidence card shows its source as written; a link from an
 * evidence item or a scope item to a criterion is a plain line between the two cards. The columns, the counts and the checks come from computeDod (the
 * rules are in DOD-RULES.md); every other number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the formulas are in rendering-dod.md. Nothing here says that anything is verified or done. Notes stand to the right.
 */
function dodSheet(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_dod')), key = (e) => refKey(e.definition.ref);
    const byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeDod(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, note: x.note, checked: x.checked, source: x.source }; }), linkEnds.flatMap(([, p]) => p ? [{ from: key(p[0]), to: key(p[1]) }] : []), options.version, options.increment);
    const COL_W = 224, GAP = 24, PAD = 10, CPAD = 8, HEAD = 46, CARD_GAP = 8, MIN_CARD = 44, EMPTY = 40, LEFT_MAX = 380, RIGHT_MAX = 260, BAND_GAP = 20, HEADER_H = 40, CARD_W = COL_W - 2 * CPAD, MARK = 14, MARK_ROOM = MARK + 8;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', red = '#b91c1c', blue = '#1d4ed8', violet = '#7e22ce', pale = '#f8fafc', rule = '#cbd5e1', paleBlue = '#eff6ff';
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const cut = (text, limit, size) => { let shown = text; while (shown.length > 1 && graphLabelBounds(shown, 0, 0, size).width > limit)
        shown = shown.slice(0, -2) + '…'; return shown; };
    const left = frame.x + 20, top = frame.y + 64, W = 3 * COL_W + 2 * GAP;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    // The header band: a fixed-height band as wide as the three columns, "Definition of Done" with the version (as written) at the left and the increment label (as written) at the right.
    const header = { x: left, y: top, width: W, height: HEADER_H };
    const headWords = 'Definition of Done' + (result.version ? ': ' + result.version : '');
    const headPrims = [rounded(header, paleBlue, blue, 8, 1.5), label(cut(headWords, LEFT_MAX, 15), left + PAD, top + 25, 15, ink, { 'font-weight': 700 })];
    if (result.increment)
        headPrims.push(label(cut(result.increment, RIGHT_MAX, 13), left + W - PAD, top + 25, 13, ink, { 'text-anchor': 'end', 'font-weight': 700 }));
    out.push(mark(owner, view, 'dod-header', header, headPrims, headWords + (result.increment ? ', increment ' + result.increment : '')));
    const cardsOf = (list) => list.flatMap(entry => {
        const node = byKey.get(entry.key);
        if (!node)
            return [];
        const titleLines = wrap(entry.title, CARD_W - 2 * PAD - (entry.checked ? MARK_ROOM : 0), 14), limit = CARD_W - 2 * PAD;
        const lines = [...entry.source ? ['Source: ' + entry.source] : [], ...entry.note ? [entry.note] : []];
        const small = lines.flatMap(l => wrap(l, limit, 11));
        return [{ entry, node, titleLines, small, height: Math.max(MIN_CARD, PAD + 18 * titleLines.length + (small.length ? 4 + 14 * small.length : 0) + PAD) }];
    });
    const columns = result.columns.map(c => ({ column: c, cards: cardsOf(c.entries) }));
    const body = (cards) => cards.length ? cards.reduce((n, c) => n + c.height + CARD_GAP, 0) : EMPTY;
    const columnHeight = HEAD + CARD_GAP + Math.max(...columns.map(c => body(c.cards))), colTop = top + HEADER_H + BAND_GAP;
    const boxes = new Map(), cardOut = [], columnOut = [];
    columns.forEach(({ column, cards }, index) => {
        const x = left + index * (COL_W + GAP), b = { x, y: colTop, width: COL_W, height: columnHeight }, count = dodCount(column.entries.length);
        const prims = [rounded(b, pale, rule, 8, 1, column.kind ? undefined : '4 3'), label(column.heading, x + PAD, colTop + 21, 13, ink, { 'font-weight': 600 }), label(count, x + PAD, colTop + 39, 12, ink, { opacity: .8 })];
        if (!cards.length)
            prims.push(label('No entries written', x + COL_W / 2, colTop + HEAD + CARD_GAP + 25, 12, ink, { 'text-anchor': 'middle', opacity: .7 }));
        columnOut.push(mark(owner, view, 'dod-column-' + (index + 1), b, prims, `${column.heading}: ${count}`));
        let y = colTop + HEAD + CARD_GAP;
        for (const card of cards) {
            const { entry } = card, cb = { x: x + CPAD, y, width: CARD_W, height: card.height };
            boxes.set(entry.key, cb);
            const fill = entry.kind === 'scope' ? '#faf5ff' : entry.kind === 'evidence' ? paleBlue : '#ffffff';
            const stroke = entry.kind === 'scope' ? violet : entry.kind === 'evidence' ? blue : line_;
            const cp = [rounded(cb, fill, stroke, 6, 1.5, entry.kind ? undefined : '4 3')];
            if (entry.checked) {
                const mx = cb.x + CARD_W - PAD - MARK, my = y + PAD;
                cp.push(box({ x: mx, y: my, width: MARK, height: MARK }, '#ffffff', ink, 1.5));
                if (entry.checked === 'yes')
                    cp.push(path(`M${mx + 3},${my + 7}L${mx + 6},${my + 10}L${mx + 11},${my + 4}`, 'none', ink, 2));
            }
            card.titleLines.forEach((l, i) => { if (l)
                cp.push(label(l, cb.x + PAD, y + PAD + 14 + 18 * i, 14, ink, { 'font-weight': 600 })); });
            card.small.forEach((l, i) => cp.push(label(l, cb.x + PAD, y + PAD + 18 * card.titleLines.length + 4 + 11 + 14 * i, 11, ink, { opacity: .7 })));
            const kindWord = entry.kind === 'scope' ? 'Scope item' : entry.kind === 'criterion' ? 'Criterion' : entry.kind === 'evidence' ? 'Evidence' : 'Entry with no valid kind';
            cardOut.push(changed(card.node, cb, cp, `${kindWord}: ${entry.title}` + (entry.checked === 'yes' ? ', marked checked by the author' : entry.checked === 'no' ? ', marked not checked by the author' : '') + (entry.source ? ', source ' + entry.source : '') + (entry.note ? ': ' + entry.note : '')));
            y += card.height + CARD_GAP;
        }
    });
    // The links: a plain line between the facing edges of the two cards (the left edge of the start to the right edge of the end when the start is further right; the right edge of the start to the left edge of the end when it is further left; the two centres when they stand in one column). A link the rules do not allow (DDN-DOD-LINK) is drawn dashed and red.
    const linkOut = [];
    const kindOfKey = new Map(result.entries.map(e => [e.key, e.kind]));
    for (const [edge, pair] of linkEnds) {
        const a = pair && boxes.get(key(pair[0])), z = pair && boxes.get(key(pair[1]));
        if (!pair || !a || !z)
            continue;
        const allowed = DOD_LINKS.some(([from, to]) => kindOfKey.get(key(pair[0])) === from && kindOfKey.get(key(pair[1])) === to);
        const sx = a.x > z.x ? a.x : a.x < z.x ? a.x + a.width : a.x + a.width / 2, ex = a.x > z.x ? z.x + z.width : a.x < z.x ? z.x : z.x + z.width / 2;
        const sy = a.y + a.height / 2, ey = z.y + z.height / 2;
        linkOut.push(changed(edge, { x: Math.min(sx, ex), y: Math.min(sy, ey), width: Math.abs(ex - sx), height: Math.abs(ey - sy) }, [line([sx, sy], [ex, ey], allowed ? slate : red, 1.5, allowed ? undefined : '4 3')], 'Link from ' + titleOf(pair[0].definition.record) + ' to ' + titleOf(pair[1].definition.record)));
    }
    // The caption under the columns.
    const caption = dodCaption(result.scope, result.criteria, result.checked, result.evidence), strip = { x: left, y: colTop + columnHeight + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'dod-summary', strip, [rounded(strip, pale, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const rightAll = left + columns.length * COL_W + (columns.length - 1) * GAP;
    let noteY = top;
    const noteOut = [];
    for (const note of notesIn) {
        const b = { x: rightAll + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...columnOut, ...linkOut, ...cardOut, captionOut, ...noteOut];
}
/**
 * burndown.chart@1 (added to catalogue entry C042): one plot of the work remaining on each day of a sprint, from numbers the author wrote. One element (object)
 * for each day, in the order written, evenly spaced along the horizontal axis; the remaining series is a solid line with a point and its number at each day, the
 * ideal series is a dashed line. The axis, the day labels and the checks come from computeBurndown (the rules are in BURNDOWN-RULES.md); every other number is a
 * fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in rendering-burndown.md. The grid,
 * the tick labels, the line colour and the label sizes are those of the line chart (data-charts.ts, via data-common.ts). Nothing here forecasts, extends or
 * smooths anything: a day with no valid remaining leaves a gap. Notes stand to the right.
 */
function burndownChart(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_burndown')), key = (e) => refKey(e.definition.ref);
    const result = computeBurndown(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), day: x.day, remaining: x.remaining, ideal: x.ideal }; }), options.unit, options.sprint);
    const SLOT = 56, MIN_W = 280, H = 240, AXIS_W = 56, PLOT_TOP = 58, UNIT_Y = 32, NUM_SIZE = 11, LEGEND_GAP = 16, SAMPLE = 24, R = 4;
    const ink = '#1e293b', grid = '#e2e8f0', axisColour = '#64748b', pale = '#f8fafc', line_ = '#94a3b8', blue = colors[0];
    const cut = (text, limit, size) => { let shown = text; while (shown.length > 1 && graphLabelBounds(shown, 0, 0, size).width > limit)
        shown = shown.slice(0, -2) + '…'; return shown; };
    const left = frame.x + 20, top = frame.y + 64, n = result.days.length, W = Math.max(MIN_W, SLOT * n), slot = W / Math.max(1, n);
    const PX = left + AXIS_W, plotTop = top + PLOT_TOP, plotBottom = plotTop + H, plotRight = PX + W;
    const yOf = (value) => plotBottom - value / result.max * H, xOf = (index) => PX + (index + .5) * slot;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    // The legend: a sample line and a word for each series drawn, right-aligned to the right end of the plot; "Ideal" only when some ideal value is plotted.
    const hasIdeal = result.days.some(d => d.ideal !== undefined);
    const words = hasIdeal ? ['Remaining', 'Ideal'] : ['Remaining'], widths = words.map(w => SAMPLE + 6 + graphLabelBounds(w, 0, 0, 12).width);
    const legendW = widths.reduce((a, b) => a + b, 0) + LEGEND_GAP * (words.length - 1);
    // The plot: horizontal grid lines and tick labels (one for each tick), the two axes, the unit above the vertical axis and the day labels.
    const plot = [];
    result.ticks.forEach(tick => {
        const y = yOf(tick);
        if (tick > 0)
            plot.push(path(`M${PX},${y}H${plotRight}`, 'none', grid, 1));
        plot.push(label(numberLabel(tick), PX - 6, y + 4, 10, ink, { 'text-anchor': 'end' }));
    });
    plot.push(path(`M${PX},${plotTop}V${plotBottom}H${plotRight}`, 'none', axisColour, 1.5));
    if (result.unit)
        plot.push(label(cut(result.unit, W, 12), PX, top + UNIT_Y, 12, ink));
    if (!n)
        plot.push(label('No days written', PX + W / 2, plotTop + H / 2, 14, ink, { 'text-anchor': 'middle', opacity: .7 }));
    out.push(mark(owner, view, 'burndown-plot', { x: left, y: top, width: AXIS_W + W, height: PLOT_TOP + H + 24 }, plot, `Work remaining${result.unit ? ' in ' + result.unit : ''}, axis from 0 to ${numberLabel(result.max)}`));
    // The series: one path for each run of days next to each other that have a value; nothing joins two runs, and nothing is added before the first or after the last.
    const runs = (pick) => {
        const found = [];
        let run = [];
        result.days.forEach((d, i) => { if (pick(d) !== undefined)
            run.push(i);
        else {
            if (run.length)
                found.push(run);
            run = [];
        } });
        if (run.length)
            found.push(run);
        return found;
    };
    const idealPrims = runs(d => d.ideal).map(run => run.length > 1
        ? path(pointsPath(run.map(i => [xOf(i), yOf(result.days[i].ideal)])), 'none', axisColour, 2, '6 4')
        : line([xOf(run[0]) - 4, yOf(result.days[run[0]].ideal)], [xOf(run[0]) + 4, yOf(result.days[run[0]].ideal)], axisColour, 2));
    if (idealPrims.length)
        out.push(mark(owner, view, 'burndown-ideal', { x: PX, y: plotTop, width: W, height: H }, idealPrims, 'Ideal line, as written'));
    const remainingPrims = runs(d => d.remaining).filter(run => run.length > 1).map(run => path(pointsPath(run.map(i => [xOf(i), yOf(result.days[i].remaining)])), 'none', blue, 2.5));
    if (remainingPrims.length)
        out.push(mark(owner, view, 'burndown-remaining', { x: PX, y: plotTop, width: W, height: H }, remainingPrims, 'Remaining line'));
    // The days: the point and the number of the remaining series, and the day label under the axis; one item for each element, as wide as its slot.
    const byKey = new Map(objects.map(o => [key(o), o]));
    result.days.forEach((d, i) => {
        const node = byKey.get(d.key);
        if (!node)
            return;
        const x = xOf(i), prims = [];
        if (d.remaining !== undefined) {
            const y = yOf(d.remaining);
            // The number stands over its point, but never further left than 4 to the right of the vertical axis, so a long number cannot reach the tick labels.
            const numberX = Math.max(x, PX + 4 + graphLabelBounds(String(d.remaining), 0, 0, NUM_SIZE).width / 2);
            prims.push(oval({ x: x - R, y: y - R, width: 2 * R, height: 2 * R }, blue, '#ffffff', 1.5), label(String(d.remaining), numberX, y - 9, NUM_SIZE, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
        }
        if (d.label)
            prims.push(label(cut(d.label, slot - 4, 10), x, plotBottom + 18, 10, ink, { 'text-anchor': 'middle' }));
        out.push(changed(node, { x: PX + i * slot, y: plotTop, width: slot, height: H + 24 }, prims, `Day ${d.label || '(no label)'}: ${d.remaining === undefined ? 'no remaining value' : d.remaining + (result.unit ? ' ' + result.unit : '') + ' remaining'}${d.ideal === undefined ? '' : ', ideal ' + d.ideal}`));
    });
    // The legend and the caption.
    const legend = [];
    let lx = plotRight - legendW;
    words.forEach((w, i) => {
        legend.push(i === 0 ? line([lx, top + 12], [lx + SAMPLE, top + 12], blue, 2.5) : line([lx, top + 12], [lx + SAMPLE, top + 12], axisColour, 2, '6 4'), label(w, lx + SAMPLE + 6, top + 16, 12, ink));
        lx += widths[i] + LEGEND_GAP;
    });
    if (result.sprint)
        legend.push(label(cut(result.sprint, Math.max(W - legendW - 16, 40), 14), PX, top + 16, 14, ink, { 'font-weight': 700 }));
    out.push(mark(owner, view, 'burndown-legend', { x: PX, y: top, width: W, height: 24 }, legend, 'Legend: ' + words.join(', ') + (result.sprint ? '; ' + result.sprint : '')));
    const caption = burndownCaption(result.count), strip = { x: left, y: plotBottom + 34, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'burndown-summary', strip, [rounded(strip, pale, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: plotRight + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * kanban.board@1 (catalogue C047): one column (container) per workflow state, left to right in source order; the cards
 * (objects) indented under a column stack inside it in the order written. Every number is a fixed constant or the label
 * estimate (graphLabelBounds), so each program can compute the same picture; the formulas are in rendering-kanban.md.
 * All text takes the view's text colour (resolvedText), so colour is carried by shapes: a column over its x_kanban.wip draws its
 * count as "cards / limit" in a red-outlined, lightly red-filled pill; a blocked card has a red stripe and the word "blocked";
 * a card in no column is listed under the board; notes stand to the right.
 */
function kanban(entries, all, frame) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const byRef = new Map(nodes.map(e => [refKey(e.definition.ref), e])), parentOf = new Map();
    const columns = nodes.filter(n => n.definition.record.role === 'container');
    const cardsOf = (column) => memberRecords(column, all).map(m => byRef.get(refKey(m.ref))).filter((e) => !!e && e.definition.record.role !== 'note' && e.definition.record.role !== 'container');
    for (const column of columns)
        for (const card of cardsOf(column))
            if (!parentOf.has(refKey(card.definition.ref)))
                parentOf.set(refKey(card.definition.ref), refKey(column.definition.ref));
    const W = 220, GAP = 16, PAD = 10, CW = W - 2 * PAD, CARD_GAP = 8, LINE = 17, MIN = 160, ink = '#1e293b', rule = '#cbd5e1', warn = '#b91c1c';
    const left = frame.x + 20, top = frame.y + 64;
    const wrap = (text, limit, size) => {
        const lines = [];
        let line = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (line && graphLabelBounds(line + ' ' + word, 0, 0, size).width > limit) {
                lines.push(line);
                line = word;
            }
            else
                line = line ? line + ' ' + word : word;
        }
        if (line)
            lines.push(line);
        return lines.length ? lines : [''];
    };
    const setting = (e) => object(metadata(e.definition.record, 'x_kanban'));
    const laid = columns.map((column, i) => {
        const options = setting(column), done = options.kind === 'done', wip = typeof options.wip === 'number' && Number.isInteger(options.wip) && options.wip >= 1 ? options.wip : undefined;
        const cards = cardsOf(column).filter(c => parentOf.get(refKey(c.definition.ref)) === refKey(column.definition.ref)).map(card => {
            const o = setting(card), lines = wrap(titleOf(card.definition.record), CW - 24, 13), meta = typeof o.owner === 'string' || typeof o.size === 'string' || o.blocked === true;
            return { card, lines, meta, height: 10 + LINE * lines.length + (meta ? 22 : 0) + 10 };
        });
        const titleLines = wrap(titleOf(column.definition.record), W - 24 - 64 - (done ? 20 : 0), 14);
        return { column, x: left + i * (W + GAP), header: 22 + 18 * titleLines.length, titleLines, done, count: wip === undefined ? String(cards.length) : `${cards.length} / ${wip}`, over: wip !== undefined && cards.length > wip, cards, stack: cards.reduce((sum, c) => sum + c.height, 0) + CARD_GAP * Math.max(0, cards.length - 1) };
    });
    const height = Math.max(MIN, ...laid.map(l => l.header + PAD + l.stack + PAD));
    const placed = [], cardsOut = [];
    for (const l of laid) {
        const b = { x: l.x, y: top, width: W, height }, text = titleOf(l.column.definition.record);
        const prims = [box(b, '#f1f5f9', rule, 1), line([l.x, top + l.header], [l.x + W, top + l.header], rule, 1)];
        if (l.done)
            prims.push(path(`M${l.x + 12},${top + 21}L${l.x + 16},${top + 25}L${l.x + 23},${top + 15}`, 'none', '#16a34a', 2));
        l.titleLines.forEach((t, k) => { if (t)
            prims.push(label(t, l.x + 12 + (l.done ? 20 : 0), top + 25 + 18 * k, 14, ink, { 'font-weight': 600 })); });
        const cw = graphLabelBounds(l.count, 0, 0, 13).width;
        if (l.over) {
            const pill = rounded({ x: l.x + W - 12 - cw, y: top + 9, width: cw, height: 22 }, warn, warn, 11, 1.5);
            prims.push({ ...pill, paint: { ...pill.paint, 'fill-opacity': .15 } }, label(l.count, l.x + W - 12 - cw / 2, top + 25, 13, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
        }
        else
            prims.push(label(l.count, l.x + W - 12, top + 25, 13, ink, { 'text-anchor': 'end' }));
        placed.push(changed(l.column, b, prims, `${text}: ${l.count} cards${l.over ? ', over its limit' : ''}`));
        let y = top + l.header + PAD;
        for (const c of l.cards) {
            const o = setting(c.card), x = l.x + PAD, cb = { x, y, width: CW, height: c.height }, blocked = o.blocked === true;
            const cp = [box(cb, '#ffffff', '#94a3b8', 1)];
            if (blocked)
                cp.push(box({ x, y, width: 4, height: c.height }, '#dc2626', 'none', 0));
            c.lines.forEach((t, k) => { if (t)
                cp.push(label(t, x + 12, y + 23 + LINE * k, 13, ink)); });
            const base = y + 26 + LINE * c.lines.length;
            if (typeof o.owner === 'string')
                cp.push(label(o.owner, x + 12, base, 11, ink));
            let right = x + CW - 12;
            if (typeof o.size === 'string') {
                cp.push(label(o.size, right, base, 11, ink, { 'text-anchor': 'end' }));
                right -= graphLabelBounds(o.size, 0, 0, 11).width + 6;
            }
            if (blocked)
                cp.push(label('blocked', right, base, 11, ink, { 'text-anchor': 'end', 'font-weight': 700 }));
            cardsOut.push(changed(c.card, cb, cp, titleOf(c.card.definition.record) + (blocked ? ' (blocked)' : '')));
            y += c.height + CARD_GAP;
        }
    }
    // A card in no column is listed under the board; notes stand to the right.
    const loose = nodes.filter(n => n.definition.record.role === 'object' && !parentOf.has(refKey(n.definition.ref)));
    const bottom = top + (laid.length ? height : 0);
    const listed = loose.map((node, i) => {
        const title = titleOf(node.definition.record), y = bottom + 28 + i * 22;
        return changed(node, { x: left, y: y - 14, width: graphLabelBounds(title + ' (no column)', 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: y - 10, width: 10, height: 10 }, 'none', '#94a3b8', 1.2), label(title + ' (no column)', left + 16, y, 13, ink)], title);
    });
    let noteY = top;
    const notes = nodes.filter(n => n.definition.record.role === 'note').map(note => {
        const b = { x: left + laid.length * (W + GAP) + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        return changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record));
    });
    return [...placed, ...cardsOut, ...listed, ...notes];
}
/**
 * flow.metrics@1 (catalogue C048): four tiles (WIP, throughput, average cycle time, oldest age) as of the observation cutoff, then one bar
 * for each work item on a shared day axis. The figures come from computeFlow (the rules are in FLOW-METRICS-RULES.md); every other number is a
 * fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in
 * rendering-flow-metrics.md. Items that have a date after the cutoff are ignored (not drawn). Notes stand to the right.
 */
function flowMetrics(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const itemsIn = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const flow = computeFlow(itemsIn.map(n => { const x = object(metadata(n.definition.record, 'x_flow')); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), arrived: x.arrived, started: x.started, finished: x.finished, class: x.class }; }), options.cutoff, options.window_start);
    const byKey = new Map(flow.items.map(i => [i.key, i]));
    const WIDTH = 848, TILE = 200, GAP = 16, TCW = TILE - 28, LABEL_W = 200, PLOT_L = 216, PLOT_W = 616, BAR = 14, ROW_GAP = 4;
    const ink = '#1e293b', rule = '#cbd5e1', soft = '#64748b', neutral = '#64748b', palette = ['#2563eb', '#d97706', '#059669', '#7c3aed', '#db2777', '#0891b2'];
    const left = frame.x + 20, top = frame.y + 64;
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const plural = (n, one, many) => n === 1 ? one : many;
    const out = [];
    const owner = itemsIn[0] ?? nodes[0];
    // Tiles.
    const tiles = flow.cutoff === undefined ? [] : [
        { head: 'WIP', value: String(flow.wip), unit: plural(flow.wip, 'item', 'items'), meaning: 'Started and not yet finished at the cutoff' },
        { head: 'Throughput', value: String(flow.throughput), unit: `${plural(flow.throughput, 'item', 'items')} in ${flow.windowDays} ${plural(flow.windowDays, 'day', 'days')}`, meaning: 'Finished inside the window' },
        { head: 'Average cycle time', value: flow.average, unit: flow.throughput ? 'days' : 'no item finished in the window', meaning: 'Finished minus started, averaged' },
        flow.oldest ? { head: 'Oldest age', value: String(flow.oldest.age), unit: `${plural(flow.oldest.age, 'day', 'days')}: ${flow.oldest.item.title}`, meaning: 'Cutoff minus started, oldest item in progress' }
            : { head: 'Oldest age', value: 'n/a', unit: 'nothing in progress', meaning: 'Cutoff minus started, oldest item in progress' },
    ].map(tile => ({ ...tile, unitLines: wrap(tile.unit, TCW, 12), meaningLines: wrap(tile.meaning, TCW, 11) }));
    const U = Math.max(1, ...tiles.map(t => t.unitLines.length)), M = Math.max(1, ...tiles.map(t => t.meaningLines.length));
    const tileHeight = 82 + 15 * (U - 1) + 20 + 14 * (M - 1) + 14;
    let bottom = top;
    if (owner && flow.cutoff === undefined) {
        out.push(mark(owner, view, 'flow-tiles', { x: left, y: top, width: WIDTH, height: 24 }, [label('Add a cutoff date (projection.options.cutoff, YYYY-MM-DD) to see the figures.', left, top + 16, 14, ink)], 'No observation cutoff'));
        bottom = top + 24;
    }
    else if (owner) {
        const prims = [];
        tiles.forEach((tile, i) => {
            const x = left + i * (TILE + GAP);
            prims.push(box({ x, y: top, width: TILE, height: tileHeight }, '#f1f5f9', rule, 1));
            prims.push(label(tile.head, x + 14, top + 24, 13, ink, { 'font-weight': 600 }), label(tile.value, x + 14, top + 62, 30, ink, { 'font-weight': 700 }));
            tile.unitLines.forEach((l, k) => prims.push(label(l, x + 14, top + 82 + 15 * k, 12, ink)));
            tile.meaningLines.forEach((l, k) => prims.push(label(l, x + 14, top + 82 + 15 * (U - 1) + 20 + 14 * k, 11, soft)));
        });
        out.push(mark(owner, view, 'flow-tiles', { x: left, y: top, width: WIDTH, height: tileHeight }, prims, `Flow metrics as of ${formatDay(flow.cutoff)}: ${flow.wip} in progress, ${flow.throughput} finished, average cycle time ${flow.average}`));
        bottom = top + tileHeight;
    }
    // The bar list.
    const classes = [];
    for (const item of itemsIn) {
        const i = byKey.get(refKey(item.definition.ref));
        if (i?.cls && !classes.includes(i.cls))
            classes.push(i.cls);
    }
    const colourOf = (i) => i.cls ? palette[classes.indexOf(i.cls) % palette.length] : neutral;
    const drawn = flow.items.filter(i => i.status !== 'invalid' && i.status !== 'none'), dayList = drawn.flatMap(i => [i.arrived, i.started, i.finished].filter((d) => d !== undefined));
    const cutoff = flow.cutoff, axisStart = cutoff === undefined ? 0 : Math.min(cutoff, ...dayList, ...(flow.windowStart !== undefined ? [flow.windowStart] : [])), span = cutoff === undefined ? 1 : Math.max(1, cutoff - axisStart);
    const X = (day) => left + PLOT_L + (day - axisStart) * PLOT_W / span;
    const steps = [1, 2, 5, 7, 14, 30, 60, 90, 180, 365, 730, 1825, 3650];
    const step = steps.find(s => s * PLOT_W / span >= 72) ?? steps[steps.length - 1];
    const axisTop = bottom + 36, rowsTop = axisTop + 14;
    const rows = [];
    let y = rowsTop;
    for (const entry of itemsIn) {
        const item = byKey.get(refKey(entry.definition.ref));
        if (!item)
            continue;
        const suffix = item.status === 'none' ? ' (no dates)' : item.status === 'invalid' ? ' (check its dates)' : '';
        const lines = wrap(item.title + suffix, LABEL_W - 8, 12), height = 12 + 16 * lines.length;
        rows.push({ entry, item, lines, height, y });
        y += height + ROW_GAP;
    }
    const rowsBottom = rows.length ? y - ROW_GAP : rowsTop;
    if (owner && cutoff !== undefined) {
        const prims = [];
        for (let day = axisStart; day <= cutoff; day += step) {
            const x = X(day);
            prims.push(line([x, axisTop + 4], [x, rowsBottom], rule, 1), label(formatDay(day), x, axisTop, 10, soft, { 'text-anchor': 'middle' }));
        }
        prims.push(line([left + PLOT_L + PLOT_W, axisTop + 4], [left + PLOT_L + PLOT_W, rowsBottom], '#7b8aa0', 1.5, '4 3'), label(`Cutoff ${formatDay(cutoff)}`, left + PLOT_L + PLOT_W, rowsBottom + 18, 11, ink, { 'text-anchor': 'end' }));
        let lx = left;
        for (const c of classes) {
            prims.push(box({ x: lx, y: rowsBottom + 30, width: 10, height: 10 }, palette[classes.indexOf(c) % palette.length], 'none', 0), label(c, lx + 16, rowsBottom + 40, 11, ink));
            lx += 16 + graphLabelBounds(c, 0, 0, 11).width + 20;
        }
        out.push(mark(owner, view, 'flow-axis', { x: left, y: axisTop - 12, width: WIDTH, height: rowsBottom + 46 - (axisTop - 12) }, prims, 'Day axis, observation cutoff and class colours'));
    }
    for (const r of rows) {
        const { item } = r, prims = [];
        r.lines.forEach((text, k) => prims.push(label(text, left, r.y + 18 + 16 * k, 12, ink)));
        const barY = r.y + (r.height - BAR) / 2, colour = colourOf(item);
        let state = 'dates missing';
        if (cutoff !== undefined && item.status === 'done') {
            const x0 = X(item.started), x1 = X(item.finished);
            prims.push(box({ x: x0, y: barY, width: Math.max(x1 - x0, 2), height: BAR }, colour, 'none', 0));
            state = `done, ${item.finished - item.started} days`;
        }
        else if (cutoff !== undefined && item.status === 'progress') {
            const x0 = X(item.started), x1 = Math.max(X(cutoff), x0 + 8);
            prims.push(polygon([[x0, barY], [x1 - 8, barY], [x1, barY + BAR / 2], [x1 - 8, barY + BAR], [x0, barY + BAR]], colour, 'none', 0));
            state = `in progress, ${cutoff - item.started} days`;
        }
        else if (cutoff !== undefined && item.status === 'waiting') {
            prims.push(box({ x: X(item.arrived), y: barY, width: 6, height: BAR }, 'none', colour, 1.5));
            state = 'waiting';
        }
        out.push(changed(r.entry, { x: left, y: r.y, width: WIDTH, height: r.height }, prims, `${item.title}: ${state}`));
    }
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + WIDTH + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * resource.load@1 (catalogue C054): one row for each resource (container), in source order; the assignments (objects) indented under it
 * are bars across the buckets (columns) they touch, stacked in lanes when they share a bucket; under the bars, a load strip with the
 * load of each bucket. The figures come from computeLoad (the rules are in RESOURCE-LOAD-RULES.md); every other number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in
 * rendering-resource-load.md. A load over capacity is drawn in a red-outlined pill, a load of zero muted. Notes stand to the right.
 */
function resourceLoad(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const byRef = new Map(nodes.map(e => [refKey(e.definition.ref), e])), owned = new Set();
    const resourcesIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const inputs = resourcesIn.map(resource => {
        const x = object(metadata(resource.definition.record, 'x_load'));
        const assignments = memberRecords(resource, all).map(m => byRef.get(refKey(m.ref))).filter((e) => !!e && e.definition.record.role === 'object').map(card => {
            const a = object(metadata(card.definition.record, 'x_load')), key = refKey(card.definition.ref);
            owned.add(key);
            return { key, title: titleOf(card.definition.record), from: a.from, to: a.to, amount: a.amount };
        });
        return { key: refKey(resource.definition.ref), title: titleOf(resource.definition.record), capacity: x.capacity, unit: x.unit, assignments };
    });
    const looseIn = nodes.filter(n => n.definition.record.role === 'object' && !owned.has(refKey(n.definition.ref)));
    const load = computeLoad(inputs, looseIn.map(n => ({ key: refKey(n.definition.ref), title: titleOf(n.definition.record) })), options.bucket, options.range_start, options.range_end);
    const LABEL_W = 200, PLOT_GAP = 8, BAR_PAD = 2, STRIP = 24, ink = '#1e293b', rule = '#cbd5e1', muted = { opacity: .7 }, warn = '#b91c1c';
    const BW = load.bucket === 'month' ? 60 : 44, n = load.buckets.length;
    const left = frame.x + 20, top = frame.y + 64, PX = left + LABEL_W + PLOT_GAP, plotRight = PX + n * BW;
    const wrap = (text, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of text.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const out = [];
    const owner = resourcesIn[0] ?? nodes[0];
    const rowsTop = top + 34;
    const rows = load.resources.map((resource, k) => {
        const entry = resourcesIn[k];
        const bars = resource.assignments.filter(a => a.status === 'ok').map(a => ({ entry: byRef.get(a.key), a, lines: wrap(a.title, (a.last - a.first + 1) * BW - 2 * BAR_PAD - 12, 11) }));
        const laneHeight = [];
        for (const bar of bars)
            laneHeight[bar.a.lane] = Math.max(laneHeight[bar.a.lane] ?? 0, 8 + 14 * bar.lines.length);
        const lanesH = Math.max(26, laneHeight.reduce((sum, h) => sum + h + 4, 0));
        const titleLines = wrap(resource.title, LABEL_W - 8, 13);
        const caption = resource.capacity === undefined ? 'capacity missing' : `capacity ${formatUnits(resource.capacity)}${resource.unit ? ' ' + resource.unit : ''}`;
        const captionLines = wrap(caption, LABEL_W - 8, 11);
        const labelH = 20 + 18 * (titleLines.length - 1) + 16 + 14 * (captionLines.length - 1) + 8;
        return { entry, resource, bars, laneHeight, lanesH, titleLines, captionLines, height: Math.max(lanesH + 4 + 2 + STRIP, labelH), y: 0 };
    });
    let y = rowsTop;
    for (const r of rows) {
        r.y = y;
        y += r.height + 10;
    }
    const rowsBottom = rows.length ? y - 10 : rowsTop;
    // The header and the grid.
    if (owner && !n) {
        out.push(mark(owner, view, 'load-grid', { x: left, y: top, width: LABEL_W, height: 24 }, [label('No time range to show: add assignments with from and to dates, or set range_start and range_end.', left, top + 16, 14, ink)], 'No time range'));
    }
    else if (owner) {
        const prims = [];
        let previousYear = '';
        load.buckets.forEach((b, i) => {
            const x = PX + i * BW, date = formatDay(b.start), year = date.slice(0, 4);
            prims.push(line([x, top + 14], [x, rowsBottom], rule, 1));
            if (year !== previousYear) {
                prims.push(label(year, x + 2, top + 10, 10, ink, muted));
                previousYear = year;
            }
            prims.push(label(load.bucket === 'month' ? date.slice(5, 7) : date.slice(5), x + BW / 2, top + 26, 10, ink, { ...muted, 'text-anchor': 'middle' }));
        });
        prims.push(line([plotRight, top + 14], [plotRight, rowsBottom], rule, 1));
        out.push(mark(owner, view, 'load-grid', { x: PX, y: top, width: n * BW, height: rowsBottom - top }, prims, `Load by ${load.bucket}, from ${formatDay(load.buckets[0].start)}`));
    }
    // One row for each resource: its label, the rule under it and the load strip.
    const bucketWord = load.bucket;
    for (const r of rows) {
        const prims = [];
        r.titleLines.forEach((t, j) => { if (t)
            prims.push(label(t, left, r.y + 20 + 18 * j, 13, ink, { 'font-weight': 600 })); });
        const captionTop = r.y + 20 + 18 * (r.titleLines.length - 1) + 16;
        r.captionLines.forEach((t, j) => prims.push(label(t, left, captionTop + 14 * j, 11, ink, muted)));
        prims.push(line([left, r.y + r.height + 5], [Math.max(plotRight, left + LABEL_W), r.y + r.height + 5], rule, 1));
        const stripY = r.y + 4 + r.lanesH + 2;
        let over = 0;
        r.resource.loads.forEach((value, i) => {
            const x = PX + i * BW, cx = x + BW / 2, text = formatUnits(value), isOver = r.resource.capacity !== undefined && value > r.resource.capacity;
            if (isOver) {
                over++;
                const pill = rounded({ x: x + 3, y: stripY + 2, width: BW - 6, height: 20 }, warn, warn, 10, 1.5);
                prims.push({ ...pill, paint: { ...pill.paint, 'fill-opacity': .15 } }, label(text, cx, stripY + 16, 11, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
            }
            else
                prims.push(label(text, cx, stripY + 16, 11, ink, value === 0 ? { ...muted, 'text-anchor': 'middle' } : { 'text-anchor': 'middle' }));
        });
        out.push(changed(r.entry, { x: left, y: r.y, width: LABEL_W + PLOT_GAP + n * BW, height: r.height }, prims, `${r.resource.title}: ${r.resource.capacity === undefined ? 'capacity missing' : 'capacity ' + formatUnits(r.resource.capacity)}${over ? `, over capacity in ${over} ${bucketWord === 'day' ? 'days' : bucketWord + 's'}` : ''}`));
    }
    // The assignments: one bar each, in the lane the load module gave it.
    for (const r of rows) {
        const laneTop = [];
        let acc = r.y + 4;
        r.laneHeight.forEach((h, k) => { laneTop[k] = acc; acc += h + 4; });
        for (const bar of r.bars) {
            const h = r.laneHeight[bar.a.lane], b = { x: PX + bar.a.first * BW + BAR_PAD, y: laneTop[bar.a.lane], width: (bar.a.last - bar.a.first + 1) * BW - 2 * BAR_PAD, height: h };
            const prims = [box(b, '#dbeafe', '#2563eb', 1)];
            bar.lines.forEach((t, j) => { if (t)
                prims.push(label(t, b.x + 6, b.y + 15 + 14 * j, 11, ink)); });
            out.push(changed(bar.entry, b, prims, `${bar.a.title}: ${formatDay(bar.a.from)} to ${formatDay(bar.a.to)}, ${formatUnits(bar.a.amount)} per ${load.bucket}`));
        }
    }
    // The key, then what is not drawn.
    let below = rowsBottom;
    if (owner && n && rows.length) {
        const pill = rounded({ x: left, y: rowsBottom + 12, width: 36, height: 20 }, warn, warn, 10, 1.5);
        out.push(mark(owner, view, 'load-key', { x: left, y: rowsBottom + 12, width: 120, height: 20 }, [{ ...pill, paint: { ...pill.paint, 'fill-opacity': .15 } }, label('over capacity', left + 44, rowsBottom + 26, 11, ink)], 'Key: a red outline means the load is over capacity'));
        below = rowsBottom + 32;
    }
    const listed = [];
    for (const node of looseIn)
        listed.push({ node, text: `${titleOf(node.definition.record)} (no resource)` });
    for (const r of rows)
        for (const a of r.resource.assignments) {
            const node = byRef.get(a.key);
            if (!node)
                continue;
            if (a.status === 'invalid')
                listed.push({ node, text: `${a.title} (check its dates and amount)` });
            else if (a.status === 'outside')
                listed.push({ node, text: `${a.title} (outside the range)` });
        }
    listed.forEach(({ node, text }, i) => {
        const yy = below + 28 + i * 22;
        out.push(changed(node, { x: left, y: yy - 14, width: graphLabelBounds(text, 0, 0, 13).width + 22, height: 18 }, [box({ x: left, y: yy - 10, width: 10, height: 10 }, 'none', '#94a3b8', 1.2), label(text, left + 16, yy, 13, ink)], titleOf(node.definition.record)));
    });
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: Math.max(plotRight, left + LABEL_W) + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * incident.timeline@1 (catalogue C109): a one-page record of an incident. A header (the view options severity, status, impact and lead),
 * a summary strip, then one row for each entry (an object) in time order with a rail down the middle: time as written, a kind badge, the
 * title, the state with its marker and who, and the runbook as a small line. The order, the checks and the summary figures come from
 * computeIncident (the rules are in INCIDENT-RULES.md); every other number is a fixed constant or the label estimate (graphLabelBounds), so
 * each program can compute the same picture: the formulas are in rendering-incident.md. Notes stand to the right.
 */
function incidentTimeline(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const itemsIn = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const byKey = new Map(itemsIn.map(n => [refKey(n.definition.ref), n]));
    const result = computeIncident(itemsIn.map(n => { const x = object(metadata(n.definition.record, 'x_incident')); return { key: refKey(n.definition.ref), title: titleOf(n.definition.record), time: x.time, kind: x.kind, who: x.who, state: x.state, runbook: x.runbook }; }));
    const ink = '#1e293b', rule = '#cbd5e1', faint = '#e2e8f0', slate = '#475569', red = '#b91c1c', green = '#15803d';
    const KINDS = { detected: ['#fef2f2', red], update: ['#f1f5f9', slate], hypothesis: ['#f5f3ff', '#6d28d9'], action: ['#eff6ff', '#1d4ed8'], mitigated: ['#fef3c7', '#b45309'], resolved: ['#dcfce7', green] };
    const STATUS = { open: ['#fef2f2', red], mitigated: ['#fef3c7', '#b45309'], resolved: ['#dcfce7', green] };
    const BADGE_W = 88, TITLE_W = 300;
    const text = (value) => typeof value === 'string' ? value.trim() : '';
    const wrap = (value, limit, size) => {
        const lines = [];
        let current = '';
        for (const word of value.split(/\s+/).filter(Boolean)) {
            if (current && graphLabelBounds(current + ' ' + word, 0, 0, size).width > limit) {
                lines.push(current);
                current = word;
            }
            else
                current = current ? current + ' ' + word : word;
        }
        if (current)
            lines.push(current);
        return lines.length ? lines : [''];
    };
    const plural = (n, one, many) => n === 1 ? one : many;
    const left = frame.x + 20, top = frame.y + 64;
    const timeW = Math.max(116, ...result.entries.map(e => graphLabelBounds(e.timeText || 'no time', 0, 0, 12).width));
    const railX = left + timeW + 14, badgeX = railX + 16, titleX = badgeX + BADGE_W + 12, right = titleX + TITLE_W, totalW = right - left;
    const out = [];
    const owner = itemsIn[0] ?? nodes[0];
    let y = top;
    // The header: the view options, shown as written.
    const severity = text(options.severity), status = text(options.status), lead = text(options.lead), impact = text(options.impact);
    if (owner && (severity || status || lead || impact)) {
        const prims = [];
        let x = left, height = 0;
        const pill = (word, fill, stroke) => {
            const w = graphLabelBounds(word, 0, 0, 12).width + 8;
            prims.push(rounded({ x, y, width: w, height: 22 }, fill, stroke, 11, 1), label(word, x + w / 2, y + 15, 12, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
            x += w + 8;
        };
        if (severity)
            pill('Severity: ' + severity, '#f1f5f9', slate);
        if (status) {
            const colours = STATUS[status] ?? ['#f1f5f9', slate];
            pill('Status: ' + status, colours[0], colours[1]);
        }
        if (lead) {
            prims.push(label('Lead: ' + lead, x + 4, y + 15, 12, ink));
        }
        if (severity || status || lead)
            height = 30;
        if (impact) {
            const lines = wrap('Impact: ' + impact, totalW, 12);
            lines.forEach((l, i) => prims.push(label(l, left, y + height + 14 + 16 * i, 12, ink)));
            height += 16 * lines.length + 4;
        }
        out.push(mark(owner, view, 'incident-header', { x: left, y, width: totalW, height }, prims, `Incident header${severity ? ', severity ' + severity : ''}${status ? ', status ' + status : ''}`));
        y += height + 12;
    }
    // The summary strip.
    const s = result.summary, minutes = (v) => v === undefined ? 'n/a' : `${v} min`;
    const parts = [`${s.count} ${plural(s.count, 'entry', 'entries')}`, `detected to mitigated: ${minutes(s.toMitigated)}`, `detected to resolved: ${minutes(s.toResolved)}`, `${s.openActions} open ${plural(s.openActions, 'action', 'actions')}`, `${s.openHypotheses} open ${plural(s.openHypotheses, 'hypothesis', 'hypotheses')}`];
    const summaryText = parts.join(' \u00b7 '), summaryLines = [];
    for (const part of parts) {
        const joined = summaryLines.length ? summaryLines[summaryLines.length - 1] + ' \u00b7 ' + part : part;
        if (summaryLines.length && graphLabelBounds(joined, 0, 0, 12).width <= totalW - 20)
            summaryLines[summaryLines.length - 1] = joined;
        else
            summaryLines.push(part);
    }
    const summaryH = 12 + 16 * summaryLines.length;
    if (owner) {
        out.push(mark(owner, view, 'incident-summary', { x: left, y, width: totalW, height: summaryH }, [box({ x: left, y, width: totalW, height: summaryH }, '#f1f5f9', rule, 1), ...summaryLines.map((l, i) => label(l, left + 10, y + 20 + 16 * i, 12, ink))], `Summary: ${summaryText}; minutes are whole minutes, rounded down`));
        y += summaryH + 16;
    }
    const rows = [];
    for (const e of result.entries) {
        const titleLines = wrap(e.title, TITLE_W, 13), stateWord = e.state ?? '', detail = !!(stateWord || e.who);
        const runLines = e.runbook ? wrap('runbook: ' + e.runbook, TITLE_W, 10) : [];
        const height = Math.max(34, 8 + 17 * titleLines.length + (detail ? 18 : 0) + 13 * runLines.length + 8);
        rows.push({ e, y, height, titleLines, runLines, detail });
        y += height;
    }
    if (owner && !rows.length) {
        out.push(mark(owner, view, 'incident-empty', { x: left, y, width: totalW, height: 24 }, [label('No entries yet: add elements with a time and a kind (x_incident.time, x_incident.kind).', left, y + 16, 14, ink)], 'No entries'));
    }
    if (owner && rows.length > 1) {
        const a = rows[0].y + 16, b = rows[rows.length - 1].y + 16;
        out.push(mark(owner, view, 'incident-rail', { x: railX - 1, y: a, width: 2, height: b - a }, [line([railX, a], [railX, b], rule, 2)], 'Time runs down the page'));
    }
    for (const r of rows) {
        const e = r.e, entry = byKey.get(e.key);
        if (!entry)
            continue;
        const prims = [];
        prims.push(label(e.timeText || 'no time', left, r.y + 20, 12, ink));
        // The dot on the rail: filled, or an empty red ring when the time cannot be read.
        prims.push(e.instant === undefined ? oval({ x: railX - 4, y: r.y + 12, width: 8, height: 8 }, 'none', red, 1.5) : oval({ x: railX - 4, y: r.y + 12, width: 8, height: 8 }, slate, slate, 1));
        const colours = e.kind ? KINDS[e.kind] : undefined, word = e.kind ?? (e.kindText ? 'unknown' : 'no kind');
        prims.push(colours ? rounded({ x: badgeX, y: r.y + 7, width: BADGE_W, height: 18 }, colours[0], colours[1], 9, 1) : rounded({ x: badgeX, y: r.y + 7, width: BADGE_W, height: 18 }, 'none', '#94a3b8', 9, 1, '3 2'), label(word, badgeX + BADGE_W / 2, r.y + 20, 11, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
        const rejected = e.state === 'rejected';
        r.titleLines.forEach((l, i) => {
            if (!l)
                return;
            const base = r.y + 21 + 17 * i;
            prims.push(label(l, titleX, base, 13, ink, { 'font-weight': 600 }));
            if (rejected)
                prims.push(line([titleX, base - 4.5], [titleX + graphLabelBounds(l, 0, 0, 13).width - 8, base - 4.5], red, 1.5));
        });
        const detailBase = r.y + 8 + 17 * r.titleLines.length + 13;
        let dx = titleX;
        if (e.state) {
            const cx = titleX + 6, cy = detailBase - 4, ring = { x: cx - 6, y: cy - 6, width: 12, height: 12 };
            if (e.state === 'open')
                prims.push(oval(ring, 'none', slate, 1.5));
            else if (e.state === 'rejected')
                prims.push(oval(ring, 'none', red, 1.5), line([cx - 3.5, cy - 3.5], [cx + 3.5, cy + 3.5], red, 1.5), line([cx - 3.5, cy + 3.5], [cx + 3.5, cy - 3.5], red, 1.5));
            else
                prims.push(oval(ring, green, green, 1.5));
            prims.push(label(e.state, titleX + 18, detailBase, 11, ink, { 'font-weight': 600 }));
            dx = titleX + 18 + graphLabelBounds(e.state, 0, 0, 11).width + 12;
        }
        if (e.who)
            prims.push(label(e.who, dx, detailBase, 11, ink, { opacity: .7 }));
        const runTop = r.y + 8 + 17 * r.titleLines.length + (r.detail ? 18 : 0);
        r.runLines.forEach((l, i) => prims.push(label(l, titleX, runTop + 11 + 13 * i, 10, ink, { opacity: .7 })));
        prims.push(line([left, r.y + r.height], [right, r.y + r.height], faint, 1));
        out.push(changed(entry, { x: left, y: r.y, width: totalW, height: r.height }, prims, `${e.timeText || 'no time'} ${word}: ${e.title}${e.state ? ', ' + e.state : ''}`));
    }
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(p => p) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return out;
}
/**
 * lineage.dataset@1 (catalogue C090): datasets and the links derived between them, drawn by the shared layered layout (ranks by the longest path, the
 * flow to the right: rendering-layout.md section 6) and the shared connector drawing; `decorateEdge` sets each arrow's line by its confidence and its two
 * captions (the transform, then the extracted day and source). This function adds what is particular to lineage: on each dataset a marker for a source or an
 * output and, in small text, its version and owner; and under the picture a key to the line styles. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the formulas are in rendering-lineage.md.
 */
function lineageDecorate(output, view) {
    const ink = '#1e293b', MARKERS = { source: { fill: '#dcfce7', stroke: '#15803d' }, output: { fill: '#ede9fe', stroke: '#6d28d9' } };
    const datasets = output.filter(e => e.definition.record.category !== 'relation' && e.definition.record.role === 'dataset');
    const decorated = output.map(entry => {
        if (!datasets.includes(entry))
            return entry;
        const x = object(metadata(entry.definition.record, 'x_lineage')), kind = lineageKind(x.kind), own = entry.item.bounds, extra = [];
        if (kind !== 'derived') {
            const w = graphLabelBounds(kind, 0, 0, 10).width, pill = { x: own.x + own.width - 20 - w, y: own.y - 8, width: w, height: 16 };
            extra.push(rounded(pill, MARKERS[kind].fill, MARKERS[kind].stroke, 8, 1), label(kind, pill.x + w / 2, pill.y + 12, 10, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
        }
        const detail = [str(x.version) ? 'version ' + str(x.version) : '', str(x.owner) ? 'owner ' + str(x.owner) : ''].filter(Boolean).join(' \u00b7 ');
        if (detail)
            extra.push(label(detail, own.x + 4, own.y + own.height + 13, 10, ink, { opacity: .7 }));
        return extra.length ? { ...entry, item: { ...entry.item, primitives: [...entry.item.primitives, ...extra] } } : entry;
    });
    const edges = output.filter(e => e.definition.record.category === 'relation');
    if (!datasets.length || !edges.length)
        return decorated;
    // The key: one sample line for each style, then (only when a link has none) the style of a link with no confidence.
    const states = [['observed', LINEAGE_DASH.observed], ['declared', LINEAGE_DASH.declared], ['inferred', LINEAGE_DASH.inferred]];
    if (edges.some(e => !str(object(metadata(e.definition.record, 'x_lineage')).confidence)))
        states.push(['not stated', '10 4 2 4 2 4']);
    const arrow = edges.flatMap(e => e.item.primitives).find((p) => p.kind === 'path' && p.paint.fill === 'none' && p.paint['stroke-width'] === 2.5), stroke = str(arrow?.paint.stroke, '#86415D');
    // All items are still in the one frame of this function (their transforms are the identity here; the view's placement moves them all together afterwards).
    const left = Math.min(...datasets.map(e => e.item.bounds.x)), bottom = Math.max(...datasets.map(e => e.item.bounds.y + e.item.bounds.height), ...edges.map(e => e.item.bounds.y + e.item.bounds.height)), top = bottom + 24;
    const prims = [label('Confidence:', left, top + 14, 11, ink, { 'font-weight': 600 })];
    let x = left + graphLabelBounds('Confidence:', 0, 0, 11).width + 12;
    for (const [name, dash] of states) {
        prims.push(line([x, top + 10], [x + 36, top + 10], stroke, 2.5, dash === 'solid' ? undefined : dash), label(name, x + 42, top + 14, 11, ink));
        x += 42 + graphLabelBounds(name, 0, 0, 11).width + 14;
    }
    return [...decorated, mark(datasets[0], view, 'lineage-key', { x: left, y: top, width: x - left, height: 24 }, prims, 'Key: the line of an arrow shows how sure the link is')];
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
    if (profile === 'kanban.board@1')
        return { entries: resolvedText(kanban(entries, all, frame), profile), diagnostics, unavailable };
    if (profile === 'flow.metrics@1')
        return { entries: resolvedText(flowMetrics(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'resource.load@1')
        return { entries: resolvedText(resourceLoad(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'sipoc.table@1')
        return { entries: resolvedText(sipoc(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'pdca.cycle@1')
        return { entries: resolvedText(pdcaCycle(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'dmaic.project@1')
        return { entries: resolvedText(dmaicProject(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'eightd.report@1')
        return { entries: resolvedText(eightdReport(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'whys.tree@1')
        return { entries: resolvedText(whysTree(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'irel.diagram@1')
        return { entries: resolvedText(irelDiagram(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'dd.diamond@1')
        return { entries: resolvedText(ddDiamond(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'smap.map@1')
        return { entries: resolvedText(smapMap(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'scen.board@1')
        return { entries: resolvedText(scenBoard(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'ost.tree@1')
        return { entries: resolvedText(ostTree(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'exp.record@1')
        return { entries: resolvedText(expRecord(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'impact.map@1')
        return { entries: resolvedText(impactMap(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'okr.tree@1')
        return { entries: resolvedText(okrTree(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'burndown.chart@1')
        return { entries: resolvedText(burndownChart(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'dod.sheet@1')
        return { entries: resolvedText(dodSheet(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'retro.board@1')
        return { entries: resolvedText(retroBoard(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'review.sheet@1')
        return { entries: resolvedText(reviewSheet(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'daily.board@1')
        return { entries: resolvedText(dailyBoard(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'backlog.list@1')
        return { entries: resolvedText(backlogList(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'pdpc.chart@1')
        return { entries: resolvedText(pdpcChart(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'a3.sheet@1')
        return { entries: resolvedText(a3Sheet(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'force.field@1')
        return { entries: resolvedText(forceField(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'incident.timeline@1')
        return { entries: resolvedText(incidentTimeline(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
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
    if (profile === 'lineage.dataset@1')
        output = lineageDecorate(output, view);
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