import { graphNodeDimensions } from './node-dimensions.js';
import { prepareRelationPresentation, relationCaption } from './relation-presentation.js';
import { center, identity, finiteBounds, changed, mark, memberRecords, endEntry, resolvedText, provisionalNodes, styled, edgeLabel, graphLabelBounds, decorateEdge, planRoutes, routingScore, boundaryPoint, layoutNative, regionFrames, graphAdornments, inlineInteractions } from './graph-common.js';
import { themeInfo } from '../../defaults/src/index.js';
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
import { computeBrain, brainCaption, BRAIN_PER_ROW } from '../../profiles/src/brain.js';
import { computeAffinity, affinityCaption, affinityCount, AFFINITY_PER_ROW } from '../../profiles/src/affinity.js';
import { computeNgt, ngtCaption, ngtCount, ngtNumber, ngtPeople } from '../../profiles/src/ngt.js';
import { computeOoo, oooCaption, oooStageName } from '../../profiles/src/ooo.js';
import { computeQplan, qplanCaption } from '../../profiles/src/qplan.js';
import { computeAdr, adrCaption } from '../../profiles/src/adr.js';
import { computeTm, tmCaption } from '../../profiles/src/tm.js';
import { computeCsf, csfCaption } from '../../profiles/src/csf.js';
import { computeAir, airCaption } from '../../profiles/src/air.js';
import { computeCte, cteCaption, cteName } from '../../profiles/src/cte.js';
import { computeRrp, rrpCaption } from '../../profiles/src/rrp.js';
import { computePm, pmCaption } from '../../profiles/src/pm.js';
import { computeSup, supCaption } from '../../profiles/src/sup.js';
import { computeVal, valCaption } from '../../profiles/src/val.js';
import { computeRbac, rbacCaption } from '../../profiles/src/rbac.js';
import { computeRunlin, runlinCaption } from '../../profiles/src/runlin.js';
import { computeProv, provCaption } from '../../profiles/src/prov.js';
import { computeTerm, termCaption } from '../../profiles/src/term.js';
import { computeReq, reqCaption } from '../../profiles/src/req.js';
import { computeChg, chgCaption } from '../../profiles/src/chg.js';
import { computeMon, monCaption, monFraction, monNumber } from '../../profiles/src/mon.js';
import { computeSlr, slrCaption, slrMargin } from '../../profiles/src/slr.js';
import { computeQfd, qfdBand, qfdCaption, qfdNumber } from '../../profiles/src/qfd.js';
import { computeKano, kanoCaption, KANO_ANSWERS, KANO_CATEGORIES } from '../../profiles/src/kano.js';
import { computeCohort, cohortCaption } from '../../profiles/src/cohort.js';
import { computeSpag, spagCaption, spagLengthText } from '../../profiles/src/spag.js';
import { computeCheck, checkCaption, checkNumber, tallyStrokes, tallyWidth, TALLY_HEIGHT, TALLY_OVERSHOOT } from '../../profiles/src/check.js';
import { computeMvote, mvoteCaption, mvoteItemCount, mvoteVoterCount, mvoteNumber } from '../../profiles/src/mvote.js';
import { computeExp, expCaption, expKindName, expOwnerText, expMethodText, expStatusText, expDateText, expSourceText, expReasonText, expDecisionText } from '../../profiles/src/exp.js';
import { computeImpact, impactCaption, impactKindName, impactOwnerText, impactMeasureText, impactStatusText, impactEvidenceText, IMPACT_LEVELS } from '../../profiles/src/impact.js';
import { computeOst, ostCaption, ostKindName, ostOwnerText, ostSourceText, ostEvidenceText, ostStatusText, ostResultText } from '../../profiles/src/ost.js';
import { computeOkr, okrCaption, okrPeriodText, okrOwnerText, okrStatusText, okrProgressText } from '../../profiles/src/okr.js';
import { computeBacklog, backlogCount } from '../../profiles/src/backlog.js';
import { computeDaily, dailyCount, dailyCaption } from '../../profiles/src/daily.js';
import { computeReview, reviewCount, reviewCaption, REVIEW_LINKS } from '../../profiles/src/review.js';
import { computeRetro, retroCount, retroCaption, RETRO_LINKS } from '../../profiles/src/retro.js';
import { computeDod, dodCount, dodCaption, DOD_LINKS } from '../../profiles/src/dod.js';
import { computeBurndown, burndownCaption, burndownAxis } from '../../profiles/src/burndown.js';
import { computeSpc, spcCaption, spcNumber } from '../../profiles/src/spc.js';
import { spcRange } from './spc-axis.js';
import { numberLabel, pointsPath, colors } from './data-common.js';
import { computeIrel, irelCaption, irelRadius, irelCentre } from '../../profiles/src/irel.js';
import { computeForce, forceName, forceCountText, forceWeight, FORCE_SIDES } from '../../profiles/src/force.js';
import { computeA3, a3Name, a3Description, a3OwnerText, a3MeasureText, a3CountsActions, A3_SECTIONS } from '../../profiles/src/a3.js';
import { array, object, str, num, pathValue, records, resolveRecord, refKey, titleOf } from './model.js';
import { graphLayout } from './graph-layouts.js';
import { wrapCell } from './table.js';
import { estimateText } from './text-estimate.js';
import { graphCatalogue } from './graph-catalogue.js';
import { nodeGlyph, coreCardText, metadata, arrowMarker, shadowPrimitive, line, label, box, oval, path, polygon, rounded } from './graph-glyphs.js';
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
/** Chebotko logical table card (`rendering-chebotko-logical.md`): the marker cell is as wide as its text, the name cell as wide as the widest `name: type`,
 * the queries the table serves wrap under the rows, and every height is exactly what is drawn. Widths use the label estimate, which is never narrower than the font. */
function chebotkoCard(entry, role, title, rows, width, textScale) {
    const m = (value) => estimateText(value, 12), queries = array(object(metadata(entry.definition.record, 'x_chebotko')).queries).map(String).filter(Boolean);
    const marker = Math.max(44, ...rows.map(r => m(r.cells?.[1] ?? '') + 20)), name = Math.max(0, ...rows.map(r => m(r.cells?.[0] ?? '') + 20));
    let w = Math.max(width, name + marker, ...queries.flatMap(q => q.split(/\s+/).map(word => m(word) + 42)));
    // The title wraps at spaces only: widen the card until every line of it fits its part of the header.
    for (let h = coreCardText(role, title, w, textScale); h.titleLines.some(l => estimateText(l, 15) > h.titleWidth); h = coreCardText(role, title, w, textScale))
        w += 20;
    const lines = queries.map(q => wrapCell(q, w - 42, m, Infinity).lines), head = coreCardText(role, title, w, textScale).height;
    const rowsEnd = head + rows.length * 22 + 5, count = lines.reduce((n, l) => n + l.length, 0);
    return { width: w, marker, queries: lines, head, rowsEnd, height: queries.length ? rowsEnd + 8 + 14 + count * 15 + (queries.length - 1) * 4 + 8 : rowsEnd + 10 };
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
    const card = decorated && profile === 'chebotko.logical@1' && typeof entry.appearance?.record.size !== 'object' ? chebotkoCard(entry, role, title, rows, bounds.width, textScale) : undefined;
    if (role === 'orm.facttype')
        bounds = { ...bounds, height: Math.max(bounds.height, 112 + rows.length * 24) };
    const levels = profile === 'dimensional.star@1' ? dimensionLevels(entry, all) : undefined, lanes = levels?.ok ? levels.links.length * 8 : 0;
    if (decorated)
        bounds = { ...bounds, height: Math.max(bounds.height, (58 + rows.length * 23 + new Set(rows.map(r => r.group)).size * 18) * Math.max(1, textScale) + (nativeCard ? coreCardText(role, title, bounds.width, textScale).height : 0)), width: Math.max(bounds.width, ...rows.map(r => Math.min(520, r.label.length * 7 * textScale + 24 + lanes))) };
    if (card)
        bounds = { ...bounds, width: card.width, height: card.height };
    const typed = role.startsWith('uaf.') || role.startsWith('req.') || role.startsWith('sysml.') || role.startsWith('soaml.') || ['uml.class', 'uml.device', 'uml.executionenv', 'uml.artifact', 'uml.interface', 'uml.enumeration', 'uml.stereotype', 'uml.metaclass', 'c4.component', 'c4.deploymentnode', 'sdl.signalset', 'sdl.procedure', 'flow.offpage', 'idef0.activity'].includes(role);
    const actorType = roleDescriptor(role)?.render.silhouette === 'actor';
    const typeName = str(roleDescriptor(role)?.render.text_label, role.slice(role.indexOf('.') + 1));
    const typeLines = typed ? wrapCell(`«${typeName}»`, Math.max(8, bounds.width - 24), value => value.length * 11 * textScale * .6, 64).lines : [];
    const titleLines = wrapCell(title, Math.max(8, bounds.width - 24), value => value.length * 15 * textScale * .6, 64).lines;
    const typeHeight = typeLines.length * 13 * textScale;
    const header = nativeCard ? coreCardText(role, title, bounds.width, textScale) : undefined;
    const headingHeight = header?.height ?? (12 + typeHeight + titleLines.length * 18 * textScale + 10);
    if (!card && !preserveBounds && pathValue(effective, 'size.height') === undefined && (decorated || typed && !actorType))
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
                const split = card ? bounds.x + bounds.width - card.marker : bounds.x + bounds.width * .35;
                primitives.push(box({ x: bounds.x, y: y - 17, width: bounds.width, height: 22 }, 'none', stroke, .7), line([split, y - 17], [split, y + 5], stroke, .7), label(row.cells[0] ?? '', bounds.x + 8, y, 12), label(row.cells[1] ?? '', split + 8, y, 12));
            }
            else
                primitives.push(label(row.label, bounds.x + 10, y, 13, '#1e293b', row.style));
            if (row.source)
                rowY.set(refKey(row.source.ref), y - 4);
        }
        if (card?.queries.length) {
            const top = bounds.y + card.rowsEnd + 8;
            primitives.push(line([bounds.x, top], [bounds.x + bounds.width, top], stroke, .8), label('QUERIES', bounds.x + 8, top + 14, 10, '#64748b'));
            let qy = top + 29;
            for (const lines of card.queries) {
                lines.forEach((text, i) => { if (!i)
                    primitives.push(label('•', bounds.x + 10, qy, 12, '#1e293b')); primitives.push(label(text, bounds.x + 24, qy, 12, '#1e293b')); qy += 15; });
                qy += 4;
            }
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
/** chebotko.conceptual@1 placement (`rendering-chebotko-conceptual.md`): the entities stand in one row on a common centre line, ordered so that related entities are neighbours.
 * A relationship between two neighbours is a diamond between them (the first of a pair); every other one is a diamond above the row, on its own level, joined to the tops of its entities. */
function chebotkoPlace(nodes, edges, all, span, frame, effective) {
    if (nodes.length < 2 || edges.some(e => array(object(metadata(e.definition.record, 'x_nary')).ends).length))
        return undefined;
    const rels = edges.flatMap(edge => { const a = endEntry(edge, 0, nodes, all), b = endEntry(edge, 1, nodes, all); return a && b ? [{ edge, a: nodes.indexOf(a), b: nodes.indexOf(b), hw: chebotkoHalf(edge, all, effective) }] : []; });
    const n = nodes.length;
    let order = nodes.map((_, i) => i);
    if (n <= 7) {
        // The order with the smallest sum of distances between the ends of each relationship; of equal ones, the first in the order the entities were written.
        let best = Infinity;
        const permute = (head, rest) => {
            if (!rest.length) {
                const at = new Map(head.map((v, i) => [v, i])), cost = rels.reduce((sum, r) => sum + Math.abs(at.get(r.a) - at.get(r.b)), 0);
                if (cost < best) {
                    best = cost;
                    order = head;
                }
                return;
            }
            rest.forEach((v, i) => permute([...head, v], rest.filter((_, j) => j !== i)));
        };
        permute([], order);
    }
    else {
        const seen = new Set(), walk = (i) => { if (seen.has(i))
            return; seen.add(i); order.push(i); for (const r of rels) {
            if (r.a === i)
                walk(r.b);
            else if (r.b === i)
                walk(r.a);
        } };
        order = [];
        nodes.forEach((_, i) => walk(i));
    }
    const at = new Map(order.map((v, i) => [v, i])), first = new Set(), straight = new Map();
    for (const r of rels) {
        const i = at.get(r.a), j = at.get(r.b), key = Math.min(i, j) + ':' + Math.max(i, j);
        if (Math.abs(i - j) === 1 && !first.has(key)) {
            first.add(key);
            straight.set(r.edge, Math.min(i, j));
        }
    }
    const F = order.map(v => Math.max(nodes[v].item.bounds.width, span(nodes[v])));
    const centre = [];
    order.forEach((v, i) => { const w = nodes[v].item.bounds.width, need = Math.max(...[...straight].filter(([, k]) => k === i - 1).map(([e]) => 2 * rels.find(r => r.edge === e).hw + 150), 300); centre.push(i ? centre[i - 1] + Math.max((F[i] + F[i - 1]) / 2 + 80, (w + nodes[order[i - 1]].item.bounds.width) / 2 + need) : frame.x + 32 + F[0] / 2); });
    // Arcs: shortest first, each on the lowest level where its x-range is free.
    const arcs = rels.filter(r => !straight.has(r.edge)).map(r => ({ ...r, i: at.get(r.a), j: at.get(r.b) })), levels = [], level = new Map();
    const mid = (r) => (centre[r.i] + centre[r.j]) / 2;
    for (const r of [...arcs].sort((p, q) => Math.abs(p.i - p.j) - Math.abs(q.i - q.j))) {
        const lo = Math.min(centre[r.i], centre[r.j], mid(r) - r.hw) - (r.i === r.j ? 60 : 0), hi = Math.max(centre[r.i], centre[r.j], mid(r) + r.hw) + (r.i === r.j ? 60 : 0);
        let k = 0;
        while (levels[k]?.some(([a, b]) => lo < b && a < hi))
            k++;
        (levels[k] ??= []).push([lo, hi]);
        level.set(r.edge, k);
    }
    const height = Math.max(...nodes.map(node => node.item.bounds.height)), top = frame.y + 64 + (levels.length ? 80 + (levels.length - 1) * 110 + Math.max(...arcs.map(r => r.hw)) * 32 / 58 + 12 : 0), line = top + height / 2;
    const moved = nodes.map((node, v) => { const b = node.item.bounds, i = at.get(v), next = { x: centre[i] - b.width / 2, y: line - b.height / 2, width: b.width, height: b.height }, m = node.item.transform, dx = next.x - b.x, dy = next.y - b.y; return { ...node, item: { ...node.item, bounds: next, transform: [m[0], m[1], m[2], m[3], m[4] + dx, m[5] + dy], hitTargets: node.item.hitTargets.map(hit => ({ ...hit, bounds: { ...hit.bounds, x: hit.bounds.x + dx, y: hit.bounds.y + dy } })) } }; });
    // Where the lines meet the top of an entity: left-going lines (longest at the left), then its own, then right-going (shortest first); 34 apart.
    const slots = new Map();
    order.forEach((v, i) => {
        const here = arcs.flatMap(r => [r.i === i ? { r, end: 0 } : undefined, r.j === i ? { r, end: 1 } : undefined]).filter((s) => !!s);
        const side = (s) => { const other = s.end === 0 ? s.r.j : s.r.i; return other < i ? -1 : other > i ? 1 : 0; }, length = (s) => Math.abs(s.r.i - s.r.j);
        const sorted = [...here].sort((p, q) => side(p) - side(q) || side(p) * (length(p) - length(q)) || p.end - q.end);
        const gap = Math.min(34, (nodes[v].item.bounds.width - 40) / Math.max(1, sorted.length - 1));
        sorted.forEach((s, k) => slots.set(refKey(s.r.edge.definition.ref) + ':' + s.end, centre[i] + (k - (sorted.length - 1) / 2) * gap));
    });
    const result = new Map();
    for (const r of arcs) {
        const topOf = (v) => line - nodes[v].item.bounds.height / 2, key = refKey(r.edge.definition.ref);
        result.set(r.edge, { x: mid(r), y: top - 80 - level.get(r.edge) * 110, hw: r.hw, ends: [[slots.get(key + ':0'), topOf(r.a)], [slots.get(key + ':1'), topOf(r.b)]] });
    }
    return { nodes: moved, arcs: result };
}
/** The line of one end of an arc: from the diamond's own edge to the entity top. */
function chebotkoArcLine(arc, i) {
    const hh = arc.hw * 32 / 58, p = arc.ends[i], dx = p[0] - arc.x, dy = p[1] - arc.y, k = 1 / (Math.abs(dx) / arc.hw + Math.abs(dy) / hh);
    return [[arc.x + dx * k, arc.y + dy * k], p];
}
/** Half the width of a Chebotko relationship diamond: 58, or wider when the caption would not fit in it. */
function chebotkoHalf(edge, all, effective) {
    return Math.max(58, Math.ceil(estimateText(relationCaption(edge, edgeLabel(edge, all), effective), 11) / 2 + 24));
}
function chen(entries, all, profile, diagnostics, unavailable, view, frame, effective) {
    const direct = (owner) => memberRecords(owner, all).filter(member => { const parent = resolveRecord(all, member.record.parent ?? pathValue(member.record, 'content.parent'), member.file); return !parent || refKey(parent.ref) === refKey(owner.definition.ref); });
    const ovalW = (member) => profile === 'chebotko.conceptual@1' ? Math.max(135, Math.ceil(estimateText(titleOf(member.record), 13)) + 30) : 135;
    const span = (owner, level = 0, trail = new Set()) => { const key = refKey(owner.definition.ref); if (level > 8 || trail.has(key))
        return 155; const next = new Set(trail); next.add(key); const children = direct(owner); return Math.max(owner.definition.record.role === 'field' ? ovalW(owner.definition) + 20 : 155, children.reduce((sum, member) => sum + span({ ...owner, definition: member }, level + 1, next), 0)); };
    const originals = entries.filter(e => e.definition.record.category !== 'relation'), attributeWidth = Math.max(240, ...originals.map(node => span(node))), edges = entries.filter(e => e.definition.record.category === 'relation'), laid = layoutGraph(originals, edges, all, profile, frame, view, { ...effective, layout: { ...object(effective?.layout ?? view.record.layout), gap: attributeWidth + 80, row_gap: 360 } }), placed = profile === 'chebotko.conceptual@1' ? chebotkoPlace(laid, edges, all, node => span(node), frame, effective) : undefined, nodes = placed?.nodes ?? laid;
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
                const meta = object(metadata(member.record, 'x_chen')), bounds = { x: cursor + (spans[i] - ovalW(member)) / 2, y: parentBounds.y + parentBounds.height + 70, width: ovalW(member), height: 48 };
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
    const arcLabels = [], arcSegments = [...(placed?.arcs ?? [])].flatMap(([e, a]) => a.ends.map((_, i) => [e, i, ...chebotkoArcLine(a, i)]));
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
        const arc = placed?.arcs.get(edge), caption = relationCaption(edge, edgeLabel(edge, all), effective), hw = placed ? chebotkoHalf(edge, all, effective) : 58, hh = hw * 32 / 58;
        const centers = arc ? [...arc.ends] : participants.map(n => center(n.item.bounds)), x = arc ? arc.x : centers.reduce((sum, p) => sum + p[0], 0) / centers.length, y = arc ? arc.y : centers.reduce((sum, p) => sum + p[1], 0) / centers.length;
        const b = { x: x - hw, y: y - hh, width: 2 * hw, height: 2 * hh }, ps = [];
        const meta = object(metadata(edge.definition.record, 'x_chen'));
        if (arc) {
            // From the diamond's own edge to the top of the entity; the cardinality beside the line near the entity (above a shallow line, outside a steep one).
            arc.ends.forEach((p, i) => {
                const from = chebotkoArcLine(arc, i)[0], dx = p[0] - x, dy = p[1] - y, card = object(meta[i === 0 ? 'from' : 'to']);
                ps.push(line(from, p));
                if (card.min === undefined && card.max === undefined)
                    return;
                const text = `(${card.min ?? '?'},${card.max ?? '?'})`, w = estimateText(text, 11) + 4, flat = Math.abs(dx) >= Math.abs(dy), side = dx >= 0 ? 1 : -1;
                // The first place along the line (from the diamond) where the text touches no other line and no other cardinality.
                const box = (t) => { const ax = from[0] + (p[0] - from[0]) * t, ay = from[1] + (p[1] - from[1]) * t, cx = flat ? ax : ax + side * (w / 2 + 8), cy = flat ? ay - 6 - Math.abs(dy / dx) * w / 2 : ay + 4; return { x: cx - w / 2, y: cy - 11, width: w, height: 14 }; };
                const clear = (b) => !arcLabels.some(o => b.x < o.x + o.width && o.x < b.x + b.width && b.y < o.y + o.height && o.y < b.y + b.height) && !arcSegments.some(([e, k, a, c]) => (e !== edge || k !== i) && Array.from({ length: 41 }, (_, n) => [a[0] + (c[0] - a[0]) * n / 40, a[1] + (c[1] - a[1]) * n / 40]).some(q => q[0] >= b.x - 2 && q[0] <= b.x + b.width + 2 && q[1] >= b.y - 2 && q[1] <= b.y + b.height + 2));
                const t = [.3, .4, .5, .6, .7, .2, .8].find(n => clear(box(n))) ?? .3, spot = box(t);
                arcLabels.push(spot);
                ps.push(label(text, spot.x + w / 2, spot.y + 11, 11, '#1e293b', { 'text-anchor': 'middle' }));
            });
            ps.push(polygon([[x, b.y], [b.x + b.width, y], [x, b.y + b.height], [b.x, y]]));
            if (meta.identifying)
                ps.push(polygon([[x, b.y + 5], [b.x + b.width - 8, y], [x, b.y + b.height - 5], [b.x + 8, y]], 'none'));
            if (caption)
                ps.push(label(caption, x, y + 4, 11, '#1e293b', { 'text-anchor': 'middle' }));
            result.push(changed(edge, finiteBounds([Math.min(b.x, ...arc.ends.map(p => p[0])), Math.min(b.y, ...arc.ends.map(p => p[1]))], [Math.max(b.x + b.width, ...arc.ends.map(p => p[0])), Math.max(b.y + b.height, ...arc.ends.map(p => p[1]))], 12), ps, `Chebotko relationship above the row; ${participants.length} participants`));
            continue;
        }
        participants.forEach((node, i) => {
            const p = center(node.item.bounds);
            const near = boundaryPoint(b, p), far = boundaryPoint(node.item.bounds, [x, y]);
            ps.push(line(near, far));
            const cardinality = object(meta[i === 0 ? 'from' : 'to']);
            const extra = object(array(object(metadata(edge.definition.record, 'x_nary')).ends)[i - 2]);
            const annotation = i > 1 ? [extra.role, extra.multiplicity].filter(Boolean).join(' ') : cardinality.min !== undefined || cardinality.max !== undefined ? `(${cardinality.min ?? '?'},${cardinality.max ?? '?'})` : '';
            if (annotation)
                ps.push(placed ? label(annotation, (near[0] + far[0]) / 2, y - 5, 11, '#1e293b', { 'text-anchor': 'middle' }) : label(annotation, (x + p[0]) / 2, (y + p[1]) / 2 - 5, 11));
        });
        ps.push(polygon([[x, b.y], [b.x + b.width, y], [x, b.y + b.height], [b.x, y]]));
        if (meta.identifying)
            ps.push(polygon([[x, b.y + 5], [b.x + b.width - 8, y], [x, b.y + b.height - 5], [b.x + 8, y]], 'none'));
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
 * ooo.record@1 (catalogue C036): one 1-2-4-All record. A header band holds the prompt and the minutes as written; under it four stage columns stand left to right in the fixed order solo,
 * pairs, fours, all (a stage that was not written is an empty dashed column labelled with its word). The entries (objects) held by a stage are cards stacked in its column in the order written,
 * each with a coloured stripe for its stage, the who text above the title and the note under it. The links (sysml.trace connectors, written from the earlier entry to the later entry it fed) are
 * straight, drawn under the cards between the facing edges, each with a small number badge near its start; the numbered list under the caption gives each link as "n. from to to", so no
 * authored text is ever left out for lack of room (the links may cross other cards or links). A stage with an unknown or repeated word and the entries in no stage stand in dashed extra columns
 * after the four. The columns, the numbers, the checks and the caption come from computeOoo (the rules are in OOO-RULES.md); nothing ranks an entry or says that a stage was completed. Every number
 * is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-one-two-four-all.md. Notes stand to the right.
 */
function oooRecord(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), stagesIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), stageByKey = new Map(stagesIn.map(c => [key(c), c]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeOoo(stagesIn.map(c => { const x = object(metadata(c.definition.record, 'x_ooo')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, stage: x.stage, note: x.note, members: memberRecords(c, all).map(m => refKey(m.ref)) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_ooo')); return { key: key(n), title: titleOf(n.definition.record), who: x.who, note: x.note }; }), linkEnds.flatMap(([e, p]) => p ? [{ key: key(e), from: key(p[0]), to: key(p[1]) }] : []), options.prompt);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', prompt = trimmed(options.prompt), minutes = trimmed(options.minutes);
    const COL_GAP = 16, COL_PAD = 12, CARD_MIN = 184, PAD = 10, STRIPE = 5, GAP_Y = 40, MIN_H = 56, MIN_COL = 120, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, NAME = 14, NAME_LINE = 17;
    const BADGE_R = 9, BADGE_AT = 24, BADGE_STEP = 20, HEAD = 10, HEAD_HALF = 4, SHIFT = 6, LIST_LINE = 17, LIST_GAP = 6, LIST_INDENT = 28, LIST_SIZE = 13, PROMPT = 16, PROMPT_LINE = 20, BAND_PAD = 8, BAND_GAP = 16;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', blue = '#1d4ed8';
    const stripes = ['#3b82f6', '#f59e0b', '#8b5cf6', '#10b981'];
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const left = frame.x + 32, top = frame.y + 64;
    const owner = objects[0] ?? stagesIn[0] ?? nodes[0];
    if (!owner) {
        for (const e of edges)
            out.push(e);
        return [...out, ...nodes];
    }
    // The width of a card: 184, or more when one word of the card (or of a column head) is wider than the room for text.
    const cardTexts = result.entries.flatMap(r => [[r.title, TITLE], [r.who, SMALL], [r.note, SMALL]]), headTexts = result.columns.flatMap(c => [[c.title || (c.stage ? oooStageName(c.stage) : ''), NAME], [c.note, SMALL]]);
    const need = Math.max(...cardTexts.map(([t, s]) => widest(t, s) + 2 * PAD + STRIPE), ...headTexts.map(([t, s]) => widest(t, s)));
    const CARD_W = Math.max(CARD_MIN, need), COL_W = CARD_W + 2 * COL_PAD, textW = CARD_W - 2 * PAD - STRIPE;
    const n = result.columns.length, totalW = n * COL_W + (n - 1) * COL_GAP, right = left + totalW, colX = (i) => left + i * (COL_W + COL_GAP);
    // The header band: the prompt, then the minutes as written; as wide as the columns, or wider when a word needs it.
    const bandW = Math.max(totalW, widest(prompt, PROMPT) + 2 * PAD, widest(minutes ? 'Minutes: ' + minutes : '', TITLE) + 2 * PAD), bandText = bandW - 2 * PAD;
    const promptLines = prompt ? wrap(prompt, bandText, PROMPT) : [], minutesLines = minutes ? wrap('Minutes: ' + minutes, bandText, TITLE) : [];
    let colsTop = top;
    if (promptLines.length || minutesLines.length) {
        const height = BAND_PAD + (promptLines.length ? 16 + PROMPT_LINE * promptLines.length : 0) + (minutesLines.length ? 4 + TITLE_LINE * minutesLines.length : 0) + BAND_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let cy = top + BAND_PAD;
        if (promptLines.length) {
            prims.push(label('Prompt', left + PAD, cy + SMALL, SMALL, ink, { 'font-weight': 600, opacity: .75 }));
            cy += 16;
            promptLines.forEach((l, j) => { if (l)
                prims.push(label(l, left + PAD, cy + PROMPT + PROMPT_LINE * j, PROMPT, ink, { 'font-weight': 700 })); });
            cy += PROMPT_LINE * promptLines.length;
        }
        minutesLines.forEach((l, j) => prims.push(label(l, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'ooo-prompt', b, prims, [prompt ? 'Prompt: ' + prompt : '', minutes ? 'Minutes: ' + minutes : ''].filter(Boolean).join('. ')));
        colsTop = top + height + BAND_GAP;
    }
    // The cards.
    const info = new Map(result.entries.flatMap(r => {
        const entry = byKey.get(r.key);
        if (!entry)
            return [];
        const whoLines = r.who ? wrap(r.who, textW, SMALL) : [], titleLines = wrap(r.title, textW, TITLE), noteLines = r.note ? wrap(r.note, textW, SMALL) : [];
        return [[r.key, { r, entry, whoLines, titleLines, noteLines, height: Math.max(MIN_H, PAD + SMALL_LINE * whoLines.length + (whoLines.length ? 2 : 0) + TITLE_LINE * titleLines.length + (noteLines.length ? 4 + SMALL_LINE * noteLines.length : 0) + PAD) }]];
    }));
    // The column heads inside the columns: the name of the stage (the title as written, or the stage word with a capital letter) and the note; "No stage" for the entries in no stage.
    const heads = result.columns.map(c => {
        const lines = [];
        const add = (text, size, italic) => { for (const l of wrap(text, CARD_W, size))
            lines.push({ text: l, size, italic }); };
        add(c.role === 'loose' ? 'No stage' : c.title || (c.stage ? oooStageName(c.stage) : '-'), NAME, false);
        if (c.note)
            add(c.note, SMALL, true);
        return { lines, height: lines.reduce((s, l) => s + (l.size === NAME ? NAME_LINE : SMALL_LINE), 0) };
    });
    const colInner = result.columns.map((c, i) => 12 + heads[i].height + 8 + c.entries.filter(k => info.has(k)).reduce((s, k, j) => s + (j ? GAP_Y : 0) + info.get(k).height, 0) + 12);
    const colH = Math.max(MIN_COL, ...colInner);
    const boxes = new Map(), colOut = [];
    result.columns.forEach((c, i) => {
        const x = colX(i), b = { x, y: colsTop, width: COL_W, height: colH };
        const prims = [rounded(b, '#f1f5f9', line_, 6, 1, c.role === 'fixed' && c.written ? undefined : '6 4')];
        let y = colsTop + 12;
        for (const l of heads[i].lines) {
            const step = l.size === NAME ? NAME_LINE : SMALL_LINE;
            prims.push(label(l.text, x + COL_PAD, y + l.size, l.size, ink, { ...(l.size === NAME ? { 'font-weight': 600 } : {}), ...(l.italic ? { 'font-style': 'italic' } : {}) }));
            y += step;
        }
        y += 8;
        for (const k of c.entries) {
            const card = info.get(k);
            if (!card)
                continue;
            boxes.set(k, { x: x + COL_PAD, y, width: CARD_W, height: card.height });
            y += card.height + GAP_Y;
        }
        const count = `${c.entries.length} ${c.entries.length === 1 ? 'entry' : 'entries'}`;
        const description = c.role === 'fixed' ? `Stage ${i + 1} of 4: ${c.title || oooStageName(c.stage)}${c.written ? '' : ' (not written)'}, ${count}`
            : c.role === 'loose' ? `Entries in no stage, ${count}` : `${c.role === 'repeat' ? 'Stage written twice' : 'Stage with an unknown word'}: ${c.title}, ${count}`;
        const entry = c.key ? stageByKey.get(c.key) : undefined;
        colOut.push(entry ? changed(entry, b, prims, description) : mark(owner, view, 'ooo-column-' + (c.role === 'loose' ? 'none' : c.stage ?? i) + (c.role === 'fixed' ? '' : '-' + i), b, prims, description));
    });
    const colsBottom = colsTop + colH;
    // The cards.
    const cardOut = [];
    for (const r of result.entries) {
        const card = info.get(r.key), b = boxes.get(r.key);
        if (!card || !b)
            continue;
        const known = r.rank === undefined ? '#94a3b8' : stripes[r.rank], tx = b.x + PAD + STRIPE;
        const prims = [rounded(b, '#ffffff', slate, 8, 1.5), box({ x: b.x + 1, y: b.y + 8, width: STRIPE, height: b.height - 16 }, known, 'none', 0)];
        let c = b.y + PAD;
        card.whoLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + SMALL + SMALL_LINE * i, SMALL, ink, { 'font-weight': 600, opacity: .75 })); });
        c += SMALL_LINE * card.whoLines.length + (card.whoLines.length ? 2 : 0);
        card.titleLines.forEach((l, i) => { if (l)
            prims.push(label(l, tx, c + TITLE + TITLE_LINE * i, TITLE, ink, { 'font-weight': 600 })); });
        c += TITLE_LINE * card.titleLines.length;
        card.noteLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + SMALL + SMALL_LINE * i, SMALL, ink, { opacity: .7 })));
        cardOut.push(changed(card.entry, b, prims, `Entry: ${r.title}` + (r.who ? ', ' + r.who : '') + (r.note ? ': ' + r.note : '')));
    }
    // The links: along the line between the centres of the two cards, from the edge of the first to the edge of the second; two links between the same two entries (one each way) are each
    // moved 6 to the right of the way they go. The badge stands on the link 24 from its start (half the length of a short link), moved a further 6 to the right when the link has one the other way; when it would touch an earlier badge or a card it is moved 20 at a time along the link, first on from the start and then back from the end.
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
        linkOut.push(changed(edge, bounds, prims, `Link ${link.number}: ${titleOf(pair[0].definition.record)} fed ${titleOf(pair[1].definition.record)}`));
        const d0 = Math.min(BADGE_AT, l2 / 2), at0 = [round(p0[0] + d[0] * d0 + sx), round(p0[1] + d[1] * d0 + sy)];
        const at = [...Array(4).keys()].flatMap(k => [d0 + BADGE_STEP * k, l2 - d0 - BADGE_STEP * k]).filter(dist => dist > 0 && dist < l2).map((dist) => [round(p0[0] + d[0] * dist + sx), round(p0[1] + d[1] * dist + sy)])
            .find(c => !badges.some(o => Math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2) && ![...boxes.values()].some(r => Math.hypot(c[0] - Math.min(Math.max(c[0], r.x), r.x + r.width), c[1] - Math.min(Math.max(c[1], r.y), r.y + r.height)) < BADGE_R + 2)) ?? at0;
        badges.push(at);
        const text = String(link.number), bb = { x: round(at[0] - BADGE_R), y: round(at[1] - BADGE_R), width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'ooo-badge-' + link.number, bb, [oval(bb, '#ffffff', ink, 1.5), label(text, at[0], round(at[1] + 4), SMALL, ink, { 'font-weight': 600, 'text-anchor': 'middle' })], `Link ${link.number}`));
    }
    // The caption under the columns, the numbered list under the caption, and the notes to the right.
    const caption = oooCaption(result), strip = { x: left, y: colsBottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'ooo-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = strip.y + strip.height + 20;
    const listW = Math.max(totalW, ...result.links.flatMap(l => { const a = byKey.get(l.from), z = byKey.get(l.to); return a && z ? [LIST_INDENT + widest(titleOf(a.definition.record), LIST_SIZE), LIST_INDENT + widest(titleOf(z.definition.record), LIST_SIZE)] : []; }));
    for (const link of result.links) {
        const a = byKey.get(link.from), z = byKey.get(link.to);
        if (!a || !z)
            continue;
        const text = `${titleOf(a.definition.record)} to ${titleOf(z.definition.record)}`, lines = wrap(text, listW - LIST_INDENT, LIST_SIZE), b = { x: left, y, width: listW, height: LIST_LINE * lines.length };
        out.push(mark(owner, view, 'ooo-list-' + link.number, b, [label(`${link.number}.`, left, y + 13, LIST_SIZE, ink, { 'font-weight': 600 }), ...lines.map((l, i) => label(l, left + LIST_INDENT, y + 13 + LIST_LINE * i, LIST_SIZE, ink))], `${link.number}. ${text}`));
        y += b.height + LIST_GAP;
    }
    let noteY = colsTop;
    for (const note of notesIn) {
        const b = { x: Math.max(right, left + bandW) + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...colOut, ...linkOut, ...cardOut, ...badgeOut, ...out];
}
/**
 * qplan.sheet@1 (catalogue C071): one quality plan. A header band holds the plan name and the scope as written; under it stands one table with the columns Step, Characteristic, Method, Acceptance criterion,
 * Owner and Evidence. Each step is one block of rows (as many rows as the longest of its four lists, at least one): the step cell (number, name, note) and the owner cell span the block, the lists are
 * aligned by position. The links (sysml.trace connectors, written from the earlier step to the later step it feeds) are small arrows in a flow column to the left of the table, each with a number badge
 * (the badge conventions of the 1-2-4-All record); the numbered list under the caption gives each link as "n. A feeds B", so no authored text is ever left out. Columns and rows grow to hold every word.
 * The steps, the numbers, the checks and the caption come from computeQplan (the rules are in QPLAN-RULES.md); nothing certifies a plan or says that a criterion was met. Every number is a fixed constant
 * or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-quality-plan.md. Notes stand to the right.
 */
function qplanSheet(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const linkEnds = edges.map(e => { const a = endEntry(e, 0, objects, all), b = endEntry(e, 1, objects, all); return [e, a && b ? [a, b] : undefined]; });
    const result = computeQplan(objects.map(n => { const x = object(metadata(n.definition.record, 'x_qplan')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, number: x.number, owner: x.owner, note: x.note, characteristics: x.characteristics, methods: x.methods, criteria: x.criteria, evidence: x.evidence }; }), linkEnds.flatMap(([e, p]) => p ? [{ key: key(e), from: key(p[0]), to: key(p[1]) }] : []), options.plan);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', plan = trimmed(options.plan), scope = trimmed(options.qplan_scope);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16;
    const LANE0 = 16, LANE_STEP = 22, BADGE_R = 9, HEAD = 10, HEAD_HALF = 4, LIST_LINE = 17, LIST_GAP = 6, LIST_INDENT = 28, LIST_SIZE = 13;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const steps = result.steps, left = frame.x + 32, top = frame.y + 64;
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['Step', 'Characteristic', 'Method', 'Acceptance criterion', 'Owner', 'Evidence'], base = [160, 160, 140, 160, 110, 140];
    const colW = heads.map((h, c) => Math.max(base[c], widest(h, SMALL) + 2 * CELL_PAD, ...steps.flatMap(s => c === 0 ? [widest(s.number, TITLE), widest(s.title, TITLE), widest(s.note, SMALL)] : c === 4 ? [widest(s.owner, TEXT)]
        : s.rows.map(r => widest([r.characteristic, r.method, r.criterion, r.evidence][c === 1 ? 0 : c === 2 ? 1 : c === 3 ? 2 : 3], TEXT))).map(w => w + 2 * CELL_PAD)));
    const tableW = colW.reduce((a, b) => a + b, 0), L = result.links.length, flowW = L ? LANE0 + LANE_STEP * (L - 1) + BADGE_R + 12 : 0, totalW = flowW + tableW;
    const tableX = left + flowW, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The header band: the plan name, then the scope as written; as wide as flow column and table, or wider when a word needs it.
    const bandW = Math.max(totalW, 360, widest(plan, 16) + 2 * PAD, widest(scope ? 'Scope: ' + scope : '', TITLE) + 2 * PAD), bandText = bandW - 2 * PAD;
    const planLines = plan ? wrap(plan, bandText, 16) : [], scopeLines = scope ? wrap('Scope: ' + scope, bandText, TITLE) : [];
    let y = top;
    if (planLines.length || scopeLines.length) {
        const height = CARD_PAD + 20 * planLines.length + (planLines.length && scopeLines.length ? 4 : 0) + TITLE_LINE * scopeLines.length + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        planLines.forEach((l, j) => prims.push(label(l, left + PAD, top + CARD_PAD + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        const sy = top + CARD_PAD + 20 * planLines.length + (planLines.length ? 4 : 0);
        scopeLines.forEach((l, j) => prims.push(label(l, left + PAD, sy + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'qplan-band', b, prims, [plan ? 'Plan: ' + plan : '', scope ? 'Scope: ' + scope : ''].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const blockOut = [];
    blockOut.push(mark(owner, view, 'qplan-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', ')));
    // The blocks: the heights of the rows from the longest cell, the block no lower than the step cell and the owner cell need.
    let ry = y + headH;
    const blocks = new Map();
    steps.forEach((s, i) => {
        const cells = (r) => [r.characteristic, r.method, r.criterion, r.evidence].map((t, k) => t ? wrap(t, colW[k === 0 ? 1 : k === 1 ? 2 : k === 2 ? 3 : 5] - 2 * CELL_PAD, TEXT) : []);
        const count = Math.max(1, s.rows.length), grid = s.rows.map(cells);
        const heights = Array.from({ length: count }, (_, j) => Math.max(MIN_ROW, 2 * CELL_PAD + LINE * Math.max(0, ...(grid[j] ?? []).map(l => l.length))));
        const numLines = [s.number], titleLines = s.title ? wrap(s.title, colW[0] - 2 * CELL_PAD, TITLE) : [], noteLines = s.note ? wrap(s.note, colW[0] - 2 * CELL_PAD, SMALL) : [], ownerLines = s.owner ? wrap(s.owner, colW[4] - 2 * CELL_PAD, TEXT) : [];
        const need = Math.max(2 * CELL_PAD + TITLE_LINE * (numLines.length + titleLines.length) + SMALL_LINE * noteLines.length, 2 * CELL_PAD + LINE * ownerLines.length);
        const have = heights.reduce((a, b) => a + b, 0);
        if (have < need)
            heights[count - 1] += need - have;
        const height = Math.max(have, need), bounds = { x: tableX, y: ry, width: tableW, height }, p = [];
        p.push(rounded({ x: colX[0], y: ry, width: colW[0], height }, '#f1f5f9', pale, 4, 1));
        let ty = ry + CELL_PAD;
        p.push(label(s.number, colX[0] + CELL_PAD, ty + TITLE, TITLE, ink, { 'font-weight': 700 }));
        ty += TITLE_LINE;
        titleLines.forEach((l, j) => p.push(label(l, colX[0] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 600 })));
        ty += TITLE_LINE * titleLines.length;
        noteLines.forEach((l, j) => p.push(label(l, colX[0] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        p.push(rounded({ x: colX[4], y: ry, width: colW[4], height }, '#ffffff', pale, 4, 1));
        ownerLines.forEach((l, j) => p.push(label(l, colX[4] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        let rowY = ry;
        for (let j = 0; j < count; j++) {
            [1, 2, 3, 5].forEach((c, k) => {
                p.push(rounded({ x: colX[c], y: rowY, width: colW[c], height: heights[j] }, '#ffffff', pale, 4, 1));
                (grid[j]?.[k] ?? []).forEach((l, m) => p.push(label(l, colX[c] + CELL_PAD, rowY + CELL_PAD + TEXT + LINE * m, TEXT, ink)));
            });
            rowY += heights[j];
        }
        const e = byKey.get(s.key);
        blocks.set(s.key, { top: ry, height });
        blockOut.push(e ? changed(e, bounds, p, `Step ${s.number}: ${s.title}` + (s.owner ? `, owner ${s.owner}` : '') + `, ${s.controls} ${s.controls === 1 ? 'control' : 'controls'}`) : mark(owner, view, 'qplan-step-' + i, bounds, p, `Step ${s.number}`));
        ry += height;
    });
    const tableBottom = ry;
    // The links: a small arrow in the flow column, from the middle of the block of the earlier step to the middle of the block of the later step (several links that start or end at one step are 8 apart around the middle), in a lane of its own (22 apart, the first 16 from the left), arrowhead pointing into the table; the badge stands on the middle of the lane.
    const linkOut = [], badgeOut = [], drawn = new Set(), byPair = new Map(result.links.map(l => [l.from + '\u0000' + l.to, l]));
    for (const [edge, pair] of linkEnds) {
        if (!pair)
            continue;
        const id = key(pair[0]) + '\u0000' + key(pair[1]), link = byPair.get(id), a = blocks.get(key(pair[0])), z = blocks.get(key(pair[1]));
        if (!link || !a || !z || drawn.has(id))
            continue;
        drawn.add(id);
        const spread = (side) => { const group = result.links.filter(l => l[side] === link[side]); return (group.indexOf(link) - (group.length - 1) / 2) * 8; };
        const lane = left + LANE0 + LANE_STEP * (link.number - 1), ya = round(a.top + a.height / 2 + spread('from')), yz = round(z.top + z.height / 2 + spread('to')), base = tableX - HEAD;
        const prims = [path(`M${tableX},${ya}H${lane}V${yz}H${base}`, 'none', slate, 1.5), polygon([[tableX, yz], [base, yz - HEAD_HALF], [base, yz + HEAD_HALF]], slate, slate, 1)];
        const sa = byKey.get(key(pair[0])), sz = byKey.get(key(pair[1]));
        linkOut.push(changed(edge, { x: lane, y: ya, width: tableX - lane, height: yz - ya }, prims, `Link ${link.number}: ${sa ? titleOf(sa.definition.record) : ''} feeds ${sz ? titleOf(sz.definition.record) : ''}`));
        const mid = round((ya + yz) / 2), bb = { x: lane - BADGE_R, y: mid - BADGE_R, width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'qplan-badge-' + link.number, bb, [oval(bb, '#ffffff', ink, 1.5), label(String(link.number), lane, round(mid + 4), SMALL, ink, { 'font-weight': 600, 'text-anchor': 'middle' })], `Link ${link.number}`));
    }
    // The caption under the table, the numbered list under the caption, and the notes to the right.
    const caption = qplanCaption(result), strip = { x: left, y: tableBottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'qplan-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    const named = new Map(steps.map(s => [s.key, s.title ? `${s.number} ${s.title}` : s.number]));
    const listW = Math.max(totalW, ...result.links.flatMap(l => [LIST_INDENT + widest(named.get(l.from) ?? '', LIST_SIZE), LIST_INDENT + widest(named.get(l.to) ?? '', LIST_SIZE)]));
    let ly = strip.y + strip.height + 20;
    for (const link of result.links) {
        const text = `${named.get(link.from)} feeds ${named.get(link.to)}`, lines = wrap(text, listW - LIST_INDENT, LIST_SIZE), b = { x: left, y: ly, width: listW, height: LIST_LINE * lines.length };
        out.push(mark(owner, view, 'qplan-list-' + link.number, b, [label(`${link.number}.`, left, ly + 13, LIST_SIZE, ink, { 'font-weight': 600 }), ...lines.map((l, i) => label(l, left + LIST_INDENT, ly + 13 + LIST_LINE * i, LIST_SIZE, ink))], `${link.number}. ${text}`));
        ly += b.height + LIST_GAP;
    }
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: left + Math.max(bandW, totalW) + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the plan (text, rectangles and ellipses; other shapes are not moved).
        const dx = b.x - note.item.bounds.x, dy = b.y - note.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...blockOut, ...linkOut, ...badgeOut, ...noteOut];
}
/**
 * adr.log@1 (catalogue C087): one architecture decision log. A header band holds the log name (and the optional note) as written; under it the records stand as cards, one under the other in the order written. A card holds
 * a coloured chip with the status word, the number, the title, the date and the sections Context, Decision, Alternatives (one bullet each), Rationale and Consequences, each only when it was written. The supersession links
 * (sysml.trace connectors, written from the NEWER record to the OLDER one) are arrows in a column to the left of the cards, each with a number badge (the conventions of the quality plan); the numbered list under the caption
 * gives each as "n. A supersedes B", so no authored text is ever left out. Cards grow to hold every word. The records, the checks and the caption come from computeAdr (the rules are in ADR-RULES.md); nothing here decides or
 * judges a decision. Every number is a fixed constant or the label estimate (graphLabelBounds): the arithmetic is in rendering-adr.md.
 */
function adrLog(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const linkEnds = edges.map(e => { const a = endEntry(e, 0, objects, all), b = endEntry(e, 1, objects, all); return [e, a && b ? [a, b] : undefined]; });
    const result = computeAdr(objects.map(n => { const x = object(metadata(n.definition.record, 'x_adr')); return { key: key(n), title: titleOf(n.definition.record), number: x.number, status: x.status, date: x.date, context: x.context, decision: x.decision, alternatives: x.alternatives, rationale: x.rationale, consequences: x.consequences }; }), linkEnds.flatMap(([e, p]) => p ? [{ key: key(e), from: key(p[0]), to: key(p[1]) }] : []), options.adr_log);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', log = trimmed(options.adr_log), note = trimmed(options.adr_note);
    const PAD = 12, CARD_PAD = 8, CARD_MIN = 520, CARD_GAP = 16, CHIP_H = 20, CHIP_GAP = 10, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, TITLE = 14, TITLE_LINE = 18, NUM = 13, NUM_LINE = 17, BULLET = 14, SECTION_GAP = 8, MIN_CARD = 40;
    const LANE0 = 16, LANE_STEP = 22, BADGE_R = 9, HEAD = 10, HEAD_HALF = 4, LIST_LINE = 17, LIST_GAP = 6, LIST_INDENT = 28, LIST_SIZE = 13;
    const ink = '#1e293b', slate = '#64748b', label_ = '#475569', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each status word: a white chip (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour that is seen on both a light and a dark surface; any other word has a grey chip.
    const chips = { proposed: '#d97706', accepted: '#16a34a', rejected: '#dc2626', deprecated: '#94a3b8', superseded: '#8b5cf6' };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const records = result.records, left = frame.x + 32, top = frame.y + 64;
    const chipW = (status) => status ? Math.ceil(graphLabelBounds(status, 0, 0, SMALL).width) + 26 : 0;
    const sections = (r) => [['Context', r.context], ['Decision', r.decision], ['Alternatives', ''], ['Rationale', r.rationale], ['Consequences', r.consequences]].filter(([n, t]) => n === 'Alternatives' ? r.alternatives.length : t);
    // The width of every card: at least 520, or more when one word of any card needs it.
    const need = (r) => Math.max(chipW(r.status) + (r.status ? CHIP_GAP : 0) + widest(r.number, NUM), widest(r.title, TITLE), widest(r.date, TEXT), widest(r.context, TEXT), widest(r.decision, TEXT), widest(r.rationale, TEXT), widest(r.consequences, TEXT), ...r.alternatives.map(a => BULLET + widest(a, TEXT)), 90) + 2 * PAD;
    const cardW = Math.max(CARD_MIN, ...records.map(need)), textW = cardW - 2 * PAD;
    const L = result.links.length, flowW = L ? LANE0 + LANE_STEP * (L - 1) + BADGE_R + 12 : 0, totalW = flowW + cardW, cardX = left + flowW;
    // The header band: the log name, then the note as written.
    const bandW = Math.max(totalW, 360, widest(log, 16) + 2 * PAD, widest(note, NUM) + 2 * PAD), bandText = bandW - 2 * PAD;
    const logLines = log ? wrap(log, bandText, 16) : [], noteLines = note ? wrap(note, bandText, NUM) : [];
    let y = top;
    if (logLines.length || noteLines.length) {
        const height = CARD_PAD + 20 * logLines.length + (logLines.length && noteLines.length ? 4 : 0) + NUM_LINE * noteLines.length + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        logLines.forEach((l, j) => prims.push(label(l, left + PAD, top + CARD_PAD + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        const sy = top + CARD_PAD + 20 * logLines.length + (logLines.length ? 4 : 0);
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, sy + NUM + NUM_LINE * j, NUM, ink)));
        out.push(mark(owner, view, 'adr-band', b, prims, [log ? 'Log: ' + log : '', note].filter(Boolean).join('. ')));
        y = top + height + CARD_GAP;
    }
    // The cards, in the order written.
    const cardOut = [], blocks = new Map();
    records.forEach((r, i) => {
        const x0 = cardX + PAD, p = [], cw = chipW(r.status), ox = cw ? cw + CHIP_GAP : 0;
        const numLines = r.number ? wrap(r.number, textW - ox, NUM) : [], titleLines = r.title ? wrap(r.title, textW, TITLE) : [], dateLines = r.date ? wrap(r.date, textW, TEXT) : [];
        const headH = Math.max(cw ? CHIP_H : 0, NUM_LINE * numLines.length);
        let cy = y + PAD;
        const body = [];
        if (cw) {
            const colour = chips[r.status] ?? '#94a3b8';
            body.push(rounded({ x: x0, y: cy, width: cw, height: CHIP_H }, '#ffffff', colour, 10, 1.5), oval({ x: x0 + 6, y: cy + 6, width: 8, height: 8 }, colour, colour, 1), label(r.status, x0 + 18, cy + 14, SMALL, ink, { 'font-weight': 700 }));
        }
        numLines.forEach((l, j) => body.push(label(l, x0 + ox, cy + 15 + NUM_LINE * j, NUM, ink, { 'font-weight': 700 })));
        cy += headH;
        if (titleLines.length) {
            cy += headH ? 6 : 0;
            titleLines.forEach((l, j) => body.push(label(l, x0, cy + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 600 })));
            cy += TITLE_LINE * titleLines.length;
        }
        if (dateLines.length) {
            cy += headH || titleLines.length ? 2 : 0;
            dateLines.forEach((l, j) => body.push(label(l, x0, cy + TEXT + LINE * j, TEXT, label_)));
            cy += LINE * dateLines.length;
        }
        for (const [name, text] of sections(r)) {
            cy += cy > y + PAD ? SECTION_GAP : 0;
            body.push(label(name, x0, cy + SMALL, SMALL, label_, { 'font-weight': 700 }));
            cy += SMALL_LINE;
            if (name === 'Alternatives') {
                r.alternatives.forEach(a => { wrap(a, textW - BULLET, TEXT).forEach((l, j) => { if (!j)
                    body.push(oval({ x: x0 + 1.5, y: cy + TEXT - 8.5, width: 5, height: 5 }, line_, line_, 1)); body.push(label(l, x0 + BULLET, cy + TEXT, TEXT, ink)); cy += LINE; }); });
            }
            else {
                wrap(text, textW, TEXT).forEach(l => { body.push(label(l, x0, cy + TEXT, TEXT, ink)); cy += LINE; });
            }
        }
        const height = Math.max(cy + PAD - y, MIN_CARD), b = { x: cardX, y, width: cardW, height };
        p.push(rounded(b, '#ffffff', pale, 8, 1.5), ...body);
        const e = byKey.get(r.key);
        blocks.set(r.key, { top: y, height });
        const desc = `Record ${r.name}: ${r.title}` + (r.status ? `, ${r.status}` : '');
        cardOut.push(e ? changed(e, b, p, desc) : mark(owner, view, 'adr-record-' + i, b, p, desc));
        y += height + CARD_GAP;
    });
    const cardsBottom = records.length ? y - CARD_GAP : y;
    // The links: an arrow in the flow column from the middle of the newer card to the middle of the older card (several links that start or end at one card are 8 apart around the middle), in a lane of its own (22 apart, the first 16 from the left), arrowhead pointing into the card; the badge stands on the middle of the lane.
    const linkOut = [], badgeOut = [], drawn = new Set(), byPair = new Map(result.links.map(l => [l.from + '\u0000' + l.to, l]));
    for (const [edge, pair] of linkEnds) {
        if (!pair)
            continue;
        const id = key(pair[0]) + '\u0000' + key(pair[1]), link = byPair.get(id), a = blocks.get(key(pair[0])), z = blocks.get(key(pair[1]));
        if (!link || !a || !z || drawn.has(id))
            continue;
        drawn.add(id);
        const spread = (side) => { const group = result.links.filter(l => l[side] === link[side]); return (group.indexOf(link) - (group.length - 1) / 2) * 8; };
        const lane = left + LANE0 + LANE_STEP * (link.number - 1), ya = round(a.top + a.height / 2 + spread('from')), yz = round(z.top + z.height / 2 + spread('to')), base = cardX - HEAD;
        const prims = [path(`M${cardX},${ya}H${lane}V${yz}H${base}`, 'none', slate, 1.5), polygon([[cardX, yz], [base, yz - HEAD_HALF], [base, yz + HEAD_HALF]], slate, slate, 1)];
        const sa = records.find(r => r.key === key(pair[0])), sz = records.find(r => r.key === key(pair[1]));
        linkOut.push(changed(edge, { x: lane, y: Math.min(ya, yz), width: cardX - lane, height: Math.abs(yz - ya) }, prims, `Link ${link.number}: ${sa?.name ?? ''} supersedes ${sz?.name ?? ''}`));
        const mid = round((ya + yz) / 2), bb = { x: lane - BADGE_R, y: mid - BADGE_R, width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'adr-badge-' + link.number, bb, [oval(bb, '#ffffff', ink, 1.5), label(String(link.number), lane, round(mid + 4), SMALL, ink, { 'font-weight': 600, 'text-anchor': 'middle' })], `Link ${link.number}`));
    }
    // The caption under the cards, the numbered list under the caption, and the notes to the right.
    const caption = adrCaption(result), strip = { x: left, y: cardsBottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'adr-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    const named = new Map(records.map(r => [r.key, r.name]));
    const listW = Math.max(totalW, ...result.links.flatMap(l => [LIST_INDENT + widest(named.get(l.from) ?? '', LIST_SIZE), LIST_INDENT + widest(named.get(l.to) ?? '', LIST_SIZE)]));
    let ly = strip.y + strip.height + 20;
    for (const link of result.links) {
        const text = `${named.get(link.from)} supersedes ${named.get(link.to)}`, lines = wrap(text, listW - LIST_INDENT, LIST_SIZE), b = { x: left, y: ly, width: listW, height: LIST_LINE * lines.length };
        out.push(mark(owner, view, 'adr-list-' + link.number, b, [label(`${link.number}.`, left, ly + 13, LIST_SIZE, ink, { 'font-weight': 600 }), ...lines.map((l, i) => label(l, left + LIST_INDENT, ly + 13 + LIST_LINE * i, LIST_SIZE, ink))], `${link.number}. ${text}`));
        ly += b.height + LIST_GAP;
    }
    const noteOut = [];
    let noteY = top;
    for (const n of notesIn) {
        const b = { x: left + Math.max(bandW, totalW) + 24, y: noteY, width: 220, height: n.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the log (text, rectangles and ellipses; other shapes are not moved).
        const dx = b.x - n.item.bounds.x, dy = b.y - n.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        noteOut.push(changed(n, b, n.item.primitives.length ? n.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(n.definition.record)));
    }
    return [...out, ...cardOut, ...linkOut, ...badgeOut, ...noteOut];
}
/**
 * tm.model@1 (catalogue C104): one threat model. A header band holds the checklist, the scope and the review as written. Under it the assets stand as rounded boxes at the positions and sizes the author gave
 * them (as in the spaghetti diagram; an asset with no position stands in a row under the diagram), each trust boundary is a dashed rounded region drawn around the boxes (and regions) written inside it, each data
 * flow is an arrow between the facing edges of two assets with its name (and data and protocol in a smaller line) written beside the line, and a flow carries a small bar across the line for each boundary it crosses. A
 * threat is never drawn in the body: it is numbered in the order written and shown as a small numbered badge on every target it names (side by side); a table under the diagram lists every threat with all its
 * text. The assets, flows, boundaries, threats and the checks come from computeTm (the rules are in TM-RULES.md); nothing here finds a threat, claims coverage or scores a risk. Every number is a fixed constant,
 * the author's positions or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-threat-model.md. All text is drawn: what has no place in the picture
 * is drawn as written under the table. Notes stand to the right.
 */
function tmModel(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), containers = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(nodes.map(n => [key(n), n]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const linkEnds = edges.filter(e => e.definition.record.role === 'assoc').map(e => [e, endEntry(e, 0, nodes, all), endEntry(e, 1, nodes, all)]);
    const meta = (e) => object(metadata(e.definition.record, 'x_tm'));
    const result = computeTm(objects.map(n => ({ key: key(n), title: titleOf(n.definition.record), ...meta(n), members: members(n) })), containers.map(c => ({ key: key(c), title: titleOf(c.definition.record), kind: meta(c).kind, members: members(c) })), linkEnds.flatMap(([e, a, b]) => a && b ? [{ key: key(e), from: key(a), to: key(b), ...meta(e) }] : []), options.tm_checklist, new Set(nodes.map(n => key(n))));
    const DEF_W = 140, DEF_H = 56, LEFT = 32, TOP = 64, BOX_PAD = 8, NAME = 12, NAME_LINE = 15, TYPE = 11, TYPE_LINE = 14, ASSET_TOP = 14, BPAD = 20, BTITLE = 13, BLINE = 16, BTITLE_TOP = 12, BGAP = 14;
    const BADGE_R = 9, BADGE_STEP = 22, FLOW_OFFSET = 20, HEAD = 10, HALF = 4, BAR = 8, FL_LIMIT = 150, FL_NAME = 12, FL_LINE = 14, FL_SMALL = 11, FL_SMALL_LINE = 13, FL_PAD_X = 4, FL_PAD_Y = 2, LABEL_GAP = 10, FALLBACK_DROP = 40, FALLBACK_GAP = 24, ROW_START = 20;
    const SMALL = 11, SMALL_LINE = 14, TXT = 12, TXT_LINE = 15, CELL_PAD = 6, HEAD_H = 28, ROW_MIN = 28, BLOCK_GAP = 16, BULLET = 10, BAND_PAD = 12, STATUS_DOT = 14;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', threatColour = '#dc2626', barColour = '#d97706';
    const dot = { open: '#dc2626', mitigated: '#16a34a', accepted: '#d97706', transferred: '#2563eb' };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const finite = (v) => typeof v === 'number' && Number.isFinite(v);
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? containers[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + LEFT, top = frame.y + TOP;
    // The header band: the checklist, the scope and the review, as written.
    const text = (v) => typeof v === 'string' ? v.trim() : '';
    const checklist = text(options.tm_checklist), scope = text(options.tm_scope), review = text(options.tm_review);
    const lineTexts = [checklist ? `Checklist: ${checklist}` : '', scope ? `Scope: ${scope}` : '', review ? `Review: ${review}` : ''];
    // The diagram in plan coordinates: the drawn box of each asset, then the region of each boundary, then the row of what has no position.
    const spec = new Map(result.assets.map(a => { const e = byKey.get(a.key), at = object(e.appearance?.record.position), size = object(e.appearance?.record.size), placed = finite(at.x) && finite(at.y); return [a.key, { x: placed ? at.x : 0, y: placed ? at.y : 0, w: finite(size.width) && size.width > 0 ? size.width : DEF_W, h: finite(size.height) && size.height > 0 ? size.height : DEF_H, placed }]; }));
    const lines = new Map(result.assets.map(a => { const s = spec.get(a.key), w = Math.max(s.w, Math.max(widest(a.title, NAME), widest(a.type, TYPE)) + 2 * BOX_PAD), n = wrap(a.title, w - 2 * BOX_PAD, NAME), t = wrap(a.type, w - 2 * BOX_PAD, TYPE); return [a.key, { w, n, t, h: Math.max(s.h, ASSET_TOP + NAME_LINE * n.length + (t.length ? 2 + TYPE_LINE * t.length : 0) + BOX_PAD) }]; }));
    const boxes = new Map(), rect = new Map();
    for (const a of result.assets) {
        const s = spec.get(a.key), l = lines.get(a.key);
        if (s.placed)
            boxes.set(a.key, { x: s.x + s.w / 2 - l.w / 2, y: s.y + s.h / 2 - l.h / 2, width: l.w, height: l.h });
    }
    const unionOf = (bs) => { const x0 = Math.min(...bs.map(b => b.x)), y0 = Math.min(...bs.map(b => b.y)), x1 = Math.max(...bs.map(b => b.x + b.width)), y1 = Math.max(...bs.map(b => b.y + b.height)); return { x: x0, y: y0, width: x1 - x0, height: y1 - y0 }; };
    const btitle = new Map(), building = new Set();
    const regionOf = (k) => {
        if (rect.has(k))
            return rect.get(k);
        const b = result.boundaries.find(x => x.key === k);
        if (!b || building.has(k))
            return undefined;
        building.add(k);
        const parts = b.members.flatMap(m => { const r = boxes.get(m) ?? regionOf(m); return r ? [r] : []; });
        building.delete(k);
        if (!parts.length)
            return undefined;
        const u = unionOf(parts), width = Math.max(u.width + 2 * BPAD, widest(b.title, BTITLE) + 2 * BOX_PAD), t = wrap(b.title, width - 2 * BOX_PAD, BTITLE), height = BTITLE_TOP + BLINE * t.length;
        btitle.set(k, t);
        const r = { x: u.x - BPAD, y: u.y - height - BGAP, width, height: u.height + height + BGAP + BPAD };
        rect.set(k, r);
        return r;
    };
    for (const b of result.boundaries)
        regionOf(b.key);
    // What has no position stands in a row under everything drawn so far: the assets, then the boundaries with nothing placed inside them.
    const placedAll = [...boxes.values(), ...rect.values()];
    const baseLeft = placedAll.length ? Math.min(...placedAll.map(b => b.x)) : 0, baseBottom = placedAll.length ? Math.max(...placedAll.map(b => b.y + b.height)) : 0;
    let fx = baseLeft;
    const loose = [], looseBoundaries = [];
    for (const a of result.assets)
        if (!spec.get(a.key).placed) {
            const l = lines.get(a.key), inside = a.chain[0] ? result.boundaries.find(b => b.key === a.chain[0])?.title : '';
            boxes.set(a.key, { x: fx, y: baseBottom + FALLBACK_DROP, width: l.w, height: l.h });
            fx += l.w + FALLBACK_GAP;
            loose.push(inside ? `${a.title || '-'} (written inside ${inside})` : a.title || '-');
        }
    for (const b of result.boundaries)
        if (!rect.has(b.key)) {
            const w = Math.max(DEF_W, widest(b.title, BTITLE) + 2 * BOX_PAD), t = wrap(b.title, w - 2 * BOX_PAD, BTITLE), h = Math.max(DEF_H, BTITLE_TOP + BLINE * t.length + BPAD);
            btitle.set(b.key, t);
            rect.set(b.key, { x: fx, y: baseBottom + FALLBACK_DROP, width: w, height: h });
            fx += w + FALLBACK_GAP;
            looseBoundaries.push(b.title || '-');
        }
    const ext = [...boxes.values(), ...rect.values()];
    // The badges of every target: along the top edge, from the left of an asset and from the right of a boundary; a full row is followed by a row above it.
    const badgeSpots = new Map();
    const topSpots = (r, count, fromRight) => { const cap = Math.max(1, Math.floor((r.width - 4) / BADGE_STEP)); return Array.from({ length: count }, (_, i) => ({ cx: fromRight ? r.x + r.width - BADGE_R - 4 - BADGE_STEP * (i % cap) : r.x + BADGE_R + 4 + BADGE_STEP * (i % cap), cy: r.y - BADGE_STEP * Math.floor(i / cap) })); };
    for (const a of result.assets) {
        const nums = result.badges.get(a.key);
        if (nums)
            badgeSpots.set(a.key, topSpots(boxes.get(a.key), nums.length, false));
    }
    for (const b of result.boundaries) {
        const nums = result.badges.get(b.key);
        if (nums)
            badgeSpots.set(b.key, topSpots(rect.get(b.key), nums.length, true));
    }
    for (const spots of badgeSpots.values())
        for (const s of spots)
            ext.push({ x: s.cx - BADGE_R, y: s.cy - BADGE_R, width: 2 * BADGE_R, height: 2 * BADGE_R });
    // The flows: a straight arrow between the facing edges of the two boxes; flows between the same two assets (in either direction) are side by side, FLOW_OFFSET apart, in the order written.
    const order = new Map(result.assets.map((a, i) => [a.key, i])), pairKey = (f) => [order.get(f.from), order.get(f.to)].sort((x, y) => x - y).join('/');
    const pairs = new Map();
    for (const f of result.flows)
        pairs.set(pairKey(f), [...(pairs.get(pairKey(f)) ?? []), f.key]);
    const through = (p, d, r) => {
        let lo = -Infinity, hi = Infinity;
        for (const [o, v, a, b] of [[p[0], d[0], r.x, r.x + r.width], [p[1], d[1], r.y, r.y + r.height]]) {
            if (Math.abs(v) < 1e-9) {
                if (o < a || o > b)
                    return undefined;
            }
            else {
                const t1 = (a - o) / v, t2 = (b - o) / v;
                lo = Math.max(lo, Math.min(t1, t2));
                hi = Math.min(hi, Math.max(t1, t2));
            }
        }
        return lo <= hi ? [lo, hi] : undefined;
    };
    // The label of each flow: the name, then data and protocol in a smaller line (data first, a vertical bar between them), each wrapped to FL_LIMIT.
    const labelRows = new Map(result.flows.map(f => {
        const small = [f.data, f.protocol].filter(Boolean).join(' | '), rows = [...wrap(f.name, FL_LIMIT, FL_NAME).map(s => ({ text: s, size: FL_NAME, weight: 600, h: FL_LINE })), ...wrap(small, FL_LIMIT, FL_SMALL).map(s => ({ text: s, size: FL_SMALL, weight: 400, h: FL_SMALL_LINE }))];
        return [f.key, { rows, w: rows.length ? Math.max(...rows.map(r => whole(r.text, r.size))) + 2 * FL_PAD_X : 0, h: rows.length ? rows.reduce((t, r) => t + r.h, 0) + 2 * FL_PAD_Y : 0 }];
    }));
    // The distance between flows drawn side by side: FLOW_OFFSET, or for three or more flows the height of the tallest label plus LABEL_GAP on both sides, so that the label of a middle flow fits between two lines.
    const spacing = new Map([...pairs].map(([k, group]) => [k, group.length < 3 ? FLOW_OFFSET : Math.max(FLOW_OFFSET, ...group.map(g => labelRows.get(g).h + 2 * LABEL_GAP))]));
    const draws = [], samePlace = [], titleOfAsset = (k) => result.assets.find(a => a.key === k)?.title ?? '';
    for (const f of result.flows) {
        const ba = boxes.get(f.from), bb = boxes.get(f.to), a = [ba.x + ba.width / 2, ba.y + ba.height / 2], b = [bb.x + bb.width / 2, bb.y + bb.height / 2];
        const group = pairs.get(pairKey(f)), k = group.indexOf(f.key), m = group.length, first = order.get(f.from) < order.get(f.to) ? a : b, second = first === a ? b : a, span = Math.hypot(second[0] - first[0], second[1] - first[1]);
        if (span === 0) {
            samePlace.push(`Flow ${f.name || '-'} joins two assets at the same position and is not drawn: ${titleOfAsset(f.from) || '-'} to ${titleOfAsset(f.to) || '-'}`);
            continue;
        }
        const off = (k - (m - 1) / 2) * spacing.get(pairKey(f)), nx = -(second[1] - first[1]) / span, ny = (second[0] - first[0]) / span;
        const p0 = [a[0] + nx * off, a[1] + ny * off], p1 = [b[0] + nx * off, b[1] + ny * off], len = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), d = [(p1[0] - p0[0]) / len, (p1[1] - p0[1]) / len];
        const grown = (r) => ({ x: r.x - Math.abs(off), y: r.y - Math.abs(off), width: r.width + 2 * Math.abs(off), height: r.height + 2 * Math.abs(off) });
        const leave = through(p0, d, ba) ?? through(p0, d, grown(ba)), enter = through(p0, d, bb) ?? through(p0, d, grown(bb));
        let t0 = leave ? Math.max(0, leave[1]) : 0, t1 = enter ? Math.min(len, enter[0]) : len;
        if (t1 - t0 < 2 * HEAD) {
            t0 = 0;
            t1 = len;
        }
        const at = (t) => [p0[0] + d[0] * t, p0[1] + d[1] * t], start = at(t0), tip = at(t1), base = at(t1 - HEAD), L = t1 - t0, mid = at((t0 + t1) / 2);
        // The label, beside the middle of the line.
        const lr = labelRows.get(f.key);
        let flowLabel;
        if (lr.rows.length) {
            const w = lr.w, h = lr.h;
            let acc = 0;
            // Beside the line: on the side of its normal that points up (right for a vertical line); the flows of one pair that are drawn side by side take opposite sides. The rectangle is moved away from the line by half its own extent along the normal, plus LABEL_GAP.
            let ux = d[1], uy = -d[0];
            if (uy > 1e-9 || (Math.abs(uy) <= 1e-9 && ux < 0)) {
                ux = -ux;
                uy = -uy;
            }
            const side = off === 0 ? 1 : Math.sign(off * (nx * ux + ny * uy)), away = Math.abs(ux) * w / 2 + Math.abs(uy) * h / 2 + LABEL_GAP, cx = mid[0] + side * ux * away, cy = mid[1] + side * uy * away;
            flowLabel = { box: { x: cx - w / 2, y: cy - h / 2, width: w, height: h }, lines: lr.rows.map(r => { acc += r.h; return { text: r.text, size: r.size, weight: r.weight, dy: acc - r.h + FL_PAD_Y + r.size }; }) };
            ext.push(flowLabel.box);
        }
        // The bars: one for each boundary the flow crosses, where the line meets the border of that boundary; with no such point the bar stands at 70% of the line, 14 apart.
        const bars = [];
        let fallback = 0;
        for (const bk of f.crossings) {
            const r = rect.get(bk), memberEnd = result.assets.find(x => x.key === f.from).chain.includes(bk) ? 0 : 1, hit = r ? through(p0, d, r) : undefined;
            const cand = hit ? hit.filter(t => t >= t0 - 1e-6 && t <= t1 + 1e-6) : [];
            bars.push(at(cand.length ? (memberEnd === 0 ? Math.min(...cand) : Math.max(...cand)) : t0 + L * 0.7 - 14 * fallback++));
        }
        const nums = result.badges.get(f.key) ?? [], badges = nums.map((_, i) => { const p = at(t0 + ROW_START + BADGE_STEP * i); return { cx: p[0], cy: p[1] }; });
        for (const s of badges)
            ext.push({ x: s.cx - BADGE_R, y: s.cy - BADGE_R, width: 2 * BADGE_R, height: 2 * BADGE_R });
        for (const p of [start, tip])
            ext.push({ x: p[0], y: p[1], width: 0, height: 0 });
        for (const p of bars)
            ext.push({ x: p[0] - BAR, y: p[1] - BAR, width: 2 * BAR, height: 2 * BAR });
        draws.push({ f, start, tip, base, d, label: flowLabel, bars, badges });
    }
    const bbox = ext.length ? unionOf(ext) : { x: 0, y: 0, width: 0, height: 0 };
    // The table: the columns No., Threat, Category, Target, Status, Mitigations, Evidence; every cell is wrapped to its column and the rows grow.
    const heads = ['No.', 'Threat', 'Category', 'Target', 'Status', 'Mitigations', 'Evidence'], caps = [0, 220, 110, 130, 0, 200, 200];
    const cellText = (t) => [[String(t.number)], [t.title], [t.category], [t.target], [t.status], [...t.mitigations], [t.evidence]];
    const indent = (c) => c === 4 ? STATUS_DOT : c === 5 ? BULLET : 0;
    const colW = heads.map((h, c) => {
        const cells = result.threats.flatMap(t => cellText(t)[c].filter(Boolean));
        const wMin = Math.max(widest(h, SMALL), ...cells.map(s => widest(s, TXT))) + indent(c) + 2 * CELL_PAD, wFull = Math.max(whole(h, SMALL), ...cells.map(s => whole(s, TXT))) + indent(c) + 2 * CELL_PAD;
        return Math.max(c === 0 ? 40 : 0, wMin, caps[c] ? Math.min(wFull, caps[c]) : wFull);
    });
    const tableW = colW.reduce((a, b) => a + b, 0), textLimit = Math.max(bbox.width, tableW, 360);
    let y = top;
    const bandLines = lineTexts.flatMap(t => t ? wrap(t, textLimit - 2 * BAND_PAD, NAME + 1) : []);
    if (bandLines.length) {
        const height = 2 * BOX_PAD + 18 * bandLines.length, b = { x: left, y, width: textLimit, height }, prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        bandLines.forEach((l, j) => prims.push(label(l, left + BAND_PAD, y + BOX_PAD + 14 + 18 * j, NAME + 1, ink, { 'font-weight': j === 0 && checklist ? 700 : 400 })));
        out.push(mark(owner, view, 'tm-band', b, prims, lineTexts.filter(Boolean).join('. ')));
        y += height + BLOCK_GAP;
    }
    // The picture, emitted at its place: the plan coordinates are moved so that the top left of everything drawn is at (left, y).
    const dx = left - bbox.x, dy = y - bbox.y, X = (v) => round(v + dx), Y = (v) => round(v + dy), P = (p) => [X(p[0]), Y(p[1])];
    const moved = (b) => ({ x: X(b.x), y: Y(b.y), width: b.width, height: b.height });
    const regionOut = [], assetOut = [], flowOut = [], badgeOut = [];
    const badge = (spot, n, target, name) => {
        const b = { x: X(spot.cx - BADGE_R), y: Y(spot.cy - BADGE_R), width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, `tm-badge-${n}-${target}`, b, [oval(b, '#ffffff', threatColour, 1.5), label(String(n), X(spot.cx), Y(spot.cy) + 3.5, 10, ink, { 'text-anchor': 'middle', 'font-weight': 700 })], `Threat ${n} on ${name || '-'}`));
    };
    for (const b of result.boundaries.slice().sort((p, q) => p.depth - q.depth)) {
        const r = moved(rect.get(b.key)), e = byKey.get(b.key), prims = [rounded(r, 'none', slate, 12, 1.5, '6 4')];
        (btitle.get(b.key) ?? []).forEach((l, j) => prims.push(label(l, r.x + BOX_PAD, r.y + BTITLE_TOP + BTITLE + BLINE * j - 2, BTITLE, ink, { 'font-weight': 700 })));
        regionOut.push(e ? changed(e, r, prims, `Boundary ${b.title || '-'}`) : mark(owner, view, 'tm-boundary-' + b.key, r, prims, `Boundary ${b.title || '-'}`));
        result.badges.get(b.key)?.forEach((n, i) => badge(badgeSpots.get(b.key)[i], n, b.key, b.title));
    }
    for (const a of result.assets) {
        const r = moved(boxes.get(a.key)), l = lines.get(a.key), e = byKey.get(a.key), cx = r.x + r.width / 2, prims = [rounded(r, '#f8fafc', slate, 8, 1.5)];
        l.n.forEach((s, j) => prims.push(label(s, cx, r.y + ASSET_TOP + NAME + NAME_LINE * j - 2, NAME, ink, { 'text-anchor': 'middle', 'font-weight': 600 })));
        l.t.forEach((s, j) => prims.push(label(s, cx, r.y + ASSET_TOP + NAME_LINE * l.n.length + 2 + TYPE + TYPE_LINE * j - 2, TYPE, ink, { 'text-anchor': 'middle', opacity: .8 })));
        assetOut.push(e ? changed(e, r, prims, `Asset ${a.title || '-'}`) : mark(owner, view, 'tm-asset-' + a.key, r, prims, `Asset ${a.title || '-'}`));
        result.badges.get(a.key)?.forEach((n, i) => badge(badgeSpots.get(a.key)[i], n, a.key, a.title));
    }
    const edgeByKey = new Map(linkEnds.map(([e]) => [key(e), e]));
    for (const w of draws) {
        const s = P(w.start), tip = P(w.tip), base = P(w.base), d = w.d, prims = [line(s, base, slate, 2)];
        const lb = w.label ? moved(w.label.box) : undefined;
        if (w.label && lb) {
            for (const l of w.label.lines)
                prims.push(label(l.text, lb.x + lb.width / 2, round(lb.y + l.dy - 1), l.size, ink, { 'text-anchor': 'middle', 'font-weight': l.weight }));
        }
        prims.push(path(`M${tip[0]},${tip[1]}L${round(base[0] - d[1] * HALF)},${round(base[1] + d[0] * HALF)}L${round(base[0] + d[1] * HALF)},${round(base[1] - d[0] * HALF)}Z`, slate, slate, 1));
        for (const q of w.bars) {
            const p = P(q);
            prims.push(line([round(p[0] - d[1] * BAR), round(p[1] + d[0] * BAR)], [round(p[0] + d[1] * BAR), round(p[1] - d[0] * BAR)], barColour, 3));
        }
        const xs = [s[0], tip[0], ...(lb ? [lb.x, lb.x + lb.width] : [])], ys = [s[1], tip[1], ...(lb ? [lb.y, lb.y + lb.height] : [])];
        const bounds = { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) }, e = edgeByKey.get(w.f.key), desc = `Flow ${w.f.name || '-'}: ${titleOfAsset(w.f.from) || '-'} to ${titleOfAsset(w.f.to) || '-'}`;
        flowOut.push(e ? changed(e, bounds, prims, desc) : mark(owner, view, 'tm-flow-' + w.f.key, bounds, prims, desc));
        result.badges.get(w.f.key)?.forEach((n, i) => badge(w.badges[i], n, w.f.key, w.f.name));
    }
    let bottom = y + bbox.height;
    const cells = [];
    if (!result.assets.length) {
        const my = bottom + BLOCK_GAP;
        cells.push(mark(owner, view, 'tm-message', { x: left, y: my, width: whole('No asset is written', 14), height: 18 }, [label('No asset is written', left, my + 14, 14, ink, { opacity: .7 })], 'No asset is written'));
        bottom = my + 18;
    }
    if (result.threats.length) {
        const ty = bottom + BLOCK_GAP, tp = [], cell = (cx, cy, w, h, fill) => rounded({ x: cx, y: cy, width: w, height: h }, fill, pale, 4, 1);
        let x = left;
        heads.forEach((h, c) => { tp.push(cell(x, ty, colW[c], HEAD_H, '#f1f5f9'), label(h, x + CELL_PAD, ty + HEAD_H / 2 + SMALL / 3, SMALL, ink, { 'font-weight': 700 })); x += colW[c]; });
        let ry = ty + HEAD_H;
        for (const t of result.threats) {
            // Each cell is a list of paragraphs (the mitigations are one paragraph each, the others one), each wrapped to the column; the status and the mitigations are indented for their dot or bullet.
            const wrapped = cellText(t).map((paras, c) => paras.filter(Boolean).map(p => wrap(p, colW[c] - 2 * CELL_PAD - indent(c), TXT)));
            const rowH = Math.max(ROW_MIN, TXT_LINE * Math.max(1, ...wrapped.map(w => w.reduce((n, l) => n + l.length, 0))) + 2 * CELL_PAD + 1);
            let cx = left;
            wrapped.forEach((paras, c) => {
                tp.push(cell(cx, ry, colW[c], rowH, '#ffffff'));
                let ly = ry + CELL_PAD;
                paras.forEach(p => p.forEach((l, j) => {
                    if (!j && c === 5)
                        tp.push(oval({ x: cx + CELL_PAD + 1, y: ly + TXT - 8, width: 5, height: 5 }, line_, line_, 1));
                    if (!j && c === 4)
                        tp.push(oval({ x: cx + CELL_PAD, y: ly + TXT - 9, width: 8, height: 8 }, dot[t.status] ?? line_, dot[t.status] ?? line_, 1));
                    tp.push(label(l, cx + CELL_PAD + indent(c), ly + TXT - 1, TXT, ink, c === 0 ? { 'font-weight': 700 } : {}));
                    ly += TXT_LINE;
                }));
                cx += colW[c];
            });
            ry += rowH;
        }
        cells.push(mark(owner, view, 'tm-table', { x: left, y: ty, width: tableW, height: ry - ty }, tp, 'Threat table: ' + result.threats.map(t => `${t.number}. ${t.title}, ${t.category}, ${t.target}, ${t.status}`).join('; ')));
        bottom = ry;
    }
    // What has no place in the picture, as written.
    const extra = [];
    for (const a of result.assets)
        if (a.note)
            extra.push(...wrap(`Asset ${a.title || '-'}: ${a.note}`, textLimit, SMALL));
    for (const t of result.threats)
        if (t.note)
            extra.push(...wrap(`Threat ${t.number}: ${t.note}`, textLimit, SMALL));
    for (const u of result.unread)
        extra.push(...wrap(`Not read (${u.why}): ${u.title || '-'}`, textLimit, SMALL));
    for (const s of samePlace)
        extra.push(...wrap(s, textLimit, SMALL));
    if (loose.length)
        extra.push(...wrap(`No position is written, so these assets stand in a row under the diagram, outside every drawn boundary: ${loose.join(', ')}`, textLimit, SMALL));
    if (looseBoundaries.length)
        extra.push(...wrap(`These boundaries have no asset with a position inside them, so each stands as an empty region in the row: ${looseBoundaries.join(', ')}`, textLimit, SMALL));
    if (extra.length) {
        const ey = bottom + BLOCK_GAP;
        cells.push(mark(owner, view, 'tm-extra', { x: left, y: ey, width: textLimit, height: SMALL_LINE * extra.length }, extra.map((l, j) => label(l, left, ey + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })), extra.join(' ')));
        bottom = ey + SMALL_LINE * extra.length;
    }
    const caption = tmCaption(result), strip = { x: left, y: bottom + 24, width: whole(caption, 13) + 16, height: 28 };
    const captionOut = mark(owner, view, 'tm-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const right = left + textLimit, noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the picture (text, rectangles and ellipses; other shapes are not moved).
        const mx = b.x - note.item.bounds.x, my = b.y - note.item.bounds.y;
        const shift = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + mx, y: r.y + my })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + mx, y: q.bounds.y + my } } : q;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(shift) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...regionOut, ...flowOut, ...assetOut, ...badgeOut, ...cells, captionOut, ...noteOut];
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
 * brain.record@1 (catalogue C030): one brainstorm record. A header band holds the prompt (the view option, as written, wrapped); under it the blocks stand one below the other, each with its
 * heading (the round's name) and its ideas as cards in a grid left to right, at most four in a row. The unlabelled block (ideas outside every round and with no round text) comes first, then
 * the blocks made from round text, then the container rounds in the order written. A card shows the idea, then its contributor and note in small type, and its status word as written; a parked
 * idea has a dashed outline. The blocks, the counts and the checks come from computeBrain (the rules are in BRAIN-RULES.md). All text is drawn: cards grow. Every number is a fixed constant or
 * the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-brainstorm.md. Notes stand to the right.
 */
function brainRecord(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), roundsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), roundByKey = new Map(roundsIn.map(c => [key(c), c]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeBrain(roundsIn.map(c => { const x = object(metadata(c.definition.record, 'x_brain')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_brain')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, contributor: x.contributor, round: x.round, note: x.note, status: x.status, members: members(n) }; }), options.prompt);
    const LEFT = 32, TOP = 64, PAD = 12, CARD_W = 200, GAP = 12, CARD_PAD = 10, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, HEAD_LINE = 16, MIN_CARD = 48, HEAD_SIZE = 14, HEAD_LINE_H = 18, BLOCK_GAP = 16, PROMPT = 16, PROMPT_LINE = 20;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', amber = '#b45309';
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const out = [];
    const owner = objects[0] ?? roundsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const detailsOf = (idea) => [idea.contributor ? 'From: ' + idea.contributor : '', idea.note].filter(Boolean);
    const ideas = result.blocks.flatMap(b => b.ideas);
    // The width of a card: 200, or wide enough for the widest word of any card; the width of the blocks: four cards across, or wide enough for the widest word of the prompt or a heading.
    let cardW = CARD_W;
    for (const i of ideas)
        for (const [text, size] of [[i.text, TITLE], [i.status, SMALL], ...detailsOf(i).map(d => [d, SMALL])])
            cardW = Math.max(cardW, Math.ceil(widest(text, size)) + 2 * CARD_PAD);
    let blockW = BRAIN_PER_ROW * cardW + (BRAIN_PER_ROW - 1) * GAP + 2 * PAD;
    for (const [text, size] of [[result.prompt, PROMPT], ...result.blocks.map(b => [b.heading, HEAD_SIZE])])
        blockW = Math.max(blockW, Math.ceil(widest(text, size)) + 2 * PAD);
    const left = frame.x + LEFT, top = frame.y + TOP, textLimit = blockW - 2 * PAD, cardLimit = cardW - 2 * CARD_PAD;
    let y = top;
    // The header band: the word Prompt in small type, then the prompt as written.
    if (result.prompt) {
        const lines = wrap(result.prompt, textLimit, PROMPT), b = { x: left, y, width: blockW, height: CARD_PAD + HEAD_LINE + PROMPT_LINE * lines.length + CARD_PAD };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5), label('Prompt', left + PAD, y + CARD_PAD + SMALL, SMALL, ink, { 'font-weight': 600, opacity: .75 })];
        lines.forEach((l, j) => { if (l)
            prims.push(label(l, left + PAD, y + CARD_PAD + HEAD_LINE + PROMPT + PROMPT_LINE * j, PROMPT, ink, { 'font-weight': 700 })); });
        out.push(mark(owner, view, 'brain-prompt', b, prims, 'Prompt: ' + result.prompt));
        y += b.height + BLOCK_GAP;
    }
    const blockOut = [], cardOut = [];
    let bottom = y - (result.prompt ? BLOCK_GAP : 0), right = left + blockW, roundNumber = 0;
    result.blocks.forEach((block, bi) => {
        const headLines = block.heading ? wrap(block.heading, textLimit, HEAD_SIZE) : [], headH = headLines.length ? CARD_PAD + HEAD_LINE_H * headLines.length + 6 : 0;
        const cardsTop = y + (headLines.length ? headH + 4 : PAD);
        // The cards of a row are as tall as the tallest of the row.
        const cards = block.ideas.map(idea => {
            const titleLines = wrap(idea.text, cardLimit, TITLE), small = detailsOf(idea).flatMap(d => wrap(d, cardLimit, SMALL));
            return { idea, titleLines, small, height: Math.max(MIN_CARD, CARD_PAD + (idea.status ? HEAD_LINE : 0) + TITLE_LINE * titleLines.length + (small.length ? 4 + SMALL_LINE * small.length : 0) + CARD_PAD) };
        });
        const placedCards = [];
        let rowTop = cardsTop;
        for (let r = 0; r * BRAIN_PER_ROW < cards.length; r++) {
            const row = cards.slice(r * BRAIN_PER_ROW, (r + 1) * BRAIN_PER_ROW), height = Math.max(...row.map(c => c.height));
            row.forEach((card, c) => placedCards.push({ card, b: { x: left + PAD + c * (cardW + GAP), y: rowTop, width: cardW, height } }));
            rowTop += height + GAP;
        }
        const blockBottom = (cards.length ? rowTop - GAP : cardsTop - 4) + PAD, bb = { x: left, y, width: blockW, height: blockBottom - y };
        const prims = [rounded(bb, '#f8fafc', pale, 8, 1)];
        headLines.forEach((l, j) => { if (l)
            prims.push(label(l, left + PAD, y + CARD_PAD + HEAD_SIZE + HEAD_LINE_H * j, HEAD_SIZE, ink, { 'font-weight': 600 })); });
        if (block.source !== 'unlabelled')
            roundNumber++;
        const description = block.source === 'unlabelled' ? 'Ideas in no round' : `Round ${roundNumber} of ${result.rounds}: ${block.heading}`;
        const entry = block.key ? roundByKey.get(block.key) : undefined;
        blockOut.push(entry ? changed(entry, bb, prims, description) : mark(owner, view, 'brain-block-' + bi, bb, prims, description));
        for (const { card, b } of placedCards) {
            const e = byKey.get(card.idea.key);
            if (!e)
                continue;
            const p = [rounded(b, card.idea.parked ? '#f8fafc' : '#fffbeb', card.idea.parked ? slate : amber, 6, 1.5, card.idea.parked ? '4 3' : undefined)];
            let c = b.y + CARD_PAD;
            if (card.idea.status) {
                p.push(label(card.idea.status, b.x + CARD_PAD, c + SMALL, SMALL, ink, { 'font-weight': 600, opacity: .75 }));
                c += HEAD_LINE;
            }
            card.titleLines.forEach((l, j) => { if (l)
                p.push(label(l, b.x + CARD_PAD, c + TITLE + TITLE_LINE * j, TITLE, ink)); });
            c += TITLE_LINE * card.titleLines.length;
            card.small.forEach((l, j) => p.push(label(l, b.x + CARD_PAD, c + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .7 })));
            cardOut.push(changed(e, b, p, `Idea: ${[card.idea.text, ...detailsOf(card.idea), card.idea.status].filter(Boolean).join(', ')}`));
        }
        y = blockBottom + BLOCK_GAP;
        bottom = blockBottom;
    });
    const caption = brainCaption(result.ideas, result.rounds, result.parked), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'brain-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...blockOut, ...cardOut, captionOut, ...noteOut];
}
/**
 * affinity.record@1 (catalogue C031): one affinity grouping record. The groups stand as blocks in a grid left to right, at most four in a row, wrapping to the next row, in the order written;
 * the Ungrouped block (notes written outside every group, dashed) comes last. A block has a heading (the group's name), a count line ("n notes", with "(+m also)" when m notes elsewhere name
 * this group in also), the group's remark in small type when it has one, and its note cards stacked under it in the order written. A card shows its original number (#n, the position of the
 * note among all the notes of the view in the order written), a pin mark when the note has a pin, the note, the contributor, the pin reason and one tag for each group the note is also annotated
 * with. The blocks, the numbers, the counts and the checks come from computeAffinity (the rules are in AFFINITY-RULES.md). All text is drawn: cards and blocks grow. Every number is a fixed
 * constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-affinity.md. Notes stand to the right.
 */
function affinityRecord(entries, all, frame, view) {
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), groupsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), groupByKey = new Map(groupsIn.map(c => [key(c), c]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeAffinity(groupsIn.map(c => { const x = object(metadata(c.definition.record, 'x_affinity')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_affinity')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, also: x.also, pin: x.pin, contributor: x.contributor, members: members(n) }; }));
    const LEFT = 32, TOP = 64, PAD = 12, CARD_W = 200, GAP = 8, CARD_PAD = 10, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, NUM_LINE = 16, MIN_CARD = 48, HEAD_SIZE = 14, HEAD_LINE_H = 18, BLOCK_GAP = 16, TAG_PAD = 6, TAG_GAP = 4;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', amber = '#b45309', rose = '#be123c', sky = '#0369a1';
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const out = [];
    const owner = objects[0] ?? groupsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const tagText = (name) => 'also: ' + name, pinText = (pin) => 'Pin: ' + pin, fromText = (who) => 'From: ' + who;
    const notes = result.blocks.flatMap(b => b.notes);
    // The width of a block: 224 (a card of 200 and 12 each side), or wide enough for the widest word of any card text, tag or block text; the cards fill the block.
    let cardW = CARD_W;
    for (const n of notes)
        for (const [text, size, extra] of [[n.text, TITLE, 0], ...(n.contributor ? [[fromText(n.contributor), SMALL, 0]] : []), ...(n.pin ? [[pinText(n.pin), SMALL, 0]] : []), ...n.also.map(a => [tagText(a), SMALL, 2 * TAG_PAD])])
            cardW = Math.max(cardW, Math.ceil(widest(text, size)) + 2 * CARD_PAD + extra);
    let blockW = cardW + 2 * PAD;
    for (const b of result.blocks)
        blockW = Math.max(blockW, Math.ceil(widest(b.heading, HEAD_SIZE)) + 2 * PAD, Math.ceil(widest(b.remark, SMALL)) + 2 * PAD);
    cardW = blockW - 2 * PAD;
    const left = frame.x + LEFT, top = frame.y + TOP, textLimit = blockW - 2 * PAD, cardLimit = cardW - 2 * CARD_PAD;
    // The cards: each is as tall as its text needs.
    const layoutCard = (n) => {
        const titleLines = wrap(n.text, cardLimit, TITLE), fromLines = n.contributor ? wrap(fromText(n.contributor), cardLimit, SMALL) : [], pinLines = n.pin ? wrap(pinText(n.pin), cardLimit, SMALL) : [];
        const tags = n.also.map(a => { const lines = wrap(tagText(a), cardLimit - 2 * TAG_PAD, SMALL); return { lines, width: Math.ceil(Math.max(...lines.map(l => graphLabelBounds(l, 0, 0, SMALL).width))) + 2 * TAG_PAD, height: SMALL_LINE * lines.length + 6 }; });
        const height = Math.max(MIN_CARD, CARD_PAD + NUM_LINE + TITLE_LINE * titleLines.length + (fromLines.length ? 4 + SMALL_LINE * fromLines.length : 0) + (pinLines.length ? 4 + SMALL_LINE * pinLines.length : 0)
            + (tags.length ? 4 + tags.reduce((sum, t) => sum + t.height, 0) + TAG_GAP * (tags.length - 1) : 0) + CARD_PAD);
        return { note: n, titleLines, fromLines, pinLines, tags, height };
    };
    const blockLayout = result.blocks.map(block => {
        const headLines = block.heading ? wrap(block.heading, textLimit, HEAD_SIZE) : [], remarkLines = block.remark ? wrap(block.remark, textLimit, SMALL) : [];
        const cardsTop = CARD_PAD + HEAD_LINE_H * headLines.length + 2 + SMALL_LINE + SMALL_LINE * remarkLines.length + 8;
        const cards = block.notes.map(layoutCard);
        return { block, headLines, remarkLines, cardsTop, cards, height: cardsTop + cards.reduce((sum, c) => sum + c.height, 0) + GAP * Math.max(0, cards.length - 1) + PAD };
    });
    const blockOut = [], cardOut = [];
    let y = top, bottom = top, right = left + blockW, groupNumber = 0;
    for (let r = 0; r * AFFINITY_PER_ROW < blockLayout.length; r++) {
        const row = blockLayout.slice(r * AFFINITY_PER_ROW, (r + 1) * AFFINITY_PER_ROW), height = Math.max(...row.map(b => b.height));
        row.forEach((layout, c) => {
            const { block } = layout, bb = { x: left + c * (blockW + BLOCK_GAP), y, width: blockW, height };
            right = Math.max(right, bb.x + blockW);
            const ungrouped = block.source === 'ungrouped';
            const prims = [rounded(bb, '#f8fafc', ungrouped ? slate : pale, 8, 1, ungrouped ? '4 3' : undefined)];
            layout.headLines.forEach((l, j) => { if (l)
                prims.push(label(l, bb.x + PAD, y + CARD_PAD + HEAD_SIZE + HEAD_LINE_H * j, HEAD_SIZE, ink, { 'font-weight': 600 })); });
            const countY = y + CARD_PAD + HEAD_LINE_H * layout.headLines.length + 2 + SMALL;
            prims.push(label(affinityCount(block.notes.length, block.alsoCount), bb.x + PAD, countY, SMALL, ink, { opacity: .75 }));
            layout.remarkLines.forEach((l, j) => prims.push(label(l, bb.x + PAD, countY + SMALL_LINE * (j + 1), SMALL, ink, { opacity: .7 })));
            if (!ungrouped)
                groupNumber++;
            const description = ungrouped ? `Notes in no group: ${affinityCount(block.notes.length, 0)}` : `Group ${groupNumber} of ${result.groups}: ${block.heading}, ${affinityCount(block.notes.length, block.alsoCount)}`;
            const entry = block.key ? groupByKey.get(block.key) : undefined;
            blockOut.push(entry ? changed(entry, bb, prims, description) : mark(owner, view, 'affinity-block-' + (r * AFFINITY_PER_ROW + c), bb, prims, description));
            let cy = y + layout.cardsTop;
            for (const card of layout.cards) {
                const e = byKey.get(card.note.key);
                const b = { x: bb.x + PAD, y: cy, width: cardW, height: card.height };
                cy += card.height + GAP;
                if (!e)
                    continue;
                const n = card.note, p = [rounded(b, '#fffbeb', amber, 6, 1.5)];
                p.push(label('#' + n.number, b.x + CARD_PAD, b.y + CARD_PAD + SMALL, SMALL, ink, { 'font-weight': 700, opacity: .75 }));
                if (n.pin) {
                    const px = b.x + b.width - CARD_PAD - 5, py = b.y + CARD_PAD;
                    p.push(oval({ x: px - 4, y: py, width: 8, height: 8 }, rose, rose, 1), line([px, py + 8], [px, py + 14], rose, 1.5));
                }
                let c2 = b.y + CARD_PAD + NUM_LINE;
                card.titleLines.forEach((l, j) => { if (l)
                    p.push(label(l, b.x + CARD_PAD, c2 + TITLE + TITLE_LINE * j, TITLE, ink)); });
                c2 += TITLE_LINE * card.titleLines.length;
                if (card.fromLines.length) {
                    card.fromLines.forEach((l, j) => p.push(label(l, b.x + CARD_PAD, c2 + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .7 })));
                    c2 += 4 + SMALL_LINE * card.fromLines.length;
                }
                if (card.pinLines.length) {
                    card.pinLines.forEach((l, j) => p.push(label(l, b.x + CARD_PAD, c2 + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 600 })));
                    c2 += 4 + SMALL_LINE * card.pinLines.length;
                }
                if (card.tags.length) {
                    c2 += 4;
                    card.tags.forEach(t => {
                        const tb = { x: b.x + CARD_PAD, y: c2, width: t.width, height: t.height };
                        p.push(rounded(tb, '#e0f2fe', sky, 8, 1));
                        t.lines.forEach((l, j) => p.push(label(l, tb.x + TAG_PAD, tb.y + 2 + SMALL + SMALL_LINE * j, SMALL, ink)));
                        c2 += t.height + TAG_GAP;
                    });
                }
                cardOut.push(changed(e, b, p, `Note #${n.number}: ${[n.text, n.contributor ? fromText(n.contributor) : '', n.pin ? pinText(n.pin) : '', ...n.also.map(tagText)].filter(Boolean).join(', ')}`));
            }
        });
        y += height + BLOCK_GAP;
        bottom = y - BLOCK_GAP;
    }
    const caption = affinityCaption(result.groups, result.notes, result.pins), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'affinity-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...blockOut, ...cardOut, captionOut, ...noteOut];
}
/**
 * ngt.record@1 (catalogue C032): one nominal group technique record. A header band holds the question, the scale and the participants as written; under it the four phases stand left to
 * right, each under its own heading: (1) the private lists, one small column for each participant, the ideas stacked in the order written; (2) the combined list, one card for each idea in the
 * round-robin order, each with its number #n and its "By" line; (3) the clarification, a note beside each idea that has one; (4) the ranking, a table with a header row and one row for each
 * combined idea, a column for each participant and a Total column holding the plain sum. The rows of the phases 2, 3 and 4 are as tall as the tallest of the three, so one idea reads straight
 * across. The lists, the sums and the checks come from computeNgt (the rules are in NGT-RULES.md). All text is drawn: cards, columns and the band grow. Every number is a fixed constant or the
 * label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-nominal-group.md. Notes stand to the right.
 */
function ngtRecord(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), listsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), listByKey = new Map(listsIn.map(c => [key(c), c]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeNgt(listsIn.map(c => { const x = object(metadata(c.definition.record, 'x_ngt')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_ngt')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, by: x.by, clarification: x.clarification, ranks: x.ranks, members: members(n) }; }), options.question, options.ranking_scale);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', question = trimmed(options.question), scaleText = trimmed(options.ranking_scale), peopleText = trimmed(options.participants);
    const LEFT = 32, TOP = 64, PAD = 12, GAP = 16, COL_GAP = 8, COL_PAD = 8, CARD_PAD = 8, ROW_GAP = 8, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, HEAD_LINE = 17, HEAD_SIZE = 13, PHASE = 12, PHASE_LINE = 16, PROMPT = 16, PROMPT_LINE = 20, MIN_ROW = 40, BLOCK_GAP = 16, CELL_PAD = 6;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', amber = '#b45309', green = '#047857';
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const whole = (text, size) => graphLabelBounds(text, 0, 0, size).width;
    const out = [];
    const owner = objects[0] ?? listsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const detailsOf = (i) => [i.by ? 'By: ' + i.by : '', i.clarification ? 'Clarified: ' + i.clarification : '', i.ranks ? 'Ranks: ' + i.ranks : ''].filter(Boolean);
    const byText = (who) => 'By: ' + who;
    const cellTexts = result.ideas.map(i => result.participants.map(p => { const mine = i.ranks.filter(r => r.name.trim().toLowerCase().replace(/\s+/g, ' ') === p.trim().toLowerCase().replace(/\s+/g, ' ')); return mine.length ? mine.map(r => ngtNumber(r.value)).join(' + ') : '-'; }));
    const totalTexts = result.ideas.map(i => i.total === undefined ? '-' : ngtNumber(i.total));
    const hasPrivates = result.privates.length > 0, hasClar = result.ideas.some(i => i.clarification), hasTable = result.participants.length > 0;
    // The widths: the private column, the combined card, the clarification note, the ranking columns.
    let privW = 160;
    for (const p of result.privates) {
        privW = Math.max(privW, Math.ceil(widest(p.heading, HEAD_SIZE)) + 2 * COL_PAD);
        for (const i of p.ideas)
            for (const [text, size] of [[i.text, TITLE], ...detailsOf(i).map(d => [d, SMALL])])
                privW = Math.max(privW, Math.ceil(widest(text, size)) + 2 * COL_PAD + 2 * CARD_PAD);
    }
    const numW = Math.max(34, Math.ceil(whole('#' + result.ideas.length, SMALL)) + 10);
    let combW = 240;
    for (const i of result.ideas)
        for (const [text, size] of [[i.text, TITLE], ...(i.by ? [[byText(i.by), SMALL]] : [])])
            combW = Math.max(combW, Math.ceil(widest(text, size)) + 2 * CARD_PAD + numW);
    let clarW = 200;
    for (const i of result.ideas)
        if (i.clarification)
            clarW = Math.max(clarW, Math.ceil(widest(i.clarification, SMALL)) + 2 * CARD_PAD);
    const colW = result.participants.map((p, c) => Math.max(56, Math.ceil(Math.max(widest(p, SMALL), ...cellTexts.map(r => whole(r[c], TITLE)))) + 2 * CELL_PAD));
    const totalW = Math.max(56, Math.ceil(Math.max(whole('Total', SMALL), ...totalTexts.map(t => whole(t, TITLE)))) + 2 * CELL_PAD);
    const tableW = hasTable ? colW.reduce((a, b) => a + b, 0) + totalW : 0;
    const privRegionW = hasPrivates ? result.privates.length * privW + (result.privates.length - 1) * COL_GAP : 0;
    // The regions, left to right.
    const left = frame.x + LEFT, top = frame.y + TOP;
    let x = left;
    const privX = x;
    if (hasPrivates)
        x += privRegionW + GAP;
    const combX = x;
    x += combW + GAP;
    const clarX = x;
    if (hasClar)
        x += clarW + GAP;
    const tableX = x;
    if (hasTable)
        x += tableW + GAP;
    const contentW = x - GAP - left;
    const phases = [];
    if (hasPrivates)
        phases.push(['1. Private idea capture', privX, privRegionW]);
    phases.push(['2. Round-robin recording', combX, combW]);
    if (hasClar)
        phases.push(['3. Clarification', clarX, clarW]);
    if (hasTable)
        phases.push(['4. Individual ranking', tableX, tableW]);
    // The header band: the question, then the scale and the participants as written.
    const bandW = Math.max(contentW, 360), textLimit = bandW - 2 * PAD;
    const questionLines = question ? wrap(question, textLimit, PROMPT) : [], scaleLines = scaleText ? wrap('Scale: ' + scaleText, textLimit, TITLE) : [], peopleLines = peopleText ? wrap('Participants: ' + peopleText, textLimit, TITLE) : [];
    let y = top;
    if (questionLines.length || scaleLines.length || peopleLines.length) {
        const prims = [];
        let cy = top + CARD_PAD;
        const heightOf = CARD_PAD + (questionLines.length ? 16 + PROMPT_LINE * questionLines.length : 0) + (scaleLines.length ? 4 + TITLE_LINE * scaleLines.length : 0) + (peopleLines.length ? 4 + TITLE_LINE * peopleLines.length : 0) + CARD_PAD;
        const b = { x: left, y: top, width: bandW, height: heightOf };
        prims.push(rounded(b, '#eff6ff', blue, 8, 1.5));
        if (questionLines.length) {
            prims.push(label('Question', left + PAD, cy + SMALL, SMALL, ink, { 'font-weight': 600, opacity: .75 }));
            cy += 16;
            questionLines.forEach((l, j) => { if (l)
                prims.push(label(l, left + PAD, cy + PROMPT + PROMPT_LINE * j, PROMPT, ink, { 'font-weight': 700 })); });
            cy += PROMPT_LINE * questionLines.length;
        }
        if (scaleLines.length) {
            scaleLines.forEach((l, j) => prims.push(label(l, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE, ink)));
            cy += 4 + TITLE_LINE * scaleLines.length;
        }
        if (peopleLines.length) {
            peopleLines.forEach((l, j) => prims.push(label(l, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE, ink)));
            cy += 4 + TITLE_LINE * peopleLines.length;
        }
        out.push(mark(owner, view, 'ngt-question', b, prims, [question ? 'Question: ' + question : '', scaleText ? 'Scale: ' + scaleText : '', peopleText ? 'Participants: ' + peopleText : ''].filter(Boolean).join('. ')));
        y = top + heightOf + BLOCK_GAP;
    }
    // The phase headings.
    const phaseLines = phases.map(([text, , w]) => wrap(text, w, PHASE));
    const phaseH = PHASE_LINE * Math.max(...phaseLines.map(l => l.length)) + 6;
    phases.forEach(([text, px], i) => {
        const lines = phaseLines[i], b = { x: px, y, width: phases[i][2], height: phaseH };
        out.push(mark(owner, view, 'ngt-phase-' + i, b, lines.map((l, j) => label(l, px, y + PHASE + PHASE_LINE * j, PHASE, ink, { 'font-weight': 700 })), text));
    });
    const regionTop = y + phaseH;
    // The private columns: the participant's name, the count, the cards stacked in the order written.
    const privLayout = result.privates.map(p => {
        const headLines = wrap(p.heading, privW - 2 * COL_PAD, HEAD_SIZE), cardsTop = COL_PAD + HEAD_LINE * headLines.length + 2 + SMALL_LINE + 8;
        const cards = p.ideas.map(i => {
            const titleLines = wrap(i.text, privW - 2 * COL_PAD - 2 * CARD_PAD, TITLE), detailLines = detailsOf(i).flatMap(d => wrap(d, privW - 2 * COL_PAD - 2 * CARD_PAD, SMALL));
            return { idea: i, titleLines, detailLines, height: Math.max(32, 2 * CARD_PAD + TITLE_LINE * titleLines.length + (detailLines.length ? 2 + SMALL_LINE * detailLines.length : 0)) };
        });
        return { list: p, headLines, cardsTop, cards, height: cardsTop + cards.reduce((s, c) => s + c.height, 0) + ROW_GAP * Math.max(0, cards.length - 1) + COL_PAD };
    });
    const privH = Math.max(0, ...privLayout.map(l => l.height));
    const listOut = [], cardOut = [], tableOut = [];
    privLayout.forEach((layout, c) => {
        const bb = { x: privX + c * (privW + COL_GAP), y: regionTop, width: privW, height: privH }, p = layout.list;
        const prims = [rounded(bb, '#f8fafc', pale, 8, 1)];
        layout.headLines.forEach((l, j) => { if (l)
            prims.push(label(l, bb.x + COL_PAD, regionTop + COL_PAD + HEAD_SIZE + HEAD_LINE * j, HEAD_SIZE, ink, { 'font-weight': 600 })); });
        prims.push(label(ngtCount(p.ideas.length), bb.x + COL_PAD, regionTop + COL_PAD + HEAD_LINE * layout.headLines.length + 2 + SMALL, SMALL, ink, { opacity: .75 }));
        const description = `Private list ${c + 1} of ${result.privates.length}: ${p.heading}, ${ngtCount(p.ideas.length)}`, entry = listByKey.get(p.key);
        listOut.push(entry ? changed(entry, bb, prims, description) : mark(owner, view, 'ngt-private-' + c, bb, prims, description));
        let cy = regionTop + layout.cardsTop;
        for (const card of layout.cards) {
            const b = { x: bb.x + COL_PAD, y: cy, width: privW - 2 * COL_PAD, height: card.height };
            cy += card.height + ROW_GAP;
            const e = byKey.get(card.idea.key);
            if (!e)
                continue;
            const q = [rounded(b, '#ffffff', line_, 6, 1)];
            card.titleLines.forEach((l, j) => { if (l)
                q.push(label(l, b.x + CARD_PAD, b.y + CARD_PAD + TITLE + TITLE_LINE * j, TITLE, ink)); });
            card.detailLines.forEach((l, j) => q.push(label(l, b.x + CARD_PAD, b.y + CARD_PAD + TITLE_LINE * card.titleLines.length + 2 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .7 })));
            cardOut.push(changed(e, b, q, `Private idea of ${p.heading}: ${card.idea.text}`));
        }
    });
    // The table header.
    const headLinesOf = result.participants.map((p, c) => wrap(p, colW[c] - 2 * CELL_PAD, SMALL).concat([]));
    const headRowH = hasTable ? Math.max(30, 2 * CELL_PAD + SMALL_LINE * Math.max(1, ...headLinesOf.map(l => l.length))) : 0;
    if (hasTable) {
        const prims = [];
        let cx = tableX;
        result.participants.forEach((p, c) => {
            const b = { x: cx, y: regionTop, width: colW[c], height: headRowH };
            prims.push(rounded(b, '#f1f5f9', pale, 4, 1));
            headLinesOf[c].forEach((l, j) => { if (l)
                prims.push(label(l, cx + colW[c] / 2, regionTop + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' })); });
            cx += colW[c];
        });
        const tb = { x: cx, y: regionTop, width: totalW, height: headRowH };
        prims.push(rounded(tb, '#f1f5f9', pale, 4, 1), label('Total', cx + totalW / 2, regionTop + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' }));
        tableOut.push(mark(owner, view, 'ngt-rank-head', { x: tableX, y: regionTop, width: tableW, height: headRowH }, prims, 'Ranking columns: ' + [...result.participants, 'Total'].join(', ')));
    }
    // The rows: the combined card, its clarification and its row of the table, as tall as the tallest of the three.
    let ry = regionTop + (hasTable ? headRowH + ROW_GAP : 0), rowsBottom = regionTop;
    result.ideas.forEach((idea, j) => {
        const titleLines = wrap(idea.text, combW - 2 * CARD_PAD - numW, TITLE), byLines = idea.by ? wrap(byText(idea.by), combW - 2 * CARD_PAD - numW, SMALL) : [];
        const clarLines = idea.clarification ? wrap(idea.clarification, clarW - 2 * CARD_PAD, SMALL) : [];
        const cardH = 2 * CARD_PAD + TITLE_LINE * titleLines.length + (byLines.length ? 2 + SMALL_LINE * byLines.length : 0), clarH = clarLines.length ? 2 * CARD_PAD + SMALL_LINE * clarLines.length : 0;
        const height = Math.max(MIN_ROW, cardH, clarH);
        const b = { x: combX, y: ry, width: combW, height }, e = byKey.get(idea.key);
        if (e) {
            const p = [rounded(b, '#fffbeb', amber, 6, 1.5), label('#' + idea.number, b.x + CARD_PAD, b.y + CARD_PAD + SMALL, SMALL, ink, { 'font-weight': 700, opacity: .75 })];
            titleLines.forEach((l, k) => { if (l)
                p.push(label(l, b.x + CARD_PAD + numW, b.y + CARD_PAD + TITLE + TITLE_LINE * k, TITLE, ink)); });
            byLines.forEach((l, k) => p.push(label(l, b.x + CARD_PAD + numW, b.y + CARD_PAD + TITLE_LINE * titleLines.length + 2 + SMALL + SMALL_LINE * k, SMALL, ink, { opacity: .7 })));
            cardOut.push(changed(e, b, p, `Idea #${idea.number}: ${[idea.text, idea.by ? byText(idea.by) : ''].filter(Boolean).join(', ')}`));
        }
        if (clarLines.length) {
            const cb = { x: clarX, y: ry, width: clarW, height }, p = [rounded(cb, '#ecfdf5', green, 6, 1)];
            clarLines.forEach((l, k) => { if (l)
                p.push(label(l, cb.x + CARD_PAD, cb.y + CARD_PAD + SMALL + SMALL_LINE * k, SMALL, ink)); });
            tableOut.push(mark(owner, view, 'ngt-clarification-' + j, cb, p, `Clarification of idea #${idea.number}: ${idea.clarification}`));
        }
        if (hasTable) {
            const p = [];
            let cx = tableX;
            result.participants.forEach((_, c) => {
                const cb = { x: cx, y: ry, width: colW[c], height }, text = cellTexts[j][c];
                p.push(rounded(cb, '#ffffff', pale, 4, 1), label(text, cx + colW[c] / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', ...(text === '-' ? { opacity: .7 } : {}) }));
                cx += colW[c];
            });
            const text = totalTexts[j];
            p.push(rounded({ x: cx, y: ry, width: totalW, height }, '#f1f5f9', pale, 4, 1), label(text, cx + totalW / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700, ...(text === '-' ? { opacity: .7 } : {}) }));
            const said = result.participants.map((n, c) => `${n} ${cellTexts[j][c]}`).join(', ');
            tableOut.push(mark(owner, view, 'ngt-rank-' + j, { x: tableX, y: ry, width: tableW, height }, p, `Ranks of idea #${idea.number}: ${said}; total ${text}`));
        }
        ry += height + ROW_GAP;
        rowsBottom = ry - ROW_GAP;
    });
    const bottom = Math.max(rowsBottom, regionTop + privH), right = left + Math.max(bandW, contentW);
    const caption = ngtCaption(ngtPeople(result), result.ideas.length, result.ideas.filter(i => i.ranks.length).length), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'ngt-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...listOut, ...cardOut, ...tableOut, captionOut, ...noteOut];
}
/**
 * check.sheet@1 (catalogue C065): one check sheet. A header band holds the sheet name and the period as written; under it stands one table: the group (when any row has one) and the category on the left,
 * one column for each label, a Total column on the right and a Total row at the bottom. A cell holding a whole number from 1 to 20 is drawn as tally marks (groups of four strokes crossed by a fifth)
 * with the number written small beside them, a larger number is drawn as the number only, zero or no count is left empty. The columns, the cells, the totals and the checks come from computeCheck
 * (the rules are in CHECK-RULES.md). All text is drawn: columns, rows and the band grow. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the
 * same picture: the arithmetic is in rendering-check-sheet.md. Notes stand to the right.
 */
function checkSheet(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeCheck(objects.map(n => { const x = object(metadata(n.definition.record, 'x_check')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, group: x.group, note: x.note, counts: x.counts }; }), options.check_columns);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', sheet = trimmed(options.sheet), period = trimmed(options.period);
    const LEFT = 32, TOP = 64, PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, MIN_ROW = 32, BLOCK_GAP = 16, CELL_PAD = 6, FOOT = 32;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // Dark theme: a drawn stroke is not recoloured by the theme as text is, so the tally strokes take the ink of the theme themselves.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), tallyInk = theme?.dark ? theme.ink : ink;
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const whole = (text, size) => graphLabelBounds(text, 0, 0, size).width;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.rows, cols = result.columns, grouped = rows.some(r => r.group !== '');
    const numberText = (v) => v === undefined ? '' : checkNumber(v);
    // What a cell holds: a tally of 1 to 20 with its digits, a larger number alone, or nothing (zero or no count).
    const tallied = (n) => n !== undefined && n >= 1 && n <= 20;
    const contentWidth = (n) => n === undefined || n < 1 ? 0 : tallied(n) ? TALLY_OVERSHOOT + tallyWidth(n) + 6 + Math.ceil(whole(checkNumber(n), SMALL)) : Math.ceil(whole(checkNumber(n), TITLE));
    // The widths.
    let catW = Math.max(160, Math.ceil(whole('Category', SMALL)) + 2 * CELL_PAD);
    for (const r of rows)
        catW = Math.max(catW, Math.ceil(widest(r.title, TITLE)) + 2 * CELL_PAD, Math.ceil(widest(r.note, SMALL)) + 2 * CELL_PAD);
    let groupW = 0;
    if (grouped) {
        groupW = Math.max(96, Math.ceil(whole('Group', SMALL)) + 2 * CELL_PAD);
        for (const r of rows)
            groupW = Math.max(groupW, Math.ceil(widest(r.group, TITLE)) + 2 * CELL_PAD);
    }
    const colW = cols.map((label, c) => Math.max(56, Math.ceil(widest(label, SMALL)) + 2 * CELL_PAD, ...rows.map(r => contentWidth(r.cells[c]) + 2 * CELL_PAD), Math.ceil(whole(numberText(result.columnTotals[c]), TITLE)) + 2 * CELL_PAD));
    const totalTexts = rows.map(r => numberText(r.total)), grandText = numberText(result.grand);
    const totalW = Math.max(56, Math.ceil(whole('Total', SMALL)) + 2 * CELL_PAD, ...[...totalTexts, grandText].map(t => Math.ceil(whole(t, TITLE)) + 2 * CELL_PAD));
    const tableW = groupW + catW + colW.reduce((a, b) => a + b, 0) + totalW;
    const left = frame.x + LEFT, top = frame.y + TOP;
    // The header band: the sheet name, then the period as written.
    const bandW = Math.max(tableW, 360), textLimit = bandW - 2 * PAD;
    const sheetLines = sheet ? wrap(sheet, textLimit, 16) : [], periodLines = period ? wrap('Period: ' + period, textLimit, TITLE) : [];
    let y = top;
    if (sheetLines.length || periodLines.length) {
        const heightOf = CARD_PAD + 20 * sheetLines.length + (sheetLines.length && periodLines.length ? 4 : 0) + TITLE_LINE * periodLines.length + CARD_PAD, b = { x: left, y: top, width: bandW, height: heightOf };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        sheetLines.forEach((l, j) => { if (l)
            prims.push(label(l, left + PAD, top + CARD_PAD + 16 + 20 * j, 16, ink, { 'font-weight': 700 })); });
        const py = top + CARD_PAD + 20 * sheetLines.length + (sheetLines.length ? 4 : 0);
        periodLines.forEach((l, j) => prims.push(label(l, left + PAD, py + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'check-band', b, prims, [sheet ? 'Sheet: ' + sheet : '', period ? 'Period: ' + period : ''].filter(Boolean).join('. ')));
        y = top + heightOf + BLOCK_GAP;
    }
    // The header row, then the rows (with the heights the group cells need), then the Total row.
    const headers = cols.map((label, c) => wrap(label, colW[c] - 2 * CELL_PAD, SMALL));
    const headH = Math.max(30, 2 * CELL_PAD + SMALL_LINE * Math.max(1, ...headers.map(h => h.length)));
    const rowLines = rows.map(r => ({ title: wrap(r.title, catW - 2 * CELL_PAD, TITLE), note: r.note ? wrap(r.note, catW - 2 * CELL_PAD, SMALL) : [] }));
    const heights = rows.map((_, i) => Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * rowLines[i].title.length + SMALL_LINE * rowLines[i].note.length));
    const norm = (r) => r.group.toLowerCase().replace(/\s+/g, ' ');
    const runs = [];
    if (grouped)
        rows.forEach((r, i) => { const last = runs[runs.length - 1]; if (last && norm(rows[last.from]) === norm(r))
            last.to = i;
        else
            runs.push({ from: i, to: i, text: r.group, lines: r.group ? wrap(r.group, groupW - 2 * CELL_PAD, TITLE) : [] }); });
    for (const run of runs) {
        const need = run.lines.length ? 2 * CELL_PAD + TITLE_LINE * run.lines.length : 0;
        let have = 0;
        for (let i = run.from; i <= run.to; i++)
            have += heights[i];
        if (have < need)
            heights[run.to] += need - have;
    }
    const tableX = left, headTop = y;
    const xs = [];
    {
        let x = tableX + groupW + catW;
        for (const w of colW) {
            xs.push(x);
            x += w;
        }
    }
    const totalX = tableX + groupW + catW + colW.reduce((a, b) => a + b, 0);
    const headPrims = [];
    const headCell = (x, w, lines, anchor) => {
        headPrims.push(rounded({ x, y: headTop, width: w, height: headH }, '#f1f5f9', pale, 4, 1));
        lines.forEach((l, j) => { if (l)
            headPrims.push(label(l, anchor === 'middle' ? x + w / 2 : x + CELL_PAD, headTop + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700, ...(anchor === 'middle' ? { 'text-anchor': 'middle' } : {}) })); });
    };
    if (grouped)
        headCell(tableX, groupW, ['Group'], 'start');
    headCell(tableX + groupW, catW, ['Category'], 'start');
    cols.forEach((_, c) => headCell(xs[c], colW[c], headers[c], 'middle'));
    headCell(totalX, totalW, ['Total'], 'middle');
    const cellOut = [];
    cellOut.push(mark(owner, view, 'check-head', { x: tableX, y: headTop, width: tableW, height: headH }, headPrims, 'Columns: ' + [...(grouped ? ['Group'] : []), 'Category', ...cols, 'Total'].join(', ')));
    let ry = headTop + headH;
    const rowTops = [];
    rows.forEach((r, i) => {
        const height = heights[i], rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        rowTops.push(ry);
        const cx = tableX + groupW;
        p.push(rounded({ x: cx, y: ry, width: catW, height }, '#ffffff', pale, 4, 1));
        rowLines[i].title.forEach((l, k) => { if (l)
            p.push(label(l, cx + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink)); });
        rowLines[i].note.forEach((l, k) => { if (l)
            p.push(label(l, cx + CELL_PAD, ry + CELL_PAD + TITLE_LINE * rowLines[i].title.length + SMALL + SMALL_LINE * k, SMALL, ink, { opacity: .75 })); });
        cols.forEach((_, c) => {
            const n = r.cells[c], x = xs[c], w = colW[c];
            p.push(rounded({ x, y: ry, width: w, height }, '#ffffff', pale, 4, 1));
            if (n === undefined || n < 1)
                return;
            const start = x + (w - contentWidth(n)) / 2;
            if (tallied(n)) {
                const x0 = start + TALLY_OVERSHOOT, y0 = ry + (height - TALLY_HEIGHT) / 2;
                p.push(path(tallyStrokes(n, x0, y0).map(s => `M${s.x1},${s.y1}L${s.x2},${s.y2}`).join(''), 'none', tallyInk, 1.5));
                p.push(label(checkNumber(n), x0 + tallyWidth(n) + 6, ry + height / 2 + SMALL / 3, SMALL, ink));
            }
            else
                p.push(label(checkNumber(n), x + w / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle' }));
        });
        p.push(rounded({ x: totalX, y: ry, width: totalW, height }, '#f1f5f9', pale, 4, 1));
        if (totalTexts[i])
            p.push(label(totalTexts[i], totalX + totalW / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
        const said = cols.map((label_, c) => r.cells[c] === undefined ? '' : `${label_} ${r.cells[c]}`).filter(Boolean).join(', ');
        const description = `Category ${r.title}${r.group ? ' (group ' + r.group + ')' : ''}: ${said || 'no counts'}${r.total === undefined ? '' : '; total ' + r.total}`, e = byKey.get(r.key);
        cellOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'check-row-' + i, rb, p, description));
        ry += height;
    });
    // The group cells: one for each run of consecutive rows with the same group text, as wide as the group column and as high as its rows.
    runs.forEach((run, k) => {
        const top_ = rowTops[run.from], bottom_ = rowTops[run.to] + heights[run.to], gb = { x: tableX, y: top_, width: groupW, height: bottom_ - top_ };
        const p = [rounded(gb, run.text ? '#f1f5f9' : '#ffffff', pale, 4, 1)];
        run.lines.forEach((l, j) => { if (l)
            p.push(label(l, tableX + CELL_PAD, top_ + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 600 })); });
        cellOut.push(mark(owner, view, 'check-group-' + k, gb, p, run.text ? `Group ${run.text}: ${run.to - run.from + 1} ${run.to === run.from ? 'category' : 'categories'}` : 'No group'));
    });
    // The Total row: the word Total across the group and category columns, the total of each column, the grand total.
    const fp = [rounded({ x: tableX, y: ry, width: groupW + catW, height: FOOT }, '#f1f5f9', pale, 4, 1), label('Total', tableX + CELL_PAD, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'font-weight': 600 })];
    cols.forEach((_, c) => {
        fp.push(rounded({ x: xs[c], y: ry, width: colW[c], height: FOOT }, '#f1f5f9', pale, 4, 1));
        const t = numberText(result.columnTotals[c]);
        if (t)
            fp.push(label(t, xs[c] + colW[c] / 2, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
    });
    fp.push(rounded({ x: totalX, y: ry, width: totalW, height: FOOT }, '#f1f5f9', pale, 4, 1));
    if (grandText)
        fp.push(label(grandText, totalX + totalW / 2, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
    cellOut.push(mark(owner, view, 'check-total', { x: tableX, y: ry, width: tableW, height: FOOT }, fp, 'Total: ' + [...cols.map((c, i) => `${c} ${numberText(result.columnTotals[i]) || 'none'}`), `all ${grandText || 'none'}`].join(', ')));
    const tableBottom = ry + FOOT;
    // The counts that did not read, and those for a column that is not on the sheet, as written, under the table.
    const extra = [];
    if (result.repeated.length)
        extra.push(...wrap(`Column written twice, drawn once: ${result.repeated.join('; ')}`, tableW, SMALL));
    for (const r of rows) {
        if (r.notRead.length)
            extra.push(...wrap(`Not read, ${r.title || '-'}: ${r.notRead.join('; ')}`, tableW, SMALL));
        if (r.offSheet.length)
            extra.push(...wrap(`Not on the sheet, ${r.title || '-'}: ${r.offSheet.join('; ')}`, tableW, SMALL));
    }
    const extraOut = [];
    let bottom = tableBottom;
    if (extra.length) {
        const eb = { x: tableX, y: tableBottom + 8, width: tableW, height: SMALL_LINE * extra.length };
        extraOut.push(mark(owner, view, 'check-extra', eb, extra.map((l, j) => label(l, tableX, tableBottom + 8 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })), extra.join(' ')));
        bottom = tableBottom + 8 + SMALL_LINE * extra.length;
    }
    const right = left + Math.max(bandW, tableW);
    const caption = checkCaption(rows.length, cols.length, result.grand ?? 0), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'check-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the sheet (text, rectangles and ellipses; other shapes are not moved).
        const dx = b.x - note.item.bounds.x, dy = b.y - note.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...cellOut, ...extraOut, captionOut, ...noteOut];
}
/**
 * air.risk@1 (catalogue C106): one AI risk assessment record. A header band holds the name of the system, its purpose and a note as written; when the author wrote lifecycle stages (air_stages) a strip of boxes with
 * an arrow between neighbours follows, then a row of chips for the stakeholders (the title and, smaller, the interest), then one table with the columns No., Risk, Stakeholders, Stage, Framework, Evaluation, Response,
 * Action and Status. The risks stand in the order written and are numbered 1, 2, 3; the Response cell is a chip with the word (white, with an outline and a dot of one colour for each word, so that it is read on a light and on
 * a dark surface); everything else is drawn as written. A caption gives the counts. The stages, the stakeholders, the risks, the numbers, the caption and the checks come from computeAir (the rules are in AIR-RULES.md);
 * nothing here judges a system, scores a risk or says that the list is complete. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-ai-risk.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function airRisk(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeAir(objects.map(n => { const x = object(metadata(n.definition.record, 'x_air')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, interest: x.interest, stakeholders: x.stakeholders, stage: x.stage, framework: x.framework, evaluation: x.evaluation, response: x.response, action: x.action, status: x.status, note: x.note }; }), options.air_system, options.air_purpose, options.air_stages);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', system = trimmed(options.air_system), purpose = trimmed(options.air_purpose), note = trimmed(options.air_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, CHIP_MAX = 200, CHIP_PAD = 8, ARROW = 18, RCHIP_H = 20, GAP = 8;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each response word: a white chip (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour that is seen on both a light and a dark surface; any other word has a grey chip.
    const dot = { mitigate: '#16a34a', accept: '#d97706', transfer: '#2563eb', avoid: '#dc2626', monitor: '#8b5cf6' };
    // Dark theme: a box filled with the theme's own ink would vanish, so the arrows take the accent of the theme (a mid-tone that the dark-surface mapping leaves alone); under any other theme they take the dark ink.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), arrowInk = theme?.dark ? theme.accent : ink;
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const risks = result.risks, stages = result.stages, left = frame.x + 32, top = frame.y + 64;
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['No.', 'Risk', 'Stakeholders', 'Stage', 'Framework', 'Evaluation', 'Response', 'Action', 'Status'], base = [44, 220, 140, 100, 120, 200, 112, 180, 96];
    const need = (w) => w + 2 * CELL_PAD, chipW = (word) => whole(word, SMALL) + 26;
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const colW = [
        colMax(0, whole(String(risks.length), TITLE)),
        colMax(1, ...risks.flatMap(r => [widest(r.title, TEXT), widest(r.note, SMALL)])),
        colMax(2, ...risks.flatMap(r => r.stakeholders.map(s => widest(s, TEXT)))),
        colMax(3, ...risks.map(r => widest(r.stage, TEXT))),
        colMax(4, ...risks.map(r => widest(r.framework, TEXT))),
        colMax(5, ...risks.map(r => widest(r.evaluation, TEXT))),
        Math.max(base[6], need(widest('Response', SMALL)), ...risks.filter(r => r.response).map(r => need(chipW(r.response)))),
        colMax(7, ...risks.map(r => widest(r.action, TEXT))),
        colMax(8, whole('in progress', TEXT), ...risks.map(r => widest(r.status, TEXT))),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The stage boxes and the stakeholder chips.
    const boxes = stages.map(name => { const lines = wrap(name, CHIP_MAX - 2 * CHIP_PAD, TEXT); return { lines, width: Math.max(...lines.map(l => whole(l, TEXT))) + 2 * CHIP_PAD, height: Math.max(24, 10 + LINE * lines.length) }; });
    const chips = result.stakeholders.map(s => {
        const t = wrap(s.title, CHIP_MAX - 2 * CHIP_PAD, TEXT), i = wrap(s.interest, CHIP_MAX - 2 * CHIP_PAD, SMALL);
        return { s, t, i, width: Math.max(0, ...t.map(l => whole(l, TEXT)), ...i.map(l => whole(l, SMALL))) + 2 * CHIP_PAD, height: Math.max(28, 2 * CARD_PAD + LINE * t.length + (i.length ? 2 + SMALL_LINE * i.length : 0)) };
    });
    const bandW = Math.max(tableW, 360, widest(system, 16) + 2 * PAD, widest(purpose, TITLE) + 2 * PAD, widest(note, SMALL) + 2 * PAD, ...boxes.map(b => b.width), ...chips.map(c => c.width));
    const bandText = bandW - 2 * PAD, sysLines = system ? wrap(system, bandText, 16) : [], purLines = purpose ? wrap(purpose, bandText, TITLE) : [], noteLines = note ? wrap(note, bandText, SMALL) : [];
    let y = top;
    if (sysLines.length || purLines.length || noteLines.length) {
        const parts = [20 * sysLines.length, TITLE_LINE * purLines.length, SMALL_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * (parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        sysLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += sysLines.length ? 20 * sysLines.length + 4 : 0;
        purLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        by += purLines.length ? TITLE_LINE * purLines.length + 4 : 0;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        out.push(mark(owner, view, 'air-band', b, prims, [system ? 'System: ' + system : '', purpose ? 'Purpose: ' + purpose : '', note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The strip of lifecycle stages: left to right in the order written with an arrow between neighbours; a box that would pass the right edge of the band starts a new line (6 below the tallest of the line before).
    if (boxes.length) {
        const places = [];
        let cx = 0, cy = 0, lineH = 0;
        boxes.forEach((c, i) => {
            if (i > 0 && cx + ARROW + c.width > bandW) {
                cy += lineH + 6;
                cx = 0;
                lineH = 0;
                places.push({ x: 0, y: cy, box: c, arrow: false });
            }
            else if (i > 0) {
                cx += ARROW;
                places.push({ x: cx, y: cy, box: c, arrow: true });
            }
            else
                places.push({ x: 0, y: 0, box: c, arrow: false });
            cx += c.width;
            lineH = Math.max(lineH, c.height);
        });
        const stripH = cy + lineH, by = y + SMALL_LINE + 4, b = { x: left, y, width: bandW, height: SMALL_LINE + 4 + stripH }, prims = [label('Lifecycle stages', left, y + SMALL, SMALL, ink, { 'font-weight': 700 })];
        for (const p of places) {
            const bx = left + p.x, bb = { x: bx, y: by + p.y, width: p.box.width, height: p.box.height };
            prims.push(rounded(bb, '#ffffff', blue, 6, 1.5));
            p.box.lines.forEach((l, j) => prims.push(label(l, bx + CHIP_PAD, by + p.y + 5 + TEXT + LINE * j, TEXT, ink)));
            if (p.arrow) {
                const ay = by + p.y + p.box.height / 2;
                prims.push(path(`M${bx - ARROW + 3},${ay}H${bx - 3}`, 'none', arrowInk, 1.5), polygon([[bx - 2, ay], [bx - 7, ay - 3], [bx - 7, ay + 3]], arrowInk, arrowInk, 1));
            }
        }
        out.push(mark(owner, view, 'air-stages', b, prims, 'Lifecycle stages: ' + stages.join(', ')));
        y += b.height + BLOCK_GAP;
    }
    // The stakeholder chips: left to right in the order written, 8 apart; a chip that would pass the right edge of the band starts a new line (8 below the tallest of the line before).
    if (chips.length) {
        const headB = { x: left, y, width: bandW, height: SMALL_LINE };
        out.push(mark(owner, view, 'air-stakeholders', headB, [label('Stakeholders', left, y + SMALL, SMALL, ink, { 'font-weight': 700 })], 'Stakeholders'));
        let cx = 0, cy = y + SMALL_LINE + 4, lineH = 0;
        chips.forEach((c, i) => {
            if (cx > 0 && cx + GAP + c.width > bandW) {
                cy += lineH + GAP;
                cx = 0;
                lineH = 0;
            }
            else if (cx > 0)
                cx += GAP;
            const b = { x: left + cx, y: cy, width: c.width, height: c.height }, p = [rounded(b, '#ffffff', pale, 6, 1)];
            c.t.forEach((l, j) => p.push(label(l, b.x + CHIP_PAD, cy + CARD_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            c.i.forEach((l, j) => p.push(label(l, b.x + CHIP_PAD, cy + CARD_PAD + LINE * c.t.length + 2 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            const e = byKey.get(c.s.key), description = `Stakeholder: ${c.s.title}` + (c.s.interest ? `; ${c.s.interest}` : '');
            out.push(e ? changed(e, b, p, description) : mark(owner, view, 'air-stakeholder-' + i, b, p, description));
            cx += c.width;
            lineH = Math.max(lineH, c.height);
        });
        y = cy + lineH + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [mark(owner, view, 'air-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', '))];
    // The rows, in the order written, each as high as its tallest cell.
    let ry = y + headH;
    risks.forEach((r, i) => {
        const inner = (c) => colW[c] - 2 * CELL_PAD, titleL = wrap(r.title, inner(1), TEXT), noteL = wrap(r.note, inner(1), SMALL);
        const stakeL = r.stakeholders.flatMap(s => wrap(s, inner(2), TEXT)), cells = [[3, r.stage], [4, r.framework], [5, r.evaluation], [7, r.action], [8, r.status]].map(([c, t]) => [c, wrap(t, inner(c), TEXT)]);
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + LINE * titleL.length + SMALL_LINE * noteL.length, 2 * CELL_PAD + LINE * stakeL.length, ...cells.map(([, l]) => 2 * CELL_PAD + LINE * l.length), r.response ? 2 * CELL_PAD + RCHIP_H : 0);
        const rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        p.push(label(String(r.number), colX[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        titleL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        noteL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ry + CELL_PAD + LINE * titleL.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        stakeL.forEach((l, j) => p.push(label(l, colX[2] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        for (const [c, lines] of cells)
            lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        if (r.response) {
            const colour = r.known ? dot[r.response] : line_, cb = { x: colX[6] + CELL_PAD, y: ry + CELL_PAD, width: chipW(r.response), height: RCHIP_H };
            p.push(rounded(cb, '#ffffff', colour, 10, 1.5), oval({ x: cb.x + 6, y: cb.y + 6, width: 8, height: 8 }, colour, colour, 1), label(r.response, cb.x + 18, cb.y + 14, SMALL, ink, { 'font-weight': 700 }));
        }
        const e = byKey.get(r.key), description = `Risk ${r.number}: ${r.title}` + (r.response ? `; ${r.response}` : '') + (r.status ? `; ${r.status}` : '');
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'air-row-' + i, rb, p, description));
        ry += height;
    });
    // The caption under the table, and the notes to the right.
    const caption = airCaption(result), strip = { x: left, y: ry + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'air-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * cte.map@1 (catalogue C107): one control-to-evidence map. A header band holds the map name, its scope and a note as written; under it two columns stand side by side, headed Controls (left) and Evidence (right), each
 * a stack of cards in the order written. A card holds the id and the title in bold, then one labelled line for each field the author wrote (a control: Version, Scope, Owner, Note; an evidence item: Version, Date, Source, Owner,
 * Note); a control card ends with the review word as a chip (white, with an outline and a dot of one colour for each word, so that it is read on a light and on a dark surface). The mappings (sysml.trace connectors, written from
 * a control to the evidence item offered for it) are straight arrows from the right edge of the control card to the left edge of the evidence card, each with a small number badge; the numbered list under the caption gives each
 * mapping as "n. control evidenced by evidence (coverage)", so no authored text is ever left out for lack of room (the lines may cross). The cards, the numbers, the caption and the checks come from computeCte (the rules are in
 * CTE-RULES.md); nothing here certifies compliance, judges evidence or says that two controls are equivalent. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the arithmetic is in rendering-control-evidence.md. Cards grow to hold every word. Notes stand to the right.
 */
function cteMap(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const linkEnds = edges.map(e => { const a = endEntry(e, 0, objects, all), b = endEntry(e, 1, objects, all); return [e, a && b ? [a, b] : undefined]; });
    const result = computeCte(objects.map(n => { const x = object(metadata(n.definition.record, 'x_cte')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, id: x.id, version: x.version, scope: x.scope, owner: x.owner, review: x.review, date: x.date, source: x.source, note: x.note }; }), linkEnds.flatMap(([e, p]) => p ? [{ key: key(e), from: key(p[0]), to: key(p[1]), coverage: object(metadata(e.definition.record, 'x_cte')).coverage }] : []), options.cte_map);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', mapName = trimmed(options.cte_map), scope = trimmed(options.cte_scope), note = trimmed(options.cte_note);
    const PAD = 10, STRIPE = 5, CARD_MIN = 260, GAP_X = 150, GAP_Y = 16, MIN_H = 48, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, HEAD = 24, CHIP_H = 20, CHIP_GAP = 6;
    const BADGE_R = 9, BADGE_AT = 24, BADGE_STEP = 20, HEAD_LEN = 10, HEAD_HALF = 4, LINK_STEP = 8, LIST_LINE = 17, LIST_GAP = 6, LIST_INDENT = 28, LIST_SIZE = 13, NAME = 16, NAME_LINE = 20, BAND_PAD = 8, BAND_GAP = 16;
    const ink = '#1e293b', slate = '#64748b', line_ = '#94a3b8', blue = '#1d4ed8';
    // The chip of each review word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour that is seen on both a light and a dark surface; any other word has a grey chip.
    const dot = { draft: '#64748b', 'in review': '#d97706', reviewed: '#16a34a', rejected: '#dc2626' };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width), chipW = (word) => whole(word, SMALL) + 26;
    const round = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64;
    // The cards: the fields in a fixed order, each as one labelled line (the label and the text are wrapped together).
    const fields = (x) => [['Version', x.version], ['Scope', x.scope ?? ''], ['Date', x.date ?? ''], ['Source', x.source ?? ''], ['Owner', x.owner], ['Note', x.note]].filter(([, v]) => v).map(([l, v]) => `${l}: ${v}`);
    const heading = (x) => [x.id, x.title].filter(Boolean).join(' ') || '-';
    const specs = [...result.controls.map(c => ({ item: c, head: heading(c), lines: fields(c), chip: c.review })), ...result.evidence.map(e => ({ item: e, head: heading(e), lines: fields(e), chip: '' }))];
    const need = Math.max(...specs.flatMap(s => [widest(s.head, TITLE), ...s.lines.map(l => widest(l, TEXT)), s.chip ? chipW(s.chip) : 0]).map(w => w + 2 * PAD + STRIPE), widest('Controls', TITLE), widest('Evidence', TITLE));
    const CARD_W = Math.max(CARD_MIN, need), textW = CARD_W - 2 * PAD - STRIPE, totalW = 2 * CARD_W + GAP_X, xs = [left, left + CARD_W + GAP_X];
    const info = new Map(specs.map(s => {
        const headLines = wrap(s.head, textW, TITLE), fieldLines = s.lines.flatMap(l => wrap(l, textW, TEXT));
        return [s.item.key, { ...s, headLines, fieldLines, height: Math.max(MIN_H, PAD + TITLE_LINE * headLines.length + (fieldLines.length ? 4 + LINE * fieldLines.length : 0) + (s.chip ? CHIP_GAP + CHIP_H : 0) + PAD) }];
    }));
    // The header band: the map name, then the scope and the note as written; as wide as the columns, or wider when a word needs it.
    const bandW = Math.max(totalW, widest(mapName, NAME) + 2 * PAD, widest(scope ? 'Scope: ' + scope : '', TITLE) + 2 * PAD, widest(note, SMALL) + 2 * PAD), bandText = bandW - 2 * PAD;
    const nameLines = mapName ? wrap(mapName, bandText, NAME) : [], scopeLines = scope ? wrap('Scope: ' + scope, bandText, TITLE) : [], noteLines = note ? wrap(note, bandText, SMALL) : [];
    let colsTop = top;
    if (nameLines.length || scopeLines.length || noteLines.length) {
        const parts = [NAME_LINE * nameLines.length, TITLE_LINE * scopeLines.length, SMALL_LINE * noteLines.length].filter(h => h > 0);
        const height = BAND_PAD + parts.reduce((a, b) => a + b, 0) + 4 * (parts.length - 1) + BAND_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + BAND_PAD;
        nameLines.forEach((l, j) => prims.push(label(l, left + PAD, by + NAME + NAME_LINE * j, NAME, ink, { 'font-weight': 700 })));
        by += nameLines.length ? NAME_LINE * nameLines.length + 4 : 0;
        scopeLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        by += scopeLines.length ? TITLE_LINE * scopeLines.length + 4 : 0;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        out.push(mark(owner, view, 'cte-band', b, prims, [mapName ? 'Map: ' + mapName : '', scope ? 'Scope: ' + scope : '', note].filter(Boolean).join('. ')));
        colsTop = top + height + BAND_GAP;
    }
    // The columns: a heading, then the cards 16 apart.
    const boxes = new Map();
    let colsBottom = colsTop + HEAD;
    [['Controls', result.controls], ['Evidence', result.evidence]].forEach(([name, list], c) => {
        out.push(mark(owner, view, 'cte-head-' + name.toLowerCase(), { x: xs[c], y: colsTop, width: CARD_W, height: HEAD }, [label(name, xs[c], colsTop + 16, TITLE, ink, { 'font-weight': 700 })], name));
        let y = colsTop + HEAD;
        for (const item of list) {
            const card = info.get(item.key);
            boxes.set(item.key, { x: xs[c], y, width: CARD_W, height: card.height });
            y += card.height + GAP_Y;
        }
        colsBottom = Math.max(colsBottom, list.length ? y - GAP_Y : colsTop + HEAD);
    });
    const cardOut = [];
    for (const [list, stripe, what] of [[result.controls, '#3b82f6', 'Control'], [result.evidence, '#10b981', 'Evidence']]) {
        for (const item of list) {
            const card = info.get(item.key), b = boxes.get(item.key), entry = byKey.get(item.key);
            if (!entry)
                continue;
            const tx = b.x + PAD + STRIPE, prims = [rounded(b, '#ffffff', slate, 8, 1.5), box({ x: b.x + 1, y: b.y + 8, width: STRIPE, height: b.height - 16 }, stripe, 'none', 0)];
            let c = b.y + PAD;
            card.headLines.forEach((l, i) => prims.push(label(l, tx, c + TITLE + TITLE_LINE * i, TITLE, ink, { 'font-weight': 700 })));
            c += TITLE_LINE * card.headLines.length;
            if (card.fieldLines.length) {
                card.fieldLines.forEach((l, i) => prims.push(label(l, tx, c + 4 + TEXT + LINE * i, TEXT, ink)));
                c += 4 + LINE * card.fieldLines.length;
            }
            if (card.chip) {
                const colour = dot[card.chip] ?? line_, cb = { x: tx, y: c + CHIP_GAP, width: chipW(card.chip), height: CHIP_H };
                prims.push(rounded(cb, '#ffffff', colour, 10, 1.5), oval({ x: cb.x + 6, y: cb.y + 6, width: 8, height: 8 }, colour, colour, 1), label(card.chip, cb.x + 18, cb.y + 14, SMALL, ink, { 'font-weight': 700 }));
            }
            cardOut.push(changed(entry, b, prims, `${what}: ${card.head}` + (card.chip ? `; review ${card.chip}` : '')));
        }
    }
    // The mappings: from the right edge of the control card to the left edge of the evidence card, in the order written. Where several mappings meet one card their ends are 8 apart around the middle of the edge (closer when the card is low:
    // the step is at most (height - 16) / (n - 1)), in the order written. The badge stands on the line 24 from its start; when it would touch an earlier badge, a card or another mapping's line it is moved 20 at a time along the line, first on from the start and then back from the end.
    const linkOut = [], badgeOut = [], badges = [], drawn = new Set(), byPair = new Map(result.links.map(l => [l.from + '\u0000' + l.to, l]));
    const slots = (pick) => { const seen = new Map(), total = new Map(); for (const l of result.links)
        total.set(pick(l), (total.get(pick(l)) ?? 0) + 1); return { total, next: (l) => { const i = seen.get(pick(l)) ?? 0; seen.set(pick(l), i + 1); return i; } }; };
    const fromSlots = slots(l => l.from), toSlots = slots(l => l.to);
    const spread = (b, n, i) => round(b.y + b.height / 2 + (i - (n - 1) / 2) * (n > 1 ? Math.min(LINK_STEP, Math.floor((b.height - 16) / (n - 1))) : 0));
    const placed = new Map();
    for (const l of result.links) {
        const a = boxes.get(l.from), z = boxes.get(l.to);
        placed.set(l.key, { p0: [a.x + a.width, spread(a, fromSlots.total.get(l.from), fromSlots.next(l))], p1: [z.x, spread(z, toSlots.total.get(l.to), toSlots.next(l))] });
    }
    const toSegment = (c, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (dx * dx + dy * dy))); return Math.hypot(c[0] - a[0] - t * dx, c[1] - a[1] - t * dy); };
    for (const [edge, pair] of linkEnds) {
        if (!pair)
            continue;
        const id = key(pair[0]) + '\u0000' + key(pair[1]), link = byPair.get(id);
        if (!link || drawn.has(id))
            continue;
        drawn.add(id);
        const { p0, p1 } = placed.get(link.key), l2 = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), d = [(p1[0] - p0[0]) / l2, (p1[1] - p0[1]) / l2], base = [p1[0] - HEAD_LEN * d[0], p1[1] - HEAD_LEN * d[1]];
        const prims = [line(p0, p1, slate, 1.5), polygon([p1, [round(base[0] - HEAD_HALF * d[1]), round(base[1] + HEAD_HALF * d[0])], [round(base[0] + HEAD_HALF * d[1]), round(base[1] - HEAD_HALF * d[0])]], slate, slate, 1)];
        const bounds = { x: Math.min(p0[0], p1[0]), y: Math.min(p0[1], p1[1]), width: Math.abs(p1[0] - p0[0]), height: Math.abs(p1[1] - p0[1]) };
        const from = info.get(link.from), to = info.get(link.to);
        linkOut.push(changed(edge, bounds, prims, `Mapping ${link.number}: ${cteName(from.item)} evidenced by ${cteName(to.item)}` + (link.coverage ? ` (${link.coverage})` : '')));
        const d0 = Math.min(BADGE_AT, l2 / 2), dists = [];
        for (let k = 0; d0 + BADGE_STEP * k <= l2 - d0 - BADGE_STEP * k + 1e-9; k++)
            dists.push(d0 + BADGE_STEP * k, l2 - d0 - BADGE_STEP * k);
        const at0 = [round(p0[0] + d[0] * d0), round(p0[1] + d[1] * d0)];
        const at = dists.filter(dist => dist > 0 && dist < l2).map((dist) => [round(p0[0] + d[0] * dist), round(p0[1] + d[1] * dist)])
            .find(c => !badges.some(o => Math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2) && ![...boxes.values()].some(r => Math.hypot(c[0] - Math.min(Math.max(c[0], r.x), r.x + r.width), c[1] - Math.min(Math.max(c[1], r.y), r.y + r.height)) < BADGE_R + 2) && ![...placed].some(([k, q]) => k !== link.key && toSegment(c, q.p0, q.p1) < BADGE_R + 2)) ?? at0;
        badges.push(at);
        const bb = { x: round(at[0] - BADGE_R), y: round(at[1] - BADGE_R), width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'cte-badge-' + link.number, bb, [oval(bb, '#ffffff', ink, 1.5), label(String(link.number), at[0], round(at[1] + 4), SMALL, ink, { 'font-weight': 600, 'text-anchor': 'middle' })], `Mapping ${link.number}`));
    }
    // The caption under the columns, the numbered list under the caption, and the notes to the right.
    const caption = cteCaption(result), strip = { x: left, y: colsBottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'cte-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let y = strip.y + strip.height + 20;
    const texts = result.links.map(l => { const a = info.get(l.from), z = info.get(l.to); return { l, text: `${cteName(a.item)} evidenced by ${cteName(z.item)}` + (l.coverage ? ` (${l.coverage})` : '') }; });
    const listW = Math.max(totalW, ...texts.map(t => LIST_INDENT + widest(t.text, LIST_SIZE)));
    for (const { l, text } of texts) {
        const lines = wrap(text, listW - LIST_INDENT, LIST_SIZE), b = { x: left, y, width: listW, height: LIST_LINE * lines.length };
        out.push(mark(owner, view, 'cte-list-' + l.number, b, [label(`${l.number}.`, left, y + 13, LIST_SIZE, ink, { 'font-weight': 600 }), ...lines.map((t, i) => label(t, left + LIST_INDENT, y + 13 + LIST_LINE * i, LIST_SIZE, ink))], `${l.number}. ${text}`));
        y += b.height + LIST_GAP;
    }
    let noteY = colsTop;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, totalW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return [...cardOut, ...linkOut, ...badgeOut, ...out];
}
/**
 * rrp.plan@1 (catalogue C108): one risk response plan record. A header band holds the plan name, the ladder of assessment level names (the author's rrp_levels, lowest first, left to right) and the note as written; under it
 * stands one table with the columns No., Risk (the identifier, the statement and the note), Response, Owner, Trigger, Actions (one line or more for each action, each with a bullet), Before, After, Change, Accepted by, Evidence and
 * Status. The plans stand in the order written and are numbered 1, 2, 3. The Response cell is a chip with the word (white, with an outline and a dot of one colour for each word, so that it is read on a light and on a dark surface).
 * The Before and After cells show the level name and a ladder of small boxes, one for each level, filled up to the level (with a dark ink, or the accent of the theme under a dark theme) and empty after it; the Change cell holds the
 * word lower, same or higher (nothing when an assessment is missing or not a level). A caption gives the counts. The levels, the rows, the Change words, the caption and the checks come from computeRrp (the rules are in
 * RRP-RULES.md); nothing here accepts a risk, schedules a remedy, scores a risk or says that a plan is adequate. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same
 * picture: the arithmetic is in rendering-risk-response.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function rrpPlan(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeRrp(objects.map(n => { const x = object(metadata(n.definition.record, 'x_rrp')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, id: x.id, response: x.response, owner: x.owner, trigger: x.trigger, actions: x.actions, before: x.before, after: x.after, accepted_by: x.accepted_by, evidence: x.evidence, status: x.status, note: x.note }; }), options.rrp_plan, options.rrp_levels);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', plan = trimmed(options.rrp_plan), note = trimmed(options.rrp_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, BOX = 10, BOX_GAP = 2, CHIP_MAX = 200, CHIP_PAD = 8, ARROW = 18, RCHIP_H = 20, BULLET = 10;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each response word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour; any other word has a grey chip.
    const dot = { mitigate: '#16a34a', avoid: '#dc2626', transfer: '#2563eb', accept: '#d97706', escalate: '#8b5cf6' };
    // Dark theme: the dark-surface mapping turns every fill lighter than 0.97 into the surface, so a box filled with the theme's own ink would vanish: the ladder boxes and the arrows take the accent of the theme under a dark theme.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink;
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.rows, levels = result.levels, n = levels.length, left = frame.x + 32, top = frame.y + 64;
    const stripW = n ? n * BOX + (n - 1) * BOX_GAP : 0;
    const stateName = (r, which) => { const level = which === 'before' ? r.beforeLevel : r.afterLevel; return level >= 0 ? levels[level] : r[which]; };
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['No.', 'Risk', 'Response', 'Owner', 'Trigger', 'Actions', 'Before', 'After', 'Change', 'Accepted by', 'Evidence', 'Status'], base = [44, 220, 112, 110, 160, 200, 120, 120, 72, 130, 180, 90];
    const need = (w) => w + 2 * CELL_PAD, chipW = (word) => whole(word, SMALL) + 26;
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const colW = [
        colMax(0, whole(String(rows.length), TITLE)),
        colMax(1, ...rows.flatMap(r => [widest(r.id, TITLE), widest(r.title, TEXT), widest(r.note, SMALL)])),
        Math.max(base[2], need(widest('Response', SMALL)), ...rows.filter(r => r.response).map(r => need(chipW(r.response)))),
        colMax(3, ...rows.map(r => widest(r.owner, TEXT))),
        colMax(4, ...rows.map(r => widest(r.trigger, TEXT))),
        colMax(5, ...rows.flatMap(r => r.actions.map(a => BULLET + widest(a, TEXT)))),
        colMax(6, stripW, ...rows.map(r => widest(stateName(r, 'before'), TEXT))),
        colMax(7, stripW, ...rows.map(r => widest(stateName(r, 'after'), TEXT))),
        colMax(8, whole('higher', TEXT)),
        colMax(9, ...rows.map(r => widest(r.acceptedBy, TEXT))),
        colMax(10, ...rows.map(r => widest(r.evidence, TEXT))),
        colMax(11, ...rows.map(r => widest(r.status, TEXT))),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The header band: the plan name, the ladder of level names, then the note as written.
    const chips = levels.map(name => { const lines = wrap(name, CHIP_MAX - 2 * CHIP_PAD, TEXT); return { name, lines, width: Math.max(...lines.map(l => whole(l, TEXT))) + 2 * CHIP_PAD, height: Math.max(24, 10 + LINE * lines.length) }; });
    const bandW = Math.max(tableW, 360, widest(plan, 16) + 2 * PAD, widest(note, TITLE) + 2 * PAD, ...chips.map(c => c.width + 2 * PAD)), bandText = bandW - 2 * PAD;
    const planLines = plan ? wrap(plan, bandText, 16) : [], noteLines = note ? wrap(note, bandText, TITLE) : [];
    // The ladder of names: left to right from the left of the text area; a chip that would pass the right edge starts a new line of chips (6 below the tallest of the line before).
    const chipPlaces = [];
    let cx = 0, cy = 0, lineH = 0, ladderH = 0;
    chips.forEach((c, i) => {
        if (i > 0 && cx + ARROW + c.width > bandText) {
            cy += lineH + 6;
            cx = 0;
            lineH = 0;
            chipPlaces.push({ x: cx, y: cy, chip: c, arrow: false });
        }
        else if (i > 0) {
            cx += ARROW;
            chipPlaces.push({ x: cx, y: cy, chip: c, arrow: true });
        }
        else
            chipPlaces.push({ x: 0, y: 0, chip: c, arrow: false });
        cx += c.width;
        lineH = Math.max(lineH, c.height);
        ladderH = cy + lineH;
    });
    let y = top;
    if (planLines.length || chips.length || noteLines.length) {
        const parts = [planLines.length ? 20 * planLines.length : 0, ladderH, TITLE_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        planLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += planLines.length ? 20 * planLines.length + 4 : 0;
        for (const p of chipPlaces) {
            const bx = left + PAD + p.x, bb = { x: bx, y: by + p.y, width: p.chip.width, height: p.chip.height };
            prims.push(rounded(bb, '#ffffff', pale, 6, 1));
            p.chip.lines.forEach((l, j) => prims.push(label(l, bx + CHIP_PAD, by + p.y + 5 + TEXT + LINE * j, TEXT, ink)));
            if (p.arrow) {
                const ay = by + p.y + p.chip.height / 2;
                prims.push(path(`M${bx - ARROW + 3},${ay}H${bx - 3}`, 'none', boxInk, 1.5), polygon([[bx - 2, ay], [bx - 7, ay - 3], [bx - 7, ay + 3]], boxInk, boxInk, 1));
            }
        }
        by += ladderH ? ladderH + 4 : 0;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'rrp-band', b, prims, [plan ? 'Plan: ' + plan : '', levels.length ? 'Levels: ' + levels.join(', ') : '', note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [mark(owner, view, 'rrp-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', '))];
    // The rows, in the order written, each as high as its tallest cell.
    let ry = y + headH;
    rows.forEach((r, i) => {
        const inner = (c) => colW[c] - 2 * CELL_PAD, idL = r.id ? wrap(r.id, inner(1), TITLE) : [], titleL = wrap(r.title, inner(1), TEXT), noteL = wrap(r.note, inner(1), SMALL);
        const actL = r.actions.map(a => wrap(a, inner(5) - BULLET, TEXT)), actN = actL.reduce((s, l) => s + l.length, 0);
        const plain = [[3, r.owner], [4, r.trigger], [9, r.acceptedBy], [10, r.evidence], [11, r.status]].map(([c, t]) => [c, wrap(t, inner(c), TEXT)]);
        const befL = wrap(stateName(r, 'before'), inner(6), TEXT), aftL = wrap(stateName(r, 'after'), inner(7), TEXT);
        const stateH = (l) => n ? 2 * CELL_PAD + LINE * l.length + (l.length ? 4 : 0) + BOX : 2 * CELL_PAD + LINE * l.length;
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * idL.length + LINE * titleL.length + SMALL_LINE * noteL.length, r.response ? 2 * CELL_PAD + RCHIP_H : 0, 2 * CELL_PAD + LINE * actN, stateH(befL), stateH(aftL), ...plain.map(([, l]) => 2 * CELL_PAD + LINE * l.length));
        const rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        p.push(label(String(r.number), colX[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        let ty = ry + CELL_PAD;
        idL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * idL.length;
        titleL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * titleL.length;
        noteL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        if (r.response) {
            const colour = r.known ? dot[r.response] : line_, cb = { x: colX[2] + CELL_PAD, y: ry + CELL_PAD, width: chipW(r.response), height: RCHIP_H };
            p.push(rounded(cb, '#ffffff', colour, 10, 1.5), oval({ x: cb.x + 6, y: cb.y + 6, width: 8, height: 8 }, colour, colour, 1), label(r.response, cb.x + 18, cb.y + 14, SMALL, ink, { 'font-weight': 700 }));
        }
        for (const [c, lines] of plain)
            lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        let ai = 0;
        actL.forEach(lines => { p.push(label('•', colX[5] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * ai, TEXT, ink)); lines.forEach((l, j) => p.push(label(l, colX[5] + CELL_PAD + BULLET, ry + CELL_PAD + TEXT + LINE * (ai + j), TEXT, ink))); ai += lines.length; });
        [[6, befL, r.beforeLevel], [7, aftL, r.afterLevel]].forEach(([c, lines, level]) => {
            lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            const sy = ry + CELL_PAD + LINE * lines.length + (lines.length ? 4 : 0);
            for (let k = 0; k < n; k++)
                p.push(rounded({ x: colX[c] + CELL_PAD + k * (BOX + BOX_GAP), y: sy, width: BOX, height: BOX }, k <= level ? boxInk : 'none', boxInk, 1, 1));
        });
        if (r.change)
            p.push(label(r.change, colX[8] + CELL_PAD, ry + CELL_PAD + TEXT, TEXT, ink, { 'font-weight': 600 }));
        const e = byKey.get(r.key), description = `Plan ${r.number}: ${r.title}` + (r.response ? `; ${r.response}` : '') + (r.change ? `; ${r.change}` : '') + (r.status ? `; ${r.status}` : '');
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'rrp-row-' + i, rb, p, description));
        ry += height;
    });
    // The caption under the table, and the notes to the right.
    const caption = rrpCaption(result), strip = { x: left, y: ry + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'rrp-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * req.board@1 (catalogue C112): one service request record. A header band holds the name of the record, the ladder of stage names (the author's req_stages, first stage first, left to right) and the note as written; under it
 * stands one table with the columns No., Request (the identifier, the request as written and the note), Requester, Owner, Information, Progress and Evidence. The requests stand in the order written and are numbered 1, 2, 3.
 * The Information cell draws every needs item on its own line with a small box before it (filled with the ink of the theme, or the accent of a dark theme, and a tick when a provided item matches it; an empty outlined box
 * otherwise), then every provided item that matches no needs item with a filled ticked box and the words (not in needs), then the tally "p of n" in small type (only when the request has needs items). The Progress cell shows the
 * stage name and a strip of small boxes, one for each stage, filled up to and including the stage. A caption gives the counts. The stages, the rows, the tallies, the caption and the checks come from computeReq (the rules are in
 * REQ-RULES.md); nothing here provisions or fulfils a request, decides that it is complete or measures a service level. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the
 * same picture: the arithmetic is in rendering-request-management.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function reqBoard(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeReq(objects.map(n => { const x = object(metadata(n.definition.record, 'x_req')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, id: x.id, requester: x.requester, owner: x.owner, needs: x.needs, provided: x.provided, stage: x.stage, evidence: x.evidence, note: x.note }; }), options.req_board, options.req_stages);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', board = trimmed(options.req_board), note = trimmed(options.req_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, BOX = 10, BOX_GAP = 2, IGAP = 6, CHIP_MAX = 200, CHIP_PAD = 8, ARROW = 18;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // Dark theme: the dark-surface mapping turns every fill lighter than 0.97 into the surface, so a box filled with the theme's own ink would vanish: the filled boxes and the arrows take the accent of the theme under a dark theme,
    // and the tick takes the surface colour of the theme there (white under any other theme). The tick is a filled shape with no outline, not a line, because the dark-surface and high-contrast mappings recolour lines (any line
    // below 7:1 against the surface takes the rule colour) and would turn a tick drawn as a line into the colour of the box.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink, tickInk = theme?.dark ? theme.surface : '#ffffff';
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.rows, stages = result.stages, n = stages.length, left = frame.x + 32, top = frame.y + 64, NOT = ' (not in needs)';
    const stripW = n ? n * BOX + (n - 1) * BOX_GAP : 0;
    const stageName = (r) => r.stageIndex >= 0 ? stages[r.stageIndex] : r.stage;
    // The Information lines of a request: the needs items, then the provided items that match none of them.
    const infoOf = (r) => [...r.needs.map(x => ({ text: x.text, on: x.provided })), ...r.extras.map(t => ({ text: t + NOT, on: true }))];
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['No.', 'Request', 'Requester', 'Owner', 'Information', 'Progress', 'Evidence'], base = [44, 220, 120, 110, 230, 150, 180];
    const need = (w) => w + 2 * CELL_PAD;
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const colW = [
        colMax(0, whole(String(rows.length), TITLE)),
        colMax(1, ...rows.flatMap(r => [widest(r.id, TITLE), widest(r.title, TEXT), widest(r.note, SMALL)])),
        colMax(2, ...rows.map(r => widest(r.requester, TEXT))),
        colMax(3, ...rows.map(r => widest(r.owner, TEXT))),
        colMax(4, ...rows.flatMap(r => infoOf(r).map(x => BOX + IGAP + widest(x.text, TEXT))), ...rows.filter(r => r.needs.length).map(r => whole(`${r.provided} of ${r.needs.length}`, SMALL))),
        colMax(5, stripW, ...rows.map(r => widest(stageName(r), TEXT))),
        colMax(6, ...rows.map(r => widest(r.evidence, TEXT))),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The header band: the record name, the ladder of stage names, then the note as written.
    const chips = stages.map(name => { const lines = wrap(name, CHIP_MAX - 2 * CHIP_PAD, TEXT); return { name, lines, width: Math.max(...lines.map(l => whole(l, TEXT))) + 2 * CHIP_PAD, height: Math.max(24, 10 + LINE * lines.length) }; });
    const bandW = Math.max(tableW, 360, widest(board, 16) + 2 * PAD, widest(note, TITLE) + 2 * PAD, ...chips.map(c => c.width + 2 * PAD)), bandText = bandW - 2 * PAD;
    const boardLines = board ? wrap(board, bandText, 16) : [], noteLines = note ? wrap(note, bandText, TITLE) : [];
    // The ladder of names: left to right from the left of the text area; a chip that would pass the right edge starts a new line of chips (6 below the tallest of the line before).
    const chipPlaces = [];
    let cx = 0, cy = 0, lineH = 0, ladderH = 0;
    chips.forEach((c, i) => {
        if (i > 0 && cx + ARROW + c.width > bandText) {
            cy += lineH + 6;
            cx = 0;
            lineH = 0;
            chipPlaces.push({ x: cx, y: cy, chip: c, arrow: false });
        }
        else if (i > 0) {
            cx += ARROW;
            chipPlaces.push({ x: cx, y: cy, chip: c, arrow: true });
        }
        else
            chipPlaces.push({ x: 0, y: 0, chip: c, arrow: false });
        cx += c.width;
        lineH = Math.max(lineH, c.height);
        ladderH = cy + lineH;
    });
    let y = top;
    if (boardLines.length || chips.length || noteLines.length) {
        const parts = [boardLines.length ? 20 * boardLines.length : 0, ladderH, TITLE_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        boardLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += boardLines.length ? 20 * boardLines.length + 4 : 0;
        for (const p of chipPlaces) {
            const bx = left + PAD + p.x, bb = { x: bx, y: by + p.y, width: p.chip.width, height: p.chip.height };
            prims.push(rounded(bb, '#ffffff', pale, 6, 1));
            p.chip.lines.forEach((l, j) => prims.push(label(l, bx + CHIP_PAD, by + p.y + 5 + TEXT + LINE * j, TEXT, ink)));
            if (p.arrow) {
                const ay = by + p.y + p.chip.height / 2;
                prims.push(path(`M${bx - ARROW + 3},${ay}H${bx - 3}`, 'none', boxInk, 1.5), polygon([[bx - 2, ay], [bx - 7, ay - 3], [bx - 7, ay + 3]], boxInk, boxInk, 1));
            }
        }
        by += ladderH ? ladderH + 4 : 0;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'req-band', b, prims, [board ? 'Record: ' + board : '', stages.length ? 'Stages: ' + stages.join(', ') : '', note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [mark(owner, view, 'req-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', '))];
    // The rows, in the order written, each as high as its tallest cell.
    let ry = y + headH;
    rows.forEach((r, i) => {
        const inner = (c) => colW[c] - 2 * CELL_PAD, idL = r.id ? wrap(r.id, inner(1), TITLE) : [], titleL = wrap(r.title, inner(1), TEXT), noteL = wrap(r.note, inner(1), SMALL);
        const infoL = infoOf(r).map(x => ({ on: x.on, lines: wrap(x.text, inner(4) - BOX - IGAP, TEXT) })), infoN = infoL.reduce((s, x) => s + x.lines.length, 0), tally = r.needs.length ? `${r.provided} of ${r.needs.length}` : '';
        const plain = [[2, r.requester], [3, r.owner], [6, r.evidence]].map(([c, t]) => [c, wrap(t, inner(c), TEXT)]);
        const stL = wrap(stageName(r), inner(5), TEXT), stH = n ? 2 * CELL_PAD + LINE * stL.length + (stL.length ? 4 : 0) + BOX : 2 * CELL_PAD + LINE * stL.length;
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * idL.length + LINE * titleL.length + SMALL_LINE * noteL.length, 2 * CELL_PAD + LINE * infoN + (tally ? 4 + SMALL_LINE : 0), stH, ...plain.map(([, l]) => 2 * CELL_PAD + LINE * l.length));
        const rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        p.push(label(String(r.number), colX[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        let ty = ry + CELL_PAD;
        idL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * idL.length;
        titleL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * titleL.length;
        noteL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        for (const [c, lines] of plain)
            lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        let ii = 0;
        infoL.forEach(x => {
            const top_ = ry + CELL_PAD + LINE * ii, bx = colX[4] + CELL_PAD, by = top_ + 3;
            p.push(rounded({ x: bx, y: by, width: BOX, height: BOX }, x.on ? boxInk : 'none', boxInk, 1, 1));
            if (x.on)
                p.push(polygon([[bx + 1.2, by + 5.2], [bx + 2.4, by + 4], [bx + 4.2, by + 5.8], [bx + 7.6, by + 1.8], [bx + 8.8, by + 3], [bx + 4.2, by + 8.2]], tickInk, 'none', 0));
            x.lines.forEach((l, j) => p.push(label(l, bx + BOX + IGAP, top_ + TEXT + LINE * j, TEXT, ink)));
            ii += x.lines.length;
        });
        if (tally)
            p.push(label(tally, colX[4] + CELL_PAD, ry + CELL_PAD + LINE * infoN + 4 + SMALL, SMALL, ink, { opacity: .75 }));
        stL.forEach((l, j) => p.push(label(l, colX[5] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        const sy = ry + CELL_PAD + LINE * stL.length + (stL.length ? 4 : 0);
        for (let k = 0; k < n; k++)
            p.push(rounded({ x: colX[5] + CELL_PAD + k * (BOX + BOX_GAP), y: sy, width: BOX, height: BOX }, k <= r.stageIndex ? boxInk : 'none', boxInk, 1, 1));
        const e = byKey.get(r.key), description = `Request ${r.number}: ${r.title}` + (stageName(r) ? `; ${stageName(r)}` : '') + (tally ? `; ${tally}` : '');
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'req-row-' + i, rb, p, description));
        ry += height;
    });
    // The caption under the table, and the notes to the right.
    const caption = reqCaption(result), strip = { x: left, y: ry + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'req-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * chg.log@1 (catalogue C114): one change record log. A header band holds the name of the log and the note as written; under it stands one table with the columns No., Change (the identifier, the change as written and the
 * note), Type, Affected (one object on each line), Plan, Review criteria, Approval records, Status and Outcome. The changes stand in the order written and are numbered 1, 2, 3. The Review criteria cell draws every criterion on
 * its own line with a small box before it (filled with the ink of the theme, or the accent of a dark theme, and a tick when a met item matches it; an empty outlined box otherwise), then every met item that matches no criterion
 * with a filled ticked box and the words (not in criteria), then the tally "p of n" in small type (only when the change has criteria). The Approval records cell draws each record on its own line: the person as written and a chip
 * with the decision word (white, with an outline and a dot of one colour for each word, so that it is read on a light and on a dark surface); a record that does not parse is drawn as written. The Status cell is a chip with the
 * word and the Outcome cell a chip with the word and, under it, the result as written. A caption gives the counts. The rows, the tallies, the caption and the checks come from computeChg (the rules are in CHG-RULES.md); an
 * approval is only a written record of someone's decision: nothing here approves, blocks, performs or schedules a change or judges whether it was good. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-change-enablement.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function chgLog(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeChg(objects.map(n => { const x = object(metadata(n.definition.record, 'x_chg')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, id: x.id, type: x.type, affected: x.affected, plan: x.plan, criteria: x.criteria, met: x.met, approvals: x.approvals, status: x.status, outcome: x.outcome, result: x.result, note: x.note }; }), options.chg_log);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', log = trimmed(options.chg_log), note = trimmed(options.chg_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, BOX = 10, IGAP = 6, RCHIP_H = 20, REC_GAP = 4;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour; any other word has a grey chip.
    const dot = { proposed: '#3b82f6', approved: '#16a34a', scheduled: '#8b5cf6', implemented: '#0d9488', closed: '#64748b', cancelled: '#dc2626', successful: '#16a34a', partial: '#d97706', failed: '#dc2626', 'rolled back': '#8b5cf6', rejected: '#dc2626', deferred: '#d97706' };
    // Dark theme: a box filled with the theme's own ink would vanish (the dark-surface mapping turns every fill lighter than 0.97 into the surface), so the filled boxes take the accent of the theme under a dark theme and the tick
    // takes the surface colour of the theme there (white under any other theme). The tick is a filled shape with no outline, not a line, because the dark-surface and high-contrast mappings recolour lines.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink, tickInk = theme?.dark ? theme.surface : '#ffffff';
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.rows, left = frame.x + 32, top = frame.y + 64, NOT = ' (not in criteria)', chipW = (word) => whole(word, SMALL) + 26;
    const chip = (x, y, word) => { const colour = dot[word] ?? line_; return [rounded({ x, y, width: chipW(word), height: RCHIP_H }, '#ffffff', colour, 10, 1.5), oval({ x: x + 6, y: y + 6, width: 8, height: 8 }, colour, colour, 1), label(word, x + 18, y + 14, SMALL, ink, { 'font-weight': 700 })]; };
    // The criteria lines of a change: the criteria, then the met items that match none of them.
    const critOf = (r) => [...r.criteria.map(x => ({ text: x.text, on: x.met })), ...r.extras.map(t => ({ text: t + NOT, on: true }))];
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['No.', 'Change', 'Type', 'Affected', 'Plan', 'Review criteria', 'Approval records', 'Status', 'Outcome'], base = [44, 200, 90, 150, 200, 220, 220, 110, 150];
    const need = (w) => w + 2 * CELL_PAD;
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const colW = [
        colMax(0, whole(String(rows.length), TITLE)),
        colMax(1, ...rows.flatMap(r => [widest(r.id, TITLE), widest(r.title, TEXT), widest(r.note, SMALL)])),
        colMax(2, ...rows.map(r => widest(r.type, TEXT))),
        colMax(3, ...rows.flatMap(r => r.affected.map(a => widest(a, TEXT)))),
        colMax(4, ...rows.map(r => widest(r.plan, TEXT))),
        colMax(5, ...rows.flatMap(r => critOf(r).map(x => BOX + IGAP + widest(x.text, TEXT))), ...rows.filter(r => r.criteria.length).map(r => whole(`${r.met} of ${r.criteria.length}`, SMALL))),
        colMax(6, ...rows.flatMap(r => r.approvals.map(a => a.parsed ? Math.max(widest(a.who, TEXT), chipW(a.decision)) : widest(a.text, TEXT)))),
        colMax(7, ...rows.filter(r => r.status).map(r => chipW(r.status))),
        colMax(8, ...rows.flatMap(r => [r.outcome ? chipW(r.outcome) : 0, widest(r.result, TEXT)])),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The header band: the log name, then the note as written.
    const bandW = Math.max(tableW, 360, widest(log, 16) + 2 * PAD, widest(note, TITLE) + 2 * PAD), bandText = bandW - 2 * PAD;
    const logLines = log ? wrap(log, bandText, 16) : [], noteLines = note ? wrap(note, bandText, TITLE) : [];
    let y = top;
    if (logLines.length || noteLines.length) {
        const parts = [logLines.length ? 20 * logLines.length : 0, TITLE_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        logLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += logLines.length ? 20 * logLines.length + 4 : 0;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'chg-band', b, prims, [log ? 'Log: ' + log : '', note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [mark(owner, view, 'chg-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', '))];
    // The rows, in the order written, each as high as its tallest cell.
    let ry = y + headH;
    rows.forEach((r, i) => {
        const inner = (c) => colW[c] - 2 * CELL_PAD, idL = r.id ? wrap(r.id, inner(1), TITLE) : [], titleL = wrap(r.title, inner(1), TEXT), noteL = wrap(r.note, inner(1), SMALL);
        const critL = critOf(r).map(x => ({ on: x.on, lines: wrap(x.text, inner(5) - BOX - IGAP, TEXT) })), critN = critL.reduce((s, x) => s + x.lines.length, 0), tally = r.criteria.length ? `${r.met} of ${r.criteria.length}` : '';
        const affL = r.affected.map(a => wrap(a, inner(3), TEXT)), affN = affL.reduce((s, l) => s + l.length, 0);
        const plain = [[2, r.type], [4, r.plan]].map(([c, t]) => [c, wrap(t, inner(c), TEXT)]);
        // An approval record: the person and the chip on one line when both fit, else the person on as many lines as needed and the chip under; a record that does not parse is its text on as many lines as needed.
        const recs = r.approvals.map(a => {
            if (!a.parsed) {
                const lines = wrap(a.text, inner(6), TEXT);
                return { a, lines, single: false, height: LINE * lines.length };
            }
            const lines = wrap(a.who, inner(6) - 0, TEXT), single = lines.length === 1 && whole(lines[0], TEXT) + IGAP + chipW(a.decision) <= inner(6);
            return { a, lines, single, height: single ? RCHIP_H : LINE * lines.length + 4 + RCHIP_H };
        });
        const recH = recs.reduce((s, x) => s + x.height, 0) + REC_GAP * Math.max(0, recs.length - 1);
        const resL = wrap(r.result, inner(8), TEXT), outH = (r.outcome ? RCHIP_H + (resL.length ? 4 : 0) : 0) + LINE * resL.length;
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * idL.length + LINE * titleL.length + SMALL_LINE * noteL.length, 2 * CELL_PAD + LINE * affN, 2 * CELL_PAD + LINE * critN + (tally ? 4 + SMALL_LINE : 0), 2 * CELL_PAD + recH, 2 * CELL_PAD + (r.status ? RCHIP_H : 0), 2 * CELL_PAD + outH, ...plain.map(([, l]) => 2 * CELL_PAD + LINE * l.length));
        const rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        p.push(label(String(r.number), colX[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        let ty = ry + CELL_PAD;
        idL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * idL.length;
        titleL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * titleL.length;
        noteL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        for (const [c, lines] of plain)
            lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        let ai = 0;
        affL.forEach(lines => lines.forEach(l => { p.push(label(l, colX[3] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * ai, TEXT, ink)); ai++; }));
        let ii = 0;
        critL.forEach(x => {
            const top_ = ry + CELL_PAD + LINE * ii, bx = colX[5] + CELL_PAD, by = top_ + 3;
            p.push(rounded({ x: bx, y: by, width: BOX, height: BOX }, x.on ? boxInk : 'none', boxInk, 1, 1));
            if (x.on)
                p.push(polygon([[bx + 1.2, by + 5.2], [bx + 2.4, by + 4], [bx + 4.2, by + 5.8], [bx + 7.6, by + 1.8], [bx + 8.8, by + 3], [bx + 4.2, by + 8.2]], tickInk, 'none', 0));
            x.lines.forEach((l, j) => p.push(label(l, bx + BOX + IGAP, top_ + TEXT + LINE * j, TEXT, ink)));
            ii += x.lines.length;
        });
        if (tally)
            p.push(label(tally, colX[5] + CELL_PAD, ry + CELL_PAD + LINE * critN + 4 + SMALL, SMALL, ink, { opacity: .75 }));
        let qy = ry + CELL_PAD;
        recs.forEach(x => {
            const qx = colX[6] + CELL_PAD;
            if (!x.a.parsed)
                x.lines.forEach((l, j) => p.push(label(l, qx, qy + TEXT + LINE * j, TEXT, ink)));
            else if (x.single)
                p.push(label(x.lines[0], qx, qy + 14, TEXT, ink), ...chip(qx + whole(x.lines[0], TEXT) + IGAP, qy, x.a.decision));
            else {
                x.lines.forEach((l, j) => p.push(label(l, qx, qy + TEXT + LINE * j, TEXT, ink)));
                p.push(...chip(qx, qy + LINE * x.lines.length + 4, x.a.decision));
            }
            qy += x.height + REC_GAP;
        });
        if (r.status)
            p.push(...chip(colX[7] + CELL_PAD, ry + CELL_PAD, r.status));
        if (r.outcome)
            p.push(...chip(colX[8] + CELL_PAD, ry + CELL_PAD, r.outcome));
        const rs = ry + CELL_PAD + (r.outcome ? RCHIP_H + 4 : 0);
        resL.forEach((l, j) => p.push(label(l, colX[8] + CELL_PAD, rs + TEXT + LINE * j, TEXT, ink)));
        const e = byKey.get(r.key), description = `Change ${r.number}: ${r.title}` + (r.status ? `; ${r.status}` : '') + (tally ? `; ${tally}` : '') + (r.outcome ? `; ${r.outcome}` : '');
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'chg-row-' + i, rb, p, description));
        ry += height;
    });
    // The caption under the table, and the notes to the right.
    const caption = chgCaption(result), strip = { x: left, y: ry + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'chg-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * slr.review@1 (catalogue C116): one service-level review. A header band holds the name of the review, the agreement the objectives are recorded from and the note, all as written. Under it stands one table with the
 * columns No., Objective (the identifier, the objective as written, then the service and the measure in small type), Window, Target (the symbol >= for atleast or <= for atmost, then the number and the unit), Observed (the
 * number and the unit and, when it is computed, the words computed from good / total with the good and total numbers under them), Gauge (the gauge of the monitoring snapshot: a bar from the minimum to the maximum with a
 * filled part up to the observation, a tick for the target, a marker above the bar and the labels of the ends and of the target), Result (a chip with the word met or missed), Margin (observation minus target with an
 * explicit sign and the unit) and Note. The objectives stand in the order written and are numbered 1, 2, 3. A caption gives the counts. The observations, the results, the margins, the gauge ranges and the caption come
 * from computeSlr (the rules are in SLR-RULES.md); nothing here reads a contract, computes a penalty or judges a service beyond the words met and missed. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-service-level-review.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function slrReview(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeSlr(objects.map(n => { const x = object(metadata(n.definition.record, 'x_slr')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, id: x.id, service: x.service, window: x.window, measure: x.measure, unit: x.unit, target: x.target, goal: x.goal, observed: x.observed, good: x.good, total: x.total, min: x.min, max: x.max, note: x.note }; }), options.slr_review);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', review = trimmed(options.slr_review), agreement = trimmed(options.slr_agreement), note = trimmed(options.slr_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, RCHIP_H = 20, BAR = 10, MARK_ROW = 14, LABEL_GAP = 6;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', tickColour = '#8b5cf6';
    // The chip of each word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour. The bar, its filled part and the marker take
    // the accent of a dark theme (a fill equal to the ink would vanish there); the target tick is a filled shape with no outline, not a line, because high-contrast and dark themes recolour lines.
    const dot = { met: '#16a34a', missed: '#dc2626' };
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink;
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.rows, left = frame.x + 32, top = frame.y + 64, chipW = (word) => whole(word, SMALL) + 26, need = (w) => w + 2 * CELL_PAD;
    const chip = (x, y, word) => { const colour = dot[word] ?? line_; return [rounded({ x, y, width: chipW(word), height: RCHIP_H }, '#ffffff', colour, 10, 1.5), oval({ x: x + 6, y: y + 6, width: 8, height: 8 }, colour, colour, 1), label(word, x + 18, y + 14, SMALL, ink, { 'font-weight': 700 })]; };
    const withUnit = (n, r) => [n, r.unit].filter(Boolean).join(' ');
    const targetText = (r) => r.target === undefined ? r.targetWritten : [r.goal === 'atleast' ? '>=' : r.goal === 'atmost' ? '<=' : r.goal, withUnit(monNumber(r.target), r)].filter(Boolean).join(' ');
    const observedText = (r) => r.observation !== undefined ? withUnit(monNumber(r.observation), r) : r.observedWritten;
    const COMPUTED = 'computed from good / total', goodText = (r) => r.computed ? `good ${monNumber(r.good)}` : r.goodWritten ? `good ${r.goodWritten}` : '', totalText = (r) => r.computed ? `total ${monNumber(r.total)}` : r.totalWritten ? `total ${r.totalWritten}` : '';
    const marginText = (r) => r.margin === undefined ? '' : withUnit(slrMargin(r.margin), r);
    // The labels under a gauge: the minimum, the maximum, then the target. A label is centred under its tick (kept inside the bar's width); one for a target outside the range starts or ends at the bar and says (off scale).
    // Each label goes on the first line (from the top) where it keeps at least 6 from every label already there.
    const labelsOf = (r) => {
        const items = [];
        if (r.range)
            items.push({ text: monNumber(r.range.min), v: r.range.min, at: 'start' }, { text: monNumber(r.range.max), v: r.range.max, at: 'end' });
        else
            items.push({ text: 'no scale', v: 0, at: 'start' });
        if (r.target !== undefined) {
            const out_ = r.range && (r.target < r.range.min ? 'low' : r.target > r.range.max ? 'high' : '');
            items.push({ text: `target ${monNumber(r.target)}${out_ ? ' (off scale)' : ''}`, v: r.target, at: !r.range || out_ === 'low' ? 'start' : out_ === 'high' ? 'end' : 'tick', ...(r.range && !out_ ? { tick: true } : {}) });
        }
        return items;
    };
    const placeLabels = (r, barW) => {
        const placed = [];
        for (const it of labelsOf(r)) {
            const w = whole(it.text, SMALL), x0 = it.at === 'start' ? 0 : it.at === 'end' ? barW - w : Math.min(Math.max(monFraction(it.v, r.range) * barW - w / 2, 0), barW - w);
            let row = 0;
            while (placed.some(q => q.row === row && x0 < q.x1 + LABEL_GAP && x0 + w > q.x0 - LABEL_GAP))
                row++;
            placed.push({ text: it.text, x0, x1: x0 + w, row, v: it.v, ...(it.tick ? { tick: true } : {}) });
        }
        return placed;
    };
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['No.', 'Objective', 'Window', 'Target', 'Observed', 'Gauge', 'Result', 'Margin', 'Note'], base = [44, 210, 120, 110, 140, 240, 100, 90, 180];
    const serviceText = (r) => r.service ? 'Service: ' + r.service : '', measureText = (r) => r.measure ? 'Measure: ' + r.measure : '';
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const colW = [
        colMax(0, whole(String(rows.length), TITLE)),
        colMax(1, ...rows.flatMap(r => [widest(r.id, TITLE), widest(r.title, TEXT), widest(serviceText(r), SMALL), widest(measureText(r), SMALL)])),
        colMax(2, ...rows.map(r => widest(r.window, TEXT))),
        colMax(3, ...rows.map(r => widest(targetText(r), TEXT))),
        colMax(4, ...rows.flatMap(r => [widest(observedText(r), TEXT), r.computed ? whole(COMPUTED, SMALL) : 0, widest(goodText(r), SMALL), widest(totalText(r), SMALL)])),
        colMax(5, ...rows.flatMap(r => r.scale ? labelsOf(r).map(l => whole(l.text, SMALL)) : [])),
        colMax(6, ...rows.filter(r => r.result).map(r => chipW(r.result))),
        colMax(7, ...rows.map(r => widest(marginText(r), TEXT))),
        colMax(8, ...rows.map(r => widest(r.note, TEXT))),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The header band: the review name, then the agreement and the note as written.
    const agreementText = agreement ? 'Agreement: ' + agreement : '';
    const bandW = Math.max(tableW, 360, widest(review, 16) + 2 * PAD, widest(agreementText, TITLE) + 2 * PAD, widest(note, TITLE) + 2 * PAD), bandText = bandW - 2 * PAD;
    const reviewLines = review ? wrap(review, bandText, 16) : [], infoLines = [agreementText, note].filter(Boolean).flatMap(t => wrap(t, bandText, TITLE));
    let y = top;
    if (reviewLines.length || infoLines.length) {
        const parts = [reviewLines.length ? 20 * reviewLines.length : 0, TITLE_LINE * infoLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        reviewLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += reviewLines.length ? 20 * reviewLines.length + 4 : 0;
        infoLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'slr-band', b, prims, [review ? 'Review: ' + review : '', agreementText, note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [mark(owner, view, 'slr-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', '))];
    // The rows, in the order written, each as high as its tallest cell.
    let ry = y + headH;
    rows.forEach((r, i) => {
        const inner = (c) => colW[c] - 2 * CELL_PAD, x = (c) => colX[c] + CELL_PAD, p = [];
        const idL = r.id ? wrap(r.id, inner(1), TITLE) : [], titleL = wrap(r.title, inner(1), TEXT), svcL = wrap(serviceText(r), inner(1), SMALL), msrL = wrap(measureText(r), inner(1), SMALL);
        const winL = wrap(r.window, inner(2), TEXT), tgtL = wrap(targetText(r), inner(3), TEXT), obsL = wrap(observedText(r), inner(4), TEXT), marL = wrap(marginText(r), inner(7), TEXT), noteL = wrap(r.note, inner(8), TEXT);
        const compL = [...(r.computed ? wrap(COMPUTED, inner(4), SMALL) : []), ...wrap(goodText(r), inner(4), SMALL), ...wrap(totalText(r), inner(4), SMALL)], compH = SMALL_LINE * compL.length;
        const barW = inner(5), labels = r.scale ? placeLabels(r, barW) : [], rowsN = labels.length ? Math.max(...labels.map(l => l.row)) + 1 : 0;
        const gaugeH = r.scale ? CELL_PAD + MARK_ROW + BAR + 5 + SMALL_LINE * rowsN + CELL_PAD : 0;
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * idL.length + LINE * titleL.length + SMALL_LINE * (svcL.length + msrL.length), 2 * CELL_PAD + LINE * winL.length, 2 * CELL_PAD + LINE * tgtL.length, 2 * CELL_PAD + LINE * obsL.length + compH, gaugeH, 2 * CELL_PAD + (r.result ? RCHIP_H : 0), 2 * CELL_PAD + LINE * marL.length, 2 * CELL_PAD + LINE * noteL.length);
        const rb = { x: tableX, y: ry, width: tableW, height };
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        p.push(label(String(r.number), x(0), ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        let ty = ry + CELL_PAD;
        idL.forEach((l, j) => p.push(label(l, x(1), ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * idL.length;
        titleL.forEach((l, j) => p.push(label(l, x(1), ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * titleL.length;
        [...svcL, ...msrL].forEach((l, j) => p.push(label(l, x(1), ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        winL.forEach((l, j) => p.push(label(l, x(2), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        tgtL.forEach((l, j) => p.push(label(l, x(3), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        obsL.forEach((l, j) => p.push(label(l, x(4), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        compL.forEach((l, j) => p.push(label(l, x(4), ry + CELL_PAD + LINE * obsL.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        if (r.scale) {
            const barY = ry + CELL_PAD + MARK_ROW, bx = x(5), pos = (v) => bx + monFraction(v, r.range) * barW;
            p.push(rounded({ x: bx, y: barY, width: barW, height: BAR }, '#ffffff', line_, 3, 1));
            if (r.range) {
                if (r.observation !== undefined && monFraction(r.observation, r.range) > 0)
                    p.push(rounded({ x: bx, y: barY, width: pos(r.observation) - bx, height: BAR }, boxInk, 'none', 3, 0));
                for (const l of labels)
                    if (l.tick)
                        p.push(box({ x: pos(l.v) - 1, y: barY - 3, width: 2, height: BAR + 6 }, tickColour, 'none', 0));
                if (r.observation !== undefined) {
                    const mx = pos(r.observation);
                    p.push(polygon([[mx, barY - 1], [mx - 5, barY - 9], [mx + 5, barY - 9]], boxInk, 'none', 0));
                    if (r.off)
                        p.push(label('off scale', r.off === 'high' ? mx - 8 - whole('off scale', SMALL) : mx + 8, barY - 3, SMALL, ink, { opacity: .75 }));
                }
            }
            labels.forEach(l => p.push(label(l.text, bx + l.x0, barY + BAR + 5 + SMALL + SMALL_LINE * l.row, SMALL, ink, { opacity: .75 })));
        }
        if (r.result)
            p.push(...chip(x(6), ry + CELL_PAD, r.result));
        marL.forEach((l, j) => p.push(label(l, x(7), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        noteL.forEach((l, j) => p.push(label(l, x(8), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        const e = byKey.get(r.key), description = `Objective ${r.number}: ${r.title}` + (targetText(r) ? `; target ${targetText(r)}` : '') + (observedText(r) ? `; observed ${observedText(r)}` : '') + (r.result ? `; ${r.result}` : '') + (r.off ? '; off scale' : '');
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'slr-row-' + i, rb, p, description));
        ry += height;
    });
    // The caption under the table, and the notes to the right.
    const caption = slrCaption(result), strip = { x: left, y: ry + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'slr-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * mon.board@1 (catalogue C113): one monitoring snapshot. A header band holds the name, the as-of moment, the stale limit and the note, all as written. Under it stand two sections, Sources and Events, each with a heading and,
 * when it has no entries, the words none written. The Sources table has the columns Source (the identity and, in smaller type, the reading's own time), Value (number and unit), Gauge (the state chip, a bar from the minimum to
 * the maximum with a filled part up to the value, a marker above the bar, a tick for each threshold and the labels of the ends and the thresholds), Age (minutes and the chip fresh or stale) and Note. The Events table has the
 * columns Time, Severity (a chip), Source and Event. An element whose kind is neither source nor event is listed under a last heading. A caption gives the counts. The states, the freshness words, the ranges, the gauge
 * positions and the caption come from computeMon (the rules are in MON-RULES.md); nothing here ingests data, judges health or sends an alert. Every number is a fixed constant or the label estimate (graphLabelBounds), so
 * each program can compute the same picture: the arithmetic is in rendering-monitoring.md. Rows grow to hold every word. Notes stand to the right.
 */
function monBoard(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeMon(objects.map(n => { const x = object(metadata(n.definition.record, 'x_mon')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, value: x.value, unit: x.unit, age: x.age, observed: x.observed, warn: x.warn, crit: x.crit, bad: x.bad, min: x.min, max: x.max, note: x.note, time: x.time, source: x.source, severity: x.severity }; }), options.mon_board, options.mon_asof, options.mon_stale);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', board = trimmed(options.mon_board), asof = trimmed(options.mon_asof), note = trimmed(options.mon_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, HEAD = 15, RCHIP_H = 20, BAR = 10, MARK_ROW = 14, LABEL_GAP = 6;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour; any other word has a grey chip. The bar, its filled part
    // and the marker take the accent of a dark theme (a fill equal to the ink would vanish there); the ticks are filled shapes with no outline, not lines, because high-contrast and dark themes recolour lines.
    const dot = { ok: '#16a34a', warning: '#d97706', critical: '#dc2626', fresh: '#16a34a', stale: '#d97706', info: '#3b82f6' };
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink;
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const { sources, events, others } = result, left = frame.x + 32, top = frame.y + 64;
    const chipW = (word) => whole(word, SMALL) + 26, need = (w) => w + 2 * CELL_PAD;
    const chip = (x, y, word) => { const colour = dot[word] ?? line_; return [rounded({ x, y, width: chipW(word), height: RCHIP_H }, '#ffffff', colour, 10, 1.5), oval({ x: x + 6, y: y + 6, width: 8, height: 8 }, colour, colour, 1), label(word, x + 18, y + 14, SMALL, ink, { 'font-weight': 700 })]; };
    // The labels under a gauge: the minimum, the maximum, then warn and crit. A label is centred under its tick (kept inside the bar's width); one for a threshold outside the range starts or ends at the bar and says (off scale).
    // Each label goes on the first line (from the top) where it keeps at least 6 from every label already there.
    const labelsOf = (s) => {
        const items = [];
        if (s.range)
            items.push({ text: monNumber(s.range.min), v: s.range.min, at: 'start' }, { text: monNumber(s.range.max), v: s.range.max, at: 'end' });
        else
            items.push({ text: 'no scale', v: 0, at: 'start' });
        for (const [word, v, colour] of [['warn', s.warn, '#d97706'], ['crit', s.crit, '#dc2626']])
            if (v !== undefined) {
                const out_ = s.range && (v < s.range.min ? 'low' : v > s.range.max ? 'high' : '');
                items.push({ text: `${word} ${monNumber(v)}${out_ ? ' (off scale)' : ''}`, v, at: !s.range || out_ === 'low' ? 'start' : out_ === 'high' ? 'end' : 'tick', ...(s.range && !out_ ? { tick: colour } : {}) });
            }
        return items;
    };
    const placeLabels = (s, barW) => {
        const placed = [];
        for (const it of labelsOf(s)) {
            const w = whole(it.text, SMALL), x0 = it.at === 'start' ? 0 : it.at === 'end' ? barW - w : Math.min(Math.max(monFraction(it.v, s.range) * barW - w / 2, 0), barW - w);
            let row = 0;
            while (placed.some(q => q.row === row && x0 < q.x1 + LABEL_GAP && x0 + w > q.x0 - LABEL_GAP))
                row++;
            placed.push({ text: it.text, x0, x1: x0 + w, row, v: it.v, ...(it.tick ? { tick: it.tick } : {}) });
        }
        return placed;
    };
    // The Sources table: a base width for each column, or more when one word of the column (or of its heading) is wider than the room for text.
    const sHeads = ['Source', 'Value', 'Gauge', 'Age', 'Note'], sBase = [190, 100, 240, 110, 180];
    const valueText = (s) => [s.value !== undefined ? monNumber(s.value) : s.written, s.unit].filter(Boolean).join(' ');
    const ageText = (s) => s.age !== undefined ? monNumber(s.age) + ' min' : s.ageWritten;
    const sMax = (c, ...widths) => Math.max(sBase[c], need(widest(sHeads[c], SMALL)), ...widths.map(need));
    const sW = [
        sMax(0, ...sources.flatMap(s => [widest(s.title, TEXT), widest(s.observed, SMALL)])),
        sMax(1, ...sources.map(s => widest(valueText(s), TEXT))),
        sMax(2, ...sources.flatMap(s => [s.state ? chipW(s.state) : 0, ...(s.scale ? labelsOf(s).map(l => whole(l.text, SMALL)) : [])])),
        sMax(3, ...sources.flatMap(s => [widest(ageText(s), TEXT), s.fresh ? chipW(s.fresh) : 0])),
        sMax(4, ...sources.map(s => widest(s.note, TEXT))),
    ];
    const eHeads = ['Time', 'Severity', 'Source', 'Event'], eBase = [130, 112, 170, 360];
    const eMax = (c, ...widths) => Math.max(eBase[c], need(widest(eHeads[c], SMALL)), ...widths.map(need));
    const eW = [eMax(0, ...events.map(e => widest(e.time, TEXT))), eMax(1, ...events.filter(e => e.severity).map(e => chipW(e.severity))), eMax(2, ...events.map(e => widest(e.source, TEXT))), eMax(3, ...events.flatMap(e => [widest(e.title, TEXT), widest(e.note, SMALL)]))];
    const sum = (a) => a.reduce((x, y) => x + y, 0), at = (a, c) => sum(a.slice(0, c));
    const sTable = sum(sW), eTable = sum(eW);
    // The header band: the name, the as-of moment, the stale limit, then the note.
    const asofText = asof ? 'As of ' + asof : '', staleText = result.stale !== undefined ? `Stale after ${monNumber(result.stale)} min` : '';
    const bandW = Math.max(sTable, eTable, 360, widest(board, 16) + 2 * PAD, widest(asofText, TITLE) + 2 * PAD, widest(staleText, TITLE) + 2 * PAD, widest(note, TITLE) + 2 * PAD), bandText = bandW - 2 * PAD, wide = Math.max(bandW, sTable, eTable);
    const boardLines = board ? wrap(board, bandText, 16) : [], infoLines = [asofText, staleText, note].filter(Boolean).flatMap(t => wrap(t, bandText, TITLE));
    let y = top;
    if (boardLines.length || infoLines.length) {
        const parts = [boardLines.length ? 20 * boardLines.length : 0, TITLE_LINE * infoLines.length].filter(h => h > 0);
        const height = CARD_PAD + sum(parts) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        boardLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += boardLines.length ? 20 * boardLines.length + 4 : 0;
        infoLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'mon-band', b, prims, [board ? 'Snapshot: ' + board : '', asofText, staleText, note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // A section heading, and the words none written under it when the section has no entries.
    const heading = (text, id, empty) => {
        const hb = { x: left, y, width: wide, height: HEAD + 9 };
        out.push(mark(owner, view, id, empty ? { ...hb, height: hb.height + 22 } : hb, [label(text, left, y + HEAD, HEAD, ink, { 'font-weight': 700 }), ...(empty ? [label('none written', left + PAD, y + HEAD + 9 + 14, TEXT, ink, { opacity: .75 })] : [])], empty ? `${text}: none written` : text));
        y += HEAD + 9 + (empty ? 22 : 0);
    };
    const headRow = (heads, widths, id) => {
        const lines = heads.map((h, c) => wrap(h, widths[c] - 2 * CELL_PAD, SMALL)), height = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...lines.map(l => l.length))), p = [];
        heads.forEach((_, c) => {
            p.push(rounded({ x: left + at(widths, c), y, width: widths[c], height }, '#f1f5f9', pale, 4, 1));
            lines[c].forEach((l, j) => p.push(label(l, left + at(widths, c) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
        });
        out.push(mark(owner, view, id, { x: left, y, width: sum(widths), height }, p, 'Columns: ' + heads.join(', ')));
        y += height;
    };
    // Sources.
    heading('Sources', 'mon-sources', !sources.length);
    if (sources.length) {
        headRow(sHeads, sW, 'mon-source-head');
        sources.forEach((s, i) => {
            const inner = (c) => sW[c] - 2 * CELL_PAD, x = (c) => left + at(sW, c) + CELL_PAD, p = [];
            const titleL = wrap(s.title, inner(0), TEXT), obsL = wrap(s.observed, inner(0), SMALL), valL = wrap(valueText(s), inner(1), TEXT), ageL = wrap(ageText(s), inner(3), TEXT), noteL = wrap(s.note, inner(4), TEXT);
            const barW = inner(2), labels = s.scale ? placeLabels(s, barW) : [], rowsN = labels.length ? Math.max(...labels.map(l => l.row)) + 1 : 0;
            const gaugeTop = CELL_PAD + (s.state ? RCHIP_H + 4 : 0), gaugeH = s.scale ? gaugeTop + MARK_ROW + BAR + 5 + SMALL_LINE * rowsN + CELL_PAD : 0;
            const ageH = 2 * CELL_PAD + LINE * ageL.length + (s.fresh ? 4 + RCHIP_H : 0);
            const height = Math.max(MIN_ROW, 2 * CELL_PAD + LINE * titleL.length + SMALL_LINE * obsL.length, 2 * CELL_PAD + LINE * valL.length, gaugeH, ageH, 2 * CELL_PAD + LINE * noteL.length), ry = y;
            const rb = { x: left, y: ry, width: sTable, height };
            sHeads.forEach((_, c) => p.push(rounded({ x: left + at(sW, c), y: ry, width: sW[c], height }, c === 0 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            titleL.forEach((l, j) => p.push(label(l, x(0), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            obsL.forEach((l, j) => p.push(label(l, x(0), ry + CELL_PAD + LINE * titleL.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            valL.forEach((l, j) => p.push(label(l, x(1), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            if (s.state)
                p.push(...chip(x(2), ry + CELL_PAD, s.state));
            if (s.scale) {
                const barY = ry + gaugeTop + MARK_ROW, bx = x(2), pos = (v) => bx + monFraction(v, s.range) * barW;
                p.push(rounded({ x: bx, y: barY, width: barW, height: BAR }, '#ffffff', line_, 3, 1));
                if (s.range) {
                    if (s.value !== undefined && monFraction(s.value, s.range) > 0)
                        p.push(rounded({ x: bx, y: barY, width: pos(s.value) - bx, height: BAR }, boxInk, 'none', 3, 0));
                    for (const l of labels)
                        if (l.tick)
                            p.push(box({ x: pos(l.v) - 1, y: barY - 3, width: 2, height: BAR + 6 }, l.tick, 'none', 0));
                    if (s.value !== undefined) {
                        const mx = pos(s.value);
                        p.push(polygon([[mx, barY - 1], [mx - 5, barY - 9], [mx + 5, barY - 9]], boxInk, 'none', 0));
                        if (s.off)
                            p.push(label('off scale', s.off === 'high' ? mx - 8 - whole('off scale', SMALL) : mx + 8, barY - 3, SMALL, ink, { opacity: .75 }));
                    }
                }
                labels.forEach(l => p.push(label(l.text, bx + l.x0, barY + BAR + 5 + SMALL + SMALL_LINE * l.row, SMALL, ink, { opacity: .75 })));
            }
            ageL.forEach((l, j) => p.push(label(l, x(3), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            if (s.fresh)
                p.push(...chip(x(3), ry + CELL_PAD + LINE * ageL.length + 4, s.fresh));
            noteL.forEach((l, j) => p.push(label(l, x(4), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            const e = byKey.get(s.key), description = `Source ${s.title}` + (valueText(s) ? `: ${valueText(s)}` : '') + (s.state ? `; ${s.state}` : '') + (s.fresh ? `; ${s.fresh}` : '') + (s.off ? '; off scale' : '');
            out.push(e ? changed(e, rb, p, description) : mark(owner, view, 'mon-source-' + i, rb, p, description));
            y += height;
        });
    }
    // Events.
    y += BLOCK_GAP;
    heading('Events', 'mon-events', !events.length);
    if (events.length) {
        headRow(eHeads, eW, 'mon-event-head');
        events.forEach((ev, i) => {
            const inner = (c) => eW[c] - 2 * CELL_PAD, x = (c) => left + at(eW, c) + CELL_PAD, p = [];
            const timeL = wrap(ev.time, inner(0), TEXT), srcL = wrap(ev.source, inner(2), TEXT), titleL = wrap(ev.title, inner(3), TEXT), noteL = wrap(ev.note, inner(3), SMALL);
            const height = Math.max(MIN_ROW, 2 * CELL_PAD + LINE * timeL.length, ev.severity ? 2 * CELL_PAD + RCHIP_H : 0, 2 * CELL_PAD + LINE * srcL.length, 2 * CELL_PAD + LINE * titleL.length + SMALL_LINE * noteL.length), ry = y, rb = { x: left, y: ry, width: eTable, height };
            eHeads.forEach((_, c) => p.push(rounded({ x: left + at(eW, c), y: ry, width: eW[c], height }, c === 0 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            timeL.forEach((l, j) => p.push(label(l, x(0), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            if (ev.severity)
                p.push(...chip(x(1), ry + CELL_PAD, ev.severity));
            srcL.forEach((l, j) => p.push(label(l, x(2), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            titleL.forEach((l, j) => p.push(label(l, x(3), ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            noteL.forEach((l, j) => p.push(label(l, x(3), ry + CELL_PAD + LINE * titleL.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            const el = byKey.get(ev.key), description = `Event: ${ev.time ? ev.time + ': ' : ''}${ev.title}` + (ev.severity ? `; ${ev.severity}` : '');
            out.push(el ? changed(el, rb, p, description) : mark(owner, view, 'mon-event-' + i, rb, p, description));
            y += height;
        });
    }
    // Elements whose kind is neither source nor event.
    if (others.length) {
        y += BLOCK_GAP;
        heading('Kind not understood', 'mon-others', false);
        others.forEach(o => {
            const lines = wrap(o.title + ` (kind written: ${o.kind})`, wide - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y, width: wide, height };
            const p = lines.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, o.title) : mark(owner, view, 'mon-other-' + o.key, b, p, o.title));
            y += height;
        });
    }
    // The caption under the last section, and the notes to the right.
    const caption = monCaption(result), strip = { x: left, y: y + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'mon-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * pm.record@1 (catalogue C110): one postmortem record. A header band holds the title, the incident, the summary, the impact and the note, all as written. Under it stand three sections in the order Timeline, Contributing
 * factors and Follow-up actions, each with a heading and, when it has no entries, the words none written. The Timeline lists the events in the order written: the time (as written) in a left column, a vertical rule with a
 * dot for each event, the event text and, in smaller type, the source and the note. The factors stand as cards numbered F1, F2, ... in the order written, each with its category (small bold type), the factor text, the evidence
 * line and the note. The actions stand in a table with the columns No. (A1, A2, ...), Action, Owner, Due, Addresses (the numbers of the matched factors only), Status (a white chip with a coloured outline and dot for each word,
 * so that it is read on a light and on a dark surface) and Evidence. An element whose kind is missing or unknown is listed under a last heading. A caption gives the counts. The numbers, the Addresses cells, the caption and
 * the checks come from computePm (the rules are in PM-RULES.md); nothing here infers a cause, names a root cause, assigns blame or says that a follow-up will prevent a recurrence. Every number is a fixed constant or the
 * label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-postmortem.md. Rows grow to hold every word. Notes stand to the right.
 */
function pmRecord(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computePm(objects.map(n => { const x = object(metadata(n.definition.record, 'x_pm')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, time: x.time, source: x.source, category: x.category, evidence: x.evidence, owner: x.owner, due: x.due, status: x.status, addresses: x.addresses, note: x.note }; }), options.pm_title);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '';
    const title = trimmed(options.pm_title), incident = trimmed(options.pm_incident), summary = trimmed(options.pm_summary), impact = trimmed(options.pm_impact), note = trimmed(options.pm_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, RCHIP_H = 20, DOT = 10, HEAD = 15, NUM_W = 52;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each status word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour; any other word has a grey chip.
    const dot = { open: '#2563eb', 'in progress': '#d97706', done: '#16a34a', dropped: '#64748b' };
    // Dark theme: the dark-surface mapping turns every fill lighter than 0.97 into the surface, so a dot filled with the theme's own ink would vanish: the dots take the accent of the theme under a dark theme.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), dotInk = theme?.dark ? theme.accent : ink;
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const { events, factors, actions, others } = result, left = frame.x + 32, top = frame.y + 64;
    // The action table: a base width for each column, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['No.', 'Action', 'Owner', 'Due', 'Addresses', 'Status', 'Evidence'], base = [44, 220, 110, 90, 100, 112, 180];
    const need = (w) => w + 2 * CELL_PAD, chipW = (word) => whole(word, SMALL) + 26;
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const addressText = (a) => a.addresses.map(n => 'F' + n).join(', ');
    const colW = [
        colMax(0, whole('A' + actions.length, TITLE)),
        colMax(1, ...actions.flatMap(a => [widest(a.title, TEXT), widest(a.note, SMALL)])),
        colMax(2, ...actions.map(a => widest(a.owner, TEXT))),
        colMax(3, ...actions.map(a => widest(a.due, TEXT))),
        colMax(4, ...actions.map(a => widest(addressText(a), TEXT))),
        Math.max(base[5], need(widest('Status', SMALL)), ...actions.filter(a => a.status).map(a => need(chipW(a.status)))),
        colMax(6, ...actions.map(a => widest(a.evidence, TEXT))),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), colX = colW.map((_, c) => left + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The width of every section: the table, or more when one word of the header, the timeline or a factor needs it.
    const TW = Math.max(90, 2 * CELL_PAD + Math.max(0, ...events.map(e => widest(e.time, TEXT)))), RULE = TW + 8, EV = TW + 26;
    const wide = Math.max(tableW, 360, widest(title, 16) + 2 * PAD, widest(incident, TITLE) + 2 * PAD, widest(summary, TITLE) + 2 * PAD, widest(impact, TITLE) + 2 * PAD, widest(note, TITLE) + 2 * PAD, ...events.map(e => EV + CELL_PAD + Math.max(widest(e.title, TITLE), widest('Source: ' + e.source, SMALL), widest(e.note, SMALL))), ...factors.map(f => NUM_W + CARD_PAD + Math.max(widest(f.title, TITLE), widest(f.category, SMALL), widest('Evidence: ' + f.evidence, TEXT), widest(f.note, SMALL))));
    const bandText = wide - 2 * PAD;
    let y = top;
    // The header band: the title, the incident, the summary and the impact (each with a small heading) and the note.
    const blocks = [
        { label: '', lines: title ? wrap(title, bandText, 16) : [], size: 16, step: 20, weight: 700 },
        { label: '', lines: incident ? wrap(incident, bandText, TITLE) : [], size: TITLE, step: TITLE_LINE, weight: 600 },
        { label: 'Summary', lines: summary ? wrap(summary, bandText, TITLE) : [], size: TITLE, step: TITLE_LINE, weight: 400 },
        { label: 'Impact', lines: impact ? wrap(impact, bandText, TITLE) : [], size: TITLE, step: TITLE_LINE, weight: 400 },
        { label: '', lines: note ? wrap(note, bandText, TITLE) : [], size: TITLE, step: TITLE_LINE, weight: 400 },
    ].filter(b => b.lines.length);
    if (blocks.length) {
        const heights = blocks.map(b => (b.label ? SMALL_LINE : 0) + b.step * b.lines.length), height = CARD_PAD + heights.reduce((a, b) => a + b, 0) + 4 * (blocks.length - 1) + CARD_PAD, b0 = { x: left, y: top, width: wide, height };
        const prims = [rounded(b0, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        blocks.forEach((b, i) => {
            if (b.label) {
                prims.push(label(b.label, left + PAD, by + SMALL, SMALL, ink, { 'font-weight': 700, opacity: .75 }));
                by += SMALL_LINE;
            }
            b.lines.forEach((l, j) => prims.push(label(l, left + PAD, by + b.size + b.step * j, b.size, ink, b.weight === 400 ? undefined : { 'font-weight': b.weight })));
            by += b.step * b.lines.length + (i < blocks.length - 1 ? 4 : 0);
        });
        out.push(mark(owner, view, 'pm-band', b0, prims, [title ? 'Postmortem: ' + title : '', incident, summary ? 'Summary: ' + summary : '', impact ? 'Impact: ' + impact : '', note].filter(Boolean).join('. ')));
        y = top + height;
    }
    // A section heading, and the words none written under it when the section has no entries.
    const heading = (text, id, empty) => {
        y += y === top ? 0 : BLOCK_GAP;
        const hb = { x: left, y, width: wide, height: HEAD + 9 };
        out.push(mark(owner, view, id, empty ? { ...hb, height: hb.height + 22 } : hb, [label(text, left, y + HEAD, HEAD, ink, { 'font-weight': 700 }), ...(empty ? [label('none written', left + PAD, y + HEAD + 9 + 14, TEXT, ink, { opacity: .75 })] : [])], empty ? `${text}: none written` : text));
        y += HEAD + 9 + (empty ? 22 : 0);
    };
    // Timeline.
    heading('Timeline', 'pm-timeline', !events.length);
    if (events.length) {
        const evW = wide - EV - CELL_PAD, centres = [], rows = [];
        for (const e of events) {
            const timeL = wrap(e.time, TW - CELL_PAD, TEXT), titleL = wrap(e.title, evW, TITLE), sourceL = e.source ? wrap('Source: ' + e.source, evW, SMALL) : [], noteL = wrap(e.note, evW, SMALL);
            const height = Math.max(MIN_ROW, 2 * CARD_PAD + TITLE_LINE * titleL.length + SMALL_LINE * (sourceL.length + noteL.length), 2 * CARD_PAD + LINE * timeL.length), p = [];
            timeL.forEach((l, j) => p.push(label(l, left, y + CARD_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            titleL.forEach((l, j) => p.push(label(l, left + EV, y + CARD_PAD + TITLE + TITLE_LINE * j, TITLE, ink)));
            let ty = y + CARD_PAD + TITLE_LINE * titleL.length;
            sourceL.forEach((l, j) => p.push(label(l, left + EV, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            ty += SMALL_LINE * sourceL.length;
            noteL.forEach((l, j) => p.push(label(l, left + EV, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            centres.push(y + CARD_PAD + DOT / 2 + 3);
            p.push(oval({ x: left + RULE - DOT / 2, y: centres[centres.length - 1] - DOT / 2, width: DOT, height: DOT }, dotInk, dotInk, 1));
            rows.push({ e, y, height, prims: p });
            y += height;
        }
        if (events.length > 1)
            out.push(mark(owner, view, 'pm-rule', { x: left + RULE - 1, y: centres[0], width: 2, height: centres[centres.length - 1] - centres[0] }, [path(`M${left + RULE},${centres[0]}V${centres[centres.length - 1]}`, 'none', line_, 2)], 'Timeline rule'));
        for (const r of rows) {
            const el = byKey.get(r.e.key), b = { x: left, y: r.y, width: wide, height: r.height }, d = `Event: ${r.e.time ? r.e.time + ': ' : ''}${r.e.title}`;
            out.push(el ? changed(el, b, r.prims, d) : mark(owner, view, 'pm-event-' + r.e.key, b, r.prims, d));
        }
    }
    // Contributing factors.
    heading('Contributing factors', 'pm-factors', !factors.length);
    factors.forEach((f, i) => {
        const fW = wide - NUM_W - CARD_PAD, catL = wrap(f.category, fW, SMALL), titleL = wrap(f.title, fW, TITLE), evL = f.evidence ? wrap('Evidence: ' + f.evidence, fW, TEXT) : [], noteL = wrap(f.note, fW, SMALL);
        const height = Math.max(MIN_ROW, 2 * CARD_PAD + SMALL_LINE * catL.length + TITLE_LINE * titleL.length + LINE * evL.length + SMALL_LINE * noteL.length), b = { x: left, y, width: wide, height };
        const p = [rounded(b, '#f8fafc', pale, 6, 1), label('F' + f.number, left + CARD_PAD, y + CARD_PAD + TITLE, TITLE, ink, { 'font-weight': 700 })];
        let ty = y + CARD_PAD;
        catL.forEach((l, j) => p.push(label(l, left + NUM_W, ty + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700, opacity: .75 })));
        ty += SMALL_LINE * catL.length;
        titleL.forEach((l, j) => p.push(label(l, left + NUM_W, ty + TITLE + TITLE_LINE * j, TITLE, ink)));
        ty += TITLE_LINE * titleL.length;
        evL.forEach((l, j) => p.push(label(l, left + NUM_W, ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * evL.length;
        noteL.forEach((l, j) => p.push(label(l, left + NUM_W, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        const el = byKey.get(f.key), d = `F${f.number}: ${f.title}`;
        out.push(el ? changed(el, b, p, d) : mark(owner, view, 'pm-factor-' + i, b, p, d));
        y += height + (i < factors.length - 1 ? CARD_PAD : 0);
    });
    // Follow-up actions.
    heading('Follow-up actions', 'pm-actions', !actions.length);
    if (actions.length) {
        const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
        const headPrims = [];
        heads.forEach((_, c) => {
            headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
            headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
        });
        out.push(mark(owner, view, 'pm-head', { x: left, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', ')));
        y += headH;
        actions.forEach((a, i) => {
            const inner = (c) => colW[c] - 2 * CELL_PAD, titleL = wrap(a.title, inner(1), TEXT), noteL = wrap(a.note, inner(1), SMALL);
            const plain = [[2, a.owner], [3, a.due], [4, addressText(a)], [6, a.evidence]].map(([c, t]) => [c, wrap(t, inner(c), TEXT)]);
            const height = Math.max(MIN_ROW, 2 * CELL_PAD + LINE * titleL.length + SMALL_LINE * noteL.length, a.status ? 2 * CELL_PAD + RCHIP_H : 0, ...plain.map(([, l]) => 2 * CELL_PAD + LINE * l.length));
            const rb = { x: left, y, width: tableW, height }, p = [];
            heads.forEach((_, c) => p.push(rounded({ x: colX[c], y, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            p.push(label('A' + a.number, colX[0] + CELL_PAD, y + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
            titleL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, y + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            noteL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, y + CELL_PAD + LINE * titleL.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            if (a.status) {
                const colour = a.known ? dot[a.status] : line_, cb = { x: colX[5] + CELL_PAD, y: y + CELL_PAD, width: chipW(a.status), height: RCHIP_H };
                p.push(rounded(cb, '#ffffff', colour, 10, 1.5), oval({ x: cb.x + 6, y: cb.y + 6, width: 8, height: 8 }, colour, colour, 1), label(a.status, cb.x + 18, cb.y + 14, SMALL, ink, { 'font-weight': 700 }));
            }
            for (const [c, lines] of plain)
                lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            const el = byKey.get(a.key), d = `A${a.number}: ${a.title}` + (a.addresses.length ? `; addresses ${addressText(a)}` : '') + (a.status ? `; ${a.status}` : '');
            out.push(el ? changed(el, rb, p, d) : mark(owner, view, 'pm-action-' + i, rb, p, d));
            y += height;
        });
    }
    // Elements whose kind is missing or unknown.
    if (others.length) {
        heading('Kind missing or unknown', 'pm-others', false);
        others.forEach(o => {
            const lines = wrap(o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)'), wide - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y, width: wide, height };
            const p = lines.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, o.title) : mark(owner, view, 'pm-other-' + o.key, b, p, o.title));
            y += height;
        });
    }
    // The caption under the last section, and the notes to the right.
    const caption = pmCaption(result), strip = { x: left, y: y + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'pm-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * sup.record@1 (catalogue C117): one supplier collaboration record. A header band holds the name of the record, the two parties as two labelled boxes (the words Buyer and Supplier, then the party names as written) and the note.
 * Under it stand three sections in the order Commitments, Issues and Handoffs, each with a heading and, when it has no entries, the words none written. Each section is a table with its own columns: No. (C1, I1, H1), the entry
 * (the identifier, the text as written and the note), the parties, the due date or the time as written, the Concerns match (the number and identifier of the matched commitment, or the text as written), a status chip (a white chip
 * with a coloured outline and dot for each word, so that it is read on a light and on a dark surface), the evidence and the Confirmed cell: two small boxes labelled B and S, each filled with the ink of the theme (the accent of a
 * dark theme) and ticked when that side confirmed, then the agreed word as written. An element whose kind is missing or unknown is listed under a last heading. A caption gives the counts. The numbers, the matches, the caption and
 * the checks come from computeSup (the rules are in SUP-RULES.md); nothing here executes a contract, handles payments, qualifies or ranks a supplier or says that anything is late: a tick is only a written record. Every number is a
 * fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-supplier-collaboration.md. Rows grow to hold every word. Notes stand to the right.
 */
function supRecord(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeSup(objects.map(n => { const x = object(metadata(n.definition.record, 'x_sup')); return { ...x, key: key(n), title: titleOf(n.definition.record) }; }), { record: options.sup_record, buyer: options.sup_buyer, supplier: options.sup_supplier });
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', note = trimmed(options.sup_note), { record, buyer, supplier } = result;
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, BOX = 10, RCHIP_H = 20, HEAD = 15, PGAP = 12;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    const dot = { open: '#2563eb', delivered: '#d97706', accepted: '#16a34a', disputed: '#dc2626', resolved: '#16a34a', withdrawn: '#64748b' };
    // Dark theme: a box filled with the theme's own ink would vanish (the dark-surface mapping turns every fill lighter than 0.97 into the surface), so the filled boxes take the accent of the theme under a dark theme and the tick
    // takes the surface colour of the theme there (white under any other theme). The tick is a filled shape with no outline, not a line, because the dark-surface and high-contrast mappings recolour lines.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink, tickInk = theme?.dark ? theme.surface : '#ffffff';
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, chipW = (word) => whole(word, SMALL) + 26, step = (s) => s === 16 ? 20 : s === TITLE ? TITLE_LINE : s === TEXT ? LINE : SMALL_LINE;
    // The Confirmed cell: the box B, the box S (each followed by its letter), then the word as written.
    const B_X = 0, S_X = BOX + 3 + whole('B', SMALL) + 8, CONF_W = S_X + BOX + 3 + whole('S', SMALL);
    const text = (s, size = TEXT, bold = false, dim = false) => s ? [{ t: 'text', text: s, size, bold, dim }] : [];
    const entry = (e) => [...text(e.id, TITLE, true), ...text(e.title), ...text(e.note, SMALL, false, true)];
    const chip = (e) => e.status ? [{ t: 'chip', word: e.status, known: e.known }] : [];
    const confirmed = (e) => [{ t: 'conf', e }];
    const sections = [
        { id: 'commitments', title: 'Commitments', prefix: 'C', list: result.commitments, cols: [{ head: 'No.', base: 44, cell: e => text('C' + e.number, TITLE, true) }, { head: 'Commitment', base: 220, cell: entry }, { head: 'Party', base: 110, cell: e => text(e.who[0]) }, { head: 'Due', base: 90, cell: e => text(e.when) }, { head: 'Status', base: 112, cell: chip }, { head: 'Evidence', base: 180, cell: e => text(e.evidence) }, { head: 'Confirmed', base: 100, cell: confirmed }] },
        { id: 'issues', title: 'Issues', prefix: 'I', list: result.issues, cols: [{ head: 'No.', base: 44, cell: e => text('I' + e.number, TITLE, true) }, { head: 'Issue', base: 220, cell: entry }, { head: 'Raised by', base: 110, cell: e => text(e.who[0]) }, { head: 'Concerns', base: 110, cell: e => text(e.concern) }, { head: 'Status', base: 112, cell: chip }, { head: 'Evidence', base: 180, cell: e => text(e.evidence) }, { head: 'Confirmed', base: 100, cell: confirmed }] },
        { id: 'handoffs', title: 'Handoffs', prefix: 'H', list: result.handoffs, cols: [{ head: 'No.', base: 44, cell: e => text('H' + e.number, TITLE, true) }, { head: 'Handoff', base: 220, cell: entry }, { head: 'From', base: 100, cell: e => text(e.who[0]) }, { head: 'To', base: 100, cell: e => text(e.who[1]) }, { head: 'Time', base: 90, cell: e => text(e.when) }, { head: 'Concerns', base: 110, cell: e => text(e.concern) }, { head: 'Evidence', base: 180, cell: e => text(e.evidence) }, { head: 'Confirmed', base: 100, cell: confirmed }] },
    ];
    const need = (w) => w + 2 * CELL_PAD;
    const partW = (p) => p.t === 'text' ? widest(p.text, p.size) : p.t === 'chip' ? chipW(p.word) : Math.max(CONF_W, widest(p.e.agreed, TEXT));
    // The columns of each table: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const widths = sections.map(s => s.cols.map((c, i) => Math.max(c.base, need(widest(c.head, SMALL)), ...s.list.flatMap(e => c.cell(e).map(p => need(partW(p)))), i === 0 ? need(whole(s.prefix + s.list.length, TITLE)) : 0)));
    const tableW = Math.max(...widths.map(w => w.reduce((a, b) => a + b, 0)));
    const partyW = Math.max(widest(buyer, TITLE), widest(supplier, TITLE), widest('Supplier', SMALL)) + 2 * CARD_PAD;
    const wide = Math.max(tableW, 360, widest(record, 16) + 2 * PAD, widest(note, TITLE) + 2 * PAD, 2 * partyW + PGAP + 2 * PAD), bandText = wide - 2 * PAD, boxW = Math.floor((bandText - PGAP) / 2);
    let y = top;
    // The header band: the record name, the two party boxes, then the note as written.
    const recordLines = record ? wrap(record, bandText, 16) : [], noteLines = note ? wrap(note, bandText, TITLE) : [];
    const buyerL = wrap(buyer, boxW - 2 * CARD_PAD, TITLE), supplierL = wrap(supplier, boxW - 2 * CARD_PAD, TITLE), boxH = CARD_PAD + SMALL_LINE + TITLE_LINE * Math.max(1, buyerL.length, supplierL.length) + CARD_PAD;
    {
        const parts = [recordLines.length ? 20 * recordLines.length : 0, boxH, TITLE_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * (parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: wide, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        recordLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += recordLines.length ? 20 * recordLines.length + 4 : 0;
        [['Buyer', buyerL, left + PAD], ['Supplier', supplierL, left + PAD + boxW + PGAP]].forEach(([word, lines, px]) => {
            prims.push(rounded({ x: px, y: by, width: boxW, height: boxH }, '#ffffff', pale, 6, 1), label(word, px + CARD_PAD, by + CARD_PAD + SMALL, SMALL, ink, { 'font-weight': 700, opacity: .75 }));
            lines.forEach((l, j) => prims.push(label(l, px + CARD_PAD, by + CARD_PAD + SMALL_LINE + TITLE + TITLE_LINE * j, TITLE, ink)));
        });
        by += boxH + 4;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'sup-band', b, prims, [record ? 'Record: ' + record : '', 'Buyer: ' + buyer, 'Supplier: ' + supplier, note].filter(Boolean).join('. ')));
        y = top + height;
    }
    // A section heading, and the words none written under it when the section has no entries.
    const heading = (title, id, empty) => {
        y += BLOCK_GAP;
        const hb = { x: left, y, width: wide, height: HEAD + 9 + (empty ? 22 : 0) };
        out.push(mark(owner, view, id, hb, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 }), ...(empty ? [label('none written', left + PAD, y + HEAD + 9 + 14, TEXT, ink, { opacity: .75 })] : [])], empty ? `${title}: none written` : title));
        y += hb.height;
    };
    sections.forEach((s, si) => {
        heading(s.title, 'sup-' + s.id, !s.list.length);
        if (!s.list.length)
            return;
        const colW = widths[si], W = colW.reduce((a, b) => a + b, 0), colX = colW.map((_, c) => left + colW.slice(0, c).reduce((a, b) => a + b, 0));
        const headLines = s.cols.map((c, i) => wrap(c.head, colW[i] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
        const headPrims = [];
        s.cols.forEach((_, c) => {
            headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
            headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
        });
        out.push(mark(owner, view, 'sup-head-' + s.id, { x: left, y, width: W, height: headH }, headPrims, 'Columns: ' + s.cols.map(c => c.head).join(', ')));
        y += headH;
        s.list.forEach((e, i) => {
            // The cells of a row: the parts of each cell stand one under the other; a text part is wrapped at the width of the column less 12.
            const cells = s.cols.map((c, ci) => c.cell(e).map(p => {
                const inner = colW[ci] - 2 * CELL_PAD, lines = p.t === 'text' ? wrap(p.text, inner, p.size) : p.t === 'conf' ? wrap(p.e.agreed, inner, TEXT) : [];
                return { p, lines, height: p.t === 'text' ? step(p.size) * lines.length : p.t === 'chip' ? RCHIP_H : 16 + LINE * lines.length };
            }));
            const height = Math.max(MIN_ROW, ...cells.map(c => 2 * CELL_PAD + c.reduce((a, x) => a + x.height, 0))), rb = { x: left, y, width: W, height }, prims = [];
            s.cols.forEach((_, c) => prims.push(rounded({ x: colX[c], y, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            cells.forEach((cell, ci) => {
                let ty = y + CELL_PAD;
                const cx = colX[ci] + CELL_PAD;
                for (const { p, lines, height: h } of cell) {
                    if (p.t === 'text')
                        lines.forEach((l, j) => prims.push(label(l, cx, ty + p.size + step(p.size) * j, p.size, ink, { ...(p.bold ? { 'font-weight': 700 } : {}), ...(p.dim ? { opacity: .75 } : {}) })));
                    else if (p.t === 'chip') {
                        const colour = p.known ? dot[p.word] : line_;
                        prims.push(rounded({ x: cx, y: ty, width: chipW(p.word), height: RCHIP_H }, '#ffffff', colour, 10, 1.5), oval({ x: cx + 6, y: ty + 6, width: 8, height: 8 }, colour, colour, 1), label(p.word, cx + 18, ty + 14, SMALL, ink, { 'font-weight': 700 }));
                    }
                    else {
                        // Two boxes, each followed by its letter; a ticked box is filled with the ink and holds a filled tick (a shape with no outline).
                        [['B', B_X, p.e.ticks[0]], ['S', S_X, p.e.ticks[1]]].forEach(([letter, dx, on]) => {
                            const bx = cx + dx, by = ty + 3;
                            prims.push(rounded({ x: bx, y: by, width: BOX, height: BOX }, on ? boxInk : 'none', boxInk, 1, 1));
                            if (on)
                                prims.push(polygon([[bx + 1.2, by + 5.2], [bx + 2.4, by + 4], [bx + 4.2, by + 5.8], [bx + 7.6, by + 1.8], [bx + 8.8, by + 3], [bx + 4.2, by + 8.2]], tickInk, 'none', 0));
                            prims.push(label(letter, bx + BOX + 3, ty + 12, SMALL, ink));
                        });
                        lines.forEach((l, j) => prims.push(label(l, cx, ty + 16 + TEXT + LINE * j, TEXT, ink)));
                    }
                    ty += h;
                }
            });
            const el = byKey.get(e.key), d = `${s.prefix}${e.number}: ${e.title}` + (e.status ? `; ${e.status}` : '') + (e.agreed ? `; agreed ${e.agreed}` : '');
            out.push(el ? changed(el, rb, prims, d) : mark(owner, view, `sup-row-${s.id}-${i}`, rb, prims, d));
            y += height;
        });
    });
    // Elements whose kind is missing or unknown.
    if (result.others.length) {
        heading('Kind missing or unknown', 'sup-others', false);
        result.others.forEach(o => {
            const lines = wrap(o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)'), wide - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y, width: wide, height };
            const p = lines.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, o.title) : mark(owner, view, 'sup-other-' + o.key, b, p, o.title));
            y += height;
        });
    }
    // The caption under the last section, and the notes to the right.
    const caption = supCaption(result), strip = { x: left, y: y + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'sup-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * val.plan@1 (catalogue C098): one validation plan. A header band holds the name of the plan, the words Intended use with the intended use as written, and the note. Under it stand the stakeholders as a row of chips
 * (the title, then the concern in a smaller line) and one table with the columns No., Scenario (the id, then the title as written and the note), Stakeholders (the matched stakeholder titles, one on each line; an item that
 * matches no stakeholder is drawn as written), Acceptance criteria, Observed and Result. The scenarios stand in the order written and are numbered 1, 2, 3. The Acceptance criteria cell draws every criterion on its own line
 * with a small box before it (filled with the ink of the theme, or the accent of a dark theme, and a tick when a met item matches it; an empty outlined box otherwise), then every met item that matches no criterion with a
 * filled ticked box and the words (not in criteria), then the tally "p of n" in small type (only when the scenario has criteria). The Result cell is a chip with the word (white, with an outline and a dot of one colour
 * for each word, so that it is read on a light and on a dark surface). A caption gives the counts. The rows, the tallies, the matches, the caption and the checks come from computeVal (the rules are in VAL-RULES.md); the plan
 * only writes down what the author wrote: nothing here certifies fitness for use or decides that a scenario passed. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the
 * same picture: the arithmetic is in rendering-validation-plan.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function valPlan(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeVal(objects.map(n => { const x = object(metadata(n.definition.record, 'x_val')); return { ...x, key: key(n), title: titleOf(n.definition.record) }; }), { plan: options.val_plan, use: options.val_use });
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', note = trimmed(options.val_note), plan = result.plan, use = result.use;
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, CHIP_MAX = 200, CHIP_PAD = 8, RCHIP_H = 20, GAP = 8, BOX = 10, IGAP = 6;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The chip of each result word: white (the night theme turns it into the surface colour, and the word takes the ink of the theme) with an outline and a dot of one mid-tone colour; any other word has a grey chip.
    const dot = { 'not run': '#64748b', passed: '#16a34a', failed: '#dc2626', inconclusive: '#d97706' };
    // Dark theme: a box filled with the theme's own ink would vanish, so the filled boxes take the accent of the theme there and the tick takes the surface colour of the theme (white under any other theme). The tick is a filled shape with no outline, not a line, because the dark-surface and high-contrast mappings recolour lines.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink, tickInk = theme?.dark ? theme.surface : '#ffffff';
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.scenarios, left = frame.x + 32, top = frame.y + 64, NOT = ' (not in criteria)', chipW = (word) => whole(word, SMALL) + 26;
    // The criteria lines of a scenario: the criteria, then the met items that match none of them.
    const critOf = (r) => [...r.criteria.map(x => ({ text: x.text, on: x.met })), ...r.extras.map(t => ({ text: t + NOT, on: true }))];
    const heads = ['No.', 'Scenario', 'Stakeholders', 'Acceptance criteria', 'Observed', 'Result'], base = [44, 220, 150, 240, 200, 120];
    const need = (w) => w + 2 * CELL_PAD;
    const colMax = (c, ...widths) => Math.max(base[c], need(widest(heads[c], SMALL)), ...widths.map(need));
    const colW = [
        colMax(0, whole(String(rows.length), TITLE)),
        colMax(1, ...rows.flatMap(r => [widest(r.id, TITLE), widest(r.title, TEXT), widest(r.note, SMALL)])),
        colMax(2, ...rows.flatMap(r => r.who.map(w => widest(w, TEXT)))),
        colMax(3, ...rows.flatMap(r => critOf(r).map(x => BOX + IGAP + widest(x.text, TEXT))), ...rows.filter(r => r.criteria.length).map(r => whole(`${r.met} of ${r.criteria.length}`, SMALL))),
        colMax(4, ...rows.map(r => widest(r.observed, TEXT))),
        colMax(5, ...rows.filter(r => r.result).map(r => chipW(r.result))),
    ];
    const tableW = colW.reduce((a, b) => a + b, 0), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The stakeholder chips.
    const chips = result.stakeholders.map(s => {
        const t = wrap(s.title, CHIP_MAX - 2 * CHIP_PAD, TEXT), i = wrap(s.concern, CHIP_MAX - 2 * CHIP_PAD, SMALL);
        return { s, t, i, width: Math.max(0, ...t.map(l => whole(l, TEXT)), ...i.map(l => whole(l, SMALL))) + 2 * CHIP_PAD, height: Math.max(28, 2 * CARD_PAD + LINE * t.length + (i.length ? 2 + SMALL_LINE * i.length : 0)) };
    });
    const bandW = Math.max(tableW, 360, widest(plan, 16) + 2 * PAD, widest(use, TITLE) + 2 * PAD, widest(note, SMALL) + 2 * PAD, ...chips.map(c => c.width)), bandText = bandW - 2 * PAD;
    const planLines = plan ? wrap(plan, bandText, 16) : [], useLines = use ? wrap(use, bandText, TITLE) : [], noteLines = note ? wrap(note, bandText, SMALL) : [];
    let y = top;
    // The header band: the plan name, the intended use under a small heading, then the note.
    if (planLines.length || useLines.length || noteLines.length) {
        const parts = [planLines.length ? 20 * planLines.length : 0, useLines.length ? SMALL_LINE + TITLE_LINE * useLines.length : 0, SMALL_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        planLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += planLines.length ? 20 * planLines.length + 4 : 0;
        if (useLines.length) {
            prims.push(label('Intended use', left + PAD, by + SMALL, SMALL, ink, { 'font-weight': 700 }));
            by += SMALL_LINE;
            useLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
            by += TITLE_LINE * useLines.length + 4;
        }
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        out.push(mark(owner, view, 'val-band', b, prims, [plan ? 'Plan: ' + plan : '', use ? 'Intended use: ' + use : '', note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The stakeholder chips: left to right in the order written, 8 apart; a chip that would pass the right edge of the band starts a new line (8 below the tallest of the line before).
    if (chips.length) {
        const headB = { x: left, y, width: bandW, height: SMALL_LINE };
        out.push(mark(owner, view, 'val-stakeholders', headB, [label('Stakeholders', left, y + SMALL, SMALL, ink, { 'font-weight': 700 })], 'Stakeholders'));
        let cx = 0, cy = y + SMALL_LINE + 4, lineH = 0;
        chips.forEach((c, i) => {
            if (cx > 0 && cx + GAP + c.width > bandW) {
                cy += lineH + GAP;
                cx = 0;
                lineH = 0;
            }
            else if (cx > 0)
                cx += GAP;
            const b = { x: left + cx, y: cy, width: c.width, height: c.height }, p = [rounded(b, '#ffffff', pale, 6, 1)];
            c.t.forEach((l, j) => p.push(label(l, b.x + CHIP_PAD, cy + CARD_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            c.i.forEach((l, j) => p.push(label(l, b.x + CHIP_PAD, cy + CARD_PAD + LINE * c.t.length + 2 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            const e = byKey.get(c.s.key), description = `Stakeholder: ${c.s.title}` + (c.s.concern ? `; ${c.s.concern}` : '');
            out.push(e ? changed(e, b, p, description) : mark(owner, view, 'val-stakeholder-' + i, b, p, description));
            cx += c.width;
            lineH = Math.max(lineH, c.height);
        });
        y = cy + lineH + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [mark(owner, view, 'val-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', '))];
    // The rows, in the order written, each as high as its tallest cell.
    let ry = y + headH;
    rows.forEach((r, i) => {
        const inner = (c) => colW[c] - 2 * CELL_PAD, idL = r.id ? wrap(r.id, inner(1), TITLE) : [], titleL = wrap(r.title, inner(1), TEXT), noteL = wrap(r.note, inner(1), SMALL);
        const whoL = r.who.map(w => wrap(w, inner(2), TEXT)), whoN = whoL.reduce((s, l) => s + l.length, 0), obsL = wrap(r.observed, inner(4), TEXT);
        const critL = critOf(r).map(x => ({ on: x.on, lines: wrap(x.text, inner(3) - BOX - IGAP, TEXT) })), critN = critL.reduce((s, x) => s + x.lines.length, 0), tally = r.criteria.length ? `${r.met} of ${r.criteria.length}` : '';
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * idL.length + LINE * titleL.length + SMALL_LINE * noteL.length, 2 * CELL_PAD + LINE * whoN, 2 * CELL_PAD + LINE * critN + (tally ? 4 + SMALL_LINE : 0), 2 * CELL_PAD + LINE * obsL.length, 2 * CELL_PAD + (r.result ? RCHIP_H : 0));
        const rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        p.push(label(String(r.number), colX[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
        let ty = ry + CELL_PAD;
        idL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * idL.length;
        titleL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * titleL.length;
        noteL.forEach((l, j) => p.push(label(l, colX[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        let wi = 0;
        whoL.forEach(lines => lines.forEach(l => { p.push(label(l, colX[2] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * wi, TEXT, ink)); wi++; }));
        let ii = 0;
        critL.forEach(x => {
            const top_ = ry + CELL_PAD + LINE * ii, bx = colX[3] + CELL_PAD, by = top_ + 3;
            p.push(rounded({ x: bx, y: by, width: BOX, height: BOX }, x.on ? boxInk : 'none', boxInk, 1, 1));
            if (x.on)
                p.push(polygon([[bx + 1.2, by + 5.2], [bx + 2.4, by + 4], [bx + 4.2, by + 5.8], [bx + 7.6, by + 1.8], [bx + 8.8, by + 3], [bx + 4.2, by + 8.2]], tickInk, 'none', 0));
            x.lines.forEach((l, j) => p.push(label(l, bx + BOX + IGAP, top_ + TEXT + LINE * j, TEXT, ink)));
            ii += x.lines.length;
        });
        if (tally)
            p.push(label(tally, colX[3] + CELL_PAD, ry + CELL_PAD + LINE * critN + 4 + SMALL, SMALL, ink, { opacity: .75 }));
        obsL.forEach((l, j) => p.push(label(l, colX[4] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        if (r.result) {
            const colour = dot[r.result] ?? line_, cb = { x: colX[5] + CELL_PAD, y: ry + CELL_PAD, width: chipW(r.result), height: RCHIP_H };
            p.push(rounded(cb, '#ffffff', colour, 10, 1.5), oval({ x: cb.x + 6, y: cb.y + 6, width: 8, height: 8 }, colour, colour, 1), label(r.result, cb.x + 18, cb.y + 14, SMALL, ink, { 'font-weight': 700 }));
        }
        const e = byKey.get(r.key), description = `Scenario ${r.number}: ${r.title}` + (r.result ? `; ${r.result}` : '') + (tally ? `; ${tally}` : '');
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'val-row-' + i, rb, p, description));
        ry += height;
    });
    // Elements whose kind is missing or unknown: a small heading and one line of text for each, under the table.
    let endY = ry;
    if (result.others.length) {
        const hb = { x: left, y: endY + BLOCK_GAP, width: tableW, height: SMALL_LINE };
        bodyOut.push(mark(owner, view, 'val-others', hb, [label('Kind missing or unknown', left, hb.y + SMALL, SMALL, ink, { 'font-weight': 700 })], 'Kind missing or unknown'));
        endY = hb.y + SMALL_LINE + 4;
        result.others.forEach(o => {
            const lines = wrap(o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)'), Math.max(tableW, bandW) - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y: endY, width: Math.max(tableW, bandW), height };
            const p = lines.map((l, j) => label(l, left + PAD, endY + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            bodyOut.push(el ? changed(el, b, p, o.title) : mark(owner, view, 'val-other-' + o.key, b, p, o.title));
            endY += height;
        });
    }
    // The caption under the table, and the notes to the right.
    const caption = valCaption(result), strip = { x: left, y: endY + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'val-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * rbac.record@1 (new catalogue entry C158): one role-based access record. A header band holds the name of the record, the word Scope with the scope as written, and the note. Under the heading Roles stands the roles list, one table
 * with the columns No. (R1, R2, ...), Role (the title, then the id and the note), Holders (one on each line, as written) and Inherits (inherits: and the titles as recorded, the matched role title or the item as written; never
 * resolved into permissions). Under the heading Recorded grants stands the matrix: a head row (a corner cell Role, then one cell for each resource with S1, S2, ..., the title, the id and the note) and one row for each role (R1 and the
 * title), in the order written. A cell draws, for each grant recorded for that role and resource in the order written, one chip for each action, one under the other (a white chip with a coloured outline and a dot; a deny grant has
 * a filled square instead of the dot and the prefix deny), then the title and the note of the grant in a smaller line; the cell is empty when there is no grant. A grant that names no role or no resource of the record is listed
 * under the heading Grants not placed as written text. A caption gives the counts. The rows, the placement, the numbers, the caption and the checks come from computeRbac (the rules are in RBAC-RULES.md); the record only writes down
 * what the author wrote: nothing here evaluates, grants or enforces access, resolves an inheritance or judges whether the arrangement is safe. Every number is a fixed constant or the label estimate (graphLabelBounds), so each
 * program can compute the same picture: the arithmetic is in rendering-role-based-access.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function rbacRecord(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeRbac(objects.map(n => { const x = object(metadata(n.definition.record, 'x_rbac')); return { ...x, key: key(n), title: titleOf(n.definition.record) }; }), { record: options.rbac_record, scope: options.rbac_scope });
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', note = trimmed(options.rbac_note), record = result.record, scope = result.scope;
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, CHIP_H = 18, CHIP_GAP = 4, GRANT_GAP = 6;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // The colour of the chip of each action: one mid-tone for each word (white chip, outline and dot or square in the colour), so that it is read on a light and on a dark surface; any other word has a grey chip.
    const tone = { read: '#3b82f6', write: '#d97706', delete: '#ef4444', admin: '#8b5cf6', approve: '#16a34a', none: '#64748b' };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const need = (w) => w + 2 * CELL_PAD, chipW = (word) => whole(word, SMALL) + 26;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, roles = result.roles, resources = result.resources, placed = result.grants.filter(g => g.roleAt >= 0 && g.resourceAt >= 0), unplaced = result.grants.filter(g => g.roleAt < 0 || g.resourceAt < 0);
    // The chips of a grant: one for each action in the order written. A deny grant has the prefix deny and a square; a grant with an effect that is neither allow nor deny has that word as prefix and a grey chip.
    const chipsOf = (g) => g.actions.map(a => ({ text: g.effect === 'allow' ? a : `${g.effect} ${a}`, colour: g.effect === 'allow' || g.effect === 'deny' ? tone[a] ?? line_ : line_, square: g.effect === 'deny' }));
    const cellOf = (ri, ci) => placed.filter(g => g.roleAt === ri && g.resourceAt === ci);
    // The roles list.
    const rHeads = ['No.', 'Role', 'Holders', 'Inherits'], rBase = [44, 200, 200, 220], inhText = (r) => r.inherits.length ? 'inherits: ' + r.inherits.join('; ') : '';
    const rMax = (c, ...widths) => Math.max(rBase[c], need(widest(rHeads[c], SMALL)), ...widths.map(need));
    const rW = [
        rMax(0, whole('R' + roles.length, TITLE)),
        rMax(1, ...roles.flatMap(r => [widest(r.title, TEXT), widest(r.id, SMALL), widest(r.note, SMALL)])),
        rMax(2, ...roles.flatMap(r => r.holders.map(h => widest(h, TEXT)))),
        rMax(3, ...roles.map(r => widest(inhText(r), TEXT))),
    ];
    const rolesW = roles.length ? rW.reduce((a, b) => a + b, 0) : 0, rX = rW.map((_, c) => left + rW.slice(0, c).reduce((a, b) => a + b, 0));
    // The matrix: the width of the first column and of every resource column, from the head cells and from everything a cell holds.
    const grid = roles.length > 0 || resources.length > 0;
    const c0 = Math.max(150, need(widest('Role', SMALL)), ...roles.map(r => need(Math.max(widest(r.title, TEXT), whole('R' + r.number, SMALL)))));
    const cW = resources.map((s, ci) => Math.max(130, need(Math.max(widest(s.title, TEXT), widest(s.id, SMALL), widest(s.note, SMALL), whole('S' + s.number, SMALL))), ...roles.flatMap((_, ri) => cellOf(ri, ci).flatMap(g => [...chipsOf(g).map(c => need(chipW(c.text))), need(widest(g.title, SMALL)), need(widest(g.note, SMALL))]))));
    const gridW = grid ? c0 + cW.reduce((a, b) => a + b, 0) : 0, gX = cW.map((_, ci) => left + c0 + cW.slice(0, ci).reduce((a, b) => a + b, 0));
    const bandW = Math.max(rolesW, gridW, 360, widest(record, 16) + 2 * PAD, widest(scope, TITLE) + 2 * PAD, widest(note, SMALL) + 2 * PAD), bandText = bandW - 2 * PAD;
    const recLines = record ? wrap(record, bandText, 16) : [], scopeLines = scope ? wrap(scope, bandText, TITLE) : [], noteLines = note ? wrap(note, bandText, SMALL) : [];
    let y = top, end = top;
    // The header band: the record name, the scope under a small heading, then the note.
    if (recLines.length || scopeLines.length || noteLines.length) {
        const parts = [recLines.length ? 20 * recLines.length : 0, scopeLines.length ? SMALL_LINE + TITLE_LINE * scopeLines.length : 0, SMALL_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        recLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += recLines.length ? 20 * recLines.length + 4 : 0;
        if (scopeLines.length) {
            prims.push(label('Scope', left + PAD, by + SMALL, SMALL, ink, { 'font-weight': 700 }));
            by += SMALL_LINE;
            scopeLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
            by += TITLE_LINE * scopeLines.length + 4;
        }
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        out.push(mark(owner, view, 'rbac-band', b, prims, [record ? 'Record: ' + record : '', scope ? 'Scope: ' + scope : '', note].filter(Boolean).join('. ')));
        end = top + height;
        y = end + BLOCK_GAP;
    }
    const heading = (text, id) => { out.push(mark(owner, view, id, { x: left, y, width: bandW, height: SMALL_LINE }, [label(text, left, y + SMALL, SMALL, ink, { 'font-weight': 700 })], text)); y += SMALL_LINE + 4; };
    // The roles list: the head row, then one row for each role in the order written.
    if (roles.length) {
        heading('Roles', 'rbac-roles');
        const headLines = rHeads.map((h, c) => wrap(h, rW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(MIN_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length))), hp = [];
        rHeads.forEach((_, c) => { hp.push(rounded({ x: rX[c], y, width: rW[c], height: headH }, '#f1f5f9', pale, 4, 1)); headLines[c].forEach((l, j) => hp.push(label(l, rX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 }))); });
        out.push(mark(owner, view, 'rbac-roles-head', { x: left, y, width: rolesW, height: headH }, hp, 'Columns: ' + rHeads.join(', ')));
        let ry = y + headH;
        roles.forEach((r, i) => {
            const inner = (c) => rW[c] - 2 * CELL_PAD, titleL = wrap(r.title, inner(1), TEXT), idL = wrap(r.id, inner(1), SMALL), noteL = wrap(r.note, inner(1), SMALL);
            const holdL = r.holders.map(h => wrap(h, inner(2), TEXT)), holdN = holdL.reduce((s, l) => s + l.length, 0), inhL = wrap(inhText(r), inner(3), TEXT);
            const height = Math.max(MIN_ROW, 2 * CELL_PAD + LINE * titleL.length + SMALL_LINE * (idL.length + noteL.length), 2 * CELL_PAD + LINE * holdN, 2 * CELL_PAD + LINE * inhL.length);
            const rb = { x: left, y: ry, width: rolesW, height }, p = [];
            rHeads.forEach((_, c) => p.push(rounded({ x: rX[c], y: ry, width: rW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            p.push(label('R' + r.number, rX[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
            let ty = ry + CELL_PAD;
            titleL.forEach((l, j) => p.push(label(l, rX[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            ty += LINE * titleL.length;
            idL.forEach((l, j) => p.push(label(l, rX[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            ty += SMALL_LINE * idL.length;
            noteL.forEach((l, j) => p.push(label(l, rX[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            let hi = 0;
            holdL.forEach(lines => lines.forEach(l => { p.push(label(l, rX[2] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * hi, TEXT, ink)); hi++; }));
            inhL.forEach((l, j) => p.push(label(l, rX[3] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            const e = byKey.get(r.key), description = `Role R${r.number}: ${r.title}` + (r.holders.length ? `; held by ${r.holders.join(', ')}` : '') + (inhText(r) ? `; ${inhText(r)}` : '');
            out.push(e ? changed(e, rb, p, description) : mark(owner, view, 'rbac-role-' + i, rb, p, description));
            ry += height;
        });
        end = ry;
        y = end + BLOCK_GAP;
    }
    // The matrix: the head row (the corner and one cell for each resource), then one row for each role.
    if (grid) {
        heading('Recorded grants', 'rbac-grid');
        const resText = resources.map(s => ({ s, t: wrap(s.title, cW[s.number - 1] - 2 * CELL_PAD, TEXT), i: wrap(s.id, cW[s.number - 1] - 2 * CELL_PAD, SMALL), n: wrap(s.note, cW[s.number - 1] - 2 * CELL_PAD, SMALL) }));
        const headH = Math.max(MIN_ROW, 2 * CELL_PAD + SMALL_LINE, ...resText.map(r => 2 * CELL_PAD + SMALL_LINE + LINE * r.t.length + SMALL_LINE * (r.i.length + r.n.length)));
        const hp = [rounded({ x: left, y, width: c0, height: headH }, '#f1f5f9', pale, 4, 1), label('Role', left + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        out.push(mark(owner, view, 'rbac-grid-corner', { x: left, y, width: c0, height: headH }, hp, 'Role'));
        resText.forEach(r => {
            const ci = r.s.number - 1, b = { x: gX[ci], y, width: cW[ci], height: headH }, p = [rounded(b, '#f1f5f9', pale, 4, 1)];
            p.push(label('S' + r.s.number, b.x + CELL_PAD, y + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 }));
            let ty = y + CELL_PAD + SMALL_LINE;
            r.t.forEach((l, j) => p.push(label(l, b.x + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            ty += LINE * r.t.length;
            r.i.forEach((l, j) => p.push(label(l, b.x + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            ty += SMALL_LINE * r.i.length;
            r.n.forEach((l, j) => p.push(label(l, b.x + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            const e = byKey.get(r.s.key), description = `Resource S${r.s.number}: ${r.s.title}`;
            out.push(e ? changed(e, b, p, description) : mark(owner, view, 'rbac-resource-' + ci, b, p, description));
        });
        let gy = y + headH;
        roles.forEach((r, ri) => {
            const titleL = wrap(r.title, c0 - 2 * CELL_PAD, TEXT);
            // What a cell holds: for each grant a block (its chips one under the other, 4 apart, then the title and the note in a smaller line); the blocks are 6 apart.
            const cells = resources.map((_, ci) => cellOf(ri, ci).map(g => { const w = cW[ci] - 2 * CELL_PAD, chips = chipsOf(g), text = [...wrap(g.title, w, SMALL), ...wrap(g.note, w, SMALL)]; return { chips, text, height: (chips.length ? chips.length * CHIP_H + (chips.length - 1) * CHIP_GAP : 0) + (chips.length && text.length ? 2 : 0) + SMALL_LINE * text.length }; }));
            const inside = (blocks) => blocks.length ? blocks.reduce((s, b) => s + b.height, 0) + GRANT_GAP * (blocks.length - 1) : 0;
            const height = Math.max(MIN_ROW, 2 * CELL_PAD + SMALL_LINE + LINE * titleL.length, ...cells.map(c => 2 * CELL_PAD + inside(c)));
            const rb = { x: left, y: gy, width: gridW, height }, p = [rounded({ x: left, y: gy, width: c0, height }, '#f1f5f9', pale, 4, 1)];
            p.push(label('R' + r.number, left + CELL_PAD, gy + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 }));
            titleL.forEach((l, j) => p.push(label(l, left + CELL_PAD, gy + CELL_PAD + SMALL_LINE + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            resources.forEach((_, ci) => {
                p.push(rounded({ x: gX[ci], y: gy, width: cW[ci], height }, '#ffffff', pale, 4, 1));
                let cy = gy + CELL_PAD;
                cells[ci].forEach(blk => {
                    blk.chips.forEach((c, k) => {
                        const cb = { x: gX[ci] + CELL_PAD, y: cy, width: chipW(c.text), height: CHIP_H };
                        p.push(rounded(cb, '#ffffff', c.colour, 9, 1.5), c.square ? rounded({ x: cb.x + 6, y: cb.y + 5, width: 8, height: 8 }, c.colour, c.colour, 1, 1) : oval({ x: cb.x + 6, y: cb.y + 5, width: 8, height: 8 }, c.colour, c.colour, 1), label(c.text, cb.x + 18, cb.y + 13, SMALL, ink, { 'font-weight': 700 }));
                        cy += CHIP_H + (k < blk.chips.length - 1 ? CHIP_GAP : 0);
                    });
                    if (blk.chips.length && blk.text.length)
                        cy += 2;
                    blk.text.forEach((l, j) => p.push(label(l, gX[ci] + CELL_PAD, cy + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
                    cy += SMALL_LINE * blk.text.length + GRANT_GAP;
                });
            });
            out.push(mark(owner, view, 'rbac-grid-row-' + ri, rb, p, `Role R${r.number} ${r.title}: ` + (resources.map((s, ci) => { const g = cellOf(ri, ci); return g.length ? `S${s.number} ` + g.map(x => `${x.effect} ${x.actions.join(', ')}`).join('; ') : ''; }).filter(Boolean).join('; ') || 'no grants')));
            gy += height;
        });
        end = gy;
        y = end + BLOCK_GAP;
    }
    // Grants that name no role or no resource of the record, and elements whose kind is missing or unknown: a heading and one entry of written text for each.
    const entriesOf = (title, id, list) => {
        if (!list.length)
            return;
        heading(title, id);
        list.forEach(o => {
            const lines = wrap(o.text, bandW - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y, width: bandW, height };
            const p = lines.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, o.text) : mark(owner, view, id + '-' + o.key, b, p, o.text));
            y += height;
        });
        end = y;
        y += BLOCK_GAP;
    };
    entriesOf('Grants not placed', 'rbac-unplaced', unplaced.map(g => ({ key: g.key, text: `${g.title || 'Grant'} (${[g.role ? `role: ${g.role}` : 'no role written', g.resource ? `resource: ${g.resource}` : 'no resource written', g.actions.length ? `actions: ${g.actions.join(', ')}` : '', `effect: ${g.effect}`, g.note ? `note: ${g.note}` : ''].filter(Boolean).join('; ')})` })));
    entriesOf('Kind missing or unknown', 'rbac-others', result.others.map(o => ({ key: o.key, text: o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)') })));
    // The caption under the last block, and the notes to the right.
    const caption = rbacCaption(result), strip = { x: left, y: end + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'rbac-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + bandW + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * runlin.record@1 (catalogue C091): one run lineage record. A header band holds the name of the record, the word Namespace with the namespace as written, and the note. For each job in the order written stands a section: the job strip (J1, the title,
 * the id and the note) and under it one row for each run of that job in the order written. A row has three columns joined by arrows: on the left one dataset box for each matched input in the order written, in the middle the run box (R1, the run label, the id,
 * a chip with the state, the start and end as written, the note), on the right one dataset box for each matched output. A dataset used by several runs is drawn once for each use. An input or output that matches no dataset is drawn as the text as written in
 * a box with a dashed outline. A job with no runs has the words no runs written. Runs that name no job (or whose job matches none) stand under the heading Runs without a job, with the job text as written; datasets named by no run stand under the heading
 * Datasets not used; the events stand in a table (No., Run, Type, Time, Event). An arrow is a straight line with a filled arrowhead. A caption gives the counts. The matches, the numbers, the caption and the checks come from computeRunlin (the rules are
 * in RUNLIN-RULES.md); the record only writes down what the author wrote: nothing here schedules, runs or captures anything or checks that a run really read or wrote what is listed. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-run-lineage.md. Boxes and rows grow to hold every word. Notes stand to the right.
 */
function runlinRecord(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeRunlin(objects.map(n => { const x = object(metadata(n.definition.record, 'x_runlin')); return { ...x, key: key(n), title: titleOf(n.definition.record) }; }), { record: options.runlin_record, namespace: options.runlin_namespace });
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', note = trimmed(options.runlin_note), record = result.record, namespace = result.namespace;
    const PAD = 12, BOX_PAD = 8, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, ROW_GAP = 12, BOX_GAP = 8, CHIP_H = 18, ARROW_GAP = 56, HEAD_LEN = 10, HEAD_HALF = 5, DS_MIN = 150, RUN_MIN = 240;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', slate = '#64748b';
    // The colour of the chip of each state and of each event type: one mid-tone for each word (white chip, outline and dot in the colour); any other word has a grey chip.
    const tone = { running: '#2563eb', completed: '#16a34a', failed: '#dc2626', aborted: '#d97706', unknown: slate, start: '#2563eb', complete: '#16a34a', fail: '#dc2626', abort: '#d97706', other: slate };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const chipW = (word) => whole(word, SMALL) + 26, need = (w) => w + 2 * CELL_PAD, r2 = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, { jobs, datasets, runs, events } = result;
    const chip = (word, x, y) => [rounded({ x, y, width: chipW(word), height: CHIP_H }, '#ffffff', tone[word] ?? line_, 9, 1.5), oval({ x: x + 6, y: y + 5, width: 8, height: 8 }, tone[word] ?? line_, tone[word] ?? line_, 1), label(word, x + 18, y + 13, SMALL, ink, { 'font-weight': 700 })];
    // The widths of the columns of a run row: dataset boxes (the dataset texts, the written texts of an input or output that matches nothing), the run box (what a run holds and its chip).
    const useTexts = runs.flatMap(r => [...r.inputs, ...r.outputs].filter(u => u.at < 0).map(u => u.text));
    const dsW = Math.max(DS_MIN, 2 * BOX_PAD + Math.max(0, ...datasets.flatMap(d => [widest(d.title, TEXT), widest(d.id, SMALL), widest(d.note, SMALL), whole('D' + d.number, SMALL)]), ...useTexts.map(t => widest(t, TEXT))));
    const jobText = (r) => r.jobAt < 0 && r.job ? 'job: ' + r.job : '', startText = (r) => r.started ? 'started: ' + r.started : '', endText = (r) => r.ended ? 'ended: ' + r.ended : '';
    const runW = Math.max(RUN_MIN, 2 * BOX_PAD + Math.max(0, ...runs.flatMap(r => [widest(r.title, TEXT), widest(r.id, SMALL), widest(r.note, SMALL), widest(jobText(r), SMALL), widest(startText(r), SMALL), widest(endText(r), SMALL), chipW(r.state), whole('R' + r.number, SMALL)])));
    const runX = left + dsW + ARROW_GAP, outX = runX + runW + ARROW_GAP, rowW = outX + dsW - left;
    // The event table: the widths of the columns; the last column takes what the band has left.
    const eHeads = ['No.', 'Run', 'Type', 'Time', 'Event'], runName = (e) => e.runAt >= 0 ? `R${runs[e.runAt].number} ${runs[e.runAt].title}` : e.run || 'no run written';
    const eW = [Math.max(44, need(whole('E' + events.length, TITLE))), Math.max(200, need(Math.max(0, ...events.map(e => widest(runName(e), TEXT))))), Math.max(90, need(Math.max(0, ...events.map(e => chipW(e.type))))), Math.max(140, need(Math.max(0, ...events.map(e => widest(e.time, TEXT)))))];
    const eMin = !events.length ? 0 : eW.reduce((a, b) => a + b, 0) + Math.max(260, need(Math.max(0, ...events.map(e => Math.max(widest(e.title, TEXT), widest(e.note, SMALL))))));
    const bandW = Math.max(rowW, eMin, 360, widest(record, 16) + 2 * PAD, widest(namespace, TITLE) + 2 * PAD, widest(note, SMALL) + 2 * PAD), bandText = bandW - 2 * PAD;
    eW.push(bandW - eW.reduce((a, b) => a + b, 0));
    const eX = eW.map((_, c) => left + eW.slice(0, c).reduce((a, b) => a + b, 0));
    const recLines = record ? wrap(record, bandText, 16) : [], nsLines = namespace ? wrap(namespace, bandText, TITLE) : [], noteLines = note ? wrap(note, bandText, SMALL) : [];
    let y = top, end = top;
    // The header band: the record name, the namespace under a small heading, then the note.
    if (recLines.length || nsLines.length || noteLines.length) {
        const parts = [recLines.length ? 20 * recLines.length : 0, nsLines.length ? SMALL_LINE + TITLE_LINE * nsLines.length : 0, SMALL_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        recLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += recLines.length ? 20 * recLines.length + 4 : 0;
        if (nsLines.length) {
            prims.push(label('Namespace', left + PAD, by + SMALL, SMALL, ink, { 'font-weight': 700 }));
            by += SMALL_LINE;
            nsLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
            by += TITLE_LINE * nsLines.length + 4;
        }
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        out.push(mark(owner, view, 'runlin-band', b, prims, [record ? 'Record: ' + record : '', namespace ? 'Namespace: ' + namespace : '', note].filter(Boolean).join('. ')));
        end = top + height;
        y = end + BLOCK_GAP;
    }
    const heading = (text, id) => { out.push(mark(owner, view, id, { x: left, y, width: bandW, height: SMALL_LINE }, [label(text, left, y + SMALL, SMALL, ink, { 'font-weight': 700 })], text)); y += SMALL_LINE + 4; };
    // A dataset box (a copy for each use): the number, the title, the id and the note; a text that matches no dataset is the text as written in a box with a dashed outline.
    const dsBox = (u) => {
        const w = dsW - 2 * BOX_PAD, d = u.at >= 0 ? datasets[u.at] : undefined, t = wrap(d ? d.title : u.text, w, TEXT), i = d ? wrap(d.id, w, SMALL) : [], n = d ? wrap(d.note, w, SMALL) : [];
        const height = 2 * BOX_PAD + (d ? SMALL_LINE : 0) + LINE * t.length + SMALL_LINE * (i.length + n.length);
        return { height, draw: (x, by) => {
                const p = [d ? rounded({ x, y: by, width: dsW, height }, '#f1f5f9', line_, 6, 1.5) : rounded({ x, y: by, width: dsW, height }, '#ffffff', slate, 6, 1.5, '4 3')];
                let ty = by + BOX_PAD;
                if (d) {
                    p.push(label('D' + d.number, x + BOX_PAD, ty + SMALL, SMALL, ink, { 'font-weight': 700 }));
                    ty += SMALL_LINE;
                }
                t.forEach((l, j) => p.push(label(l, x + BOX_PAD, ty + TEXT + LINE * j, TEXT, ink, { 'font-weight': d ? 600 : 400 })));
                ty += LINE * t.length;
                i.forEach((l, j) => p.push(label(l, x + BOX_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
                ty += SMALL_LINE * i.length;
                n.forEach((l, j) => p.push(label(l, x + BOX_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
                return p;
            } };
    };
    // A straight arrow from a to the tip z: the line stops at the base of the head, the head is a filled triangle (10 long, 5 to each side).
    const arrow = (a, z) => {
        const len = Math.hypot(z[0] - a[0], z[1] - a[1]) || 1, ux = (z[0] - a[0]) / len, uy = (z[1] - a[1]) / len, base = [r2(z[0] - HEAD_LEN * ux), r2(z[1] - HEAD_LEN * uy)];
        return [line(a, base, slate, 1.5), polygon([z, [r2(base[0] - HEAD_HALF * uy), r2(base[1] + HEAD_HALF * ux)], [r2(base[0] + HEAD_HALF * uy), r2(base[1] - HEAD_HALF * ux)]], slate, slate, 1)];
    };
    // One row for a run: the input boxes (a stack, centred on the row), the run box (the whole height of the row), the output boxes; the arrows end at the run box 1/(2n), 3/(2n), ... of its height from the top.
    const runRow = (r, ry) => {
        const w = runW - 2 * BOX_PAD, t = wrap(r.title, w, TEXT), idL = wrap(r.id, w, SMALL), jobL = wrap(jobText(r), w, SMALL), stL = wrap(startText(r), w, SMALL), enL = wrap(endText(r), w, SMALL), noteL = wrap(r.note, w, SMALL);
        const runH = 2 * BOX_PAD + SMALL_LINE + LINE * t.length + SMALL_LINE * idL.length + 4 + CHIP_H + 4 + SMALL_LINE * (jobL.length + stL.length + enL.length + noteL.length);
        const ins = r.inputs.map(dsBox), outs = r.outputs.map(dsBox), stack = (l) => l.reduce((s, b) => s + b.height, 0) + BOX_GAP * Math.max(0, l.length - 1);
        const height = Math.max(runH, stack(ins), stack(outs)), p = [];
        const side = (list, x, toRun) => {
            let cy = ry + (height - stack(list)) / 2;
            list.forEach((b, k) => {
                p.push(...b.draw(x, cy));
                const mid = cy + b.height / 2, at = r2(ry + height * (2 * k + 1) / (2 * list.length));
                p.push(...(toRun ? arrow([x + dsW, mid], [runX, at]) : arrow([runX + runW, at], [x, mid])));
                cy += b.height + BOX_GAP;
            });
        };
        side(ins, left, true);
        side(outs, outX, false);
        p.push(rounded({ x: runX, y: ry, width: runW, height }, '#ffffff', blue, 8, 1.5));
        let ty = ry + BOX_PAD;
        p.push(label('R' + r.number, runX + BOX_PAD, ty + SMALL, SMALL, ink, { 'font-weight': 700 }));
        ty += SMALL_LINE;
        t.forEach((l, j) => p.push(label(l, runX + BOX_PAD, ty + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
        ty += LINE * t.length;
        idL.forEach((l, j) => p.push(label(l, runX + BOX_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        ty += SMALL_LINE * idL.length + 4;
        p.push(...chip(r.state, runX + BOX_PAD, ty));
        ty += CHIP_H + 4;
        for (const lines of [jobL, stL, enL]) {
            lines.forEach((l, j) => p.push(label(l, runX + BOX_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink)));
            ty += SMALL_LINE * lines.length;
        }
        noteL.forEach((l, j) => p.push(label(l, runX + BOX_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        const names = (list) => list.map(u => u.text).join(', ') || 'none';
        const e = byKey.get(r.key), description = `Run R${r.number}: ${r.title}, ${r.state}; inputs: ${names(r.inputs)}; outputs: ${names(r.outputs)}`, b = { x: left, y: ry, width: rowW, height };
        out.push(e ? changed(e, b, p, description) : mark(owner, view, 'runlin-run-' + r.number, b, p, description));
        return height;
    };
    const rows = (list) => { list.forEach((r, k) => { y += runRow(r, y) + (k < list.length - 1 ? ROW_GAP : 0); }); end = y; y += BLOCK_GAP; };
    // The job sections, in the order written: the job strip, then one row for each run of the job (or the words no runs written).
    jobs.forEach((j, ji) => {
        const w = bandW - 2 * PAD, t = wrap(j.title, w, TITLE), idL = wrap(j.id, w, SMALL), noteL = wrap(j.note, w, SMALL), height = 2 * CARD_PAD + SMALL_LINE + TITLE_LINE * t.length + SMALL_LINE * (idL.length + noteL.length), b = { x: left, y, width: bandW, height };
        const p = [rounded(b, '#e8f0fe', blue, 8, 2), label('J' + j.number, left + PAD, y + CARD_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        let ty = y + CARD_PAD + SMALL_LINE;
        t.forEach((l, k) => p.push(label(l, left + PAD, ty + TITLE + TITLE_LINE * k, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * t.length;
        idL.forEach((l, k) => p.push(label(l, left + PAD, ty + SMALL + SMALL_LINE * k, SMALL, ink, { opacity: .75 })));
        ty += SMALL_LINE * idL.length;
        noteL.forEach((l, k) => p.push(label(l, left + PAD, ty + SMALL + SMALL_LINE * k, SMALL, ink, { opacity: .75 })));
        const e = byKey.get(j.key), mine = runs.filter(r => r.jobAt === ji);
        out.push(e ? changed(e, b, p, `Job J${j.number}: ${j.title}`) : mark(owner, view, 'runlin-job-' + ji, b, p, `Job J${j.number}`));
        y += height + 8;
        if (mine.length)
            rows(mine);
        else {
            out.push(mark(owner, view, 'runlin-norun-' + ji, { x: left, y, width: bandW, height: LINE }, [label('no runs written', left + PAD, y + TEXT, TEXT, ink, { opacity: .75 })], `Job J${j.number} has no runs written`));
            end = y + LINE;
            y = end + BLOCK_GAP;
        }
    });
    const loose = runs.filter(r => r.jobAt < 0);
    if (loose.length) {
        heading('Runs without a job', 'runlin-loose');
        rows(loose);
    }
    // Datasets named by no run: boxes in rows, as many in a row as the band holds (12 apart).
    if (result.unused.length) {
        heading('Datasets not used', 'runlin-unused');
        const per = Math.max(1, Math.floor((bandW + 12) / (dsW + 12))), made = result.unused.map(i => ({ d: datasets[i], b: dsBox({ text: '', at: i }) }));
        for (let s = 0; s < made.length; s += per) {
            const group = made.slice(s, s + per), height = Math.max(...group.map(g => g.b.height));
            group.forEach((g, k) => { const x = left + k * (dsW + 12), e = byKey.get(g.d.key), b = { x, y, width: dsW, height: g.b.height }; out.push(e ? changed(e, b, g.b.draw(x, y), `Dataset D${g.d.number}: ${g.d.title}, named by no run`) : mark(owner, view, 'runlin-ds-' + g.d.number, b, g.b.draw(x, y), `Dataset D${g.d.number}`)); });
            y += height + BOX_GAP;
        }
        end = y - BOX_GAP;
        y = end + BLOCK_GAP;
    }
    // The events: the head row, then one row for each event in the order written.
    if (events.length) {
        heading('Events', 'runlin-events');
        const headH = MIN_ROW, hp = [];
        eHeads.forEach((h, c) => { hp.push(rounded({ x: eX[c], y, width: eW[c], height: headH }, '#f1f5f9', pale, 4, 1)); hp.push(label(h, eX[c] + CELL_PAD, y + CELL_PAD + SMALL + 2, SMALL, ink, { 'font-weight': 700 })); });
        out.push(mark(owner, view, 'runlin-events-head', { x: left, y, width: bandW, height: headH }, hp, 'Columns: ' + eHeads.join(', ')));
        let ey = y + headH;
        events.forEach(e => {
            const inner = (c) => eW[c] - 2 * CELL_PAD, runL = wrap(runName(e), inner(1), TEXT), timeL = wrap(e.time, inner(3), TEXT), titleL = wrap(e.title, inner(4), TEXT), noteL = wrap(e.note, inner(4), SMALL);
            const height = Math.max(MIN_ROW, 2 * CELL_PAD + LINE * runL.length, 2 * CELL_PAD + CHIP_H, 2 * CELL_PAD + LINE * timeL.length, 2 * CELL_PAD + LINE * titleL.length + SMALL_LINE * noteL.length), p = [];
            eHeads.forEach((_, c) => p.push(rounded({ x: eX[c], y: ey, width: eW[c], height }, c === 0 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            p.push(label('E' + e.number, eX[0] + CELL_PAD, ey + CELL_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }));
            runL.forEach((l, j) => p.push(label(l, eX[1] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink, e.runAt < 0 ? { opacity: .75 } : {})));
            p.push(...chip(e.type, eX[2] + CELL_PAD, ey + CELL_PAD));
            timeL.forEach((l, j) => p.push(label(l, eX[3] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            titleL.forEach((l, j) => p.push(label(l, eX[4] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            noteL.forEach((l, j) => p.push(label(l, eX[4] + CELL_PAD, ey + CELL_PAD + LINE * titleL.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            const el = byKey.get(e.key), b = { x: left, y: ey, width: bandW, height }, description = `Event E${e.number}: ${e.title}; ${e.type}; run ${runName(e)}` + (e.time ? `; ${e.time}` : '');
            out.push(el ? changed(el, b, p, description) : mark(owner, view, 'runlin-event-' + e.number, b, p, description));
            ey += height;
        });
        end = ey;
        y = end + BLOCK_GAP;
    }
    // Elements whose kind is missing or unknown: a heading and one entry of written text for each.
    if (result.others.length) {
        heading('Kind missing or unknown', 'runlin-others');
        for (const o of result.others) {
            const text = o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)'), lines = wrap(text, bandW - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y, width: bandW, height };
            const p = lines.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, text) : mark(owner, view, 'runlin-others-' + o.key, b, p, text));
            y += height;
        }
        end = y;
        y += BLOCK_GAP;
    }
    // The caption under the last block, and the notes to the right.
    const caption = runlinCaption(result), strip = { x: left, y: end + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'runlin-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + bandW + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * prov.record@1 (catalogue C092): one provenance record. A header band holds the name of the record and the note. Three horizontal bands stand from top to bottom, the agents, the activities and the entities, each a row of boxes of one width and one height in the
 * order written, centred in the width of the record; a word in the rail on the left names the band. An entity is a box with rounded corners, an activity a box with square corners and an agent a box with square corners and a filled triangle in its top right corner; every
 * box carries its number (E, T or A) and the written kind word, its title, its id, an activity its started and ended texts, and the note. A relation whose two ends match two different elements is a straight line from the edge of its from box to the edge of its to box with a
 * filled arrowhead at the to end and a badge with its number (R1, R2) on the line. The ends of a line are placed by a fixed rule (five places along each edge, the first pair that keeps clear of the boxes in a band between and of the other ends on the same edge), a line
 * that cannot avoid a box passes behind it, and a badge stands where it is clear of every box, every other line and every earlier badge. The Relations table under a key of the three box shapes lists every relation (No., Type, From, To, Role, Time, Note), so no authored text is
 * ever left out for lack of room; an end that matches no element is shown as written with the words no element, and then the line is not drawn. A caption gives the counts. The matches, the numbers, the caption and the checks come from computeProv (the rules are in PROV-RULES.md);
 * the record only writes down what the author wrote: nothing here checks that anything happened or that the provenance is true. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-provenance.md. Boxes and rows grow to hold every word. Notes stand to the right.
 */
function provRecord(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeProv(objects.map(n => { const x = object(metadata(n.definition.record, 'x_prov')); return { ...x, key: key(n), title: titleOf(n.definition.record) }; }), { record: options.prov_record });
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', note = trimmed(options.prov_note), record = result.record;
    const PAD = 12, BOX_PAD = 8, CARD_PAD = 8, TITLE = 13, SMALL = 11, TEXT = 12, LINE = 15, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, BOX_MIN = 150, GAP = 48, RAIL = 96, LINE_GAP = 80, HEAD_LEN = 10, HEAD_HALF = 5, BADGE_R = 12, ANCHOR_GAP = 14, MARGIN = 4, CLEAR = BADGE_R + 2;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', slate = '#64748b', brown = '#a16207', grey = '#475569';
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width), need = (w) => w + 2 * CELL_PAD, r2 = (v) => Math.round(v * 100) / 100;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, { things, relations } = result;
    const KINDS = ['agent', 'activity', 'entity'], PREFIX = { agent: 'A', activity: 'T', entity: 'E' }, NAMES = { agent: 'Agents', activity: 'Activities', entity: 'Entities' };
    // The width of every box and its text lines: the number and kind word, the title, the id, started and ended (an activity) and the note.
    const head = (t) => (PREFIX[t.kind] ?? '') + t.number + ' ' + t.kind, startText = (t) => t.started ? 'started: ' + t.started : '', endText = (t) => t.ended ? 'ended: ' + t.ended : '';
    const boxW = Math.max(BOX_MIN, 2 * BOX_PAD + Math.max(0, ...things.flatMap(t => [widest(t.title, TEXT), widest(t.id, SMALL), widest(t.note, SMALL), widest(startText(t), SMALL), widest(endText(t), SMALL), whole(head(t), SMALL)])));
    const parts = (t) => { const w = boxW - 2 * BOX_PAD; return { title: wrap(t.title, w, TEXT), id: wrap(t.id, w, SMALL), started: wrap(startText(t), w, SMALL), ended: wrap(endText(t), w, SMALL), note: wrap(t.note, w, SMALL) }; };
    const boxH = (t) => { const p = parts(t); return 2 * BOX_PAD + SMALL_LINE + LINE * p.title.length + SMALL_LINE * (p.id.length + p.started.length + p.ended.length + p.note.length); };
    const bands = KINDS.map(k => things.map((t, at) => ({ t, at })).filter(x => x.t.kind === k));
    const rowH = bands.map(b => b.length ? Math.max(...b.map(x => boxH(x.t))) : MIN_ROW), rowW = bands.map(b => b.length * boxW + Math.max(0, b.length - 1) * GAP);
    // The Relations table: the columns No., Type, From, To, Role, Time, Note; the last takes what the record has left.
    const eHeads = ['No.', 'Type', 'From', 'To', 'Role', 'Time', 'Note'], drawn = (r) => r.fromAt >= 0 && r.toAt >= 0 && r.fromAt !== r.toAt;
    const relEnd = (at, text) => at >= 0 ? (PREFIX[things[at].kind] ?? '') + things[at].number + ' ' + things[at].title : text ? 'no element: ' + text : 'no element written', typeText = (r) => r.type || 'no type written';
    const noteLines = (r, w) => ({ title: wrap(r.title, w, TEXT), note: wrap(r.note, w, SMALL), skipped: drawn(r) ? [] : ['line not drawn'] });
    const tW = [Math.max(44, need(whole('R' + relations.length, TEXT))), Math.max(100, need(Math.max(0, ...relations.map(r => widest(typeText(r), TEXT))))), Math.max(150, need(Math.max(0, ...relations.map(r => widest(relEnd(r.fromAt, r.from), TEXT))))), Math.max(150, need(Math.max(0, ...relations.map(r => widest(relEnd(r.toAt, r.to), TEXT))))), Math.max(100, need(Math.max(0, ...relations.map(r => widest(r.role, TEXT))))), Math.max(100, need(Math.max(0, ...relations.map(r => widest(r.time, TEXT)))))];
    const tMin = !relations.length ? 0 : tW.reduce((a, b) => a + b, 0) + Math.max(200, need(Math.max(0, ...relations.map(r => Math.max(widest(r.title, TEXT), widest(r.note, SMALL))))));
    const keyItems = [['entity', 'entity: rounded corners'], ['activity', 'activity: square corners'], ['agent', 'agent: marked corner']], keyW = keyItems.reduce((s, k) => s + 24 + 6 + whole(k[1], SMALL) + 24, -24);
    const bandW = Math.max(RAIL + Math.max(0, ...rowW), tMin, keyW, 360, widest(record, 16) + 2 * PAD, widest(note, SMALL) + 2 * PAD), bandText = bandW - 2 * PAD, contentW = bandW - RAIL;
    tW.push(bandW - tW.reduce((a, b) => a + b, 0));
    const tX = tW.map((_, c) => left + tW.slice(0, c).reduce((a, b) => a + b, 0));
    const recLines = record ? wrap(record, bandText, 16) : [], noteL = note ? wrap(note, bandText, SMALL) : [];
    let y = top, end = top;
    // The header band: the record name, then the note.
    if (recLines.length || noteL.length) {
        const blocks = [recLines.length ? 20 * recLines.length : 0, SMALL_LINE * noteL.length].filter(h => h > 0);
        const height = CARD_PAD + blocks.reduce((a, b) => a + b, 0) + 4 * Math.max(0, blocks.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        recLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += recLines.length ? 20 * recLines.length + 4 : 0;
        noteL.forEach((l, j) => prims.push(label(l, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        out.push(mark(owner, view, 'prov-band', b, prims, [record ? 'Record: ' + record : '', note].filter(Boolean).join('. ')));
        end = top + height;
        y = end + BLOCK_GAP;
    }
    // The boxes: row k starts at rowTop[k]; the row is centred in the width of the record.
    const rowTop = rowH.map((_, k) => y + rowH.slice(0, k).reduce((a, b) => a + b, 0) + LINE_GAP * k), boxes = new Map(), bandOf = new Map(), place = new Map();
    bands.forEach((b, k) => { const x0 = left + RAIL + r2((contentW - rowW[k]) / 2); b.forEach((x, i) => { boxes.set(x.at, { x: r2(x0 + i * (boxW + GAP)), y: rowTop[k], width: boxW, height: rowH[k] }); bandOf.set(x.at, k); place.set(x.at, i); }); });
    // The lines. Cross-band: from the bottom edge of the upper box to the top edge of the lower box; same band: from the right edge of the left box to the left edge of the right box. Each end is one of five places (1/2, 1/4, 3/4, 1/8, 7/8 of the edge);
    // the pairs are tried in the order of the sum of their places, then of the first; the first pair that keeps clear (MARGIN) of the boxes of a band between the two ends and 14 from every earlier end on the same edge (and, for a line inside one band, 14 from the height of every earlier line of that band) is taken, else the first that keeps 14 from the earlier ends, else the middles.
    const FR = [1 / 2, 1 / 4, 3 / 4, 1 / 8, 7 / 8], PAIRS = [0, 1, 2, 3, 4].flatMap(a => [0, 1, 2, 3, 4].map(b => [a, b])).sort((p, q) => p[0] + p[1] - q[0] - q[1] || p[0] - q[0]);
    const crosses = (a, z, rects) => rects.some(q => {
        const x0 = q.x - MARGIN, x1 = q.x + q.width + MARGIN, y0 = q.y - MARGIN, y1 = q.y + q.height + MARGIN, dx = z[0] - a[0], dy = z[1] - a[1];
        let t0 = 0, t1 = 1;
        for (const [p, d] of [[-dx, a[0] - x0], [dx, x1 - a[0]], [-dy, a[1] - y0], [dy, y1 - a[1]]]) {
            if (Math.abs(p) < 1e-9) {
                if (d < 0)
                    return false;
            }
            else if (p < 0)
                t0 = Math.max(t0, d / p);
            else
                t1 = Math.min(t1, d / p);
        }
        return t0 < t1 - 1e-6;
    });
    const edges = new Map(), lines = [];
    for (const r of relations) {
        if (!drawn(r))
            continue;
        const ba = bandOf.get(r.fromAt), bz = bandOf.get(r.toAt), A = boxes.get(r.fromAt), Z = boxes.get(r.toAt);
        let pa, pz, ka, kz, between = [];
        if (ba !== bz) {
            const upper = ba < bz ? A : Z, lower = ba < bz ? Z : A, uk = ba < bz ? r.fromAt : r.toAt, lk = ba < bz ? r.toAt : r.fromAt, um = (f) => [r2(upper.x + f * upper.width), upper.y + upper.height], lm = (f) => [r2(lower.x + f * lower.width), lower.y];
            [pa, pz] = ba < bz ? [um, lm] : [lm, um];
            ka = (ba < bz ? uk + 'b' : lk + 't');
            kz = (ba < bz ? lk + 't' : uk + 'b');
            if (Math.abs(ba - bz) === 2)
                between = bands[1].map(x => boxes.get(x.at));
        }
        else {
            const rightward = place.get(r.fromAt) < place.get(r.toAt), from = (f) => [rightward ? A.x + A.width : A.x, r2(A.y + f * A.height)], to = (f) => [rightward ? Z.x : Z.x + Z.width, r2(Z.y + f * Z.height)];
            pa = from;
            pz = to;
            ka = r.fromAt + (rightward ? 'r' : 'l');
            kz = r.toAt + (rightward ? 'l' : 'r');
        }
        const sameBand = ba === bz, free = (k, v) => (edges.get(k) ?? []).every(o => Math.abs(o - v) >= ANCHOR_GAP), coord = (k, p) => k.endsWith('b') || k.endsWith('t') ? p[0] : p[1];
        const ends = (i, j) => ({ a: pa(FR[i]), z: pz(FR[sameBand ? i : j]) });
        const fits = (i, j, avoid) => { if (sameBand && i !== j)
            return false; const e = ends(i, j); return free(ka, coord(ka, e.a)) && free(kz, coord(kz, e.z)) && (!sameBand || free('row' + ba, e.a[1])) && (!avoid || !crosses(e.a, e.z, between)); };
        const pick = PAIRS.find(([i, j]) => fits(i, j, true)) ?? PAIRS.find(([i, j]) => fits(i, j, false)) ?? [0, 0], e = ends(pick[0], pick[1]);
        (edges.get(ka) ?? edges.set(ka, []).get(ka)).push(coord(ka, e.a));
        (edges.get(kz) ?? edges.set(kz, []).get(kz)).push(coord(kz, e.z));
        if (sameBand)
            (edges.get('row' + ba) ?? edges.set('row' + ba, []).get('row' + ba)).push(e.a[1]);
        lines.push({ r, a: e.a, z: e.z });
    }
    // The line, then its filled arrowhead (10 long, 5 to each side) with the tip at the to end.
    const lineOut = [], badgeOut = [];
    for (const d of lines) {
        const len = Math.hypot(d.z[0] - d.a[0], d.z[1] - d.a[1]) || 1, ux = (d.z[0] - d.a[0]) / len, uy = (d.z[1] - d.a[1]) / len, base = [r2(d.z[0] - HEAD_LEN * ux), r2(d.z[1] - HEAD_LEN * uy)];
        const prims = [line(d.a, base, slate, 1.5), polygon([d.z, [r2(base[0] - HEAD_HALF * uy), r2(base[1] + HEAD_HALF * ux)], [r2(base[0] + HEAD_HALF * uy), r2(base[1] - HEAD_HALF * ux)]], slate, slate, 1)];
        const q = (n) => (PREFIX[things[n].kind] ?? '') + things[n].number;
        lineOut.push(mark(owner, view, 'prov-line-' + d.r.number, { x: Math.min(d.a[0], d.z[0]), y: Math.min(d.a[1], d.z[1]), width: Math.abs(d.z[0] - d.a[0]), height: Math.abs(d.z[1] - d.a[1]) }, prims, `Relation R${d.r.number}: ${d.r.type || 'no type'} from ${q(d.r.fromAt)} to ${q(d.r.toAt)}`));
    }
    // The badges, in the order of the relations: on the line, from its middle outwards in steps of 4 (first on, then back), the first place whose centre is 13 from every box, 13 from every other line and 24 from every earlier badge; none clear: the middle.
    const rects = [...boxes.values()], dist = (c, a, z) => { const dx = z[0] - a[0], dy = z[1] - a[1], t = Math.max(0, Math.min(1, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(c[0] - a[0] - t * dx, c[1] - a[1] - t * dy); };
    const toRect = (c, q) => Math.hypot(c[0] - Math.min(Math.max(c[0], q.x), q.x + q.width), c[1] - Math.min(Math.max(c[1], q.y), q.y + q.height)), spots = [];
    for (const d of lines) {
        const len = Math.hypot(d.z[0] - d.a[0], d.z[1] - d.a[1]), at = (s) => [r2(d.a[0] + (d.z[0] - d.a[0]) * s / len), r2(d.a[1] + (d.z[1] - d.a[1]) * s / len)];
        const clear = (c) => rects.every(q => toRect(c, q) >= CLEAR) && lines.every(o => o === d || dist(c, o.a, o.z) >= CLEAR) && spots.every(o => Math.hypot(o[0] - c[0], o[1] - c[1]) >= 2 * BADGE_R + 2);
        const cands = [...Array(Math.ceil(len / 4) + 1).keys()].map(k => len / 2 + (k % 2 ? 4 * (k + 1) / 2 : -4 * k / 2)).filter(s => s > 0 && s < len).map(at);
        const c = cands.find(clear) ?? at(len / 2);
        spots.push(c);
        const bb = { x: r2(c[0] - BADGE_R), y: r2(c[1] - BADGE_R), width: 2 * BADGE_R, height: 2 * BADGE_R };
        badgeOut.push(mark(owner, view, 'prov-badge-' + d.r.number, bb, [oval(bb, '#ffffff', ink, 1.5), label('R' + d.r.number, c[0], r2(c[1] + 3), 9, ink, { 'font-weight': 700, 'text-anchor': 'middle' })], `Relation R${d.r.number}`));
    }
    // The boxes themselves, drawn over the lines; the rail with the band names.
    const boxOut = [], railOut = [];
    bands.forEach((b, k) => {
        railOut.push(mark(owner, view, 'prov-rail-' + k, { x: left, y: rowTop[k], width: RAIL - 12, height: 16 }, [label(NAMES[KINDS[k]], left, rowTop[k] + 13, 13, ink, { 'font-weight': 700 })], NAMES[KINDS[k]]));
        if (!b.length)
            railOut.push(mark(owner, view, 'prov-none-' + k, { x: left + RAIL, y: rowTop[k], width: contentW, height: MIN_ROW }, [label('none written', left + RAIL, rowTop[k] + 17, TEXT, ink, { opacity: .75 })], `No ${KINDS[k]} written`));
        for (const x of b) {
            const t = x.t, bx = boxes.get(x.at), p = parts(t), prims = [t.kind === 'entity' ? rounded(bx, '#eff6ff', blue, 14, 1.5) : t.kind === 'activity' ? box(bx, '#f1f5f9', grey, 1.5) : box(bx, '#fefce8', brown, 1.5)];
            if (t.kind === 'agent')
                prims.push(polygon([[bx.x + bx.width - 14, bx.y], [bx.x + bx.width, bx.y], [bx.x + bx.width, bx.y + 14]], brown, brown, 1));
            let ty = bx.y + BOX_PAD;
            prims.push(label(head(t), bx.x + BOX_PAD, ty + SMALL, SMALL, ink, { 'font-weight': 700 }));
            ty += SMALL_LINE;
            p.title.forEach((l, j) => prims.push(label(l, bx.x + BOX_PAD, ty + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
            ty += LINE * p.title.length;
            for (const [lines2, faint] of [[p.id, true], [p.started, false], [p.ended, false], [p.note, true]]) {
                lines2.forEach((l, j) => prims.push(label(l, bx.x + BOX_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, faint ? { opacity: .75 } : {})));
                ty += SMALL_LINE * lines2.length;
            }
            const e = byKey.get(t.key), description = `${t.kind[0].toUpperCase()}${t.kind.slice(1)} ${head(t).split(' ')[0]}: ${t.title}` + (t.id ? ` (${t.id})` : '');
            boxOut.push(e ? changed(e, bx, prims, description) : mark(owner, view, 'prov-box-' + x.at, bx, prims, description));
        }
    });
    out.push(...railOut, ...lineOut, ...boxOut, ...badgeOut);
    y = rowTop[2] + rowH[2];
    end = y;
    y += 24;
    // The key of the three box shapes.
    if (things.length) {
        let kx = left;
        const kp = [];
        for (const [k, text] of keyItems) {
            const s = { x: kx, y, width: 24, height: 14 };
            kp.push(k === 'entity' ? rounded(s, '#eff6ff', blue, 6, 1.5) : k === 'activity' ? box(s, '#f1f5f9', grey, 1.5) : box(s, '#fefce8', brown, 1.5));
            if (k === 'agent')
                kp.push(polygon([[kx + 16, y], [kx + 24, y], [kx + 24, y + 8]], brown, brown, 1));
            kp.push(label(text, kx + 30, y + 11, SMALL, ink));
            kx += 24 + 6 + whole(text, SMALL) + 24;
        }
        out.push(mark(owner, view, 'prov-key', { x: left, y, width: keyW, height: 14 }, kp, 'Key: ' + keyItems.map(k => k[1]).join('; ')));
        end = y + 14;
        y = end + BLOCK_GAP;
    }
    const heading = (text, id) => { out.push(mark(owner, view, id, { x: left, y, width: bandW, height: SMALL_LINE }, [label(text, left, y + SMALL, SMALL, ink, { 'font-weight': 700 })], text)); y += SMALL_LINE + 4; };
    // The Relations table: the head row, then one row for each relation in the order written.
    if (relations.length) {
        heading('Relations', 'prov-relations');
        const hp = [];
        eHeads.forEach((h, c) => { hp.push(rounded({ x: tX[c], y, width: tW[c], height: MIN_ROW }, '#f1f5f9', pale, 4, 1)); hp.push(label(h, tX[c] + CELL_PAD, y + CELL_PAD + SMALL + 2, SMALL, ink, { 'font-weight': 700 })); });
        out.push(mark(owner, view, 'prov-relations-head', { x: left, y, width: bandW, height: MIN_ROW }, hp, 'Columns: ' + eHeads.join(', ')));
        let ey = y + MIN_ROW;
        for (const r of relations) {
            const inner = (c) => tW[c] - 2 * CELL_PAD, tp = wrap(typeText(r), inner(1), TEXT), fr = wrap(relEnd(r.fromAt, r.from), inner(2), TEXT), to = wrap(relEnd(r.toAt, r.to), inner(3), TEXT), ro = wrap(r.role, inner(4), TEXT), ti = wrap(r.time, inner(5), TEXT), nl = noteLines(r, inner(6));
            const height = Math.max(MIN_ROW, ...[tp, fr, to, ro, ti].map(l => 2 * CELL_PAD + LINE * l.length), 2 * CELL_PAD + LINE * nl.title.length + SMALL_LINE * (nl.note.length + nl.skipped.length)), p = [];
            eHeads.forEach((_, c) => p.push(rounded({ x: tX[c], y: ey, width: tW[c], height }, c === 0 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            p.push(label('R' + r.number, tX[0] + CELL_PAD, ey + CELL_PAD + TEXT, TEXT, ink, { 'font-weight': 700 }));
            tp.forEach((l, j) => p.push(label(l, tX[1] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600, ...(r.type ? {} : { opacity: .75 }) })));
            fr.forEach((l, j) => p.push(label(l, tX[2] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink, r.fromAt < 0 ? { opacity: .75 } : {})));
            to.forEach((l, j) => p.push(label(l, tX[3] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink, r.toAt < 0 ? { opacity: .75 } : {})));
            ro.forEach((l, j) => p.push(label(l, tX[4] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            ti.forEach((l, j) => p.push(label(l, tX[5] + CELL_PAD, ey + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            let ny = ey + CELL_PAD;
            nl.title.forEach((l, j) => p.push(label(l, tX[6] + CELL_PAD, ny + TEXT + LINE * j, TEXT, ink)));
            ny += LINE * nl.title.length;
            [...nl.note, ...nl.skipped].forEach((l, j) => p.push(label(l, tX[6] + CELL_PAD, ny + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
            const el = byKey.get(r.key), b = { x: left, y: ey, width: bandW, height }, description = `Relation R${r.number}: ${typeText(r)}; ${relEnd(r.fromAt, r.from)} to ${relEnd(r.toAt, r.to)}`;
            out.push(el ? changed(el, b, p, description) : mark(owner, view, 'prov-relation-' + r.number, b, p, description));
            ey += height;
        }
        end = ey;
        y = end + BLOCK_GAP;
    }
    // Elements whose kind is missing or unknown: a heading and one entry of written text for each.
    if (result.others.length) {
        heading('Kind missing or unknown', 'prov-others');
        for (const o of result.others) {
            const text = o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)'), lines2 = wrap(text, bandW - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines2.length, b = { x: left, y, width: bandW, height };
            const p = lines2.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, text) : mark(owner, view, 'prov-others-' + o.key, b, p, text));
            y += height;
        }
        end = y;
        y += BLOCK_GAP;
    }
    // The caption under the last block, and the notes to the right.
    const caption = provCaption(result), strip = { x: left, y: end + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'prov-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + bandW + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * term.glossary@1 (catalogue C094): one linked glossary. A header band holds the name of the glossary, its scope and the note. One table lists the terms in the order written with the columns No. (T1, T2), Term (the preferred label in bold, then the id), Aliases (one on each
 * line), Definition (then, in smaller type, the source and the note), Scope, Status (a chip) and Links. The Links cell draws the links in the groups broader, narrower, related and replaced by as lines of the form "broader: T3 Water" (the number and the preferred label of the
 * matched term); a link that matches no term is drawn as written in a dashed box with the words not in this glossary. Under the table an indented outline, Broader and narrower, lists the terms by their broader and narrower links (the roots first, cycles broken at the first
 * repeat). A caption gives the counts. The matches, the numbers, the outline, the caption and the checks come from computeTerm (the rules are in TERM-RULES.md); the glossary only writes down what the author wrote: nothing here decides what a word means, judges a definition, merges
 * or equates terms or translates. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-terminology.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function termGlossary(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeTerm(objects.map(n => { const x = object(metadata(n.definition.record, 'x_term')); return { ...x, key: key(n), title: titleOf(n.definition.record) }; }), { record: options.term_record });
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', scope = trimmed(options.term_scope), note = trimmed(options.term_note), { record, terms } = result;
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, RCHIP_H = 20, HEAD = 15, BOX_PAD = 4, INDENT = 20, OUT_PAD = 2;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8', slate = '#7b8aa0';
    const dot = { draft: '#d97706', approved: '#16a34a', deprecated: '#dc2626' };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, chipW = (word) => whole(word, SMALL) + 26, step = (s) => s === 16 ? 20 : s === TITLE ? TITLE_LINE : s === TEXT ? LINE : SMALL_LINE;
    const NOT = 'not in this glossary';
    const text = (s, size = TEXT, bold = false, dim = false) => s ? [{ t: 'text', text: s, size, bold, dim }] : [];
    const linkText = (l) => l.at >= 0 ? [l.group + ':', 'T' + terms[l.at].number, terms[l.at].title].filter(Boolean).join(' ') : l.group + ': ' + l.text;
    const cols = [
        { head: 'No.', base: 44, cell: e => text('T' + e.number, TITLE, true) },
        { head: 'Term', base: 150, cell: e => [...text(e.title, TITLE, true), ...text(e.id, SMALL, false, true)] },
        { head: 'Aliases', base: 110, cell: e => e.aliases.flatMap(a => text(a)) },
        { head: 'Definition', base: 260, cell: e => [...text(e.definition), ...text(e.source ? 'Source: ' + e.source : '', SMALL, false, true), ...text(e.note ? 'Note: ' + e.note : '', SMALL, false, true)] },
        { head: 'Scope', base: 110, cell: e => text(e.scope) },
        { head: 'Status', base: 104, cell: e => e.status ? [{ t: 'chip', word: e.status, known: e.known }] : [] },
        { head: 'Links', base: 230, cell: e => e.links.map(l => ({ t: 'link', text: linkText(l), matched: l.at >= 0 })) },
    ];
    const need = (w) => w + 2 * CELL_PAD;
    const partW = (p) => p.t === 'text' ? widest(p.text, p.size) : p.t === 'chip' ? chipW(p.word) : widest(p.text, TEXT) + (p.matched ? 0 : 2 * BOX_PAD);
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const colW = cols.map((c, i) => Math.max(c.base, need(widest(c.head, SMALL)), ...terms.flatMap(e => c.cell(e).map(p => need(partW(p)))), i === 0 ? need(whole('T' + terms.length, TITLE)) : 0));
    const tableW = colW.reduce((a, b) => a + b, 0), outlineW = Math.max(0, ...result.outline.map(r => INDENT * r.depth + whole('T' + terms.length, TITLE) + 6 + widest(terms[r.at].title + (r.repeat ? ' (repeats)' : ''), TEXT)));
    const wide = Math.max(tableW, 360, widest(record, 16) + 2 * PAD, widest('Scope: ' + scope, TITLE) + 2 * PAD, widest(note, TITLE) + 2 * PAD, outlineW + 2 * PAD), bandText = wide - 2 * PAD;
    let y = top;
    // The header band: the glossary name, the scope line, then the note as written.
    const recordLines = record ? wrap(record, bandText, 16) : [], scopeLines = scope ? wrap('Scope: ' + scope, bandText, TITLE) : [], noteLines = note ? wrap(note, bandText, TITLE) : [];
    {
        const parts = [recordLines.length * 20, scopeLines.length * TITLE_LINE, noteLines.length * TITLE_LINE].filter(h => h > 0);
        if (parts.length) {
            const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * (parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: wide, height };
            const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
            let by = top + CARD_PAD;
            recordLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
            by += recordLines.length ? 20 * recordLines.length + 4 : 0;
            scopeLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
            by += scopeLines.length ? TITLE_LINE * scopeLines.length + 4 : 0;
            noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
            out.push(mark(owner, view, 'term-band', b, prims, [record ? 'Glossary: ' + record : '', scope ? 'Scope: ' + scope : '', note].filter(Boolean).join('. ')));
            y = top + height;
        }
    }
    // A section heading, and the words none written under it when the section has no entries.
    const heading = (title, id, empty) => {
        y += BLOCK_GAP;
        const hb = { x: left, y, width: wide, height: HEAD + 9 + (empty ? 22 : 0) };
        out.push(mark(owner, view, id, hb, [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 }), ...(empty ? [label('none written', left + PAD, y + HEAD + 9 + 14, TEXT, ink, { opacity: .75 })] : [])], empty ? `${title}: none written` : title));
        y += hb.height;
    };
    heading('Terms', 'term-terms', !terms.length);
    if (terms.length) {
        const W = tableW, colX = colW.map((_, c) => left + colW.slice(0, c).reduce((a, b) => a + b, 0));
        const headLines = cols.map((c, i) => wrap(c.head, colW[i] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
        const headPrims = [];
        cols.forEach((_, c) => {
            headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
            headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
        });
        out.push(mark(owner, view, 'term-head', { x: left, y, width: W, height: headH }, headPrims, 'Columns: ' + cols.map(c => c.head).join(', ')));
        y += headH;
        terms.forEach((e, i) => {
            // The cells of a row: the parts of each cell stand one under the other; a text part is wrapped at the width of the column less 12, a dashed link box at that width less 8.
            const cells = cols.map((c, ci) => c.cell(e).map(p => {
                const inner = colW[ci] - 2 * CELL_PAD, lines = p.t === 'text' ? wrap(p.text, inner, p.size) : p.t === 'link' ? wrap(p.text, inner - (p.matched ? 0 : 2 * BOX_PAD), TEXT) : [];
                return { p, lines, height: p.t === 'text' ? step(p.size) * lines.length : p.t === 'chip' ? RCHIP_H : p.matched ? LINE * lines.length : 2 * BOX_PAD + LINE * lines.length + SMALL_LINE + 2 };
            }));
            const height = Math.max(MIN_ROW, ...cells.map(c => 2 * CELL_PAD + c.reduce((a, x) => a + x.height, 0))), rb = { x: left, y, width: W, height }, prims = [];
            cols.forEach((_, c) => prims.push(rounded({ x: colX[c], y, width: colW[c], height }, c < 2 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
            cells.forEach((cell, ci) => {
                let ty = y + CELL_PAD;
                const cx = colX[ci] + CELL_PAD;
                for (const { p, lines, height: h } of cell) {
                    if (p.t === 'text')
                        lines.forEach((l, j) => prims.push(label(l, cx, ty + p.size + step(p.size) * j, p.size, ink, { ...(p.bold ? { 'font-weight': 700 } : {}), ...(p.dim ? { opacity: .75 } : {}) })));
                    else if (p.t === 'chip') {
                        const colour = p.known ? dot[p.word] : line_;
                        prims.push(rounded({ x: cx, y: ty, width: chipW(p.word), height: RCHIP_H }, '#ffffff', colour, 10, 1.5), oval({ x: cx + 6, y: ty + 6, width: 8, height: 8 }, colour, colour, 1), label(p.word, cx + 18, ty + 14, SMALL, ink, { 'font-weight': 700 }));
                    }
                    else if (p.matched)
                        lines.forEach((l, j) => prims.push(label(l, cx, ty + TEXT + LINE * j, TEXT, ink)));
                    else {
                        prims.push(rounded({ x: cx, y: ty, width: colW[ci] - 2 * CELL_PAD, height: h - 2 }, '#ffffff', slate, 4, 1.5, '4 3'));
                        lines.forEach((l, j) => prims.push(label(l, cx + BOX_PAD, ty + BOX_PAD + TEXT + LINE * j, TEXT, ink)));
                        prims.push(label(NOT, cx + BOX_PAD, ty + BOX_PAD + LINE * lines.length + SMALL, SMALL, ink, { opacity: .75 }));
                    }
                    ty += h;
                }
            });
            const el = byKey.get(e.key), d = `T${e.number}: ${e.title}` + (e.status ? `; ${e.status}` : '');
            out.push(el ? changed(el, rb, prims, d) : mark(owner, view, `term-row-${i}`, rb, prims, d));
            y += height;
        });
    }
    // The outline Broader and narrower: one line for each term, indented by its depth, the number in bold and the preferred label; a repeat (a cycle) carries the words (repeats).
    heading('Broader and narrower', 'term-outline', !terms.length);
    const numW = whole('T' + terms.length, TITLE) + 6;
    result.outline.forEach((r, i) => {
        const t = terms[r.at], x = left + INDENT * r.depth, lines = wrap(t.title + (r.repeat ? ' (repeats)' : ''), wide - INDENT * r.depth - numW, TEXT), height = 2 * OUT_PAD + LINE * Math.max(1, lines.length), b = { x: left, y, width: wide, height };
        const p = [label('T' + t.number, x, y + OUT_PAD + TITLE, TITLE, ink, { 'font-weight': 700 }), ...lines.map((l, j) => label(l, x + numW, y + OUT_PAD + TEXT + LINE * j, TEXT, ink))];
        out.push(mark(owner, view, 'term-out-' + i, b, p, `${'  '.repeat(r.depth)}T${t.number} ${t.title}${r.repeat ? ' (repeats)' : ''}`));
        y += height;
    });
    // Elements whose kind is missing or unknown.
    if (result.others.length) {
        heading('Kind missing or unknown', 'term-others', false);
        result.others.forEach(o => {
            const lines = wrap(o.title + (o.kind ? ` (kind written: ${o.kind})` : ' (no kind written)'), wide - 2 * PAD, TEXT), height = 2 * 2 + LINE * lines.length, b = { x: left, y, width: wide, height };
            const p = lines.map((l, j) => label(l, left + PAD, y + 2 + TEXT + LINE * j, TEXT, ink)), el = byKey.get(o.key);
            out.push(el ? changed(el, b, p, o.title) : mark(owner, view, 'term-other-' + o.key, b, p, o.title));
            y += height;
        });
    }
    // The caption under the last section, and the notes to the right.
    const caption = termCaption(result), strip = { x: left, y: y + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'term-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * csf.profile@1 (catalogue C105): one cybersecurity current and target profile. A header band holds the profile name, the ladder of state names (the author's csf_levels, lowest first, left to right) and the
 * note as written; under it stands one table with the columns Outcome, Current, Target, Gap, Evidence and Action. The outcomes stand in the order written under full-width function headings (consecutive outcomes with
 * the same function text share one). The Current and Target cells show the state name and a ladder of small boxes, one for each level, filled up to the state (with a dark ink, or the accent of the theme under a dark theme) and empty after it, so that the
 * two can be compared by eye; the Gap cell holds the word below target, at target or above target (nothing when a state is missing or not a level). A caption gives the counts. The levels, the rows, the gap words,
 * the caption and the checks come from computeCsf (the rules are in CSF-RULES.md); nothing here certifies a profile, scores it or says that it is complete. Every number is a fixed constant or the label estimate
 * (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-csf-profile.md. Columns and rows grow to hold every word. Notes stand to the right.
 */
function csfProfile(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const result = computeCsf(objects.map(n => { const x = object(metadata(n.definition.record, 'x_csf')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, outcome: x.outcome, function: x.function, category: x.category, current: x.current, target: x.target, evidence: x.evidence, action: x.action, note: x.note }; }), options.csf_profile, options.csf_levels);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', profile = trimmed(options.csf_profile), note = trimmed(options.csf_note);
    const PAD = 12, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, CELL_PAD = 6, MIN_ROW = 28, BLOCK_GAP = 16, BOX = 10, BOX_GAP = 2, CHIP_MAX = 200, CHIP_PAD = 8, ARROW = 18, GAP_SLACK = 12;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
    // Dark theme: the dark-surface mapping (darkSurfaces) turns every fill lighter than 0.97 into the surface and every line lighter than 0.6 into the rule colour, so a box filled with the theme's own ink would vanish.
    // Under a dark theme the ladder boxes and the arrows therefore take the accent of the theme (a mid-tone that the mapping leaves alone); under any other theme they take the dark ink.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), boxInk = theme?.dark ? theme.accent : ink;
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const rows = result.rows, levels = result.levels, n = levels.length, left = frame.x + 32, top = frame.y + 64;
    const stripW = n ? n * BOX + (n - 1) * BOX_GAP : 0;
    const stateName = (r, which) => { const level = which === 'current' ? r.currentLevel : r.targetLevel; return level >= 0 ? levels[level] : r[which]; };
    // The columns: a base width, or more when one word of the column (or of its heading) is wider than the room for text.
    const heads = ['Outcome', 'Current', 'Target', 'Gap', 'Evidence', 'Action'], base = [220, 120, 120, 96, 160, 160];
    const need = (w) => w + 2 * CELL_PAD;
    const outW = Math.max(base[0], need(widest('Outcome', SMALL)), ...rows.flatMap(r => [widest(r.outcome, TITLE), widest(r.title, TEXT), widest(r.category ? 'Category: ' + r.category : '', SMALL), widest(r.note, SMALL)].map(need)));
    const stateW = Math.max(base[1], need(stripW), need(widest('Current', SMALL)), ...rows.flatMap(r => [widest(stateName(r, 'current'), TEXT), widest(stateName(r, 'target'), TEXT)].map(need)));
    const gapW = Math.max(base[3], need(widest('Gap', SMALL)), need(Math.max(whole('below target', TEXT), whole('at target', TEXT), whole('above target', TEXT))) + GAP_SLACK);
    const evW = Math.max(base[4], ...rows.map(r => need(widest(r.evidence, TEXT))), need(widest('Evidence', SMALL)));
    const actW = Math.max(base[5], ...rows.map(r => need(widest(r.action, TEXT))), need(widest('Action', SMALL)));
    const headingNeed = Math.max(0, ...rows.map(r => need(widest(r.function, TITLE))), need(widest('No function written', TITLE)));
    let colW = [outW, stateW, stateW, gapW, evW, actW];
    const sum = () => colW.reduce((a, b) => a + b, 0);
    if (sum() < headingNeed)
        colW = [outW + headingNeed - sum(), stateW, stateW, gapW, evW, actW];
    const tableW = sum(), tableX = left, colX = colW.map((_, c) => tableX + colW.slice(0, c).reduce((a, b) => a + b, 0));
    // The header band: the profile name, the ladder of level names, then the note as written.
    const chips = levels.map(name => { const lines = wrap(name, CHIP_MAX - 2 * CHIP_PAD, TEXT); return { name, lines, width: Math.max(...lines.map(l => whole(l, TEXT))) + 2 * CHIP_PAD, height: Math.max(24, 10 + LINE * lines.length) }; });
    const bandW = Math.max(tableW, 360, whole(profile, 16) > 0 ? widest(profile, 16) + 2 * PAD : 0, widest(note, TITLE) + 2 * PAD, ...chips.map(c => c.width + 2 * PAD)), bandText = bandW - 2 * PAD;
    const profileLines = profile ? wrap(profile, bandText, 16) : [], noteLines = note ? wrap(note, bandText, TITLE) : [];
    // The ladder of names: left to right from the left of the text area; a chip that would pass the right edge starts a new line of chips (6 below the tallest of the line before).
    const chipPlaces = [];
    let cx = 0, cy = 0, lineH = 0, ladderH = 0;
    chips.forEach((c, i) => {
        if (i > 0 && cx + ARROW + c.width > bandText) {
            cy += lineH + 6;
            cx = 0;
            lineH = 0;
            chipPlaces.push({ x: cx, y: cy, chip: c, arrow: false });
        }
        else if (i > 0) {
            cx += ARROW;
            chipPlaces.push({ x: cx, y: cy, chip: c, arrow: true });
        }
        else
            chipPlaces.push({ x: 0, y: 0, chip: c, arrow: false });
        cx += c.width;
        lineH = Math.max(lineH, c.height);
        ladderH = cy + lineH;
    });
    let y = top;
    if (profileLines.length || chips.length || noteLines.length) {
        const parts = [profileLines.length ? 20 * profileLines.length : 0, ladderH, TITLE_LINE * noteLines.length].filter(h => h > 0);
        const height = CARD_PAD + parts.reduce((a, b) => a + b, 0) + 4 * Math.max(0, parts.length - 1) + CARD_PAD, b = { x: left, y: top, width: bandW, height };
        const prims = [rounded(b, '#eff6ff', blue, 8, 1.5)];
        let by = top + CARD_PAD;
        profileLines.forEach((l, j) => prims.push(label(l, left + PAD, by + 16 + 20 * j, 16, ink, { 'font-weight': 700 })));
        by += profileLines.length ? 20 * profileLines.length + 4 : 0;
        for (const p of chipPlaces) {
            const bx = left + PAD + p.x, bb = { x: bx, y: by + p.y, width: p.chip.width, height: p.chip.height };
            prims.push(rounded(bb, '#ffffff', pale, 6, 1));
            p.chip.lines.forEach((l, j) => prims.push(label(l, bx + CHIP_PAD, by + p.y + 5 + TEXT + LINE * j, TEXT, ink)));
            if (p.arrow) {
                const ay = by + p.y + p.chip.height / 2;
                prims.push(path(`M${bx - ARROW + 3},${ay}H${bx - 3}`, 'none', boxInk, 1.5), polygon([[bx - 2, ay], [bx - 7, ay - 3], [bx - 7, ay + 3]], boxInk, boxInk, 1));
            }
        }
        by += ladderH ? ladderH + 4 : 0;
        noteLines.forEach((l, j) => prims.push(label(l, left + PAD, by + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'csf-band', b, prims, [profile ? 'Profile: ' + profile : '', levels.length ? 'Levels: ' + levels.join(', ') : '', note].filter(Boolean).join('. ')));
        y = top + height + BLOCK_GAP;
    }
    // The header row.
    const headLines = heads.map((h, c) => wrap(h, colW[c] - 2 * CELL_PAD, SMALL)), headH = Math.max(28, 2 * CELL_PAD + SMALL_LINE * Math.max(...headLines.map(h => h.length)));
    const headPrims = [];
    heads.forEach((_, c) => {
        headPrims.push(rounded({ x: colX[c], y, width: colW[c], height: headH }, '#f1f5f9', pale, 4, 1));
        headLines[c].forEach((l, j) => headPrims.push(label(l, colX[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700 })));
    });
    const bodyOut = [];
    bodyOut.push(mark(owner, view, 'csf-head', { x: tableX, y, width: tableW, height: headH }, headPrims, 'Columns: ' + heads.join(', ')));
    // The rows: a heading row where one starts, then the row, as high as its tallest cell.
    let ry = y + headH, headings = 0;
    rows.forEach((r, i) => {
        if (r.heading !== 'none') {
            const text = r.heading === 'function' ? r.function : 'No function written', lines = wrap(text, tableW - 2 * CELL_PAD, TITLE), height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * lines.length), hb = { x: tableX, y: ry, width: tableW, height };
            bodyOut.push(mark(owner, view, 'csf-function-' + headings++, hb, [rounded(hb, '#f1f5f9', line_, 4, 1), ...lines.map((l, j) => label(l, tableX + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 }))], 'Function: ' + text));
            ry += height;
        }
        const idLines = r.outcome ? wrap(r.outcome, colW[0] - 2 * CELL_PAD, TITLE) : [], titleLines = r.title ? wrap(r.title, colW[0] - 2 * CELL_PAD, TEXT) : [];
        const catLines = r.category ? wrap('Category: ' + r.category, colW[0] - 2 * CELL_PAD, SMALL) : [], noteL = r.note ? wrap(r.note, colW[0] - 2 * CELL_PAD, SMALL) : [];
        const curLines = wrap(stateName(r, 'current'), stateW - 2 * CELL_PAD, TEXT), tarLines = wrap(stateName(r, 'target'), stateW - 2 * CELL_PAD, TEXT);
        const gapLines = r.gap ? wrap(r.gap, gapW - 2 * CELL_PAD, TEXT) : [], evLines = wrap(r.evidence, evW - 2 * CELL_PAD, TEXT), actLines = wrap(r.action, actW - 2 * CELL_PAD, TEXT);
        const stateH = (l) => n ? 2 * CELL_PAD + LINE * l.length + (l.length ? 4 : 0) + BOX : 2 * CELL_PAD + LINE * l.length;
        const height = Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * idLines.length + LINE * titleLines.length + SMALL_LINE * (catLines.length + noteL.length), stateH(curLines), stateH(tarLines), 2 * CELL_PAD + LINE * gapLines.length, 2 * CELL_PAD + LINE * evLines.length, 2 * CELL_PAD + LINE * actLines.length);
        const rb = { x: tableX, y: ry, width: tableW, height }, p = [];
        heads.forEach((_, c) => p.push(rounded({ x: colX[c], y: ry, width: colW[c], height }, c === 0 ? '#f1f5f9' : '#ffffff', pale, 4, 1)));
        let ty = ry + CELL_PAD;
        idLines.forEach((l, j) => p.push(label(l, colX[0] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
        ty += TITLE_LINE * idLines.length;
        titleLines.forEach((l, j) => p.push(label(l, colX[0] + CELL_PAD, ty + TEXT + LINE * j, TEXT, ink)));
        ty += LINE * titleLines.length;
        [...catLines, ...noteL].forEach((l, j) => p.push(label(l, colX[0] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        [[1, curLines, r.currentLevel], [2, tarLines, r.targetLevel]].forEach(([c, lines, level]) => {
            lines.forEach((l, j) => p.push(label(l, colX[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
            const sy = ry + CELL_PAD + LINE * lines.length + (lines.length ? 4 : 0);
            for (let k = 0; k < n; k++)
                p.push(rounded({ x: colX[c] + CELL_PAD + k * (BOX + BOX_GAP), y: sy, width: BOX, height: BOX }, k <= level ? boxInk : 'none', boxInk, 1, 1));
        });
        gapLines.forEach((l, j) => p.push(label(l, colX[3] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink, { 'font-weight': 600 })));
        evLines.forEach((l, j) => p.push(label(l, colX[4] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        actLines.forEach((l, j) => p.push(label(l, colX[5] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, ink)));
        const e = byKey.get(r.key), description = `Outcome ${r.outcome || '-'}: ${r.title}; current ${stateName(r, 'current') || 'not written'}, target ${stateName(r, 'target') || 'not written'}${r.gap ? '; ' + r.gap : ''}`;
        bodyOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'csf-row-' + i, rb, p, description));
        ry += height;
    });
    // The caption under the table, and the notes to the right.
    const caption = csfCaption(result), strip = { x: left, y: ry + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(...bodyOut, mark(owner, view, 'csf-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + Math.max(bandW, tableW) + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return out;
}
/**
 * qfd.house@1 (catalogue C067): one house of quality. The needs stand as rows (title, note and weight on the left), the characteristics as columns of one common width (the heading holds the direction
 * glyph, the title, the unit and the note), the cell where a need and a characteristic meet shows the number written on the need with a ring style (1 open circle, 3 double ring, 9 filled circle;
 * any other number is the number alone), the bottom row Importance holds the sum of weight x number over the needs, and above the headings stands the roof: a triangle whose diamond cells hold a plus or a
 * minus for each pair of characteristics the author correlated. The cells, the importance and the checks come from computeQfd (the rules are in QFD-RULES.md). All text is drawn: a text that has no place
 * in the house is drawn under it as written. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-qfd.md.
 * Notes stand to the right.
 */
function qfdHouse(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, objects, all), b = endEntry(edge, 1, objects, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const result = computeQfd(objects.map(n => { const x = object(metadata(n.definition.record, 'x_qfd')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, weight: x.weight, unit: x.unit, direction: x.direction, note: x.note, links: x.links }; }), linkEnds.flatMap(([e, p]) => p ? [{ key: key(e), from: key(p[0]), to: key(p[1]), correlation: object(metadata(e.definition.record, 'x_qfd')).correlation }] : []), options.qfd_strengths);
    const LEFT = 32, TOP = 64, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, MIN_ROW = 40, FOOT = 36, GLYPH_BAND = 22, MIN_COL = 72, SYMBOL = 18, SYMBOL_GAP = 6, BLOCK_GAP = 12;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1';
    // Dark theme: a drawn stroke is not recoloured by the theme as text is, so the symbols and glyphs take the ink of the theme themselves.
    const theme = themeInfo(pathValue(viewProperties, 'style.theme')), symInk = theme?.dark ? theme.ink : ink;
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const whole = (text, size) => graphLabelBounds(text, 0, 0, size).width;
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const needs = result.needs, chars = result.chars, c = chars.length;
    const weightText = (n) => n.weight !== undefined ? qfdNumber(n.weight) : n.written;
    const cellWidth = (v) => v === undefined ? 0 : qfdBand(v) ? SYMBOL + SYMBOL_GAP + Math.ceil(whole(qfdNumber(v), SMALL)) : Math.ceil(whole(qfdNumber(v), TITLE));
    // The widths: the need column, the weight column and ONE width for every characteristic column (so that the roof cells are diamonds).
    let needW = 180;
    for (const n of needs)
        needW = Math.max(needW, Math.ceil(widest(n.title, TITLE)) + 2 * CELL_PAD, Math.ceil(widest(n.note, SMALL)) + 2 * CELL_PAD);
    const weightW = Math.max(64, Math.ceil(whole('Weight', SMALL)) + 2 * CELL_PAD, ...needs.map(n => Math.ceil(whole(weightText(n), TITLE)) + 2 * CELL_PAD));
    let colW = MIN_COL;
    for (const ch of chars)
        colW = Math.max(colW, Math.ceil(Math.max(widest(ch.title, SMALL), widest(ch.unit, SMALL), widest(ch.note, SMALL), whole(qfdNumber(ch.importance), TITLE))) + 2 * CELL_PAD);
    for (const n of needs)
        for (const v of n.cells)
            colW = Math.max(colW, cellWidth(v) + 2 * CELL_PAD);
    const tableW = needW + weightW + c * colW, left = frame.x + LEFT, top = frame.y + TOP, x0 = left + needW + weightW;
    const headLines = chars.map(ch => ({ title: wrap(ch.title, colW - 2 * CELL_PAD, SMALL), unit: ch.unit ? wrap(ch.unit, colW - 2 * CELL_PAD, SMALL) : [], note: ch.note ? wrap(ch.note, colW - 2 * CELL_PAD, SMALL) : [] }));
    const headH = CELL_PAD + GLYPH_BAND + SMALL_LINE * Math.max(1, ...headLines.map(h => h.title.length + h.unit.length + h.note.length)) + CELL_PAD;
    const needLines = needs.map(n => ({ title: wrap(n.title, needW - 2 * CELL_PAD, TITLE), note: n.note ? wrap(n.note, needW - 2 * CELL_PAD, SMALL) : [] }));
    const heights = needs.map((_, i) => Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * needLines[i].title.length + SMALL_LINE * needLines[i].note.length));
    // The roof: a triangle over the columns, drawn only when at least one correlation is drawn; its diamond cell for the columns i < j is centred half way between the two column centres, (j - i) half column widths above the headings.
    const roofH = result.roof.length ? c * colW / 2 : 0, base = top + roofH, headTop = base;
    const centreX = (i) => x0 + (i + .5) * colW;
    const roofOut = [];
    if (roofH) {
        const prims = [polygon([[x0 + c * colW / 2, top], [x0, base], [x0 + c * colW, base]], '#f8fafc', pale, 1)];
        let d = '';
        for (let k = 1; k < c; k++) {
            const t = (c - k) * colW / 2, u = k * colW / 2;
            d += `M${x0 + k * colW},${base}L${x0 + k * colW + t},${base - t}M${x0 + k * colW},${base}L${x0 + k * colW - u},${base - u}`;
        }
        if (d)
            prims.push(path(d, 'none', pale, 1));
        roofOut.push(mark(owner, view, 'qfd-roof', { x: x0, y: top, width: c * colW, height: roofH }, prims, `Roof of ${result.roof.length} correlation${result.roof.length === 1 ? '' : 's'}`));
        for (const r of result.roof) {
            const e = linkEnds.find(([edge]) => key(edge) === r.key)?.[0], cx = (centreX(r.i) + centreX(r.j)) / 2, cy = base - (r.j - r.i) * colW / 2;
            const bounds = { x: cx - colW / 2, y: cy - colW / 2, width: colW, height: colW }, sign = r.sign === '+' ? `M${cx - 6},${cy}L${cx + 6},${cy}M${cx},${cy - 6}L${cx},${cy + 6}` : `M${cx - 6},${cy}L${cx + 6},${cy}`;
            const description = `${r.sign === '+' ? 'Positive' : 'Negative'} correlation between ${chars[r.i].title} and ${chars[r.j].title}`, prims2 = [path(sign, 'none', symInk, 2.5)];
            roofOut.push(e ? changed(e, bounds, prims2, description) : mark(owner, view, 'qfd-roof-' + r.key, bounds, prims2, description));
        }
    }
    // The heading row: Need and Weight, then one heading for each characteristic with its direction glyph.
    const cellOut = [];
    const plain = (x, y, w, h, fill = '#ffffff') => rounded({ x, y, width: w, height: h }, fill, pale, 4, 1);
    const headPrims = [plain(left, headTop, needW, headH, '#f1f5f9'), label('Need', left + CELL_PAD, headTop + CELL_PAD + GLYPH_BAND + SMALL, SMALL, ink, { 'font-weight': 700 }), plain(left + needW, headTop, weightW, headH, '#f1f5f9'), label('Weight', left + needW + weightW / 2, headTop + CELL_PAD + GLYPH_BAND + SMALL, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' })];
    cellOut.push(mark(owner, view, 'qfd-head', { x: left, y: headTop, width: needW + weightW, height: headH }, headPrims, 'Columns: Need, Weight'));
    chars.forEach((ch, k) => {
        const x = x0 + k * colW, cx = x + colW / 2, gy = headTop + CELL_PAD + GLYPH_BAND / 2, p = [plain(x, headTop, colW, headH, '#f1f5f9')];
        if (ch.direction === 'up')
            p.push(path(`M${cx},${gy + 7}L${cx},${gy - 7}M${cx - 4},${gy - 3}L${cx},${gy - 7}L${cx + 4},${gy - 3}`, 'none', symInk, 2));
        else if (ch.direction === 'down')
            p.push(path(`M${cx},${gy - 7}L${cx},${gy + 7}M${cx - 4},${gy + 3}L${cx},${gy + 7}L${cx + 4},${gy + 3}`, 'none', symInk, 2));
        else if (ch.direction === 'target')
            p.push(oval({ x: cx - 6, y: gy - 6, width: 12, height: 12 }, 'none', symInk, 2));
        let n = 0;
        const put = (lines, extra) => lines.forEach(l => { if (l)
            p.push(label(l, cx, headTop + CELL_PAD + GLYPH_BAND + SMALL + SMALL_LINE * n, SMALL, ink, { 'text-anchor': 'middle', ...extra })); n++; });
        put(headLines[k].title, { 'font-weight': 700 });
        put(headLines[k].unit, { opacity: .75 });
        put(headLines[k].note, { opacity: .75 });
        const description = `Characteristic ${k + 1} of ${c}: ${ch.title}${ch.unit ? ' (' + ch.unit + ')' : ''}${ch.direction ? ', direction ' + ch.direction : ''}, importance ${qfdNumber(ch.importance)}`, e = byKey.get(ch.key);
        const b = { x, y: headTop, width: colW, height: headH };
        cellOut.push(e ? changed(e, b, p, description) : mark(owner, view, 'qfd-char-' + k, b, p, description));
    });
    // The rows.
    let ry = headTop + headH;
    needs.forEach((nd, i) => {
        const height = heights[i], rb = { x: left, y: ry, width: tableW, height }, p = [plain(left, ry, needW, height)];
        needLines[i].title.forEach((l, j) => { if (l)
            p.push(label(l, left + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, ink)); });
        needLines[i].note.forEach((l, j) => p.push(label(l, left + CELL_PAD, ry + CELL_PAD + TITLE_LINE * needLines[i].title.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .75 })));
        p.push(plain(left + needW, ry, weightW, height, '#f1f5f9'));
        if (weightText(nd))
            p.push(label(weightText(nd), left + needW + weightW / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700 }));
        chars.forEach((_, k) => {
            const v = nd.cells[k], x = x0 + k * colW, cy = ry + height / 2;
            p.push(plain(x, ry, colW, height));
            if (v === undefined)
                return;
            const band = qfdBand(v), num = qfdNumber(v);
            if (!band) {
                p.push(label(num, x + colW / 2, cy + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle' }));
                return;
            }
            const sx = x + (colW - cellWidth(v)) / 2, scx = sx + SYMBOL / 2, r = SYMBOL / 2 - 1;
            // The filled circle is a thick ring (radius r / 2, line r wide): a stroke takes the ink of the theme, a fill would be turned into the surface colour by the dark theme.
            if (band === 9)
                p.push(oval({ x: scx - r / 2, y: cy - r / 2, width: r, height: r }, 'none', symInk, r));
            else {
                p.push(oval({ x: scx - r, y: cy - r, width: 2 * r, height: 2 * r }, 'none', symInk, 1.5));
                if (band === 3)
                    p.push(oval({ x: scx - r / 2, y: cy - r / 2, width: r, height: r }, 'none', symInk, 1.5));
            }
            p.push(label(num, sx + SYMBOL + SYMBOL_GAP, cy + SMALL / 3, SMALL, ink));
        });
        const said = chars.map((ch, k) => nd.cells[k] === undefined ? '' : `${ch.title} ${qfdNumber(nd.cells[k])}`).filter(Boolean).join(', ');
        const description = `Need ${nd.title}${weightText(nd) ? ', weight ' + weightText(nd) : ''}: ${said || 'no links'}`, e = byKey.get(nd.key);
        cellOut.push(e ? changed(e, rb, p, description) : mark(owner, view, 'qfd-need-' + i, rb, p, description));
        ry += height;
    });
    // The Importance row.
    const fp = [plain(left, ry, needW + weightW, FOOT, '#f1f5f9'), label('Importance', left + CELL_PAD, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'font-weight': 600 })];
    chars.forEach((ch, k) => { fp.push(plain(x0 + k * colW, ry, colW, FOOT, '#f1f5f9'), label(qfdNumber(ch.importance), x0 + k * colW + colW / 2, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700 })); });
    cellOut.push(mark(owner, view, 'qfd-importance', { x: left, y: ry, width: tableW, height: FOOT }, fp, 'Importance: ' + (chars.map(ch => `${ch.title} ${qfdNumber(ch.importance)}`).join(', ') || 'none')));
    const tableBottom = ry + FOOT, textLimit = Math.max(tableW, 360);
    // The key under the table: the legend as written, the ring styles and the arithmetic.
    const strengths = typeof options.qfd_strengths === 'string' ? options.qfd_strengths.trim() : '';
    const keyLines = [...(strengths ? wrap('Strengths: ' + strengths, textLimit, SMALL) : []), ...wrap('Rings: 1 open circle, 3 double ring, 9 filled circle; any other number is shown as the number alone.', textLimit, SMALL), ...wrap('Importance = the sum over the needs of (weight x the number in the cell).', textLimit, SMALL)];
    // What has no place in the house, as written.
    const title_ = (t) => t || '-', extra = [];
    for (const u of result.unplaced)
        extra.push(...wrap(`Not in the house, ${title_(u.title)}: kind ${u.kind || 'missing'}`, textLimit, SMALL));
    for (const nd of needs) {
        if (nd.notRead.length)
            extra.push(...wrap(`Not read, ${title_(nd.title)}: ${nd.notRead.join('; ')}`, textLimit, SMALL));
        if (nd.offHouse.length)
            extra.push(...wrap(`No such characteristic, ${title_(nd.title)}: ${nd.offHouse.join('; ')}`, textLimit, SMALL));
        if (nd.repeated.length)
            extra.push(...wrap(`Named twice, ${title_(nd.title)}: ${nd.repeated.join('; ')}`, textLimit, SMALL));
    }
    for (const ch of chars)
        if (ch.badDirection)
            extra.push(...wrap(`Direction not read, ${title_(ch.title)}: ${ch.badDirection}`, textLimit, SMALL));
    for (const s of result.skipped)
        extra.push(...wrap(`Correlation not drawn, ${title_(s.a)} and ${title_(s.b)}: ${s.word || 'no word'}`, textLimit, SMALL));
    const keyOut = [];
    const block = (id, lines, y, description) => {
        keyOut.push(mark(owner, view, id, { x: left, y, width: textLimit, height: SMALL_LINE * lines.length }, lines.map((l, j) => label(l, left, y + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })), description));
        return y + SMALL_LINE * lines.length;
    };
    let bottom = block('qfd-key', keyLines, tableBottom + BLOCK_GAP, keyLines.join(' '));
    if (extra.length)
        bottom = block('qfd-extra', extra, bottom + BLOCK_GAP, extra.join(' '));
    const right = left + Math.max(tableW, textLimit);
    const caption = qfdCaption(needs.length, c), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'qfd-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the house (text, rectangles and ellipses; other shapes are not moved).
        const dx = b.x - note.item.bounds.x, dy = b.y - note.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...roofOut, ...cellOut, ...keyOut, captionOut, ...noteOut];
}
/**
 * mvote.record@1 (catalogue C033): one multivoting record. A header band holds the question and the allowance as written; under it each round stands as a block, one under the other, in the
 * order written: its heading, then a table whose rows are the items in the order written, whose columns are the ballots in the order written (the header is the voter) and whose last column
 * Total holds the plain sum of the row, and a footer row Votes used holding the plain sum of each ballot. A vote for a title that is in no item is drawn as an extra row marked "not in this round",
 * and a votes part that does not read is drawn under the table as written. The rounds, the sums and the checks come from computeMvote (the rules are in MVOTE-RULES.md). All text is drawn:
 * columns, rows and the band grow. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in
 * rendering-multivote.md. Notes stand to the right.
 */
function mvoteRecord(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), roundsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n])), roundByKey = new Map(roundsIn.map(c => [key(c), c]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeMvote(roundsIn.map(c => { const x = object(metadata(c.definition.record, 'x_mvote')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_mvote')); return { key: key(n), title: titleOf(n.definition.record), kind: x.kind, voter: x.voter, votes: x.votes, members: members(n) }; }), options.question, options.allowance);
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', question = trimmed(options.question), allowanceText = trimmed(options.allowance);
    const LEFT = 32, TOP = 64, PAD = 12, COL_PAD = 8, CARD_PAD = 8, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, HEAD_LINE = 17, PROMPT = 16, PROMPT_LINE = 20, MIN_ROW = 32, BLOCK_GAP = 16, CELL_PAD = 6;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', blue = '#1d4ed8';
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const whole = (text, size) => graphLabelBounds(text, 0, 0, size).width;
    const out = [];
    const owner = objects[0] ?? roundsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const cellText = (numbers) => numbers.length ? numbers.map(mvoteNumber).join(' + ') : '-';
    const totalText = (total) => total === undefined ? '-' : mvoteNumber(total);
    // The header of a ballot column: the voter as written, then the title of the ballot when it says something else.
    const headerOf = (b) => {
        const voter = b.voter, title = b.title && b.title.trim().toLowerCase().replace(/\s+/g, ' ') !== voter.trim().toLowerCase().replace(/\s+/g, ' ') ? b.title : '';
        return voter ? { strong: voter, weak: title } : { strong: title || '-', weak: '' };
    };
    // The widths of every round: the item column, a column for each ballot, the Total column.
    const layouts = result.rounds.map(round => {
        const rows = [...round.items.map(i => ({ text: i.text, extra: false, cells: i.cells, total: i.total, key: i.key })), ...round.extras.map(x => ({ text: x.text, extra: true, cells: x.cells, total: x.total, key: undefined }))];
        let itemW = Math.max(200, Math.ceil(whole('Votes used', TITLE)) + 2 * CELL_PAD, Math.ceil(whole('Item', SMALL)) + 2 * CELL_PAD);
        for (const r of rows)
            itemW = Math.max(itemW, Math.ceil(widest(r.text, TITLE)) + 2 * CELL_PAD, r.extra ? Math.ceil(widest('not in this round', SMALL)) + 2 * CELL_PAD : 0);
        const usedTexts = round.ballots.map(b => totalText(b.used));
        const colW = round.ballots.map((b, c) => { const h = headerOf(b); return Math.max(56, Math.ceil(Math.max(widest(h.strong, SMALL), widest(h.weak, SMALL), whole(usedTexts[c], TITLE), ...rows.map(r => whole(cellText(r.cells[c]), TITLE)))) + 2 * CELL_PAD); });
        const totalW = Math.max(56, Math.ceil(Math.max(whole('Total', SMALL), ...rows.map(r => whole(totalText(r.total), TITLE)))) + 2 * CELL_PAD);
        const tableW = itemW + colW.reduce((a, b) => a + b, 0) + totalW;
        return { round, rows, itemW, colW, totalW, tableW, panelW: tableW + 2 * COL_PAD, usedTexts };
    });
    const left = frame.x + LEFT, top = frame.y + TOP;
    const contentW = Math.max(0, ...layouts.map(l => l.panelW));
    // The header band: the question, then the allowance as written.
    const bandW = Math.max(contentW, 360), textLimit = bandW - 2 * PAD;
    const questionLines = question ? wrap(question, textLimit, PROMPT) : [], allowanceLines = allowanceText ? wrap('Allowance: ' + allowanceText, textLimit, TITLE) : [];
    let y = top;
    if (questionLines.length || allowanceLines.length) {
        const prims = [];
        let cy = top + CARD_PAD;
        const heightOf = CARD_PAD + (questionLines.length ? 16 + PROMPT_LINE * questionLines.length : 0) + (allowanceLines.length ? 4 + TITLE_LINE * allowanceLines.length : 0) + CARD_PAD;
        const b = { x: left, y: top, width: bandW, height: heightOf };
        prims.push(rounded(b, '#eff6ff', blue, 8, 1.5));
        if (questionLines.length) {
            prims.push(label('Question', left + PAD, cy + SMALL, SMALL, ink, { 'font-weight': 600, opacity: .75 }));
            cy += 16;
            questionLines.forEach((l, j) => { if (l)
                prims.push(label(l, left + PAD, cy + PROMPT + PROMPT_LINE * j, PROMPT, ink, { 'font-weight': 700 })); });
            cy += PROMPT_LINE * questionLines.length;
        }
        if (allowanceLines.length)
            allowanceLines.forEach((l, j) => prims.push(label(l, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE, ink)));
        out.push(mark(owner, view, 'mvote-question', b, prims, [question ? 'Question: ' + question : '', allowanceText ? 'Allowance: ' + allowanceText : ''].filter(Boolean).join('. ')));
        y = top + heightOf + BLOCK_GAP;
    }
    const panelOut = [], cellOut = [];
    let bottom = y;
    layouts.forEach((lay, r) => {
        const { round, rows, itemW, colW, totalW, tableW, panelW, usedTexts } = lay;
        const headingLines = round.heading ? wrap(round.heading, tableW, TITLE) : [];
        const tableX = left + COL_PAD, tableTop = y + COL_PAD + (headingLines.length ? HEAD_LINE * headingLines.length + 8 : 0);
        const headers = round.ballots.map((b, c) => { const h = headerOf(b); return { strong: wrap(h.strong, colW[c] - 2 * CELL_PAD, SMALL), weak: h.weak ? wrap(h.weak, colW[c] - 2 * CELL_PAD, SMALL) : [] }; });
        const headH = Math.max(30, 2 * CELL_PAD + SMALL_LINE * Math.max(1, ...headers.map(h => h.strong.length + h.weak.length)));
        const rowLayout = rows.map(row => { const lines = wrap(row.text, itemW - 2 * CELL_PAD, TITLE); return { row, lines, height: Math.max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * lines.length + (row.extra ? SMALL_LINE : 0)) }; });
        const FOOT = 32;
        const rowsBottom = tableTop + headH + rowLayout.reduce((s, l) => s + l.height, 0), tableBottom = rowsBottom + FOOT;
        const notReadLines = round.ballots.flatMap(b => b.notRead.length ? wrap(`Not read, ${b.voter || b.title || '-'}: ${b.notRead.join('; ')}`, tableW, SMALL) : []);
        const panelH = tableBottom - y + (notReadLines.length ? 8 + SMALL_LINE * notReadLines.length : 0) + COL_PAD;
        const pb = { x: left, y, width: panelW, height: panelH };
        const prims = [rounded(pb, '#f8fafc', pale, 8, 1)];
        headingLines.forEach((l, j) => { if (l)
            prims.push(label(l, tableX, y + COL_PAD + TITLE + HEAD_LINE * j, TITLE, ink, { 'font-weight': 700 })); });
        notReadLines.forEach((l, j) => prims.push(label(l, tableX, tableBottom + 8 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })));
        const roundDescription = `Round ${r + 1} of ${result.rounds.length}${round.heading ? ': ' + round.heading : ''}, ${round.items.length} ${round.items.length === 1 ? 'item' : 'items'}, ${round.ballots.length} ${round.ballots.length === 1 ? 'ballot' : 'ballots'}`, entry = round.key === undefined ? undefined : roundByKey.get(round.key);
        panelOut.push(entry ? changed(entry, pb, prims, roundDescription) : mark(owner, view, 'mvote-round-' + r, pb, prims, roundDescription));
        // The header row: Item and Total, and the header cell of each ballot (the element of the ballot).
        const hb = { x: tableX, y: tableTop, width: tableW, height: headH };
        const hp = [rounded({ x: tableX, y: tableTop, width: itemW, height: headH }, '#f1f5f9', pale, 4, 1), label('Item', tableX + CELL_PAD, tableTop + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700 })];
        const tx = tableX + itemW + colW.reduce((a, b) => a + b, 0);
        hp.push(rounded({ x: tx, y: tableTop, width: totalW, height: headH }, '#f1f5f9', pale, 4, 1), label('Total', tx + totalW / 2, tableTop + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' }));
        cellOut.push(mark(owner, view, 'mvote-head-' + r, hb, hp, 'Columns: Item, ' + [...round.ballots.map(b => headerOf(b).strong), 'Total'].join(', ')));
        let cx = tableX + itemW;
        round.ballots.forEach((b, c) => {
            const cb = { x: cx, y: tableTop, width: colW[c], height: headH }, p = [rounded(cb, '#f1f5f9', pale, 4, 1)];
            headers[c].strong.forEach((l, j) => { if (l)
                p.push(label(l, cx + colW[c] / 2, tableTop + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' })); });
            headers[c].weak.forEach((l, j) => { if (l)
                p.push(label(l, cx + colW[c] / 2, tableTop + CELL_PAD + SMALL + SMALL_LINE * (headers[c].strong.length + j), SMALL, ink, { 'text-anchor': 'middle', opacity: .7 })); });
            const e = byKey.get(b.key), description = `Ballot of ${headerOf(b).strong}, votes used ${usedTexts[c]}`;
            cellOut.push(e ? changed(e, cb, p, description) : mark(owner, view, `mvote-ballot-${r}-${c}`, cb, p, description));
            cx += colW[c];
        });
        // The rows: the item, a cell for each ballot, the total.
        let ry = tableTop + headH;
        rowLayout.forEach((lay2, j) => {
            const { row, lines, height } = lay2, rb = { x: tableX, y: ry, width: tableW, height }, p = [rounded({ x: tableX, y: ry, width: itemW, height }, '#ffffff', pale, 4, 1)];
            lines.forEach((l, k) => { if (l)
                p.push(label(l, tableX + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * k, TITLE, ink)); });
            if (row.extra)
                p.push(label('not in this round', tableX + CELL_PAD, ry + CELL_PAD + TITLE_LINE * lines.length + SMALL, SMALL, ink, { opacity: .7 }));
            let x2 = tableX + itemW;
            round.ballots.forEach((_, c) => {
                const text = cellText(row.cells[c]);
                p.push(rounded({ x: x2, y: ry, width: colW[c], height }, '#ffffff', pale, 4, 1), label(text, x2 + colW[c] / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', ...(text === '-' ? { opacity: .7 } : {}) }));
                x2 += colW[c];
            });
            const total = totalText(row.total);
            p.push(rounded({ x: x2, y: ry, width: totalW, height }, '#f1f5f9', pale, 4, 1), label(total, x2 + totalW / 2, ry + height / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700, ...(total === '-' ? { opacity: .7 } : {}) }));
            const said = round.ballots.map((b, c) => `${headerOf(b).strong} ${cellText(row.cells[c])}`).join(', '), e = row.key === undefined ? undefined : byKey.get(row.key);
            const description = `${row.extra ? 'Vote for an item not in this round' : 'Item'} ${row.text}: ${said}; total ${total}`;
            cellOut.push(e ? changed(e, rb, p, description) : mark(owner, view, `mvote-row-${r}-${j}`, rb, p, description));
            ry += height;
        });
        // The footer: Votes used for each ballot.
        const fp = [rounded({ x: tableX, y: ry, width: itemW, height: FOOT }, '#f1f5f9', pale, 4, 1), label('Votes used', tableX + CELL_PAD, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'font-weight': 600 })];
        let fx = tableX + itemW;
        round.ballots.forEach((_, c) => {
            const text = usedTexts[c];
            fp.push(rounded({ x: fx, y: ry, width: colW[c], height: FOOT }, '#f1f5f9', pale, 4, 1), label(text, fx + colW[c] / 2, ry + FOOT / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 700, ...(text === '-' ? { opacity: .7 } : {}) }));
            fx += colW[c];
        });
        fp.push(rounded({ x: fx, y: ry, width: totalW, height: FOOT }, '#f1f5f9', pale, 4, 1));
        cellOut.push(mark(owner, view, 'mvote-used-' + r, { x: tableX, y: ry, width: tableW, height: FOOT }, fp, 'Votes used: ' + round.ballots.map((b, c) => `${headerOf(b).strong} ${usedTexts[c]}`).join(', ')));
        y += panelH + BLOCK_GAP;
        bottom = y - BLOCK_GAP;
    });
    const right = left + bandW;
    const caption = mvoteCaption(result.rounds.length, mvoteItemCount(result), mvoteVoterCount(result)), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'mvote-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(q => q) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...panelOut, ...cellOut, captionOut, ...noteOut];
}
/**
 * spag.diagram@1 (catalogue C070): one spaghetti diagram. The places stand at the positions and sizes the author gave them (position.x, position.y: the top-left corner; size.width, size.height; 140 by 56 when not
 * written) on a plan frame that is just large enough to hold them; each step is a straight arrow between the facing edges of two places in the line style and colour of its alternative, with its order number in a small
 * circle on the line; steps between the same two places are drawn side by side. A legend names each alternative and a table under the drawing gives its steps, places and length. The alternatives, the lengths and
 * the checks come from computeSpag (the rules are in SPAG-RULES.md). Every number is a fixed constant, the author's positions or the label estimate (graphLabelBounds), so each program can compute the same picture:
 * the arithmetic is in rendering-spaghetti.md. All text is drawn: what has no place in the picture is drawn as written under the table. Notes stand to the right.
 */
function spagDiagram(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation'), edges = entries.filter(e => e.definition.record.category === 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(objects.map(n => [key(n), n]));
    const ends = (edge) => { const a = endEntry(edge, 0, nodes, all), b = endEntry(edge, 1, nodes, all); return a && b ? [a, b] : undefined; };
    const linkEnds = edges.map(e => [e, ends(e)]);
    const DEF_W = 140, DEF_H = 56, LEFT = 32, TOP = 64, PLAN_PAD = 16, MIN_PLAN_W = 360, MIN_PLAN_H = 200, TITLE = 12, TITLE_LINE = 15, BOX_PAD = 8, OFFSET = 20, HEAD = 10, HALF = 4, BADGE = 9, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, SAMPLE = 36, HEAD_H = 28, ROW_MIN = 28, CELL_PAD = 6, FALLBACK_GAP = 24, FALLBACK_DROP = 40;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', boxLine = '#64748b';
    // The line styles in the fixed order: each alternative takes the next one, and the seventh starts again at the first.
    const DASH = ['', '8 5', '2 4', '10 4 2 4', '16 6', '10 4 2 4 2 4'], STROKE = colors.slice(0, 6);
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const whole = (text, size) => graphLabelBounds(text, 0, 0, size).width;
    // The position and size the author gave each object (both coordinates are needed for a position).
    const finite = (v) => typeof v === 'number' && Number.isFinite(v);
    const spec = (n) => {
        const at = object(n.appearance?.record.position), size = object(n.appearance?.record.size), placed = finite(at.x) && finite(at.y);
        return { x: placed ? at.x : 0, y: placed ? at.y : 0, w: finite(size.width) && size.width > 0 ? size.width : DEF_W, h: finite(size.height) && size.height > 0 ? size.height : DEF_H, placed };
    };
    const specs = new Map(objects.map(n => [key(n), spec(n)]));
    const result = computeSpag(objects.map(n => { const s = specs.get(key(n)); return { key: key(n), title: titleOf(n.definition.record), kind: object(metadata(n.definition.record, 'x_spag')).kind, centre: s.placed ? [s.x + s.w / 2, s.y + s.h / 2] : undefined }; }), linkEnds.flatMap(([e, p]) => p ? [{ key: key(e), from: key(p[0]), to: key(p[1]), kind: object(metadata(e.definition.record, 'x_spag')).kind, path: object(metadata(e.definition.record, 'x_spag')).path, order: object(metadata(e.definition.record, 'x_spag')).order, note: object(metadata(e.definition.record, 'x_spag')).note }] : []), options.spag_scale, options.spag_unit);
    const out = [];
    const owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const placeList = result.places.map(p => ({ ...p, entry: byKey.get(p.key), spec: specs.get(p.key) }));
    // The places that have no position stand in a row under the plan: left edge of the plan, below the lowest place.
    const placedList = placeList.filter(p => p.spec.placed);
    const baseLeft = placedList.length ? Math.min(...placedList.map(p => p.spec.x)) : 0, baseBottom = placedList.length ? Math.max(...placedList.map(p => p.spec.y + p.spec.h)) : 0;
    let fx = baseLeft;
    const at = new Map();
    for (const p of placeList) {
        if (p.spec.placed)
            at.set(p.key, { x: p.spec.x, y: p.spec.y, w: p.spec.w, h: p.spec.h });
        else {
            at.set(p.key, { x: fx, y: baseBottom + FALLBACK_DROP, w: p.spec.w, h: p.spec.h });
            fx += p.spec.w + FALLBACK_GAP;
        }
    }
    // The drawn box: the written width (wider only when a word is wider than the box), the height grown to hold the wrapped title; both grow about the centre, so the centre is the author's.
    const drawn = new Map(placeList.map(p => {
        const a = at.get(p.key), cx = a.x + a.w / 2, cy = a.y + a.h / 2, w = Math.max(a.w, Math.ceil(widest(p.title, TITLE)) + 2 * BOX_PAD);
        const lines = p.title ? wrap(p.title, w - 2 * BOX_PAD, TITLE) : [], h = Math.max(a.h, 2 * BOX_PAD + TITLE_LINE * lines.length);
        return [p.key, { box: { x: cx - w / 2, y: cy - h / 2, width: w, height: h }, cx, cy, lines }];
    }));
    const boxes = [...drawn.values()].map(d => d.box);
    const minX = boxes.length ? Math.min(...boxes.map(b => b.x)) : 0, minY = boxes.length ? Math.min(...boxes.map(b => b.y)) : 0, maxX = boxes.length ? Math.max(...boxes.map(b => b.x + b.width)) : 0, maxY = boxes.length ? Math.max(...boxes.map(b => b.y + b.height)) : 0;
    const planW = Math.max(MIN_PLAN_W, maxX - minX + 2 * PLAN_PAD), planH = Math.max(boxes.length ? MIN_PLAN_H : 120, maxY - minY + 2 * PLAN_PAD);
    // The legend, the table and the text under them are measured first, because the width of the page is the widest of them.
    const alts = result.alternatives, scale = result.scale;
    const altName = (name) => name || '(unnamed)';
    const lengthTexts = alts.map(a => spagLengthText(a, scale));
    const headers = ['Alternative', 'Steps', 'Places', 'Length'];
    const nameW = Math.max(120, Math.ceil(Math.max(widest(headers[0], SMALL), ...alts.map(a => widest(altName(a.name), TITLE)))) + 2 * CELL_PAD, Math.min(260, Math.ceil(Math.max(0, ...alts.map(a => whole(altName(a.name), TITLE)))) + 2 * CELL_PAD));
    const numW = (head, values) => Math.max(56, Math.ceil(Math.max(whole(head, SMALL), ...values.map(v => whole(v, TITLE)))) + 2 * CELL_PAD);
    const stepsW = numW(headers[1], alts.map(a => String(a.steps.length))), placesW = numW(headers[2], alts.map(a => String(a.places))), lenW = numW(headers[3], lengthTexts);
    const colW = [nameW, stepsW, placesW, lenW], tableW = colW.reduce((a, b) => a + b, 0);
    const contentW = Math.max(planW, tableW), textLimit = Math.max(contentW, 360);
    const left = frame.x + LEFT;
    let top = frame.y + TOP;
    const noteLines = typeof options.spag_note === 'string' && options.spag_note.trim() ? wrap(options.spag_note.trim(), textLimit, TITLE) : [];
    if (noteLines.length) {
        const nb = { x: left, y: top, width: textLimit, height: TITLE_LINE * noteLines.length };
        out.push(mark(owner, view, 'spag-note', nb, noteLines.map((l, j) => label(l, left, top + TITLE + TITLE_LINE * j, TITLE, ink, { opacity: .8 })), noteLines.join(' ')));
        top += nb.height + 8;
    }
    // The plan frame and the places. Drawn position = plan left/top + (author position - the plan's own top-left corner).
    const planBox = { x: left, y: top, width: planW, height: planH };
    const planX = minX - PLAN_PAD, planY = minY - PLAN_PAD, dx = left - planX, dy = top - planY;
    out.push(mark(owner, view, 'spag-plan', planBox, [rounded(planBox, 'none', line_, 6, 1)], 'Plan'));
    const placeOut = [], where = new Map();
    placeList.forEach((p, k) => {
        const d = drawn.get(p.key), b = { x: d.box.x + dx, y: d.box.y + dy, width: d.box.width, height: d.box.height }, cx = d.cx + dx, cy = d.cy + dy;
        where.set(p.key, { x: cx, y: cy });
        const prims = [rounded(b, '#f8fafc', boxLine, 6, 1.5)];
        const first = cy - TITLE_LINE * d.lines.length / 2 + TITLE;
        d.lines.forEach((l, j) => { if (l)
            prims.push(label(l, cx, first + TITLE_LINE * j - 1, TITLE, ink, { 'text-anchor': 'middle', 'font-weight': 600 })); });
        placeOut.push(changed(p.entry, b, prims, `Place ${k + 1} of ${placeList.length}: ${p.title || '-'}`));
    });
    // The steps. Several steps between the same two places (in either direction) are drawn side by side, OFFSET apart, in the order written.
    const order = new Map(placeList.map((p, i) => [p.key, i]));
    const stepList = alts.flatMap((a, ai) => a.steps.map(s => ({ s, ai, alt: a })));
    const pairKey = (s) => [order.get(s.from), order.get(s.to)].sort((x, y) => x - y).join('/');
    const pairSteps = new Map();
    for (const item of stepList.slice().sort((p, q) => p.s.written - q.s.written)) {
        const k = pairKey(item.s);
        pairSteps.set(k, [...(pairSteps.get(k) ?? []), item]);
    }
    const edgeByKey = new Map(linkEnds.map(([e]) => [key(e), e])), stepOut = [], sameSpot = [];
    const titleOfPlace = (k) => placeList.find(p => p.key === k)?.title ?? '';
    // The part of the straight line p + t d (t from 0 to length) that lies inside a rectangle, as [enter, exit], or undefined.
    const through = (p, d, r) => {
        let lo = -Infinity, hi = Infinity;
        for (const [o, v, a, b] of [[p[0], d[0], r.x, r.x + r.width], [p[1], d[1], r.y, r.y + r.height]]) {
            if (Math.abs(v) < 1e-9) {
                if (o < a || o > b)
                    return undefined;
            }
            else {
                const t1 = (a - o) / v, t2 = (b - o) / v;
                lo = Math.max(lo, Math.min(t1, t2));
                hi = Math.min(hi, Math.max(t1, t2));
            }
        }
        return lo <= hi ? [lo, hi] : undefined;
    };
    for (const { s, ai, alt } of stepList) {
        const a = where.get(s.from), b = where.get(s.to);
        if (!a || !b)
            continue;
        const group = pairSteps.get(pairKey(s)), k = group.findIndex(g => g.s.key === s.key), m = group.length;
        const first = order.get(s.from) < order.get(s.to) ? a : b, second = first === a ? b : a, span = Math.hypot(second.x - first.x, second.y - first.y);
        if (span === 0) {
            sameSpot.push(`Step ${s.n} of ${altName(alt.name)} joins two places at the same position and is not drawn: ${titleOfPlace(s.from) || '-'} to ${titleOfPlace(s.to) || '-'}`);
            continue;
        }
        const nx = -(second.y - first.y) / span, ny = (second.x - first.x) / span, off = (k - (m - 1) / 2) * OFFSET;
        const p0 = [a.x + nx * off, a.y + ny * off], p1 = [b.x + nx * off, b.y + ny * off], len = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), d = [(p1[0] - p0[0]) / len, (p1[1] - p0[1]) / len];
        const bf = drawn.get(s.from).box, bt = drawn.get(s.to).box, rf = { x: bf.x + dx, y: bf.y + dy, width: bf.width, height: bf.height }, rt = { x: bt.x + dx, y: bt.y + dy, width: bt.width, height: bt.height };
        // A line that misses a box (a side-by-side offset larger than half the box) is cut at the box grown by the offset on every side.
        const grown = (r) => ({ x: r.x - Math.abs(off), y: r.y - Math.abs(off), width: r.width + 2 * Math.abs(off), height: r.height + 2 * Math.abs(off) });
        const leave = through(p0, d, rf) ?? through(p0, d, grown(rf)), enter = through(p0, d, rt) ?? through(p0, d, grown(rt));
        let t0 = leave ? Math.max(0, leave[1]) : 0, t1 = enter ? Math.min(len, enter[0]) : len;
        if (t1 - t0 < 2 * HEAD) {
            t0 = 0;
            t1 = len;
        }
        const tip = [p0[0] + d[0] * t1, p0[1] + d[1] * t1], base = [tip[0] - d[0] * HEAD, tip[1] - d[1] * HEAD], start = [p0[0] + d[0] * t0, p0[1] + d[1] * t0];
        const colour = STROKE[ai % 6], dash = DASH[ai % 6], mid = [(start[0] + tip[0]) / 2, (start[1] + tip[1]) / 2];
        const prims = [line(start, base, colour, 2, dash), path(`M${tip[0]},${tip[1]}L${base[0] - d[1] * HALF},${base[1] + d[0] * HALF}L${base[0] + d[1] * HALF},${base[1] - d[0] * HALF}Z`, colour, colour, 1),
            oval({ x: mid[0] - BADGE, y: mid[1] - BADGE, width: 2 * BADGE, height: 2 * BADGE }, '#f8fafc', colour, 1.5), label(String(s.n), mid[0], mid[1] + 3.5, 10, ink, { 'text-anchor': 'middle', 'font-weight': 700 })];
        const xs = [start[0], tip[0], mid[0] - BADGE, mid[0] + BADGE], ys = [start[1], tip[1], mid[1] - BADGE, mid[1] + BADGE], bounds = { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
        const edge = edgeByKey.get(s.key), description = `Step ${s.n} of ${altName(alt.name)}: ${titleOfPlace(s.from) || '-'} to ${titleOfPlace(s.to) || '-'}`;
        stepOut.push(edge ? changed(edge, bounds, prims, description) : mark(owner, view, 'spag-step-' + s.key, bounds, prims, description));
    }
    let bottom = top + planH;
    // What is missing, then the legend.
    const message = !result.places.length ? 'No place is written' : !alts.length ? 'No step is written' : '';
    const cells = [];
    if (message) {
        const my = bottom + BLOCK_GAP;
        cells.push(mark(owner, view, 'spag-message', { x: left, y: my, width: whole(message, 14), height: 18 }, [label(message, left, my + 14, 14, ink, { opacity: .7 })], message));
        bottom = my + 18;
    }
    if (alts.length) {
        const ly = bottom + BLOCK_GAP, lp = [];
        let y = ly;
        alts.forEach((a, i) => {
            const lines = wrap(altName(a.name), Math.max(60, textLimit - SAMPLE - 16), TITLE), rowH = Math.max(18, TITLE_LINE * lines.length), cy = y + rowH / 2, colour = STROKE[i % 6], tipX = left + SAMPLE;
            lp.push(line([left, cy], [tipX - HEAD, cy], colour, 2, DASH[i % 6]), path(`M${tipX},${cy}L${tipX - HEAD},${cy - HALF}L${tipX - HEAD},${cy + HALF}Z`, colour, colour, 1));
            lines.forEach((l, j) => lp.push(label(l, left + SAMPLE + 10, y + TITLE + TITLE_LINE * j - 1, TITLE, ink)));
            y += rowH;
        });
        const how = wrap('The number on a line is the order of the step in its alternative. Steps between the same two places are drawn side by side.', textLimit, SMALL);
        how.forEach((l, j) => lp.push(label(l, left, y + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })));
        y += 4 + SMALL_LINE * how.length;
        cells.push(mark(owner, view, 'spag-legend', { x: left, y: ly, width: textLimit, height: y - ly }, lp, 'Legend: ' + alts.map(a => altName(a.name)).join(', ')));
        bottom = y;
        // The table: one row for each alternative in the order written.
        const ty = bottom + BLOCK_GAP, tp = [];
        const cell = (x, y2, w, h, fill) => rounded({ x, y: y2, width: w, height: h }, fill, pale, 4, 1);
        let x = left;
        headers.forEach((h, c) => { tp.push(cell(x, ty, colW[c], HEAD_H, '#f1f5f9'), label(h, c ? x + colW[c] - CELL_PAD : x + CELL_PAD, ty + HEAD_H / 2 + SMALL / 3, SMALL, ink, { 'font-weight': 700, ...(c ? { 'text-anchor': 'end' } : {}) })); x += colW[c]; });
        let ry = ty + HEAD_H;
        alts.forEach((a, i) => {
            const lines = wrap(altName(a.name), nameW - 2 * CELL_PAD, TITLE), rowH = Math.max(ROW_MIN, TITLE_LINE * lines.length + 2 * CELL_PAD + 1), texts = [lines.join('\n'), String(a.steps.length), String(a.places), lengthTexts[i]];
            let cx = left;
            texts.forEach((t, c) => {
                tp.push(cell(cx, ry, colW[c], rowH, '#ffffff'));
                if (c === 0)
                    lines.forEach((l, j) => tp.push(label(l, cx + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * j - 1, TITLE, ink)));
                else
                    tp.push(label(t, cx + colW[c] - CELL_PAD, ry + rowH / 2 + TITLE / 3, TITLE, ink, { 'text-anchor': 'end' }));
                cx += colW[c];
            });
            ry += rowH;
        });
        cells.push(mark(owner, view, 'spag-table', { x: left, y: ty, width: tableW, height: ry - ty }, tp, 'Table: ' + alts.map((a, i) => `${altName(a.name)}, ${a.steps.length} steps, ${a.places} places, ${lengthTexts[i]}`).join('; ')));
        bottom = ry;
    }
    // What has no place in the picture, as written.
    const extra = [];
    for (const o of result.other)
        extra.push(...wrap(`Not a place, ${o.title || '-'}: kind ${o.kind}`, textLimit, SMALL));
    for (const u of result.unread)
        extra.push(...wrap(`Step not read (${u.why}): ${u.from || '-'} to ${u.to || '-'}`, textLimit, SMALL));
    for (const t of sameSpot)
        extra.push(...wrap(t, textLimit, SMALL));
    for (const a of alts)
        for (const s of a.steps)
            if (s.note)
                extra.push(...wrap(`${altName(a.name)}, step ${s.n}, ${titleOfPlace(s.from) || '-'} to ${titleOfPlace(s.to) || '-'}: ${s.note}`, textLimit, SMALL));
    const loose = placeList.filter(p => !p.spec.placed).map(p => p.title || '-');
    if (loose.length)
        extra.push(...wrap(`No position is written, so these places stand in a row under the plan and no length is measured for a step that touches them: ${loose.join(', ')}`, textLimit, SMALL));
    if (extra.length) {
        const ey = bottom + BLOCK_GAP;
        cells.push(mark(owner, view, 'spag-extra', { x: left, y: ey, width: textLimit, height: SMALL_LINE * extra.length }, extra.map((l, j) => label(l, left, ey + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })), extra.join(' ')));
        bottom = ey + SMALL_LINE * extra.length;
    }
    const caption = spagCaption(result.places.length, alts.length, alts.reduce((t, a) => t + a.steps.length, 0)), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'spag-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const right = left + textLimit, noteOut = [];
    let noteY = frame.y + TOP;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the picture (text, rectangles and ellipses; other shapes are not moved).
        const mx = b.x - note.item.bounds.x, my = b.y - note.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + mx, y: r.y + my })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + mx, y: q.bounds.y + my } } : q;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...out, ...placeOut, ...stepOut, ...cells, captionOut, ...noteOut];
}
/**
 * kano.model@1 (catalogue C068): one Kano model record. At the top the author's classification table (kano_table) stands as a 5 x 5 grid (the functional answers as rows, the dysfunctional answers as columns,
 * both in the fixed order like, expect, neutral, tolerate, dislike, the category word in each cell the author wrote and a blank cell for each cell not written), then a key of the six category colours.
 * Under it each feature stands as a panel in the order written: its name and note, a stacked horizontal bar of its six category counts (the categories in the fixed order, segments of zero omitted, all bars on one
 * scale, no segment narrower than the minimum), the six counts written as text under the bar, the number of responses, the most common category and the list of the who and note texts. The responses are
 * not drawn one by one except as counts. The categories, the counts and the checks come from computeKano (the rules are in KANO-RULES.md). All text is drawn: what has no place in the picture is drawn as written
 * under the panels. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-kano.md. Notes stand to the right.
 */
function kanoModel(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), featuresIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), featureByKey = new Map(featuresIn.map(c => [key(c), c]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeKano(featuresIn.map(c => { const x = object(metadata(c.definition.record, 'x_kano')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_kano')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, functional: x.functional, dysfunctional: x.dysfunctional, who: x.who, note: x.note, members: members(n) }; }), options.kano_table);
    const LEFT = 32, TOP = 64, PAD = 8, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, COL_GAP = 16, NAME_MIN = 180, BAR_W = 360, BAR_H = 24, MIN_SEG = 24, HEAD_H = 40, ROW_H = 28, MIN_COL = 64, SWATCH = 12, INFO_MIN = 96;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1';
    // The colour of each category: a strong outline colour (kept by the dark theme) and a pale fill (mapped to the theme's background by the dark theme; the number and the words are text and take the theme's ink).
    const strong = ['#15803d', '#1d4ed8', '#b91c1c', '#64748b', '#a16207', '#7e22ce'], tint = ['#dcfce7', '#eff6ff', '#fef2f2', '#f1f5f9', '#fef3c7', '#f5f3ff'];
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
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => graphLabelBounds(w, 0, 0, size).width));
    const whole = (text, size) => graphLabelBounds(text, 0, 0, size).width;
    const out = [];
    const owner = objects[0] ?? featuresIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const features = result.features, table = result.table;
    // The table: a corner cell, the five answers as column heads and as row heads, 25 cells.
    const answers = KANO_ANSWERS, left = frame.x + LEFT, top = frame.y + TOP;
    const rowHeadW = Math.ceil(Math.max(whole('Dysfunctional', SMALL), ...answers.map(a => whole(a, SMALL)))) + 2 * CELL_PAD;
    const colW = Math.max(MIN_COL, Math.ceil(Math.max(...KANO_CATEGORIES.map(c => whole(c, SMALL)), ...answers.map(a => whole(a, SMALL)))) + 2 * CELL_PAD);
    const tableW = rowHeadW + 5 * colW, gridH = HEAD_H + 5 * ROW_H;
    const countsOf = (f) => f.counts.map((c, i) => `${KANO_CATEGORIES[i]} ${c}`).join(', ');
    const classifiedOf = (f) => f.counts.reduce((a, b) => a + b, 0);
    const maxN = Math.max(0, ...features.map(f => f.responses.length)), unit = maxN ? BAR_W / maxN : 0;
    // The segments of every bar: the width of a segment is the larger of the minimum and count x unit; the minimum also holds the digits of the number.
    const segmentsOf = (f) => { let x = 0; return f.counts.flatMap((c, i) => { if (!c)
        return []; const w = Math.max(MIN_SEG, Math.ceil(whole(String(c), SMALL)) + 8, c * unit), s = { i, c, x, w }; x += w; return [s]; }); };
    const segs = features.map(segmentsOf), barLen = segs.map(s => s.reduce((a, b) => a + b.w, 0));
    const barArea = Math.max(BAR_W, ...barLen);
    const nameW = Math.max(NAME_MIN, Math.ceil(Math.max(0, ...features.map(f => Math.max(widest(f.title, TITLE), widest(f.note, SMALL), widest(f.badKind ? 'Kind not read: ' + f.badKind : '', SMALL))))));
    const countText = (n) => `${n} ${n === 1 ? 'response' : 'responses'}`, unclassifiedOf = (f) => f.responses.length - classifiedOf(f);
    const infoLines = (f) => [countText(f.responses.length), f.mostCommon, ...(unclassifiedOf(f) ? [`not classified: ${unclassifiedOf(f)}`] : [])];
    const infoW = Math.max(INFO_MIN, Math.ceil(Math.max(0, ...features.flatMap(f => infoLines(f).map((l, j) => whole(l, j === 2 ? SMALL : TITLE))))));
    const panelW = PAD + nameW + COL_GAP + barArea + COL_GAP + infoW + PAD, contentW = Math.max(tableW, panelW), textLimit = Math.max(contentW, 360);
    const cellOut = [], panelOut = [];
    // The heading and the grid.
    const headLines = [...wrap('Classification table', textLimit, TITLE), ...wrap(table.written ? 'Rows: the functional answer (how it feels if the feature is present). Columns: the dysfunctional answer (how it feels if the feature is absent).' : 'No kano_table is written, so no cell is filled. Rows: the functional answer. Columns: the dysfunctional answer.', textLimit, SMALL)];
    const headTitleLines = wrap('Classification table', textLimit, TITLE).length;
    const headH = TITLE_LINE * headTitleLines + SMALL_LINE * (headLines.length - headTitleLines);
    const hp = headLines.map((l, j) => j < headTitleLines ? label(l, left, top + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 }) : label(l, left, top + TITLE_LINE * headTitleLines + SMALL + SMALL_LINE * (j - headTitleLines), SMALL, ink, { opacity: .8 }));
    cellOut.push(mark(owner, view, 'kano-heading', { x: left, y: top, width: textLimit, height: headH }, hp, headLines.join(' ')));
    const gridTop = top + headH + 8, gp = [];
    const cell = (x, y, w, h, fill) => rounded({ x, y, width: w, height: h }, fill, pale, 4, 1);
    gp.push(cell(left, gridTop, rowHeadW, HEAD_H, '#f1f5f9'), label('Dysfunctional', left + rowHeadW - CELL_PAD, gridTop + CELL_PAD + SMALL, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'end' }), label('Functional', left + CELL_PAD, gridTop + HEAD_H - CELL_PAD - 2, SMALL, ink, { 'font-weight': 700 }));
    answers.forEach((a, c) => gp.push(cell(left + rowHeadW + c * colW, gridTop, colW, HEAD_H, '#f1f5f9'), label(a, left + rowHeadW + c * colW + colW / 2, gridTop + HEAD_H / 2 + SMALL / 3, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' })));
    const written = [];
    answers.forEach((f, r) => {
        const y = gridTop + HEAD_H + r * ROW_H;
        gp.push(cell(left, y, rowHeadW, ROW_H, '#f1f5f9'), label(f, left + CELL_PAD, y + ROW_H / 2 + SMALL / 3, SMALL, ink, { 'font-weight': 700 }));
        answers.forEach((d, c) => {
            const category = table.cells.get(f + '/' + d), at = category ? KANO_CATEGORIES.indexOf(category) : -1, x = left + rowHeadW + c * colW;
            gp.push(cell(x, y, colW, ROW_H, at >= 0 ? tint[at] : '#ffffff'));
            if (at >= 0) {
                gp.push(label(category, x + colW / 2, y + ROW_H / 2 + SMALL / 3, SMALL, ink, { 'text-anchor': 'middle' }));
                written.push(`${f}/${d} ${category}`);
            }
        });
    });
    cellOut.push(mark(owner, view, 'kano-table', { x: left, y: gridTop, width: tableW, height: gridH }, gp, 'Classification table: ' + (written.join(', ') || 'no cell written')));
    // The key: a swatch and the word of each category, in the fixed order, wrapped at the text limit.
    const keyTop = gridTop + gridH + BLOCK_GAP, kp = [];
    let kx = left + whole('Bar colours, in this order:', SMALL) + 8, ky = keyTop;
    kp.push(label('Bar colours, in this order:', left, ky + SMALL, SMALL, ink, { opacity: .8 }));
    KANO_CATEGORIES.forEach((c, i) => {
        const w = SWATCH + 4 + whole(c, SMALL);
        if (kx + w > left + textLimit && kx > left) {
            kx = left;
            ky += SMALL_LINE + 4;
        }
        kp.push(box({ x: kx, y: ky + SMALL - SWATCH + 2, width: SWATCH, height: SWATCH }, tint[i], strong[i], 2), label(c, kx + SWATCH + 4, ky + SMALL, SMALL, ink));
        kx += w + 14;
    });
    const keyLines = wrap(`Each bar counts the responses of a feature in these categories, left to right; a category with no response is left out of the bar. A segment is at least ${MIN_SEG} wide. All bars use one scale: the feature with the most responses is ${BAR_W} wide.`, textLimit, SMALL);
    const keyNoteTop = ky + SMALL_LINE + 6;
    keyLines.forEach((l, j) => kp.push(label(l, left, keyNoteTop + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })));
    const keyH = keyNoteTop + SMALL_LINE * keyLines.length - keyTop;
    cellOut.push(mark(owner, view, 'kano-key', { x: left, y: keyTop, width: textLimit, height: keyH }, kp, 'Bar colours in order: ' + KANO_CATEGORIES.join(', ')));
    // The panels.
    let y = keyTop + keyH + BLOCK_GAP, bottom = y - BLOCK_GAP;
    features.forEach((f, k) => {
        const nameLines = f.title ? wrap(f.title, nameW, TITLE) : [], noteLines = f.note ? wrap(f.note, nameW, SMALL) : [], kindLines = f.badKind ? wrap('Kind not read: ' + f.badKind, nameW, SMALL) : [];
        const leftH = TITLE_LINE * nameLines.length + (noteLines.length || kindLines.length ? 4 : 0) + SMALL_LINE * (noteLines.length + kindLines.length);
        const countLines = wrap(countsOf(f), barArea, SMALL), midH = BAR_H + 6 + SMALL_LINE * countLines.length, info = infoLines(f), rightH = TITLE_LINE * Math.min(2, info.length) + (info.length > 2 ? SMALL_LINE : 0);
        const topH = Math.max(leftH, midH, rightH, BAR_H);
        const listLines = f.responses.flatMap(r => {
            const lines = [];
            if (r.category === undefined)
                lines.push(...wrap(`Not classified, ${r.who || r.title || 'a response'}: ${r.functional || '-'}/${r.dysfunctional || '-'}`, panelW - 2 * PAD, SMALL));
            const text = [r.title, [r.who, r.note].filter(Boolean).join(': ')].filter(Boolean).join(' - ');
            if (text)
                lines.push(...wrap(text, panelW - 2 * PAD, SMALL));
            return lines;
        });
        const panelH = PAD + topH + (listLines.length ? 8 + SMALL_LINE * listLines.length : 0) + PAD, pb = { x: left, y, width: panelW, height: panelH };
        const barX = left + PAD + nameW + COL_GAP, infoX = barX + barArea + COL_GAP, ty = y + PAD;
        const prims = [rounded(pb, '#f8fafc', pale, 8, 1)];
        nameLines.forEach((l, j) => { if (l)
            prims.push(label(l, left + PAD, ty + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })); });
        [...noteLines, ...kindLines].forEach((l, j) => { if (l)
            prims.push(label(l, left + PAD, ty + TITLE_LINE * nameLines.length + 4 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })); });
        countLines.forEach((l, j) => prims.push(label(l, barX, ty + BAR_H + 6 + SMALL + SMALL_LINE * j, SMALL, ink)));
        info.forEach((l, j) => prims.push(j < 2 ? label(l, infoX, ty + TITLE + TITLE_LINE * j, TITLE, ink, j === 0 ? { 'font-weight': 700 } : {}) : label(l, infoX, ty + TITLE_LINE * 2 + SMALL, SMALL, ink, { opacity: .8 })));
        listLines.forEach((l, j) => prims.push(label(l, left + PAD, ty + topH + 8 + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })));
        const entry = featureByKey.get(f.key), description = `Feature ${k + 1} of ${features.length}: ${f.title || '-'}, ${countText(f.responses.length)}, ${f.mostCommon}`;
        panelOut.push(entry ? changed(entry, pb, prims, description) : mark(owner, view, 'kano-feature-' + k, pb, prims, description));
        // The bar: one segment for each category with a response, the number inside, and a short rule at its start so that an empty bar still shows where it begins.
        const bp = [line([barX, ty], [barX, ty + BAR_H], line_, 1)];
        segs[k].forEach(s => {
            bp.push(box({ x: barX + s.x, y: ty, width: s.w, height: BAR_H }, tint[s.i], strong[s.i], 2), label(String(s.c), barX + s.x + s.w / 2, ty + BAR_H / 2 + SMALL / 3, SMALL, ink, { 'font-weight': 700, 'text-anchor': 'middle' }));
        });
        cellOut.push(mark(owner, view, 'kano-bar-' + k, { x: barX, y: ty, width: Math.max(1, barLen[k]), height: BAR_H }, bp, `Bar of ${f.title || '-'}: ${countsOf(f)}`));
        y += panelH + BLOCK_GAP;
        bottom = y - BLOCK_GAP;
    });
    // What has no place in the picture, as written.
    const title_ = (t) => t || '-', extra = [];
    for (const part of table.bad)
        extra.push(...wrap(`Table part not read: ${part}`, textLimit, SMALL));
    for (const part of table.repeated)
        extra.push(...wrap(`Table cell written twice, not used: ${part}`, textLimit, SMALL));
    for (const r of result.outside)
        extra.push(...wrap(`Outside every feature, ${[r.title, [r.who, r.note].filter(Boolean).join(': ')].filter(Boolean).join(' - ') || '-'}: ${r.functional || '-'}/${r.dysfunctional || '-'}`, textLimit, SMALL));
    for (const o of result.other)
        extra.push(...wrap(`Not a response, ${title_(o.title)}: kind ${o.kind}`, textLimit, SMALL));
    if (extra.length) {
        const ey = bottom + BLOCK_GAP;
        cellOut.push(mark(owner, view, 'kano-extra', { x: left, y: ey, width: textLimit, height: SMALL_LINE * extra.length }, extra.map((l, j) => label(l, left, ey + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })), extra.join(' ')));
        bottom = ey + SMALL_LINE * extra.length;
    }
    const right = left + Math.max(contentW, textLimit);
    const caption = kanoCaption(features.length, features.reduce((a, f) => a + f.responses.length, 0)), strip = { x: left, y: bottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    const captionOut = mark(owner, view, 'kano-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption);
    const noteOut = [];
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: right + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the picture (text, rectangles and ellipses; other shapes are not moved).
        const dx = b.x - note.item.bounds.x, dy = b.y - note.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        noteOut.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
    }
    return [...cellOut.slice(0, 3), ...panelOut, ...cellOut.slice(3), captionOut, ...noteOut];
}
/**
 * cohort.retention@1 (catalogue C159): one cohort retention matrix. A caption strip (c cohorts, p periods) stands on top; under it one table: a heading (Cohort, Size and the period heading, for example Period (month), over the
 * numbers of the periods), one row for each cohort in the order written (its label, its size as n = size, and one cell for each period from the smallest to the largest period written anywhere: the count and the percent as
 * "n (p%)", shaded on one ramp from 0 to 100 percent; a period not written is a blank cell) and the row all cohorts (for each period the sum of the counts and the percent of the sum of the sizes, over only the cohorts that have that
 * period written). Under it a legend of the ramp, a list of the notes of cohorts and periods, and a list of what is written but not drawn as a cell. The cells, the totals and the checks come from computeCohort (the rules are in COHORT-RULES.md);
 * the matrix writes down what the author wrote and derives only percentages. Every number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the arithmetic is in rendering-cohort.md. Notes stand to the right.
 */
function cohortRetention(entries, all, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), cohortsIn = nodes.filter(n => n.definition.record.role === 'container'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const key = (e) => refKey(e.definition.ref), byKey = new Map(cohortsIn.map(c => [key(c), c]));
    const members = (e) => memberRecords(e, all).map(m => refKey(m.ref));
    const result = computeCohort(cohortsIn.map(c => { const x = object(metadata(c.definition.record, 'x_cohort')); return { key: key(c), title: titleOf(c.definition.record), kind: x.kind, size: x.size, note: x.note, members: members(c) }; }), objects.map(n => { const x = object(metadata(n.definition.record, 'x_cohort')); return { key: key(n), title: typeof n.definition.record.title === 'string' ? n.definition.record.title : '', kind: x.kind, period: x.period, count: x.count, note: x.note, members: members(n) }; }));
    const trimmed = (v) => typeof v === 'string' ? v.trim() : '', periodLabel = trimmed(options.period_label) || 'Period', periodUnit = trimmed(options.period_unit);
    const PAD = 12, CELL_PAD = 6, TITLE = 13, TITLE_LINE = 17, TEXT = 12, LINE = 15, SMALL = 11, SMALL_LINE = 14, BLOCK_GAP = 16, HEAD = 15, MIN_NAME = 120, MIN_SIZE = 72, MIN_COL = 76, ROW_MIN = 32, HEAD_ROW = 24, STEPS = 11, STEP_W = 22, STEP_H = 16, LEGEND_GAP = 8;
    const ink = '#1e293b', line_ = '#94a3b8', pale = '#cbd5e1', white = '#ffffff';
    // The ramp: one hue, a straight line in each colour channel (rounded) from the 0 percent colour to the 100 percent colour. The text of a cell takes the ink of the theme (resolvedText), so the ramp is chosen to keep that ink readable (4.5 to 1 or more): from a light blue to a mid blue
    // under a light theme (dark ink), and from a deep blue to a mid-dark blue under a dark theme (light ink). Every filled cell is an item of its own.
    const dark = themeInfo(pathValue(viewProperties, 'style.theme'))?.dark === true, RAMP0 = dark ? [10, 36, 60] : [200, 224, 242], RAMP1 = dark ? [42, 110, 163] : [102, 163, 210];
    const hex = (c) => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
    const shade = (percent) => { const t = Math.max(0, Math.min(100, percent)) / 100; return RAMP0.map((a, i) => Math.round(a + (RAMP1[i] - a) * t)); };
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
        return lines;
    };
    const widest = (text, size) => Math.max(0, ...text.split(/\s+/).filter(Boolean).map(w => Math.ceil(graphLabelBounds(w, 0, 0, size).width)));
    const whole = (text, size) => Math.ceil(graphLabelBounds(text, 0, 0, size).width);
    const out = [], cellsOut = [];
    const owner = objects[0] ?? cohortsIn[0] ?? nodes[0];
    if (!owner)
        return out;
    const left = frame.x + 32, top = frame.y + 64, rows = result.cohorts, columns = result.columns;
    const percentText = (p) => p === undefined ? 'n/a' : p + '%', cellText = (count, p) => `${count} (${percentText(p)})`;
    const caption = cohortCaption(rows.length, columns.length), captionW = whole(caption, 13) + 16;
    // The columns: the name column, the size column and one column of one width for every period.
    const sizeText = (r) => r.size !== undefined ? 'n = ' + r.size : r.sizeWritten ? 'n = ' + r.sizeWritten : 'size not written';
    const CAP = 'weighted, cohorts with this period only', ALL = 'All cohorts';
    const nameW = Math.max(MIN_NAME, 2 * CELL_PAD + Math.max(widest(ALL, TITLE), widest(CAP, SMALL), widest('Cohort', SMALL), ...rows.map(r => Math.max(widest(r.title, TITLE), widest(r.badKind ? 'Kind not read: ' + r.badKind : '', SMALL)))));
    const sizeW = Math.max(MIN_SIZE, 2 * CELL_PAD + Math.max(widest('Size', SMALL), ...rows.map(r => widest(sizeText(r), SMALL))));
    const cellTexts = [...rows.flatMap(r => [...r.cells.values()].map(c => cellText(c.count, c.percent))), ...result.totals.map(t => cellText(t.count, t.percent)), ...result.totals.map(t => 'of ' + t.size)];
    const colW = columns.length ? Math.max(MIN_COL, 2 * CELL_PAD + Math.max(...cellTexts.map(t => whole(t, TEXT)), ...columns.map(p => whole(String(p), TEXT)))) : 0;
    const tableW = nameW + sizeW + colW * columns.length, periodHead = periodLabel + (periodUnit ? ` (${periodUnit})` : '');
    const headLines = columns.length ? wrap(periodHead, colW * columns.length - 2 * CELL_PAD, SMALL) : [];
    const head1 = Math.max(HEAD_ROW, 2 * CELL_PAD + SMALL_LINE * Math.max(1, headLines.length)), headH = columns.length ? head1 + HEAD_ROW : head1;
    const wide = Math.max(tableW, captionW, STEPS * STEP_W + 2 * 40 + 24, 360), bandText = wide - 2 * PAD;
    let y = top;
    // The caption on top.
    const strip = { x: left, y, width: captionW, height: 28 };
    out.push(mark(owner, view, 'cohort-summary', strip, [rounded(strip, '#f8fafc', line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    y += 28 + BLOCK_GAP;
    const colX = (c) => left + nameW + sizeW + colW * c;
    if (rows.length) {
        // The heading: the cohort cell and the size cell stand over both heading rows; the period heading spans every period column; under it the numbers.
        const hp = [];
        const cell = (b, text, size, fill, bold, centre) => { hp.push(rounded(b, fill, pale, 4, 1)); text.forEach((l, j) => hp.push(label(l, centre ? b.x + b.width / 2 : b.x + CELL_PAD, b.y + CELL_PAD + size + (size === SMALL ? SMALL_LINE : LINE) * j, size, ink, { ...(bold ? { 'font-weight': 700 } : {}), ...(centre ? { 'text-anchor': 'middle' } : {}) }))); };
        cell({ x: left, y, width: nameW, height: headH }, ['Cohort'], SMALL, '#f1f5f9', true, false);
        cell({ x: left + nameW, y, width: sizeW, height: headH }, ['Size'], SMALL, '#f1f5f9', true, false);
        if (columns.length) {
            cell({ x: colX(0), y, width: colW * columns.length, height: head1 }, headLines, SMALL, '#f1f5f9', true, true);
            columns.forEach((p, c) => cell({ x: colX(c), y: y + head1, width: colW, height: HEAD_ROW }, [String(p)], SMALL, '#f1f5f9', true, true));
        }
        out.push(mark(owner, view, 'cohort-head', { x: left, y, width: tableW, height: headH }, hp, 'Columns: Cohort, Size' + (columns.length ? ', ' + periodHead + ' ' + columns.join(', ') : '')));
        y += headH;
        rows.forEach((r, i) => {
            const nameLines = wrap(r.title, nameW - 2 * CELL_PAD, TITLE), kindLines = r.badKind ? wrap('Kind not read: ' + r.badKind, nameW - 2 * CELL_PAD, SMALL) : [];
            const sizeLines = wrap(sizeText(r), sizeW - 2 * CELL_PAD, SMALL);
            const height = Math.max(ROW_MIN, 2 * CELL_PAD + TITLE_LINE * nameLines.length + SMALL_LINE * kindLines.length, 2 * CELL_PAD + SMALL_LINE * sizeLines.length), rb = { x: left, y, width: tableW, height }, prims = [];
            prims.push(rounded({ x: left, y, width: nameW, height }, '#f1f5f9', pale, 4, 1), rounded({ x: left + nameW, y, width: sizeW, height }, '#f1f5f9', pale, 4, 1));
            nameLines.forEach((l, j) => prims.push(label(l, left + CELL_PAD, y + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
            kindLines.forEach((l, j) => prims.push(label(l, left + CELL_PAD, y + CELL_PAD + TITLE_LINE * nameLines.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })));
            sizeLines.forEach((l, j) => prims.push(label(l, left + nameW + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, ink)));
            columns.forEach((p, c) => {
                const cellB = { x: colX(c), y, width: colW, height }, v = r.cells.get(p);
                if (!v) {
                    prims.push(rounded(cellB, white, pale, 4, 1));
                    return;
                }
                const fill = v.exact === undefined ? [255, 255, 255] : shade(v.exact), text = cellText(v.count, v.percent);
                cellsOut.push(mark(owner, view, `cohort-cell-${i}-${c}`, cellB, [rounded(cellB, hex(fill), pale, 4, 1), label(text, colX(c) + colW / 2, y + height / 2 + 4, TEXT, ink, { 'text-anchor': 'middle' })], `${r.title}, ${periodLabel} ${p}: ${text}`));
            });
            const el = byKey.get(r.key), d = `${r.title}, ${sizeText(r)}: ` + (columns.map(p => { const v = r.cells.get(p); return v ? `${p} ${cellText(v.count, v.percent)}` : ''; }).filter(Boolean).join(', ') || 'no period');
            out.push(el ? changed(el, rb, prims, d) : mark(owner, view, `cohort-row-${i}`, rb, prims, d));
            y += height;
        });
        // The row all cohorts: the label and the words that say how it is weighted, then for each period the sum of the counts with the percent of the sum of the sizes and, smaller, of how many members.
        if (columns.length) {
            const nameLines = wrap(ALL, nameW - 2 * CELL_PAD, TITLE), capLines = wrap(CAP, nameW - 2 * CELL_PAD, SMALL);
            const height = Math.max(ROW_MIN + SMALL_LINE, 2 * CELL_PAD + TITLE_LINE * nameLines.length + SMALL_LINE * capLines.length), rb = { x: left, y, width: tableW, height }, prims = [];
            prims.push(rounded({ x: left, y, width: nameW, height }, '#f1f5f9', pale, 4, 1), rounded({ x: left + nameW, y, width: sizeW, height }, '#f1f5f9', pale, 4, 1));
            nameLines.forEach((l, j) => prims.push(label(l, left + CELL_PAD, y + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, ink, { 'font-weight': 700 })));
            capLines.forEach((l, j) => prims.push(label(l, left + CELL_PAD, y + CELL_PAD + TITLE_LINE * nameLines.length + SMALL + SMALL_LINE * j, SMALL, ink, { opacity: .8 })));
            result.totals.forEach((t, c) => {
                const cellB = { x: colX(c), y, width: colW, height }, fill = t.exact === undefined ? [255, 255, 255] : shade(t.exact), text = cellText(t.count, t.percent);
                cellsOut.push(mark(owner, view, `cohort-all-${c}`, cellB, [rounded(cellB, hex(fill), pale, 4, 1), label(text, colX(c) + colW / 2, y + height / 2 - 2, TEXT, ink, { 'text-anchor': 'middle' }), label('of ' + t.size, colX(c) + colW / 2, y + height / 2 + SMALL_LINE - 1, SMALL, ink, { 'text-anchor': 'middle' })], `${ALL}, ${periodLabel} ${t.period}: ${text} of ${t.size}`));
            });
            out.push(mark(owner, view, 'cohort-all', rb, prims, ALL + ' (' + CAP + '): ' + result.totals.map(t => `${t.period} ${cellText(t.count, t.percent)} of ${t.size}`).join(', ')));
            y += height;
        }
        // The legend: the ramp as eleven swatches (0, 10, ... 100 percent) between the words 0% and 100%.
        y += BLOCK_GAP;
        const lp = [], zeroW = whole('0%', SMALL), hundredW = whole('100%', SMALL), rampX = left + zeroW + LEGEND_GAP;
        lp.push(label('0%', left, y + STEP_H - 3, SMALL, ink));
        for (let k = 0; k < STEPS; k++)
            lp.push(rounded({ x: rampX + k * STEP_W, y, width: STEP_W, height: STEP_H }, hex(shade(k * 10)), pale, 0, 1));
        lp.push(label('100%', rampX + STEPS * STEP_W + LEGEND_GAP, y + STEP_H - 3, SMALL, ink));
        const keyX = rampX + STEPS * STEP_W + LEGEND_GAP + hundredW + 16, keyLines = wrap('Shade: the count divided by the size of the cohort, from 0% to 100% (a figure above 100% is shaded as 100%).', Math.max(120, left + wide - keyX), SMALL);
        keyLines.forEach((l, j) => lp.push(label(l, keyX, y + SMALL + SMALL_LINE * j - 1, SMALL, ink, { opacity: .8 })));
        const legendH = Math.max(STEP_H, SMALL_LINE * keyLines.length);
        out.push(mark(owner, view, 'cohort-legend', { x: left, y, width: wide, height: legendH }, lp, 'Shade from 0% to 100%'));
        y += legendH;
    }
    // A section heading with its lines (notes, and what is written but not drawn as a cell).
    const section = (title, id, lines) => {
        if (!lines.length)
            return;
        y += BLOCK_GAP;
        const wrapped = lines.map(l => wrap(l, bandText, SMALL)), h = HEAD + 6 + wrapped.reduce((a, w) => a + SMALL_LINE * w.length + 2, 0), p = [label(title, left, y + HEAD, HEAD, ink, { 'font-weight': 700 })];
        let ly = y + HEAD + 6;
        wrapped.forEach(w => { w.forEach((l, j) => p.push(label(l, left + PAD, ly + SMALL + SMALL_LINE * j, SMALL, ink))); ly += SMALL_LINE * w.length + 2; });
        out.push(mark(owner, view, id, { x: left, y, width: wide, height: h }, p, title + ': ' + lines.join(' ')));
        y += h;
    };
    section('Notes', 'cohort-notes', rows.flatMap(r => [...(r.note ? [`${r.title}: ${r.note}`] : []), ...r.periodNotes.map(n => `${r.title}, ${periodLabel.toLowerCase()} ${n.period}: ${n.note}`)]));
    section('Not drawn in the matrix', 'cohort-undrawn', [...rows.flatMap(r => r.notDrawn.map(t => `${r.title}: ${t}`)), ...result.outside.map(t => `Outside every cohort: ${t}`), ...result.other.map(o => `${o.title || 'Untitled'} (kind written: ${o.kind})`)]);
    let noteY = top;
    for (const nt of notesIn) {
        const b = { x: left + wide + 24, y: noteY, width: 220, height: nt.item.bounds.height || 80 };
        noteY += b.height + 20;
        const dx = b.x - nt.item.bounds.x, dy = b.y - nt.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(nt, b, nt.item.primitives.length ? nt.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(nt.definition.record)));
    }
    return [...out, ...cellsOut];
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
 * spc.chart@1 (catalogue C066, initial statistical-control pack): an individuals and moving-range control chart from numbers the author wrote. One element (object) for
 * each point, in the order written, evenly spaced. The statistics (X-bar, MR-bar, UCL, LCL, the flags) come from computeSpc and the vertical range of the individuals
 * chart from spcRange; every other number is a fixed constant or the label estimate (graphLabelBounds), so each program can compute the same picture: the formulas are in
 * rendering-control-chart.md. Nothing here judges a process: a flagged point is drawn and counted, and no rule suite, capability or "in control" verdict exists.
 */
function spcChart(entries, frame, viewProperties, view) {
    const options = object(pathValue(viewProperties, 'projection.options'));
    const nodes = entries.filter(e => e.definition.record.category !== 'relation');
    const objects = nodes.filter(n => n.definition.record.role === 'object'), notesIn = nodes.filter(n => n.definition.record.role === 'note');
    const setting = (e) => object(metadata(e.definition.record, 'x_spc')), key = (e) => refKey(e.definition.ref);
    const result = computeSpc(objects.map(n => { const x = setting(n); return { key: key(n), title: titleOf(n.definition.record), label: x.label, value: x.value, note: x.note }; }), options.unit, options.spc_baseline);
    const MIN_SLOT = 44, MIN_W = 280, H1 = 240, H2 = 120, PAD1 = 26, PAD2 = 14, R = 4;
    const ink = '#1e293b', grid = '#e2e8f0', axisColour = '#64748b', limitColour = '#dc2626', pale = '#f8fafc', line_ = '#94a3b8', blue = colors[0];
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
        return current ? [...lines, current] : lines;
    };
    const out = [], owner = objects[0] ?? nodes[0];
    if (!owner)
        return out;
    const n = result.points.length, ucl = result.ucl, lcl = result.lcl, xbar = result.xbar, mrbar = result.mrbar, limits = ucl !== undefined && lcl !== undefined && xbar !== undefined && mrbar !== undefined;
    // The vertical ranges: the individuals chart covers every valid value and both limits; the moving-range chart runs from 0 to a nice maximum of the largest moving range.
    const values = result.points.flatMap(p => p.value === undefined ? [] : [p.value]), mrs = result.points.flatMap(p => p.mr === undefined ? [] : [p.mr]);
    const yr = spcRange(values.length || limits ? Math.min(...values, ...(limits ? [lcl] : [])) : 0, values.length || limits ? Math.max(...values, ...(limits ? [ucl] : [])) : 1);
    const mr = burndownAxis(Math.max(0, ...mrs, mrbar ?? 0));
    // Widths: the vertical axis column holds the widest tick label; a slot holds the longest word of a point label; the right column holds the widest line label.
    const tickWidth = Math.max(0, ...yr.ticks.map(t => graphLabelBounds(numberLabel(t), 0, 0, 10).width), ...mr.ticks.map(t => graphLabelBounds(numberLabel(t), 0, 0, 10).width));
    const AXIS_W = Math.max(56, Math.ceil(tickWidth) + 14);
    const words = result.points.flatMap(p => p.label.split(/\s+/).filter(Boolean)).map(w => graphLabelBounds(w, 0, 0, 10).width);
    const SLOT = Math.max(MIN_SLOT, Math.ceil(Math.max(0, ...words)) + 8);
    const lineLabels = limits ? [`UCL = ${spcNumber(ucl)}`, `X-bar = ${spcNumber(xbar)}`, `LCL = ${spcNumber(lcl)}`, `MR-bar = ${spcNumber(mrbar)}`] : [];
    const GUT = lineLabels.length ? Math.ceil(Math.max(...lineLabels.map(t => graphLabelBounds(t, 0, 0, 11).width))) + 12 : 0;
    const left = frame.x + 20, top = frame.y + 64, W = Math.max(MIN_W, SLOT * n), slot = W / Math.max(1, n), PX = left + AXIS_W, plotRight = PX + W;
    const plotTop = top + 62, plotBottom = plotTop + H1;
    const yOf = (v) => plotBottom - PAD1 - (v - yr.lo) / (yr.hi - yr.lo) * (H1 - 2 * PAD1), xOf = (i) => PX + (i + .5) * slot;
    const labelLines = result.points.map(p => wrap(p.label, slot - 4, 10)), maxLines = Math.max(1, ...labelLines.map(l => l.length));
    const labelsBottom = plotBottom + 16 + 12 * (maxLines - 1) + 3;
    const baseIdx = result.points.flatMap((p, i) => p.inBaseline ? [i] : []);
    const bracketY = labelsBottom + 10, belowBracket = baseIdx.length ? bracketY + 16 : labelsBottom;
    const mrTop = belowBracket + 24, mrPlotTop = mrTop + 26, mrPlotBottom = mrPlotTop + H2;
    const yMr = (v) => mrPlotBottom - PAD2 - v / mr.max * (H2 - 2 * PAD2);
    // The individuals plot: grid lines and tick labels, the two axes, the heading, the unit and (with no point) a plain sentence.
    const plot = [label('Individuals', PX, top + 14, 13, ink, { 'font-weight': 700 })];
    yr.ticks.forEach(t => { const y = yOf(t); plot.push(path(`M${PX},${y}H${plotRight}`, 'none', grid, 1), label(numberLabel(t), PX - 6, y + 4, 10, ink, { 'text-anchor': 'end' })); });
    plot.push(path(`M${PX},${plotTop}V${plotBottom}H${plotRight}`, 'none', axisColour, 1.5));
    if (result.unit)
        plot.push(label(result.unit, PX, top + 38, 12, ink));
    if (!n)
        plot.push(label('No points written', PX + W / 2, plotTop + H1 / 2, 14, ink, { 'text-anchor': 'middle', opacity: .7 }));
    out.push(mark(owner, view, 'spc-plot', { x: left, y: top, width: AXIS_W + W, height: plotBottom - top }, plot, `Individuals chart${result.unit ? ' in ' + result.unit : ''}, axis from ${numberLabel(yr.lo)} to ${numberLabel(yr.hi)}`));
    // The centre line and the limits (dashed), with their labels in the right column; the labels of lines that are close are moved apart by 14 (the limits move away from the centre line).
    if (limits) {
        const yX = yOf(xbar), yU = yOf(ucl), yL = yOf(lcl), lx = plotRight + 8, ys = [Math.min(yU + 4, yX + 4 - 14), yX + 4, Math.max(yL + 4, yX + 4 + 14)];
        const dashed = [[yU, limitColour], [yX, axisColour], [yL, limitColour]];
        out.push(mark(owner, view, 'spc-limits', { x: PX, y: Math.min(yU, ys[0] - 10), width: W + GUT, height: Math.max(yL, ys[2]) - Math.min(yU, ys[0] - 10) + 10 }, [...dashed.map(([y, c]) => path(`M${PX},${y}H${plotRight}`, 'none', c, 1.5, '6 4')), ...[0, 1, 2].map(i => label(lineLabels[i], lx, ys[i], 11, ink))], `Centre line ${spcNumber(xbar)}, limits ${spcNumber(lcl)} and ${spcNumber(ucl)}`));
    }
    // The line: one path for each run of points next to each other that have a value; a point without a value breaks it and nothing is interpolated.
    const runs = (pick) => {
        const found = [];
        let run = [];
        result.points.forEach((p, i) => { if (pick(p) !== undefined)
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
    const joins = (pick, yFor) => runs(pick).filter(r => r.length > 1).map(r => path(pointsPath(r.map(i => [xOf(i), yFor(pick(result.points[i]))])), 'none', blue, 2.5));
    const valueLine = joins(p => p.value, yOf);
    if (valueLine.length)
        out.push(mark(owner, view, 'spc-line', { x: PX, y: plotTop, width: W, height: H1 }, valueLine, 'Individuals line'));
    // The moving-range chart: heading, grid, ticks, axes, the dashed mean line with its label, and the line.
    const mrPlot = [label('Moving range', PX, mrTop + 14, 13, ink, { 'font-weight': 700 })];
    mr.ticks.forEach(t => { const y = yMr(t); mrPlot.push(path(`M${PX},${y}H${plotRight}`, 'none', grid, 1), label(numberLabel(t), PX - 6, y + 4, 10, ink, { 'text-anchor': 'end' })); });
    mrPlot.push(path(`M${PX},${mrPlotTop}V${mrPlotBottom}H${plotRight}`, 'none', axisColour, 1.5));
    out.push(mark(owner, view, 'spc-mr-plot', { x: left, y: mrTop, width: AXIS_W + W, height: mrPlotBottom - mrTop }, mrPlot, `Moving-range chart, axis from 0 to ${numberLabel(mr.max)}`));
    if (limits)
        out.push(mark(owner, view, 'spc-mr-mean', { x: PX, y: yMr(mrbar) - 10, width: W + GUT, height: 20 }, [path(`M${PX},${yMr(mrbar)}H${plotRight}`, 'none', axisColour, 1.5, '6 4'), label(lineLabels[3], plotRight + 8, yMr(mrbar) + 4, 11, ink)], `Mean moving range ${spcNumber(mrbar)}`));
    const mrLine = joins(p => p.mr, yMr);
    if (mrLine.length)
        out.push(mark(owner, view, 'spc-mr-line', { x: PX, y: mrPlotTop, width: W, height: H2 }, mrLine, 'Moving-range line'));
    // The points: the marker (a ring and the word "outside" for a flagged point), the label under the axis and the moving-range marker; one item for each element, as wide as its slot.
    const byKey = new Map(objects.map(o => [key(o), o]));
    result.points.forEach((p, i) => {
        const node = byKey.get(p.key);
        if (!node)
            return;
        const x = xOf(i), prims = [];
        if (p.value !== undefined) {
            const y = yOf(p.value);
            if (p.flagged) {
                const above = p.value > ucl;
                prims.push(oval({ x: x - 9, y: y - 9, width: 18, height: 18 }, 'none', limitColour, 2), label('outside', x, above ? y - 14 : y + 20, 11, ink, { 'text-anchor': 'middle', 'font-weight': 600 }));
            }
            prims.push(oval({ x: x - R, y: y - R, width: 2 * R, height: 2 * R }, p.flagged ? limitColour : blue, '#ffffff', 1.5));
        }
        labelLines[i].forEach((t, k) => prims.push(label(t, x, plotBottom + 16 + 12 * k, 10, ink, { 'text-anchor': 'middle' })));
        if (p.mr !== undefined)
            prims.push(oval({ x: x - R, y: yMr(p.mr) - R, width: 2 * R, height: 2 * R }, blue, '#ffffff', 1.5));
        out.push(changed(node, { x: PX + i * slot, y: plotTop, width: slot, height: mrPlotBottom - plotTop }, prims, `Point ${p.label || '(no label)'}: ${p.value === undefined ? 'no value' : spcNumber(p.value)}${p.flagged ? ', outside the limits' : ''}`));
    });
    // The baseline bracket under the labels and the caption.
    if (baseIdx.length) {
        const x1 = xOf(baseIdx[0]) - slot / 2 + 4, x2 = xOf(baseIdx[baseIdx.length - 1]) + slot / 2 - 4, text = `baseline (${baseIdx.length})`;
        out.push(mark(owner, view, 'spc-baseline', { x: x1, y: bracketY - 5, width: x2 - x1, height: 24 }, [path(`M${x1},${bracketY - 5}V${bracketY}H${x2}V${bracketY - 5}`, 'none', axisColour, 1.5), label(text, (x1 + x2) / 2, bracketY + 13, 10, ink, { 'text-anchor': 'middle' })], `Baseline: the first ${baseIdx.length} points`));
    }
    const caption = spcCaption(result.valid, result.baseline, result.flagged), strip = { x: left, y: mrPlotBottom + 24, width: graphLabelBounds(caption, 0, 0, 13).width + 16, height: 28 };
    out.push(mark(owner, view, 'spc-summary', strip, [rounded(strip, pale, line_, 6, 1), label(caption, strip.x + 8, strip.y + 19, 13, ink, { 'font-weight': 600 })], caption));
    // Every authored text that has no place in the charts is written out under the caption: the notes of the points, the points that were not plotted (a missing value, or the value as written) and a baseline that could not be used.
    const sections = [
        ['Notes', result.points.filter(p => p.note).flatMap(p => wrap(`${p.label ? p.label + ': ' : ''}${p.note}`, AXIS_W + W - 8, 11))],
        ['Not plotted', [...result.points.filter(p => p.value === undefined).flatMap(p => wrap(`${p.label || '(no label)'}: ${p.written ? p.written : 'no value'}`, AXIS_W + W - 8, 11)), ...(result.badBaseline ? [`spc_baseline was not used: ${result.badBaseline}`] : [])]],
    ];
    const listed = sections.filter(([, lines]) => lines.length);
    if (listed.length) {
        const prims = [];
        let y = strip.y + 52;
        for (const [title, lines] of listed) {
            prims.push(label(title, left, y, 12, ink, { 'font-weight': 700 }));
            y += 18;
            for (const t of lines) {
                prims.push(label(t, left, y, 11, ink));
                y += 14;
            }
            y += 8;
        }
        out.push(mark(owner, view, 'spc-notes', { x: left, y: strip.y + 38, width: AXIS_W + W, height: y - strip.y - 46 }, prims, 'Notes of the points and the points not plotted'));
    }
    let noteY = top;
    for (const note of notesIn) {
        const b = { x: plotRight + GUT + 24, y: noteY, width: 220, height: note.item.bounds.height || 80 };
        noteY += b.height + 20;
        // The note's own drawing is made where the note stands in the view; it is moved by the difference between that place and the place it takes beside the chart (text, rectangles and ellipses; other shapes are not moved).
        const dx = b.x - note.item.bounds.x, dy = b.y - note.item.bounds.y;
        const moved = (q) => q.kind === 'text' ? { ...q, runs: q.runs.map(r => ({ ...r, x: r.x + dx, y: r.y + dy })) } : q.kind === 'rect' || q.kind === 'ellipse' ? { ...q, bounds: { ...q.bounds, x: q.bounds.x + dx, y: q.bounds.y + dy } } : q;
        out.push(changed(note, b, note.item.primitives.length ? note.item.primitives.map(moved) : [box(b, '#fff7d6', '#d4b84a', 1)], titleOf(note.definition.record)));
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
    return result;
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
    if (profile === 'affinity.record@1')
        return { entries: resolvedText(affinityRecord(entries, all, frame, view), profile), diagnostics, unavailable };
    if (profile === 'ngt.record@1')
        return { entries: resolvedText(ngtRecord(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'ooo.record@1')
        return { entries: resolvedText(oooRecord(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'qplan.sheet@1')
        return { entries: resolvedText(qplanSheet(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'adr.log@1')
        return { entries: resolvedText(adrLog(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'cte.map@1')
        return { entries: resolvedText(cteMap(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'air.risk@1')
        return { entries: resolvedText(airRisk(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'rrp.plan@1')
        return { entries: resolvedText(rrpPlan(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'req.board@1')
        return { entries: resolvedText(reqBoard(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'chg.log@1')
        return { entries: resolvedText(chgLog(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'slr.review@1')
        return { entries: resolvedText(slrReview(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'mon.board@1')
        return { entries: resolvedText(monBoard(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'sup.record@1')
        return { entries: resolvedText(supRecord(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'val.plan@1')
        return { entries: resolvedText(valPlan(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'rbac.record@1')
        return { entries: resolvedText(rbacRecord(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'runlin.record@1')
        return { entries: resolvedText(runlinRecord(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'prov.record@1')
        return { entries: resolvedText(provRecord(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'term.glossary@1')
        return { entries: resolvedText(termGlossary(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'pm.record@1')
        return { entries: resolvedText(pmRecord(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'csf.profile@1')
        return { entries: resolvedText(csfProfile(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'tm.model@1')
        return { entries: resolvedText(tmModel(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'spc.chart@1')
        return { entries: resolvedText(spcChart(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'qfd.house@1')
        return { entries: resolvedText(qfdHouse(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'check.sheet@1')
        return { entries: resolvedText(checkSheet(entries, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'spag.diagram@1')
        return { entries: resolvedText(spagDiagram(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'kano.model@1')
        return { entries: resolvedText(kanoModel(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'cohort.retention@1')
        return { entries: resolvedText(cohortRetention(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'mvote.record@1')
        return { entries: resolvedText(mvoteRecord(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
    if (profile === 'brain.record@1')
        return { entries: resolvedText(brainRecord(entries, all, frame, options.viewProperties ?? view.record, view), profile), diagnostics, unavailable };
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