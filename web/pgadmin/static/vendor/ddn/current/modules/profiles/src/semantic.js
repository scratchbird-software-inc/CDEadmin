import { getProfile, resolveRecord, selectedItems } from './core.js';
import { getPath, isRecord, stableStringify, validateSchema } from './schema-core.js';
import { analyzeDecision, calculateCriticalPath } from './analysis.js';
import { flatTraceAnalysis } from './analysis-profile.js';
import { projectionDiagnostics, projectionRows } from './projection-rules.js';
import { parseRailroad, railroadReferences } from './railroad.js';
import { computeFlow } from './flow-metrics.js';
import { computeLoad } from './resource-load.js';
import { computeIncident } from './incident.js';
import { computeSipoc } from './sipoc.js';
import { computePdca } from './pdca.js';
import { computeDmaic } from './dmaic.js';
import { computeEightd } from './eightd.js';
import { computeA3 } from './a3.js';
import { computeForce } from './force.js';
import { computeWhys } from './whys.js';
import { computeIrel } from './irel.js';
import { computePdpc } from './pdpc.js';
import { computeOkr } from './okr.js';
import { computeOst } from './ost.js';
import { computeImpact } from './impact.js';
import { computeExp } from './exp.js';
import { computeBrain } from './brain.js';
import { computeAffinity } from './affinity.js';
import { computeNgt } from './ngt.js';
import { computeMvote } from './mvote.js';
import { computeCheck } from './check.js';
import { computeQfd } from './qfd.js';
import { computeKano } from './kano.js';
import { computeDiscovery } from './pdiscovery.js';
import { computeRoleResp } from './role-resp.js';
import { computeCalendar } from './calevents.js';
import { computeEmissions } from './emissions.js';
import { computeTutorial } from './tutorial.js';
import { computeCohort } from './cohort.js';
import { computeHowto } from './howto.js';
import { computeAttribution } from './attribution.js';
import { computePconformance } from './pconformance.js';
import { computeCapability } from './capability.js';
import { computePerformance } from './pperformance.js';
import { computeOrgChange } from './orgchange.js';
import { computeRefdoc } from './refdoc.js';
import { computeOlap } from './olap.js';
import { computeBcf } from './bcf.js';
import { computeStakeholders } from './stakeholder.js';
import { computeExplain } from './explain.js';
import { computeCausal } from './causal.js';
import { computeTm } from './tm.js';
import { computeCsf } from './csf.js';
import { computeAir } from './air.js';
import { computeRrp } from './rrp.js';
import { computePm } from './pm.js';
import { computeSup } from './sup.js';
import { computeVal } from './val.js';
import { computeRbac } from './rbac.js';
import { computeRunlin } from './runlin.js';
import { computeProv } from './prov.js';
import { computeTerm } from './term.js';
import { computeReq } from './req.js';
import { computeChg } from './chg.js';
import { computeMon } from './mon.js';
import { computeSlr } from './slr.js';
import { computeCte } from './cte.js';
import { computeSpag } from './spag.js';
import { computeOoo } from './ooo.js';
import { computeQplan } from './qplan.js';
import { computeAdr } from './adr.js';
import { computeSmap } from './smap.js';
import { computeDd } from './dd.js';
import { computeScen } from './scen.js';
import { computeBacklog } from './backlog.js';
import { computeDaily } from './daily.js';
import { computeReview } from './review.js';
import { computeRetro } from './retro.js';
import { computeDod } from './dod.js';
import { computeBurndown } from './burndown.js';
import { computeSpc } from './spc.js';
import { computeLineage } from './lineage.js';
import { computeIds } from './ids.js';
import { computeWardley } from './wardley.js';
import { computeTopicmap } from './topicmap.js';
import { computeScor } from './scor.js';
import { computePublish } from './doc-publish.js';
import { computeProcurement } from './procurement.js';
import { computeDecision } from './decision.js';
import { computeProduction } from './production.js';
import { computeReturns } from './circular-returns.js';
import { computeStockFlow } from './stockflow.js';
import { computeScenarioCalc } from './scenario-calc.js';
const object = (v) => isRecord(v) ? v : {};
const array = (v) => Array.isArray(v) ? v : [];
const text = (v) => typeof v === 'string' ? v : '';
const key = (v) => v.file + '\0' + v.ref.id;
const role = (v) => text(v.record.role);
const finite = (v) => typeof v === 'number' && Number.isFinite(v);
const meta = (v, name) => getPath(v.record, 'metadata.' + name);
export function profileSelection(view, records) {
    const selected = new Map();
    const resolve = (ref, owner = view) => typeof ref === 'string' ? records.find(r => r.file === owner.file && (r.record.name === ref || r.ref.id === ref)) : resolveRecord(records, owner.file, ref);
    for (const [k, item] of selectedItems(view, records, getProfile(typeof view.record.profile === 'string' ? view.record.profile : 'sbn@1')?.relation_roles ?? []).selected)
        selected.set(k, item);
    const nodes = [...selected.values()].filter(r => r.record.category !== 'relation'), edges = [...selected.values()].filter(r => r.record.category === 'relation');
    const links = [];
    for (const item of edges) {
        const ends = array(item.record.endpoints).filter(isRecord), from = resolve(ends[0]?.definition, item), to = resolve(ends[1]?.definition, item);
        if (from && to)
            links.push({ item, from, to, ends });
    }
    return { nodes, edges, links, selected, resolve };
}
function topological(nodes, links) {
    const ids = new Set(nodes.map(key)), degree = new Map(nodes.map(n => [key(n), 0])), outgoing = new Map(nodes.map(n => [key(n), []]));
    for (const l of links)
        if (ids.has(key(l.from)) && ids.has(key(l.to))) {
            degree.set(key(l.to), degree.get(key(l.to)) + 1);
            outgoing.get(key(l.from)).push(key(l.to));
        }
    const queue = [...degree].filter(([, n]) => !n).map(([id]) => id);
    for (let i = 0; i < queue.length; i++)
        for (const next of outgoing.get(queue[i])) {
            degree.set(next, degree.get(next) - 1);
            if (!degree.get(next))
                queue.push(next);
        }
    return queue.length === nodes.length;
}
export function completeProfileDiagnostics(view, records, review = false) {
    const profileId = text(view.record.profile), profile = getProfile(profileId);
    if (!profile)
        return [];
    const result = [];
    const issue = (code, message, target = view.ref, severity = 'error') => result.push({ code, severity, message, target, rule: 'sbn.profile.' + profileId });
    const incomplete = (message, target = view.ref) => { if (review)
        issue('SBN-PROFILE-INCOMPLETE', message, target, 'warning'); };
    const { nodes, edges, links, selected, resolve } = profileSelection(view, records);
    const regions = array(view.record.regions).filter(isRecord);
    const regionOf = (n) => regions.find(region => array(region.members).some(ref => resolve(ref) === n));
    const regionOwner = (n) => { const region = regionOf(n); return region ? resolve(region.scope) : resolve(object(meta(n, 'x_diagram')).owner, n); };
    const regionKey = (n) => text(regionOf(n)?.id) || text(object(meta(n, 'x_diagram')).owner);
    const regionIds = new Set();
    for (const region of regions) {
        const id = text(region.id);
        if (regionIds.has(id))
            issue('SBN-REGION-ID', 'Region IDs must be unique');
        regionIds.add(id);
        for (const member of array(region.members))
            if (!resolve(member) || !selected.has(key(resolve(member))))
                issue('SBN-REGION-MEMBER', 'Region member must resolve to a selected item');
        if (region.scope !== undefined && !resolve(region.scope))
            issue('SBN-REGION-SCOPE', 'Region scope must resolve');
    }
    for (const region of regions) {
        const seen = new Set();
        let current = region;
        while (current) {
            const id = text(current.id);
            if (seen.has(id)) {
                issue('SBN-REGION-CYCLE', 'Region nesting must be acyclic');
                break;
            }
            seen.add(id);
            const parent = current.parent;
            if (parent !== undefined && !regionIds.has(text(parent))) {
                issue('SBN-REGION-PARENT', 'Region parent must exist');
                break;
            }
            current = parent === undefined ? undefined : regions.find(r => r.id === parent);
        }
    }
    const incoming = (n, within = links) => within.filter(l => key(l.to) === key(n));
    const outgoing = (n, within = links) => within.filter(l => key(l.from) === key(n));
    const members = (n) => array(n.record.members).map(r => resolve(r, n)).filter((r) => !!r);
    const selectedRef = (reference, owner, roles) => { const target = resolve(reference, owner); return target && selected.has(key(target)) && (!roles || roles.includes(role(target))) ? target : undefined; };
    const unique = (values, code, description) => { const defined = values.filter((v) => !!v); if (new Set(defined).size !== defined.length)
        issue(code, description); };
    const cycle = (subset, code) => { if (!topological(nodes, subset))
        issue(code, 'The declared relationship graph must be acyclic'); };
    // Metadata is typed by schema, but ownership and cross-reference predicates are semantic.
    for (const n of [...nodes, ...edges]) {
        const m = object(n.record.metadata), r = role(n);
        for (const [name, admitted] of Object.entries({ x_petri: ['petri.'], x_idef0: ['idef0.'], x_vsm: ['vsm.process'], x_contact: ['ladder.contact'], x_coil: ['ladder.coil'], x_gateway: ['flow.gateway'], x_event: ['flow.start', 'flow.end', 'flow.intermediate'], x_epc: ['epk.connector'], x_chen: ['entity', 'field', 'assoc', 'ref'], x_instance: ['object', 'record'], x_rack: ['network.rack', 'network.server', 'network.switch'], x_states: ['uml.', 'msc.', 'object', 'service', 'application'], x_gate: ['tree.gate'], x_activity: ['flow.process', 'flow.subprocess', 'flow.choreotask'], x_io: ['flow.datainput', 'flow.dataoutput'], x_bands: ['flow.choreotask'], x_sentry: ['cmmn.sentry'], x_boxed: ['dmn.decision', 'dmn.bkm'] })) {
            if (m[name] !== undefined && !admitted.some(a => a.endsWith('.') ? r.startsWith(a) : r === a))
                issue('SBN-METADATA-OWNER', name + ' is not legal on ' + r, n.ref);
        }
        if (m.x_petri !== undefined) {
            const p = object(m.x_petri);
            if (p.tokens !== undefined && r !== 'petri.place' || p.weight !== undefined && !['petri.arc', 'petri.testarc'].includes(r))
                issue('SBN-PETRI-OWNER', 'Tokens belong to places; weights belong to ordinary and test arcs', n.ref);
        }
        if (m.x_vsm !== undefined) {
            const v = object(m.x_vsm);
            if ((v.va !== undefined || v.nva !== undefined) && !text(v.unit))
                incomplete('VA/NVA durations require a declared unit', n.ref);
        }
        if (m.x_subdiagram !== undefined) {
            const child = resolve(object(m.x_subdiagram).view, n);
            if (!child || child.owner !== 'view_definition')
                issue('SBN-SUBDIAGRAM-TARGET', 'Subdiagram must reference a workspace view', n.ref);
            else if (key(child) === key(view))
                issue('SBN-SUBDIAGRAM-RECURSION', 'A view cannot embed itself', n.ref);
            else if (profileId === 'dmn.drd@1' && child.record.profile !== 'decision.rules@1')
                issue('SBN-DMN-DRILLDOWN', 'DMN decision drill-down must reference a decision table view', n.ref);
        }
        if (m.x_boxed !== undefined) {
            const boxed = object(m.x_boxed);
            if (['literal', 'invocation'].includes(text(boxed.form)) && !text(boxed.text) || ['context', 'relation'].includes(text(boxed.form)) && !array(boxed.entries).length)
                incomplete('Boxed expression requires text or entries for its declared presentation form', n.ref);
        }
        if (m.x_contract !== undefined) {
            const ref = object(m.x_contract).choreography;
            if (ref !== undefined) {
                const target = resolve(ref, n);
                if (!target || target.owner !== 'view_definition' || !['sequence', 'graph'].includes(getProfile(text(target.record.profile))?.projection ?? '') || !/sequence|statemachine/.test(text(target.record.profile)))
                    issue('SBN-SERVICE-CHOREOGRAPHY', 'Service choreography must reference a sequence or state-machine view', n.ref);
            }
        }
        if (m.x_sdl !== undefined && profileId === 'sdl.process@1') {
            const sdl = object(m.x_sdl);
            if (['priority', 'spontaneous', 'continuous', 'active'].some(p => sdl[p] !== undefined) && r !== 'sdl.input')
                issue('SBN-SDL-MARKER-OWNER', 'Input markers belong only to SDL input nodes', n.ref);
            if ((sdl.timer !== undefined || sdl.duration !== undefined) && !['sdl.set', 'sdl.reset'].includes(r))
                issue('SBN-SDL-TIMER-OWNER', 'Timer references belong to set/reset nodes', n.ref);
        }
        if (m.x_sdl !== undefined)
            for (const ref of array(object(m.x_sdl).signals))
                if (role(resolve(ref, n) ?? n) !== 'sdl.signal')
                    issue('SBN-SDL-SIGNAL', 'Signal references must resolve to sdl.signal', n.ref);
        if (m.x_jump !== undefined && !selectedRef(object(m.x_jump).target, n, ['ladder.label']))
            issue('SBN-LADDER-JUMP', 'Jump target must be a selected ladder label', n.ref);
        if (m.x_derive !== undefined && r !== 'orm.facttype')
            issue('SBN-ORM-DERIVATION', 'Derivation text belongs to a fact type', n.ref);
        if (m.x_planning !== undefined && !['cmmn.stage', 'cmmn.humantask'].includes(r))
            issue('SBN-CMMN-PLANNING', 'Planning tables belong to a stage or human task', n.ref);
    }
    // Core ports retain endpoint identity; their method metadata has exact standalone schemas.
    for (const owner of nodes)
        for (const member of members(owner))
            if (role(member) === 'core::Port') {
                const declared = resolve(getPath(member.record, 'content.owner'), member);
                if (declared && declared !== owner)
                    issue('SBN-PORT-OWNER', 'Port owner and containing member list must agree', member.ref);
                for (const [name, value] of Object.entries(object(member.record.metadata))) {
                    if (['x_fbd', 'x_icom', 'x_service', 'x_port', 'x_pin', 'x_interfaces'].includes(name)) {
                        for (const failure of validateSchema('meta_' + name + '_port', value))
                            issue('SBN-PORT-METADATA', name + ': ' + failure.message, member.ref);
                    }
                }
                const service = object(meta(member, 'x_service'));
                const serviceOwner = ['soaml.participant', 'soaml.agent'].includes(role(owner)) || role(owner) === 'soaml.serviceinterface' && service.kind === 'service';
                if (service.kind !== undefined && !serviceOwner)
                    issue('SBN-SERVICE-PORT', 'Service/request ports belong to participants or agents; a service interface may declare its provided service port', member.ref);
                if (meta(member, 'x_fbd') !== undefined && !['fbd.block', 'fbd.variable'].includes(role(owner)))
                    issue('SBN-FBD-PORT', 'FBD pins belong to blocks or variables', member.ref);
                if (meta(member, 'x_icom') !== undefined && role(owner) !== 'idef0.activity')
                    issue('SBN-IDEF0-PORT', 'ICOM ports belong to IDEF0 functions', member.ref);
                if (meta(member, 'x_pin') !== undefined && !['flow.process', 'flow.subprocess', 'flow.sendsignal', 'flow.acceptsignal'].includes(role(owner)))
                    issue('SBN-ACTIVITY-PIN', 'Activity pins belong to supported action kinds', member.ref);
                if (role(owner) === 'sdl.agent')
                    issue('SBN-SDL-GATE', 'SDL gates belong to blocks', member.ref);
            }
    // Optional interface assertions are explicit bounded compatibility claims.
    for (const link of links.filter(link => ['uml.assembly', 'uml.connector', 'uml.delegation'].includes(role(link.item)))) {
        const source = resolve(link.ends[0]?.member, link.item) ?? link.from, target = resolve(link.ends[1]?.member, link.item) ?? link.to;
        const assertions = (item, path) => array(object(meta(item, 'x_interfaces'))[path]).map(ref => resolve(ref, item)).filter((r) => !!r);
        const provided = assertions(source, 'provides'), required = assertions(target, 'requires');
        if (role(link.item) === 'uml.delegation' && role(source) !== 'core::Port')
            issue('SBN-DELEGATION-PORT', 'Delegation starts at a port', link.item.ref);
        const mode = text(object(meta(link.item, 'x_compatibility')).mode) || 'same';
        const compatible = (a, b) => {
            if (a === b)
                return true;
            if (mode === 'operation-coverage') {
                const signature = (field) => stableStringify({ name: field.record.name ?? '', datatype: getPath(field.record, 'content.datatype') ?? getPath(field.record, 'properties.datatype') ?? null, domain: getPath(field.record, 'content.domain') ?? getPath(field.record, 'properties.domain') ?? null, parameters: getPath(field.record, 'properties.parameters') ?? null });
                const signatures = new Set(members(a).filter(f => object(meta(f, 'x_member')).kind === 'operation').map(signature));
                return members(b).filter(f => object(meta(f, 'x_member')).kind === 'operation').every(f => signatures.has(signature(f)));
            }
            const roles = mode === 'specialization' ? ['uml.generalization'] : mode === 'realization' ? ['uml.realization', 'uml.generalization'] : [];
            const visited = new Set(), queue = [a];
            for (let i = 0; i < queue.length; i++) {
                const item = queue[i];
                if (item === b)
                    return true;
                if (visited.has(key(item)))
                    continue;
                visited.add(key(item));
                for (const edge of links)
                    if (edge.from === item && roles.includes(role(edge.item)))
                        queue.push(edge.to);
            }
            return false;
        };
        if (required.length && !required.every(r => provided.some(p => compatible(p, r))))
            issue('SBN-INTERFACE-COMPATIBILITY', 'Provided interfaces do not satisfy the declared required interface assertion', link.item.ref);
        const reverseRequired = assertions(source, 'requires'), reverseProvided = assertions(target, 'provides');
        if (reverseRequired.length && !reverseRequired.every(r => reverseProvided.some(p => compatible(p, r))))
            issue('SBN-INTERFACE-COMPATIBILITY', 'Reverse provided interfaces do not satisfy the declared required interface assertion', link.item.ref);
        if (profileId === 'soaml.services@1') {
            const service = object(meta(source, 'x_service')), request = object(meta(target, 'x_service'));
            const a = resolve(getPath(source.record, 'content.schema'), source), b = resolve(getPath(target.record, 'content.schema'), target);
            if (service.kind === 'service' && request.kind === 'request') {
                if (!a || !b)
                    incomplete('Service/request ports require interface types', link.item.ref);
                else if (!compatible(a, b))
                    issue('SBN-SERVICE-COMPATIBILITY', 'Service and request interface types are incompatible under the selected mode', link.item.ref);
            }
        }
    }
    const treeProfiles = ['org.tree@1', 'wbs.tree@1'];
    if (treeProfiles.includes(profileId)) {
        if (review && nodes.length && nodes.filter(n => !incoming(n).length).length !== 1)
            issue('SBN-TREE-ROOT', 'Exactly one decomposition root is required');
        if (nodes.some(n => incoming(n).length > 1))
            issue('SBN-TREE-PARENT', 'A child cannot have multiple parents');
        cycle(links, 'SBN-TREE-CYCLE');
    }
    if (profileId === 'family.tree@1') {
        const parents = links.filter(l => /parent/.test(role(l.item)));
        cycle(parents, 'SBN-FAMILY-CYCLE');
        for (const n of nodes)
            if (incoming(n, parents).length > 2)
                issue('SBN-FAMILY-PARENTS', 'At most two parents are supported', n.ref);
    }
    if (/^(flow\.(?!metrics@)|uml\.activity|sysml\.activity)/.test(profileId)) {
        const flow = links.filter(l => ['flow.next', 'flow.continues', 'uml.flow'].includes(role(l.item))), active = nodes.filter(n => !/annotation|note|data|lane|group/.test(role(n)));
        const starts = active.filter(n => /(?:^|\.)start$|initial$/.test(role(n))), ends = active.filter(n => /(?:^|\.)end$|final$|terminate$/.test(role(n)));
        if (review && active.length && (!starts.length || !ends.length))
            issue('SBN-FLOW-TERMINALS', 'Completed flow requires a start and an end');
        for (const n of starts)
            if (incoming(n, flow).length)
                issue('SBN-FLOW-START', 'Start cannot have incoming control flow', n.ref);
        for (const n of ends)
            if (outgoing(n, flow).length)
                issue('SBN-FLOW-END', 'End cannot have outgoing control flow', n.ref);
        for (const n of active) {
            const ins = incoming(n, flow), outs = outgoing(n, flow);
            if (/decision$/.test(role(n)) && review) {
                const labels = outs.map(l => text(getPath(l.item.record, 'metadata.x_diagram.branch')) || text(l.item.record.title));
                if (outs.length < 2 || labels.some(s => !s.trim()) || new Set(labels).size !== labels.length)
                    issue('SBN-FLOW-BRANCH', 'Decisions require at least two distinct nonempty branch labels', n.ref);
            }
            if (/forkjoin$/.test(role(n)) && review && !(ins.length === 1 && outs.length >= 2 || ins.length >= 2 && outs.length === 1))
                issue('SBN-ACTIVITY-FAN', 'Fork/join requires a valid split or join fan', n.ref);
            if (/merge$/.test(role(n)) && review && (ins.length < 2 || outs.length !== 1))
                issue('SBN-ACTIVITY-MERGE', 'Merge requires at least two incoming and exactly one outgoing flow', n.ref);
            if (/fork$/.test(role(n)) && review && (ins.length !== 1 || outs.length < 2) || /(?<!fork)join$/.test(role(n)) && review && (ins.length < 2 || outs.length !== 1))
                issue('SBN-ACTIVITY-FAN', 'Fork and join fan counts are invalid', n.ref);
        }
        const reachable = (origins, reverse) => { const visited = new Set(origins.map(key)), queue = [...origins]; for (let i = 0; i < queue.length; i++)
            for (const l of reverse ? incoming(queue[i], flow) : outgoing(queue[i], flow)) {
                const next = reverse ? l.from : l.to;
                if (!visited.has(key(next))) {
                    visited.add(key(next));
                    queue.push(next);
                }
            } return visited; };
        if (review && starts.length && ends.length) {
            const from = reachable(starts, false), to = reachable(ends, true);
            for (const n of active)
                if (!from.has(key(n)) || !to.has(key(n)))
                    issue('SBN-FLOW-REACHABILITY', 'Every control node must be reachable from a start and able to reach an end', n.ref);
        }
        const continuations = nodes.filter(n => meta(n, 'x_continuation') !== undefined), groups = new Map();
        for (const n of continuations) {
            const k = text(object(meta(n, 'x_continuation')).key);
            groups.set(k, [...groups.get(k) ?? [], n]);
        }
        for (const [id, pair] of groups) {
            const source = pair.find(n => object(meta(n, 'x_continuation')).side === 'out'), target = pair.find(n => object(meta(n, 'x_continuation')).side === 'in');
            if (review && (pair.length !== 2 || !source || !target || !flow.some(l => role(l.item) === 'flow.continues' && l.from === source && l.to === target)))
                issue('SBN-FLOW-CONTINUATION', 'Continuation ' + id + ' requires one outgoing and one incoming connector joined by flow.continues');
        }
        const lanes = new Set([...nodes.filter(n => /lane$/.test(role(n))).flatMap(n => [n.ref.id, text(n.record.name)]), ...regions.flatMap(region => [text(region.id), text(region.name)])]);
        for (const n of nodes)
            if (meta(n, 'x_partition') !== undefined && !lanes.has(text(object(meta(n, 'x_partition')).lane)))
                issue('SBN-ACTIVITY-PARTITION', 'Partition must name a declared lane', n.ref);
    }
    if (profileId.startsWith('dfd.')) {
        const processes = nodes.filter(n => role(n) === 'dfd.process');
        unique(processes.map(n => text(object(meta(n, 'x_diagram')).number)), 'SBN-DFD-NUMBER', 'Process numbers must be unique');
        for (const n of processes)
            if (review && (!text(object(meta(n, 'x_diagram')).number) || !incoming(n).length || !outgoing(n).length))
                incomplete('Completed process needs a number and incoming/outgoing data flow', n.ref);
        for (const l of links)
            if (role(l.from) !== 'dfd.process' && role(l.to) !== 'dfd.process')
                issue('SBN-DFD-BYPASS', 'A data flow requires a process at one end', l.item.ref);
    }
    const composition = [];
    for (const link of links) {
        const sourceMark = getPath(link.item.record, 'qualifiers.source.mark'), targetMark = getPath(link.item.record, 'qualifiers.target.mark');
        const aggregates = ['diamond', 'filled-diamond'];
        if (aggregates.includes(text(sourceMark)) && aggregates.includes(text(targetMark)))
            issue('SBN-ASSOCIATION-AGGREGATION', 'Aggregation/composition may be declared at only one association end', link.item.ref);
        if (sourceMark === 'filled-diamond' || role(link.item) === 'sysml.composition')
            composition.push(link);
        else if (targetMark === 'filled-diamond')
            composition.push({ ...link, from: link.to, to: link.from });
        for (const side of ['source', 'target']) {
            const cardinality = object(getPath(link.item.record, 'qualifiers.' + side + '.cardinality'));
            if (finite(cardinality.min) && finite(cardinality.max) && cardinality.min > cardinality.max)
                issue('SBN-CARDINALITY-ORDER', 'Cardinality minimum cannot exceed maximum', link.item.ref);
        }
    }
    if (composition.length) {
        cycle(composition, 'SBN-COMPOSITION-CYCLE');
        for (const node of nodes)
            if (incoming(node, composition).length > 1)
                issue('SBN-COMPOSITION-OWNER', 'A composed part cannot have multiple composite owners', node.ref);
    }
    const generalizations = links.filter(l => /generaliz|\.extends$/.test(role(l.item)));
    if (generalizations.length) {
        cycle(generalizations, 'SBN-GENERALIZATION-CYCLE');
        for (const l of generalizations)
            if (role(l.from) !== role(l.to))
                issue('SBN-GENERALIZATION-KIND', 'Generalization endpoints must have the same classifier kind', l.item.ref);
    }
    if (/^uml\.|^sysml\.|^soaml\./.test(profileId)) {
        const sets = new Map();
        for (const link of links)
            if (meta(link.item, 'x_genset') !== undefined) {
                if (!generalizations.includes(link))
                    issue('SBN-GENERALIZATION-SET', 'Generalization sets belong only to generalization relations', link.item.ref);
                const name = text(object(meta(link.item, 'x_genset')).name);
                sets.set(name, [...sets.get(name) ?? [], link]);
            }
        for (const set of sets.values())
            if (set.some(link => link.to !== set[0].to || stableStringify(meta(link.item, 'x_genset') ?? null) !== stableStringify(meta(set[0].item, 'x_genset') ?? null)))
                issue('SBN-GENERALIZATION-SET', 'Members of a named generalization set must share a general classifier and flags', set[0].item.ref);
        for (const n of nodes) {
            if (meta(n, 'x_template') !== undefined && !['uml.class', 'uml.interface', 'uml.component', 'uml.enumeration', 'sysml.block', 'sysml.interfaceblock', 'sysml.valuetype'].includes(role(n)))
                issue('SBN-TEMPLATE-OWNER', 'Templates belong to classifiers', n.ref);
            for (const field of members(n)) {
                const kind = object(meta(field, 'x_member')).kind;
                if (kind === 'literal' && role(n) !== 'uml.enumeration' || role(n) === 'uml.enumeration' && kind !== undefined && kind !== 'literal')
                    issue('SBN-ENUMERATION-MEMBER', 'Enumeration members are literals and literal members belong to enumerations', field.ref);
                if (role(n) === 'uml.enumeration' && kind === undefined)
                    incomplete('Enumeration members require the literal member kind', field.ref);
                const part = object(meta(field, 'x_part'));
                if (part.classifier !== undefined) {
                    const classifier = resolve(part.classifier, field);
                    if (!classifier || !['uml.class', 'uml.interface', 'uml.component', 'uml.collaboration', 'sysml.block', 'sysml.interfaceblock', 'sysml.valuetype'].includes(role(classifier)))
                        issue('SBN-PART-CLASSIFIER', 'Composite part type must resolve to a classifier', field.ref);
                }
            }
        }
        const packageParent = (n) => resolve(object(meta(n, 'x_pack')).package, n);
        for (const n of nodes) {
            const seen = new Set([key(n)]);
            let parent = packageParent(n);
            while (parent) {
                if (seen.has(key(parent))) {
                    issue('SBN-PACKAGE-CYCLE', 'Package ownership cannot cycle', n.ref);
                    break;
                }
                seen.add(key(parent));
                parent = packageParent(parent);
            }
        }
        for (const l of links) {
            if (/import|access/.test(role(l.item)) && object(meta(l.to, 'x_pack')).visibility === 'private' && packageParent(l.from) !== packageParent(l.to))
                issue('SBN-PACKAGE-PRIVATE', 'Private package content cannot be imported from another package', l.item.ref);
            if (/merge/.test(role(l.item))) {
                let ancestor = l.from;
                const seen = new Set();
                while (ancestor && !seen.has(key(ancestor))) {
                    seen.add(key(ancestor));
                    if (ancestor === l.to) {
                        issue('SBN-PACKAGE-MERGE', 'A package cannot merge itself or an ancestor', l.item.ref);
                        break;
                    }
                    ancestor = packageParent(ancestor);
                }
            }
            if (meta(l.item, 'x_association_class') !== undefined && !selectedRef(object(meta(l.item, 'x_association_class')).class, l.item, ['uml.class', 'cls']))
                issue('SBN-ASSOCIATION-CLASS', 'Association class must resolve to a selected classifier', l.item.ref);
            if (/communication_path|communicationpath/.test(role(l.item)) && Object.values(object(meta(l.item, 'x_endlabels'))).some(v => object(v).qualifier !== undefined))
                issue('SBN-DEPLOYMENT-QUALIFIER', 'Communication paths cannot carry qualifiers', l.item.ref);
        }
    }
    if (/usecase/.test(profileId)) {
        cycle(links.filter(l => /include|generaliz/.test(role(l.item))), 'SBN-USECASE-CYCLE');
        if (!profileId.endsWith('@1') || profileId.startsWith('sysml.'))
            for (const l of links.filter(l => /include|extend/.test(role(l.item)))) {
                const subjects = (n) => array(object(meta(n, 'x_usecase')).subjects).map(ref => resolve(ref, n)).filter(Boolean);
                const a = subjects(l.from), b = subjects(l.to);
                if (review && (!a.length || !b.length))
                    incomplete('Use cases require declared subjects', l.item.ref);
                else if (a.length && !a.some(s => b.includes(s)))
                    issue('SBN-USECASE-SUBJECT', 'Include and extend endpoints must share a subject', l.item.ref);
                if (/extend/.test(role(l.item))) {
                    const detail = object(meta(l.item, 'x_usecase'));
                    if (detail.condition !== undefined && detail.condition_ref !== undefined)
                        issue('SBN-USECASE-CONDITION', 'Extend cannot have conflicting condition forms', l.item.ref);
                    if (!array(object(meta(l.to, 'x_usecase')).extension_points).includes(detail.extension_point ?? ''))
                        issue('SBN-USECASE-EXTENSION', 'Extend must target a declared extension point', l.item.ref);
                }
            }
    }
    if (profileId === 'requirements.basic@1' || profileId === 'sysml.requirements@1') {
        const requirements = nodes.filter(n => /requirement$/.test(role(n)));
        unique(requirements.map(n => text(object(meta(n, 'x_diagram')).code)), 'SBN-REQUIREMENT-CODE', 'Requirement codes must be unique');
        for (const n of requirements)
            if (review && (!text(object(meta(n, 'x_diagram')).code).trim() || !text(object(meta(n, 'x_diagram')).text).trim()))
                incomplete('A completed requirement needs nonempty code and text', n.ref);
    }
    if (profileId.startsWith('chen.') || profileId === 'chebotko.conceptual@1') {
        for (const l of links) {
            if (l.ends.some(e => e.member !== undefined))
                issue('SBN-CHEN-MEMBER', 'Chen relationships connect entities, not member endpoints', l.item.ref);
            const extras = array(object(meta(l.item, 'x_nary')).ends);
            if (extras.length && profileId !== 'chen.nary@3')
                issue('SBN-CHEN-NARY', 'N-ary associations require chen.nary@3', l.item.ref);
            if (extras.length) {
                const ends = [l.from, l.to, ...extras.map(v => selectedRef(object(v).element, l.item, ['entity']))];
                if (role(l.item) !== 'assoc' || ends.some(e => !e) || new Set(ends.filter((e) => !!e).map(key)).size !== ends.length)
                    issue('SBN-CHEN-NARY-ENDS', 'N-ary assoc ends must be distinct selected entities', l.item.ref);
            }
            if (profileId !== 'chen.basic@1' && review)
                for (const side of ['from', 'to']) {
                    const card = object(object(meta(l.item, 'x_chen'))[side]);
                    if (card.min === undefined || card.max === undefined)
                        incomplete('Chen participant ends require explicit min/max bounds', l.item.ref);
                }
        }
        const ownerLinks = [];
        for (const n of nodes) {
            const chen = object(meta(n, 'x_chen'));
            for (const field of members(n)) {
                const c = object(meta(field, 'x_chen'));
                if ((c.key || c.partial_key) && (c.derived || c.multivalued))
                    issue('SBN-CHEN-KEY', 'A key cannot be derived or multivalued', field.ref);
            }
            if (chen.weak) {
                const owner = selectedRef(chen.owner, n, ['entity']);
                if (!owner || owner === n)
                    issue('SBN-CHEN-OWNER', 'Weak entity requires a different selected entity owner', n.ref);
                else
                    ownerLinks.push({ from: owner, to: n, item: n, ends: [] });
                const identifying = links.filter(l => object(meta(l.item, 'x_chen')).identifying && [l.from, l.to].includes(n));
                if (review && (!members(n).some(f => object(meta(f, 'x_chen')).partial_key) || identifying.length !== 1))
                    incomplete('Weak entity requires a partial key and exactly one identifying relation', n.ref);
            }
        }
        cycle(ownerLinks, 'SBN-CHEN-OWNER-CYCLE');
    }
    if (profileId === 'chebotko.logical@1') {
        for (const n of nodes.filter(n => role(n) === 'table')) {
            const cols = members(n), prop = (c) => object(c.record.properties);
            const partition = cols.filter(c => prop(c).key === 'partition'), clustering = cols.filter(c => prop(c).key === 'clustering');
            if (!partition.length)
                incomplete('A Chebotko table needs at least one partition-key column', n.ref);
            if (!array(object(meta(n, 'x_chebotko')).queries).length)
                incomplete('A Chebotko table needs the queries it serves (x_chebotko.queries)', n.ref);
            for (const c of [...partition, ...clustering]) {
                if (prop(c).nullable === true)
                    issue('SBN-CHEBOTKO-KEY-NULLABLE', 'Key columns cannot be nullable', c.ref);
                if (object(meta(c, 'x_member')).static === true)
                    issue('SBN-CHEBOTKO-KEY-STATIC', 'A key column cannot be static', c.ref);
                if (['set', 'array', 'map'].includes(text(prop(c).shape)))
                    issue('SBN-CHEBOTKO-KEY-COLLECTION', 'A key column cannot be a collection', c.ref);
            }
            for (const c of cols) {
                if (prop(c).sort !== undefined && prop(c).key !== 'clustering')
                    issue('SBN-CHEBOTKO-SORT', 'Sort direction applies to clustering columns only', c.ref);
                if (object(meta(c, 'x_member')).static === true && !clustering.length)
                    issue('SBN-CHEBOTKO-STATIC', 'Static columns require the table to have a clustering column', c.ref);
            }
        }
    }
    if (profileId === 'erd.crowfoot@1')
        for (const l of links) {
            const ends = object(meta(l.item, 'x_endlabels'));
            for (const side of ['source', 'target']) {
                const card = object(object(meta(l.item, 'x_chen'))[side === 'source' ? 'from' : 'to']);
                const derived = card.min === 1 && card.max === 1 ? 'one' : card.min === 0 && card.max === 1 ? 'zeroone' : card.min === 1 && card.max === 'many' ? 'many' : card.min === 0 && card.max === 'many' ? 'zeromany' : undefined;
                const mark = getPath(l.item.record, 'properties.' + (side === 'source' ? 'source_mark' : 'target_mark')) ?? object(ends[side]).multiplicity ?? derived;
                if (mark === undefined)
                    incomplete('Crows-foot connections require both endpoint marks', l.item.ref);
                else if (!['one', 'zeroone', 'many', 'zeromany'].includes(String(mark)))
                    issue('SBN-CROWFOOT-MARK', 'Unknown crows-foot endpoint mark', l.item.ref);
            }
        }
    if (profileId === 'quadrant.chart@1')
        for (const n of nodes) {
            if (role(n) === 'note')
                continue;
            const q = object(meta(n, 'x_quadrant'));
            if (typeof q.x !== 'number' || typeof q.y !== 'number')
                issue('SBN-QUADRANT-POSITION', 'Quadrant item needs both x_quadrant.x and x_quadrant.y (0 to 1); it is listed under the plot', n.ref, 'warning');
        }
    if (profileId === 'railroad.syntax@1') {
        // Each rule's syntax expression must parse; the rules it refers to should exist in the view.
        const names = new Set(nodes.filter(n => role(n) === 'rr.rule').map(n => text(n.record.title) || text(n.record.name)));
        for (const n of nodes.filter(n => role(n) === 'rr.rule')) {
            const syntax = getPath(n.record, 'properties.syntax');
            if (typeof syntax !== 'string' || !syntax.trim())
                continue;
            const parsed = parseRailroad(syntax);
            if (!parsed.ok) {
                issue('SBN-RR-SYNTAX', `Syntax error at position ${parsed.at + 1}: ${parsed.error}`, n.ref);
                continue;
            }
            for (const name of new Set(railroadReferences(parsed.node)))
                if (!names.has(name))
                    issue('SBN-RR-UNKNOWN', `No rule named ${name} in this view`, n.ref, 'warning');
        }
    }
    if (profileId === 'event.model@1') {
        // The method's arrow pairs; commands produce events; read models are fed by events.
        const allowed = new Set(['em.screen>em.command', 'em.automation>em.command', 'em.command>em.event', 'em.event>em.view', 'em.view>em.screen', 'em.view>em.automation']);
        for (const l of links)
            if (!allowed.has(role(l.from) + '>' + role(l.to)))
                issue('SBN-EM-FLOW', `Event Modeling arrows do not run from ${role(l.from)} to ${role(l.to)}`, l.item.ref);
        for (const c of nodes.filter(n => role(n) === 'em.command'))
            if (!links.some(l => l.from === c && role(l.to) === 'em.event'))
                issue('SBN-EM-COMMAND', 'This command produces no event', c.ref, 'warning');
        for (const v of nodes.filter(n => role(n) === 'em.view'))
            if (!links.some(l => l.to === v && role(l.from) === 'em.event'))
                issue('SBN-EM-VIEW', 'This read model is fed by no event', v.ref, 'warning');
    }
    if (profileId === 'agent.flow@1') {
        // One start; an end reachable from it along flows and hand-offs; a decision branches.
        const starts = nodes.filter(n => role(n) === 'agent.start'), ends = nodes.filter(n => role(n) === 'agent.end');
        if (starts.length > 1)
            for (const s of starts.slice(1))
                issue('SBN-AGENT-START', 'An agent workflow has one start', s.ref);
        const next = new Map();
        for (const l of links.filter(l => ['agent.flow', 'agent.handoff'].includes(role(l.item))))
            next.set(key(l.from), [...(next.get(key(l.from)) ?? []), key(l.to)]);
        if (starts.length && ends.length) {
            const seen = new Set(), queue = [key(starts[0])];
            while (queue.length) {
                const k = queue.shift();
                if (seen.has(k))
                    continue;
                seen.add(k);
                queue.push(...(next.get(k) ?? []));
            }
            if (!ends.some(e => seen.has(key(e))))
                issue('SBN-AGENT-END', 'No end is reachable from the start along flows and hand-offs', starts[0].ref, 'warning');
        }
        for (const d of nodes.filter(n => role(n) === 'flow.decision'))
            if ((next.get(key(d)) ?? []).length < 2)
                issue('SBN-AGENT-DECISION', 'A decision should have at least two outgoing flows', d.ref, 'warning');
    }
    if (profileId === 'git.history@1') {
        // Commits are in source order; a branch-off or merge connector must point forward in time.
        const order = new Map(nodes.map((n, i) => [key(n), i]));
        for (const l of links) {
            const a = order.get(key(l.from)), b = order.get(key(l.to));
            if (a !== undefined && b !== undefined && b < a)
                issue('SBN-GIT-ORDER', 'This connector points back in time: its target comes before its source', l.item.ref, 'warning');
        }
    }
    if (profileId === 'block.grid@1') {
        // Spans must fit their grid; a block belongs to at most one group block.
        const owner = new Map(), groups = nodes.filter(n => role(n) === 'container');
        const grid = (v) => typeof v === 'number' && Number.isInteger(v) && v >= 1 ? v : undefined;
        const viewColumns = grid(getPath(view.record, 'layout.columns')) ?? 3, columnsOf = new Map();
        for (const g of groups) {
            const members = Array.isArray(g.record.members) ? g.record.members : [];
            columnsOf.set(key(g), grid(object(meta(g, 'x_grid')).columns) ?? Math.min(3, Math.max(1, members.length)));
            for (const m of members) {
                const member = object(m), k = (text(member.file) || g.file) + '\0' + text(member.id), first = owner.get(k);
                if (first && first !== g)
                    issue('SBN-GRID-PARENT', 'A block can be in only one group block', g.ref);
                else
                    owner.set(k, g);
            }
        }
        for (const n of nodes) {
            const span = grid(object(meta(n, 'x_grid')).span), parent = owner.get(key(n)), limit = parent ? columnsOf.get(key(parent)) ?? 3 : viewColumns;
            if (span && span > limit)
                issue('SBN-GRID-SPAN', `Block spans ${span} columns but its grid has ${limit}; it is drawn full width`, n.ref, 'warning');
        }
    }
    if (profileId === 'resource.load@1') {
        // Dates are real and consistent, capacity and amount are numbers, every assignment is under one resource, a resource is within capacity, assignments are inside the range (the figures are in resource-load.ts).
        const byKey = new Map(nodes.map(n => [key(n), n])), owned = new Set();
        const resources = nodes.filter(n => role(n) === 'container').map(r => {
            const x = object(meta(r, 'x_load'));
            const assignments = (Array.isArray(r.record.members) ? r.record.members : []).flatMap(m => {
                const member = object(m), k = (text(member.file) || r.file) + '\0' + text(member.id), n = byKey.get(k);
                if (!n || role(n) !== 'object')
                    return [];
                owned.add(k);
                const a = object(meta(n, 'x_load'));
                return [{ key: k, title: text(n.record.title) || text(n.record.name), from: a.from, to: a.to, amount: a.amount }];
            });
            return { key: key(r), title: text(r.record.title) || text(r.record.name), capacity: x.capacity, unit: x.unit, daysOff: x.days_off, weekdays: x.weekdays, assignments };
        });
        const loose = nodes.filter(n => role(n) === 'object' && !owned.has(key(n))).map(n => ({ key: key(n), title: text(n.record.title) || text(n.record.name) }));
        const options = (name) => getPath(view.record, 'projection.options.' + name);
        for (const f of computeLoad(resources, loose, options('bucket'), options('range_start'), options('range_end'), { count: options('count'), calendar: options('calendar') }).issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.code === 'SBN-LOAD-DATES' && !(f.incomplete && !review) ? 'error' : 'warning');
    }
    if (profileId === 'spag.diagram@1') {
        // The scale and unit (a scale that is not a finite number above 0 is an error; a scale with no unit and a unit with no scale are warnings), the kinds, the order and the two ends of each step (errors), a path that is broken or repeats an order, repeated places and repeated steps, and a diagram with no place or no step (warnings); the checks are in spag.ts. Positions and lengths are drawing matters and are not checked here.
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const mine = links.filter(l => role(l.item) === 'assoc');
        const found = computeSpag(objects.map(n => ({ key: key(n), title: text(n.record.title) || text(n.record.name), kind: object(meta(n, 'x_spag')).kind })), mine.map(l => { const x = object(meta(l.item, 'x_spag')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, path: x.path, order: x.order, note: x.note }; }), getPath(view.record, 'projection.options.spag_scale'), getPath(view.record, 'projection.options.spag_unit'));
        const targets = new Map([...byKey].map(([k, n]) => [k, n.ref]).concat(mine.map(l => [key(l.item), l.item.ref])));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error ? 'error' : 'warning');
    }
    if (profileId === 'lineage.dataset@1') {
        // No dataset is derived from itself; a link says how sure it is (missing is a warning while drafting, an error in a review); the extracted day is real; a dataset with no links is a warning (the figures are in lineage.ts).
        const datasets = nodes.filter(n => role(n) === 'dataset'), byKey = new Map(datasets.map(n => [key(n), n]));
        const found = computeLineage(datasets.map(n => ({ key: key(n), title: text(n.record.title) || text(n.record.name) })), links.filter(l => role(l.item) === 'derives' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => { const x = object(meta(l.item, 'x_lineage')); return { key: key(l.item), from: key(l.from), to: key(l.to), extracted: x.extracted, confidence: x.confidence }; }));
        const targets = new Map([...datasets.map(n => [key(n), n.ref]), ...links.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.code === 'SBN-LINEAGE-ORPHAN' || (f.code === 'SBN-LINEAGE-CONFIDENCE' && f.incomplete && !review) ? 'warning' : 'error');
    }
    if (profileId === 'incident.timeline@1') {
        // Times can be read (a missing time or kind is a warning while drafting, an error in a review), mitigated and resolved are not before detected, every entry has a known kind, a hypothesis or an action has its state, a detected entry exists (the figures are in incident.ts).
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(entries.map(n => [key(n), n]));
        const found = computeIncident(entries.map(n => { const x = object(meta(n, 'x_incident')); return { key: key(n), title: text(n.record.title) || text(n.record.name), time: x.time, kind: x.kind, who: x.who, state: x.state, runbook: x.runbook }; }));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.code === 'SBN-INCIDENT-TIME' && !(f.incomplete && !review) || (f.code === 'SBN-INCIDENT-KIND' && review) ? 'error' : 'warning');
    }
    if (profileId === 'sipoc.table@1') {
        // Five columns, each named once (a missing name is a warning while drafting, an error in a review); a column has entries; the process has 3 to 8 steps; a link joins adjacent columns (the placing is in sipoc.ts).
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodes.map(n => [key(n), n]));
        const containers = nodes.filter(n => role(n) === 'container').map(c => ({ key: key(c), title: text(c.record.title) || text(c.record.name), column: object(meta(c, 'x_sipoc')).column, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }));
        const found = computeSipoc(containers, entries.map(n => ({ key: key(n), title: text(n.record.title) || text(n.record.name), note: object(meta(n, 'x_sipoc')).note })), links.filter(l => role(l.item) === 'assoc').map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to) })));
        const targets = new Map([...byKey].map(([k, n]) => [k, n.ref]).concat(links.map(l => [key(l.item), l.item.ref])));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.code === 'SBN-SIPOC-COLUMN' && !(f.incomplete && !review) ? 'error' : 'warning');
    }
    if (profileId === 'pdca.cycle@1') {
        // Four stages, each named once (a missing name is a warning while drafting, an error in a review); a stage has entries; a Check entry has a target and an observed value together, both numbers; an Act decision is adopt, adapt or abandon (the placing is in pdca.ts).
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodes.map(n => [key(n), n]));
        const containers = nodes.filter(n => role(n) === 'container').map(c => ({ key: key(c), title: text(c.record.title) || text(c.record.name), stage: object(meta(c, 'x_pdca')).stage, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }));
        const found = computePdca(containers, entries.map(n => { const x = object(meta(n, 'x_pdca')); return { key: key(n), title: text(n.record.title) || text(n.record.name), note: x.note, measure: x.measure, target: x.target, observed: x.observed, direction: x.direction, decision: x.decision }; }));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, (f.code === 'SBN-PDCA-STAGE' && !(f.incomplete && !review)) || f.code === 'SBN-PDCA-NUMBER' ? 'error' : 'warning');
    }
    if (profileId === 'eightd.report@1') {
        // Eight disciplines, each named once (a missing name is a warning while drafting, an error in a review); empty, order, cause, validation and member checks (the placing is in eightd.ts).
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodes.map(n => [key(n), n]));
        const containers = nodes.filter(n => role(n) === 'container').map(c => { const x = object(meta(c, 'x_eightd')); return { key: key(c), title: text(c.record.title) || text(c.record.name), discipline: x.discipline, status: x.status, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; });
        const found = computeEightd(containers, entries.map(n => { const x = object(meta(n, 'x_eightd')); return { key: key(n), title: text(n.record.title) || text(n.record.name), note: x.note, kind: x.kind, owner: x.owner, verified: x.verified }; }));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, (f.code === 'SBN-8D-DISCIPLINE' && !(f.incomplete && !review)) ? 'error' : 'warning');
    }
    if (profileId === 'a3.sheet@1') {
        // Seven sections, each named once (a missing name or placing is a warning while drafting, an error in a review); empty, target, analysis and owner warnings; due dates and numbers are errors when wrong (the placing is in a3.ts).
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodes.map(n => [key(n), n]));
        const containers = nodes.filter(n => role(n) === 'container').map(c => { const x = object(meta(c, 'x_a3')); return { key: key(c), title: text(c.record.title) || text(c.record.name), section: x.section, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; });
        const found = computeA3(containers, entries.map(n => { const x = object(meta(n, 'x_a3')); return { key: key(n), title: text(n.record.title) || text(n.record.name), note: x.note, kind: x.kind, owner: x.owner, due: x.due, baseline: x.baseline, target: x.target, unit: x.unit }; }));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, (f.code === 'SBN-A3-SECTION' && !(f.incomplete && !review)) || f.code === 'SBN-A3-DATE' || f.code === 'SBN-A3-NUMBER' ? 'error' : 'warning');
    }
    if (profileId === 'force.field@1') {
        // Two sides, each named once; a change option; scores are whole numbers from 1 to 5; evidence, empty and mixed warnings (the placing is in force.ts). Missing things are warnings while drafting and errors in a review.
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodes.map(n => [key(n), n]));
        const containers = nodes.filter(n => role(n) === 'container').map(c => { const x = object(meta(c, 'x_force')); return { key: key(c), title: text(c.record.title) || text(c.record.name), side: x.side, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; });
        const found = computeForce(containers, entries.map(n => { const x = object(meta(n, 'x_force')); return { key: key(n), title: text(n.record.title) || text(n.record.name), note: x.note, evidence: x.evidence, score: x.score }; }), getPath(view.record, 'projection.options.change'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, (['SBN-FORCE-SIDE', 'SBN-FORCE-CHANGE'].includes(f.code) && !(f.incomplete && !review)) || f.code === 'SBN-FORCE-SCORE' ? 'error' : 'warning');
    }
    if (profileId === 'whys.tree@1') {
        // One problem, no cycle, one parent for every other node (a missing problem or parent is a warning while drafting, an error in a review); a supported why has evidence, an action follows a supported why, a status is read on a why only (the levels and figures are in whys.ts).
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const found = computeWhys(objects.map(n => { const x = object(meta(n, 'x_whys')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, status: x.status, owner: x.owner, note: x.note }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, ['SBN-WHYS-PROBLEM', 'SBN-WHYS-CYCLE', 'SBN-WHYS-PARENT'].includes(f.code) && !(f.incomplete && !review) ? 'error' : 'warning');
    }
    if (profileId === 'irel.diagram@1') {
        // No issue influences itself (an error); a repeated influence, an issue with no influence, fewer than two issues and more than twelve are warnings (the counts are in irel.ts).
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const mine = links.filter(l => role(l.item) === 'sysml.trace' && byKey.has(key(l.from)) && byKey.has(key(l.to)));
        const found = computeIrel(objects.map(n => { const x = object(meta(n, 'x_irel')); return { key: key(n), title: text(n.record.title) || text(n.record.name), note: x.note }; }), mine.map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to) })));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.code === 'SBN-IREL-SELF' ? 'error' : 'warning');
    }
    if (profileId === 'daily.board@1') {
        // A sprint goal (a missing one is a warning while drafting, an error in a review); every entry has a kind (a missing kind likewise, an unknown one always an error); a status on an impediment is open or resolved; a link goes from an impediment to a work item (an error); an open impediment says when it was raised (the columns and counts are in daily.ts).
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const found = computeDaily(objects.map(n => { const x = object(meta(n, 'x_daily')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, state: x.state, owner: x.owner, note: x.note, raised: x.raised, status: x.status }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.sprint_goal'), getPath(view.record, 'projection.options.day'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'review.sheet@1') {
        // A sprint goal (a missing one is a warning while drafting, an error in a review); every entry has a kind (a missing kind likewise, an unknown one always an error); a status is read on a change and is proposed, accepted or declined; a link goes from evidence to an outcome or from feedback to a change (an error); an outcome has linked evidence (the columns and counts are in review.ts).
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const found = computeReview(objects.map(n => { const x = object(meta(n, 'x_review')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, source: x.source, status: x.status }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.sprint_goal'), getPath(view.record, 'projection.options.sprint'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'retro.board@1') {
        // Every entry has a kind (a missing kind is a warning while drafting, an error in a review; an unknown one always an error); a status is read on an action and is open, done or dropped; a link goes from a contribution to a prompt or a theme, or from a theme to an action (an error); an open action has an owner; a done action has a follow-up; a theme has contributions (the columns and counts are in retro.ts).
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const found = computeRetro(objects.map(n => { const x = object(meta(n, 'x_retro')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, author: x.author, owner: x.owner, due: x.due, status: x.status, followup: x.followup }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.sprint'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'dod.sheet@1') {
        // The sheet has a version (missing is a warning while drafting, an error in a review); every entry has a kind (missing likewise; an unknown one always an error); checked is read on a criterion and is yes or no; a link goes from an evidence item or a scope item to a criterion (an error); a criterion marked checked yes has evidence linked to it; the sheet has criteria (the columns and counts are in dod.ts). Nothing computes whether the increment is done.
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const found = computeDod(objects.map(n => { const x = object(meta(n, 'x_dod')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, checked: x.checked, source: x.source }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.version'), getPath(view.record, 'projection.options.increment'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'burndown.chart@1') {
        // Every day has a label (missing is a warning while drafting, an error in a review); remaining and ideal, when written, are numbers that are not negative (an error); the chart has days; no two days share a label; the ideal series is on every day or on none (the days, the axis and the checks are in burndown.ts). Nothing here says whether the sprint is on track.
        const days = nodes.filter(n => role(n) === 'object'), byKey = new Map(days.map(n => [key(n), n]));
        const found = computeBurndown(days.map(n => { const x = object(meta(n, 'x_burndown')); return { key: key(n), title: text(n.record.title) || text(n.record.name), day: x.day, remaining: x.remaining, ideal: x.ideal }; }), getPath(view.record, 'projection.options.unit'), getPath(view.record, 'projection.options.sprint'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'backlog.list@1') {
        // A product goal (a missing one is a warning while drafting, an error in a review); items; an item selected into a sprint is ready; ready is yes or no; no two items share a title. All the others are warnings (the groups and ranks are in backlog.ts).
        const items = nodes.filter(n => role(n) === 'object'), byKey = new Map(items.map(n => [key(n), n]));
        const found = computeBacklog(items.map(n => { const x = object(meta(n, 'x_backlog')); return { key: key(n), title: text(n.record.title) || text(n.record.name), size: x.size, ready: x.ready, sprint: x.sprint, note: x.note, evidence: x.evidence, owner: x.owner }; }), getPath(view.record, 'projection.options.product_goal'), getPath(view.record, 'projection.options.sprint_goal'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.code === 'SBN-BACKLOG-GOAL' && !(f.incomplete && !review) ? 'error' : 'warning');
    }
    if (profileId === 'pdpc.chart@1') {
        // One objective (a missing one is a warning while drafting, an error in a review), the right kind of parent, no cycle; a failure with no countermeasure, a feasible mark that is not yes or no on a countermeasure, and a node with no parent are warnings (the kinds and counts are in pdpc.ts).
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const found = computePdpc(objects.map(n => { const x = object(meta(n, 'x_pdpc')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, feasible: x.feasible }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, ['SBN-PDPC-OBJECTIVE', 'SBN-PDPC-PARENT', 'SBN-PDPC-CYCLE'].includes(f.code) && !(f.incomplete && !review) ? 'error' : 'warning');
    }
    if (profileId === 'okr.tree@1') {
        // The kind (an unknown one is an error, a missing one a warning while drafting and an error in a review), the right kind of parent, no cycle, the numbers of a key result and a target different from its start (errors); a key result with no target, an objective with no owner and a node with no parent are warnings; a missing period is a warning while drafting and an error in a review (the progress formula and the checks are in okr.ts). Nothing here judges the quality of an objective.
        const nodesOf = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodesOf.map(n => [key(n), n]));
        const found = computeOkr(nodesOf.map(n => { const x = object(meta(n, 'x_okr')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, owner: x.owner, note: x.note, start: x.start, current: x.current, target: x.target, unit: x.unit, status: x.status }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.period'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'scen.board@1') {
        // The kind of each column and entry (an unknown one is an error, a missing one a warning while drafting and an error in a review), exactly one baseline (the same severities), every entry in a column, a finite number in every measure (errors); a measure with different units in different columns, a label twice in one column, a scenario with no narrative and a scenario that changes nothing are warnings (the checks are in scen.ts). Nothing here judges how likely a scenario is.
        const entries = nodes.filter(n => role(n) === 'object'), columns = nodes.filter(n => role(n) === 'container');
        const found = computeScen(columns.map(c => { const x = object(meta(c, 'x_scen')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, note: x.note, owner: x.owner, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; }), entries.map(n => { const x = object(meta(n, 'x_scen')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, label: x.label, value: x.value, unit: x.unit, text: x.text, note: x.note, owner: x.owner }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'brain.record@1') {
        // The kind of an idea and of a round (a wrong word is an error; a missing kind is accepted), no round inside a round or an idea inside an idea (errors); a missing prompt is a warning while drafting and an error in a review; a status other than kept or parked, no idea in the record or in a round, and two ideas with the same text are warnings (the checks are in brain.ts). Nothing here judges, ranks or groups an idea.
        const ideas = nodes.filter(n => role(n) === 'object'), rounds = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeBrain(rounds.map(c => { const x = object(meta(c, 'x_brain')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, members: membersOf(c) }; }), ideas.map(n => { const x = object(meta(n, 'x_brain')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, contributor: x.contributor, round: x.round, note: x.note, status: x.status, members: membersOf(n) }; }), getPath(view.record, 'projection.options.prompt'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'ngt.record@1') {
        // The kind of a private list and of an idea (a wrong word is an error; a missing kind is accepted), no list inside a list or an idea, no idea inside an idea (errors); a ranks part that does not read as name:number or whose number is not finite (an error), a participant named twice in one idea (a warning), a participant who ranked only some of the ideas, a combined idea in no private list and a record with no combined idea (warnings); a missing question, and ranks with no ranking_scale, are warnings while drafting and errors in a review (the checks are in ngt.ts). Nothing here interprets the scale, orders or ranks an idea or names a winner.
        const ideas = nodes.filter(n => role(n) === 'object'), lists = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeNgt(lists.map(c => { const x = object(meta(c, 'x_ngt')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, members: membersOf(c) }; }), ideas.map(n => { const x = object(meta(n, 'x_ngt')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, by: x.by, clarification: x.clarification, ranks: x.ranks, members: membersOf(n) }; }), getPath(view.record, 'projection.options.question'), getPath(view.record, 'projection.options.ranking_scale'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'spc.chart@1') {
        // A value that is not a finite number (an error; a missing value is a warning), a spc_baseline that is not a whole number from 2 to the number of valid points (an error), fewer than 2 valid points in the baseline (a warning while drafting, an error in a review), no points and two points with the same label (warnings). A flagged point is never a diagnostic (the statistics are in spc.ts).
        const points = nodes.filter(n => role(n) === 'object'), targets = new Map(points.map(n => [key(n), n.ref]));
        const found = computeSpc(points.map(n => { const x = object(meta(n, 'x_spc')); return { key: key(n), title: text(n.record.title) || text(n.record.name), label: x.label, value: x.value, note: x.note }; }), getPath(view.record, 'projection.options.unit'), getPath(view.record, 'projection.options.spc_baseline'));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'check.sheet@1') {
        // The kind of a row (a wrong word is an error; a missing kind is accepted), counts that do not read as Label:number with a whole non-negative number or that name a column that is not on the sheet (errors), a category, a column or a counted column written twice (warnings), a sheet with no category (a warning), and a sheet whose columns cannot be determined (a warning while drafting, an error in a review); the checks are in check.ts. Nothing here sorts, scores or claims that a count is reliable.
        const rows = nodes.filter(n => role(n) === 'object');
        const found = computeCheck(rows.map(n => { const x = object(meta(n, 'x_check')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, group: x.group, note: x.note, counts: x.counts }; }), getPath(view.record, 'projection.options.check_columns'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'qfd.house@1') {
        // The kind of each object (a wrong word is an error; a missing kind is a warning while drafting), the weight of a need (a wrong one is an error, a missing one a warning while drafting), the links of a need (unread parts and titles that match no characteristic are errors), the direction and the roof correlations (wrong words, a need at an end and a characteristic correlated with itself are errors), repeated titles, repeated pairs and empty houses (warnings), and a missing qfd_strengths legend (a warning while drafting); the checks are in qfd.ts. Nothing here ranks a characteristic or decides a trade-off.
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const mine = links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to)));
        const found = computeQfd(objects.map(n => { const x = object(meta(n, 'x_qfd')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, weight: x.weight, unit: x.unit, direction: x.direction, note: x.note, links: x.links }; }), mine.map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to), correlation: object(meta(l.item, 'x_qfd')).correlation })), getPath(view.record, 'projection.options.qfd_strengths'));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'kano.model@1') {
        // The kano_table (missing is a warning while drafting and an error in a review; a part that does not read, an unknown word or a cell written twice with different categories is an error), the answers and the pair of each response looked up in the author's table (errors), the kinds, a response outside every feature, a feature in a feature and an object in an object (errors), repeated feature titles and empty features (warnings); the checks are in kano.ts. Nothing here infers a preference or recommends what to build.
        const objects = nodes.filter(n => role(n) === 'object'), features = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeKano(features.map(c => { const x = object(meta(c, 'x_kano')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_kano')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, functional: x.functional, dysfunctional: x.dysfunctional, who: x.who, note: x.note, members: membersOf(n) }; }), getPath(view.record, 'projection.options.kano_table'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'process.discovery@1') {
        // The kinds (event), the case, activity and finish time, the start time, the limits, names that differ only in capitals, events with the same time or written twice, a container or a relation, and an empty log are the checks of pdiscovery.ts and eventlog.ts: a wrong value is an error; a missing one (a kind, a case, an activity, a finish time) is a warning while drafting and an error in a review; the rest are warnings.
        const objects = nodes.filter(n => role(n) === 'object'), strays = [...nodes.filter(n => role(n) === 'container').map(n => ({ key: key(n), title: text(n.record.title), what: 'container' })), ...links.map(l => ({ key: key(l.item), title: text(l.item.record.title), what: 'relation' }))];
        const found = computeDiscovery(objects.map(n => { const x = object(meta(n, 'x_pdiscovery')); return { key: key(n), title: text(n.record.title), kind: x.kind, case: x.case, activity: x.activity, at: x.at, start: x.start, note: x.note }; }), strays);
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...links.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'role.resp@1') {
        // The kinds, the titles, the decision words, the assignments (a letter R, A, C or I, from a role to a responsibility), the repeated titles and letters, the nesting, the limits and the plain checks "no A", "2 A" and "no R" are the checks of role-resp.ts: a wrong value is an error; a missing one (a title, a letter) is a warning while drafting and an error in a review; the three checks, repeated titles, an empty role and no role or responsibility are warnings. Nothing here judges a person, a role or a design.
        const objects = nodes.filter(n => role(n) === 'object'), roles = nodes.filter(n => role(n) === 'container'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeRoleResp(roles.map(c => { const x = object(meta(c, 'x_role')); return { key: key(c), title: text(c.record.title), kind: x.kind, purpose: x.purpose, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_role')); return { key: key(n), title: text(n.record.title), kind: x.kind, decision: x.decision, process: x.process, asset: x.asset, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_role')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, raci: x.raci, note: x.note }; }));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'calendar.events@1') {
        // The month, the dates (a missing start is a warning while drafting and an error in a review; a start or an end that is not a real date, an end that is not after the start, a month that is not year-month and a week_start, language or today that is not read are errors), the missing title and the repeated id (warnings), the limit of 120 entries and an empty view are the checks of calevents.ts. Nothing here schedules, levels or suggests anything.
        const objects = nodes.filter(n => role(n) === 'object');
        const found = computeCalendar(objects.map(n => { const x = object(meta(n, 'x_calevent')); return { key: key(n), title: x.title, elementTitle: text(n.record.title), id: x.id, start: x.start, end: x.end, kind: x.kind, status: x.status, link: x.link }; }), { month: getPath(view.record, 'projection.options.month'), week_start: getPath(view.record, 'projection.options.week_start'), language: getPath(view.record, 'projection.options.language'), today: getPath(view.record, 'projection.options.today') });
        const targets = new Map(objects.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'emissions.inventory@1') {
        // The kinds, the titles, the scope, the amounts, the units, the evidence, the factors (value, unit, source, year), the use links, the boundary and the period are the checks of emissions.ts: a wrong value is an error (a number that is not read, a scope that is not 1, 2 or 3, a date that is not a date, a unit that differs from the factor's, a link that is not from an activity to a factor); a missing one is a warning while drafting and an error in a review; repeated titles, an activity with no factor and no element at all are warnings. Nothing here converts a unit, supplies a factor or judges a total.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeEmissions(objects.map(n => { const x = object(meta(n, 'x_emissions')); return { key: key(n), title: text(n.record.title), kind: x.kind, value: x.value, per: x.per, source: x.source, year: x.year, scope: x.scope, amount: x.amount, unit: x.unit, evidence: x.evidence, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_emissions')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind }; }), { organisation: getPath(view.record, 'projection.options.organisation'), period_start: getPath(view.record, 'projection.options.period_start'), period_end: getPath(view.record, 'projection.options.period_end'), approach: getPath(view.record, 'projection.options.approach') });
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'doc.tutorial@1') {
        // The kinds, the titles, the audience line, the order numbers (missing, not read, written twice, a gap), the action and outcome texts, the diagram references, the text limits, the repeated titles, the nesting and the empty tutorial are the checks of tutorial.ts: a wrong value is an error; a missing one (a title, an audience, an action, an outcome, an order number) is a warning while drafting and an error in a review; a gap between order numbers, repeated titles and an empty tutorial are warnings. Nothing here runs, grades, tracks or certifies anything.
        const objects = nodes.filter(n => role(n) === 'object'), tutorials = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeTutorial(tutorials.map(c => { const x = object(meta(c, 'x_tutorial')); return { key: key(c), title: text(c.record.title), kind: x.kind, audience: x.audience, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_tutorial')); return { key: key(n), title: text(n.record.title), kind: x.kind, order: x.order, action: x.action, state: x.state, diagram: x.diagram, outcome: x.outcome, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'cohort.retention@1') {
        // A cohort with no size (a warning while drafting, an error in a review), a size that is not a whole number or is negative, a period with a wrong or missing number or count, a period number written twice in a cohort, the kinds, a period outside every cohort, a cohort in a cohort and an object in an object (errors); a size of 0, a count above the size, repeated cohort titles, no cohort and a cohort with no period (warnings); the checks are in cohort.ts. Nothing here forecasts or judges a figure.
        const objects = nodes.filter(n => role(n) === 'object'), cohorts = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeCohort(cohorts.map(c => { const x = object(meta(c, 'x_cohort')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, size: x.size, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_cohort')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, period: x.period, count: x.count, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'process.conformance@1') {
        // The kinds, the events (case, activity, finish time, the shared reading of the log), the states (a title, the flags written as yes, one initial state, a final state), the steps (from a state to a state with an activity, none twice from one state) and the nesting are the checks of pconformance.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; a view with nothing written is a warning. Nothing here judges a process.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computePconformance(objects.map(n => { const x = object(meta(n, 'x_pconformance')); return { key: key(n), title: text(n.record.title), kind: x.kind, case: x.case, activity: x.activity, at: x.at, start: x.start, initial: x.initial, final: x.final, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_pconformance')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, activity: x.activity, note: x.note }; }), text(view.record.title));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'capability.plan@1') {
        // The scale (the option levels: missing is a warning while drafting and an error in a review; an empty name, fewer than 2 or more than 9 names or a name twice are errors), the kinds, the current and target levels (missing is the same; a level that is not a name of the scale is an error), the evidence (text, source), the actions (text, owner, due, status word) and the nesting are the checks of capability.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; a repeated capability title and a capability with no evidence and no action are warnings. Nothing here scores, ranks or certifies anything.
        const objects = nodes.filter(n => role(n) === 'object'), caps = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeCapability(caps.map(c => { const x = object(meta(c, 'x_capability')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, current: x.current, target: x.target, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_capability')); return { key: key(n), title: text(n.record.title), kind: x.kind, source: x.source, owner: x.owner, due: x.due, status: x.status, note: x.note, members: membersOf(n) }; }), getPath(view.record, 'projection.options.levels'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'doc.howto@1') {
        // The kinds, the goal (one), the prerequisites, the steps (order 1 to 99, no order used twice in a list), the alternatives (name, use_when, the step they stand for, at most 5 steps) and the nesting are the checks of howto.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; an alternative with no step and no step at all are warnings. Nothing here runs, ticks, grades or publishes a procedure, and a runbook reference is never resolved.
        const objects = nodes.filter(n => role(n) === 'object'), alternatives = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeHowto(alternatives.map(c => { const x = object(meta(c, 'x_howto')); return { key: key(c), title: text(c.record.title), kind: x.kind, step: x.step, useWhen: x.use_when, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_howto')); return { key: key(n), title: text(n.record.title), kind: x.kind, order: x.order, check: x.check, runbook: x.runbook, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'attribution.record@1') {
        // No attribution_models (a warning while drafting, an error in a review), an unknown or repeated model word, position without both weights or decay without a half-life (the same), weights, a half-life, a day or a value that is wrong, a touch with no channel or with no day under decay (the same), the kinds, a touch outside every journey, a journey in a journey and an object in an object (errors); channel names that differ only by capital letters, repeated journey titles, no journey and a journey with no touch (warnings); the checks are in attribution.ts. Nothing here chooses or judges a model.
        const objects = nodes.filter(n => role(n) === 'object'), journeys = nodes.filter(n => role(n) === 'container'), option = (name) => getPath(view.record, 'projection.options.' + name);
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeAttribution(journeys.map(c => { const x = object(meta(c, 'x_attribution')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, value: x.value, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_attribution')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, channel: x.channel, day: x.day, note: x.note, members: membersOf(n) }; }), { models: option('attribution_models'), first: option('position_first'), last: option('position_last'), halfLife: option('decay_half_life') });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'process.performance@1') {
        // The kind, the case, the activity, the finish and start times, the nesting, events with one finish time in a case, the limits and an empty view are the checks of pperformance.ts: a wrong value is an error; a missing one (a kind, a case, an activity, a finish time) is a warning while drafting and an error in a review; the rest are warnings. Nothing here estimates a time or names a bottleneck.
        const objects = nodes.filter(n => role(n) === 'object');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computePerformance(objects.map(n => { const x = object(meta(n, 'x_pperformance')); return { key: key(n), title: text(n.record.title), kind: x.kind, case: x.case, activity: x.activity, at: x.at, start: x.start, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'org.change@1') {
        // The kinds, the groups, the impacts (the group each names), the concerns, the interventions (owner, due, status), the outcomes (measure, unit, before, after), the links (an intervention to a concern, once for each pair), the title of the view and the nesting are the checks of orgchange.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; a view with nothing written is a warning. Nothing here judges a change.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeOrgChange(objects.map(n => { const x = object(meta(n, 'x_orgchange')); return { key: key(n), title: text(n.record.title), kind: x.kind, group: x.group, raisedBy: x.raised_by, owner: x.owner, due: x.due, status: x.status, measure: x.measure, unit: x.unit, before: x.before, after: x.after, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_orgchange')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, note: x.note }; }), text(view.record.title));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'doc.reference@1') {
        // The kinds, the names, types and definitions, the repeated names of a section, the options include and order, the nesting and the limit are the checks of refdoc.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; a section with no entry and no section are warnings. Nothing here judges an entry.
        const objects = nodes.filter(n => role(n) === 'object'), sections = nodes.filter(n => role(n) === 'container'), option = (name) => getPath(view.record, 'projection.options.' + name);
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeRefdoc(sections.map(c => { const x = object(meta(c, 'x_refdoc')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_refdoc')); return { key: key(n), title: text(n.record.title), kind: x.kind, type: x.type, definition: x.definition, default: x.default, constraint: x.constraint, since: x.since, note: x.note, members: membersOf(n) }; }), { include: option('include'), order: option('order') });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'olap.cube@1') {
        // The kinds, the parents, the aggregation words, the facts (at, values, names, numbers, repeated coordinates), rows, columns, slice, measures and show_totals, and the nesting are the checks of olap.ts: a wrong value is an error; a missing one (rows, columns, an aggregation, a kind, an at or values, a title) is a warning while drafting and an error in a review; a fact naming a parent, a fact missing a pivot dimension, repeated dimension or measure titles, no member, no measure, no dimension and no fact are warnings. Nothing here judges the size or the design of a cube.
        const objects = nodes.filter(n => role(n) === 'object'), dims = nodes.filter(n => role(n) === 'container'), option = (name) => getPath(view.record, 'projection.options.' + name);
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeOlap(dims.map(c => { const x = object(meta(c, 'x_olap')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_olap')); return { key: key(n), title: text(n.record.title), kind: x.kind, parent: x.parent, aggregation: x.aggregation, unit: x.unit, note: x.note, at: x.at, values: x.values, members: membersOf(n) }; }), { rows: option('rows'), columns: option('columns'), measures: option('measures'), slice: option('slice'), totals: option('show_totals') });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'bim.requirements@1') {
        // The kinds, the facet sides, types, parameters and cardinalities, the IFC versions, the identifiers, the results (a specification, a checker, checked and failed as whole numbers with failed no more than checked), the nesting and the limits are the checks of ids.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; a specification with no requirement facet, the same title twice and no specification are warnings. Nothing here checks a model or reads an IDS file.
        const objects = nodes.filter(n => role(n) === 'object'), specs = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeIds(specs.map(c => ({ key: key(c), title: text(c.record.title), x: object(meta(c, 'x_ids')), members: membersOf(c) })), objects.map(n => ({ key: key(n), title: text(n.record.title), x: object(meta(n, 'x_ids')), members: membersOf(n) })));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'wardley.map@1') {
        // The kinds (need, component; dependency, movement), the nesting, the titles, the evolution, visibility and target numbers, the ends of a dependency and of a movement, repeated dependencies and movements, a loop of dependencies, elements with no dependency, the same place, the limits and an empty map are the checks of wardley.ts: a wrong value is an error; a missing one (a kind, a title, an evolution, a target) is a warning while drafting and an error in a review; the rest are warnings. Nothing here recommends anything or says that a position proves maturity.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeWardley(objects.map(n => { const x = object(meta(n, 'x_wardley')); return { key: key(n), title: text(n.record.title), kind: x.kind, evolution: x.evolution, visibility: x.visibility, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_wardley')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, target: x.target, note: x.note }; }));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'doc.topicmap@1') {
        // The kinds, the titles, the id words, the bodies, the includes and their order numbers, the cross-references and their link texts, the repeats, the cycles, the root, the unused topics, the targets of cross-references that are not in the outline, the limits, the nesting and the empty cases are the checks of topicmap.ts: a wrong value is an error (a cycle is one); a missing one (a title, an id, a body, a kind of connector, an order, a link text) is a warning while drafting and an error in a review; repeats, an unused topic, a target not in the outline, a limit, equal order numbers and an empty map are warnings. Nothing here publishes, converts or runs a map.
        const maps = nodes.filter(n => role(n) === 'container'), topics = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeTopicmap(maps.map(c => { const x = object(meta(c, 'x_topicmap')); return { key: key(c), title: text(c.record.title), kind: x.kind, id: x.id, note: x.note, members: membersOf(c) }; }), topics.map(n => { const x = object(meta(n, 'x_topicmap')); return { key: key(n), title: text(n.record.title), kind: x.kind, id: x.id, body: x.body, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_topicmap')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, order: x.order, link: x.link, note: x.note }; }), { root: getPath(view.record, 'projection.options.root') });
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'scor.map@1') {
        // The categories (a kind, a category word that is missing, unknown or written twice), the kinds inside a category, the names, the values and the targets, and the nesting are the checks of scor.ts: a wrong value is an error; a missing one (a category word, a name, a value) is a warning while drafting and an error in a review; repeated names in one category, a category with nothing in it and no category are warnings. Nothing here compares a value with its target or judges a measure.
        const objects = nodes.filter(n => role(n) === 'object'), cats = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeScor(cats.map(c => { const x = object(meta(c, 'x_scor')); return { key: key(c), title: text(c.record.title), kind: x.kind, category: x.category, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_scor')); return { key: key(n), title: text(n.record.title), kind: x.kind, owner: x.owner, link: x.link, value: x.value, unit: x.unit, target: x.target, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'doc.publish@1') {
        // The kinds, the titles, the audiences and the policy of a profile, the required words, the lists of words, the references (from a topic to another topic), the required topics that a profile would drop, the references that a profile leaves unresolved, the repeated titles, the topics that are in no profile, the nesting, the empty plan and the limits are the checks of doc-publish.ts: a wrong value is an error; a missing one (a title, an audience, a policy) is a warning while drafting and an error in a review; a required topic that a profile would drop is always an error; an unresolved reference is an error under the policy fail and a warning under omit. Nothing here builds, publishes, grades or certifies, and no audience is read from a person.
        const objects = nodes.filter(n => role(n) === 'object'), profiles = nodes.filter(n => role(n) === 'container'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computePublish(profiles.map(c => { const x = object(meta(c, 'x_publish')); return { key: key(c), title: text(c.record.title), kind: x.kind, audiences: x.audiences, variants: x.variants, policy: x.policy, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_publish')); return { key: key(n), title: text(n.record.title), kind: x.kind, required: x.required, for: x.for, variant: x.variant, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_publish')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, note: x.note }; }));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'procurement.flow@1') {
        // The kinds, the nesting (an order inside a handoff, the rest outside), the titles, the links (a plan to a need, a handoff to an alternative), the weights, the scores, the status words and the as-of dates are the checks of procurement.ts: a wrong value is an error; a missing one (a kind, a title, a link, a weight, a score, a status, a date) is a warning while drafting and an error in a review; repeated titles, a total weight of 0, nothing written, a matrix with no criterion or no alternative and a handoff with no order are warnings. Nothing here picks a supplier, ranks an alternative or compares a date with today.
        const objects = nodes.filter(n => role(n) === 'object'), handoffs = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeProcurement(handoffs.map(c => { const x = object(meta(c, 'x_procurement')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, alternative: x.alternative, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_procurement')); return { key: key(n), title: text(n.record.title), kind: x.kind, need: x.need, weight: x.weight, scores: x.scores, status: x.status, as_of: x.as_of, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'decision.history@1') {
        // The kinds, the titles, the dates, the status words, the alternatives (a reason, chosen yes or no, at most one chosen), the approvals (a name, a role, a date), the evidence and change texts, the supersession links (two different decisions, once for each ordered pair, no cycle), the nesting, the limits and the plain checks "no choice", "no approval", "no successor" and "status words disagree" are the checks of decision.ts: a wrong value is an error; a missing one (a title, a date, a status, a question, a reason, a role) is a warning while drafting and an error in a review; the plain checks and no decision are warnings, except status words that disagree and a cycle, which are errors. Nothing here runs, signs, grades or certifies anything.
        const objects = nodes.filter(n => role(n) === 'object'), decisions = nodes.filter(n => role(n) === 'container'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeDecision(decisions.map(c => { const x = object(meta(c, 'x_decision')); return { key: key(c), title: text(c.record.title), kind: x.kind, date: x.date, status: x.status, question: x.question, rationale: x.rationale, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_decision')); return { key: key(n), title: text(n.record.title), kind: x.kind, reason: x.reason, chosen: x.chosen, role: x.role, date: x.date, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_decision')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, note: x.note }; }));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'production.flow@1') {
        // The kinds, the constraint types, the work records (id, item, quantity, status, as_of, the same id twice), the handoffs (from, to, count, the same pair twice) and the nesting are the checks of production.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; two steps with one title and no step are warnings. Nothing here judges a plan.
        const objects = nodes.filter(n => role(n) === 'object'), steps = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeProduction(steps.map(c => { const x = object(meta(c, 'x_production')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_production')); return { key: key(n), title: text(n.record.title), kind: x.kind, type: x.type, id: x.id, quantity: x.quantity, status: x.status, asOf: x.as_of, from: x.from, to: x.to, count: x.count, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'circular.returns@1') {
        // The kinds, the titles, the quantities and units, the disposition words, the recovery evidence, the repeated titles, the nesting and the empty reasons are the checks of circular-returns.ts: a wrong value is an error; a missing one (a title, a quantity, a unit, a disposition, a recovered unit or evidence) is a warning while drafting and an error in a review; a quantity of 0, repeated titles and an empty reason are warnings. Nothing here decides a credit or a refund, certifies a material or scores circularity.
        const objects = nodes.filter(n => role(n) === 'object'), reasons = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeReturns(reasons.map(c => { const x = object(meta(c, 'x_returns')); return { key: key(c), title: text(c.record.title), kind: x.kind, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_returns')); return { key: key(n), title: text(n.record.title), kind: x.kind, quantity: x.quantity, unit: x.unit, assessment: x.assessment, disposition: x.disposition, recovered: x.recovered, recovered_unit: x.recovered_unit, evidence: x.evidence, note: x.note, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'stock.flow@1') {
        // The kinds, the symbols, the numbers, the formulas and rates (they read, name only stocks, auxiliaries, constants and time, and the auxiliaries do not read each other in a loop), the ends of a flow, the options step, horizon and report_every, the nesting and the simulation itself are the checks of stockflow.ts: a wrong value is an error; a missing one (a kind, an initial value, a value, a formula, a rate, step, horizon) is a warning while drafting and an error in a review; a unit mismatch and no stock are warnings. Nothing here judges a model.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc'), option = (name) => getPath(view.record, 'projection.options.' + name);
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeStockFlow(objects.map(n => { const x = object(meta(n, 'x_stock')); return { key: key(n), title: text(n.record.title), kind: x.kind, symbol: x.symbol, initial: x.initial, value: x.value, formula: x.formula, unit: x.unit, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_stock')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, rate: x.rate, name: x.name, unit: x.unit, note: x.note }; }), { step: option('step'), horizon: option('horizon'), reportEvery: option('report_every') });
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'scenario.calc@1') {
        // The kinds, the names, the numbers, the formulas (they read, name only inputs and calculations, no cycle), the overrides, the observed values, the sweeps (from, to, step or points, at most 200 points, a plot that is a calculation), what cannot be computed and the nesting are the checks of scenario-calc.ts: a wrong value is an error; a missing one (a kind, a name, a value, a formula, an input, a calc, a tool, from, to, step or points, a scenario title) is a warning while drafting and an error in a review; a calculation that cannot be computed at some points of a sweep, a repeated scenario title, a scenario that sets nothing, no input and no calculation are warnings. Nothing here judges a result.
        const objects = nodes.filter(n => role(n) === 'object'), scenarios = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeScenarioCalc(scenarios.map(c => { const x = object(meta(c, 'x_scenario')); return { key: key(c), title: text(c.record.title), kind: x.kind, note: x.note, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_scenario')); return { key: key(n), title: text(n.record.title), kind: x.kind, name: x.name, formula: x.formula, value: x.value, unit: x.unit, note: x.note, input: x.input, from: x.from, to: x.to, step: x.step, points: x.points, calc: x.calc, tool: x.tool, plot: x.plot, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'bim.issues@1') {
        // The kinds, the topic's title, status, creator and created time (missing is a warning while drafting and an error in a review), every time written (a wrong one is an error), the comments (text, author, time), the components (name, a 22-character ifc_guid from the BCF alphabet: wrong is an error), the viewpoints (snapshot), the attachments (file, supported yes or no, a reason when it is no), repeated topic titles and a component named twice in a topic (warnings), the nesting (errors) and the limits are the checks of bcf.ts. Nothing here reads a package, reads geometry or finds a clash.
        const objects = nodes.filter(n => role(n) === 'object'), topics = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeBcf(topics.map(c => { const x = object(meta(c, 'x_bcf')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, status: x.status, priority: x.priority, topicType: x.topic_type, assignedTo: x.assigned_to, due: x.due, creator: x.creator, created: x.created, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_bcf')); return { key: key(n), title: text(n.record.title), kind: x.kind, author: x.author, at: x.at, ifcGuid: x.ifc_guid, snapshot: x.snapshot, note: x.note, file: x.file, supported: x.supported, reason: x.reason, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'stakeholder.map@1') {
        // The kinds, the titles, the two numbers and the scale, the dimensions, the ends and type and direction of a relationship, repeats, the limit of lines for one pair, the nesting and the empty case are the checks of stakeholder.ts: a wrong value is an error; a missing one (a title, a value, a relationship type) is a warning while drafting and an error in a review; repeated titles, a repeated relationship, the same name for both dimensions, more than three relationships between one pair and no stakeholder are warnings. Nothing here infers an attitude or judges an assessment.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeStakeholders(objects.map(n => { const x = object(meta(n, 'x_stakeholder')); return { key: key(n), title: text(n.record.title), kind: x.kind, role: x.role, concerns: x.concerns, x: x.x, y: x.y, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_stakeholder')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, type: x.type, direction: x.direction, note: x.note }; }), { x_axis: getPath(view.record, 'projection.options.x_axis'), y_axis: getPath(view.record, 'projection.options.y_axis'), scale_min: getPath(view.record, 'projection.options.scale_min'), scale_max: getPath(view.record, 'projection.options.scale_max') });
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'doc.explain@1') {
        // The kinds, the one question, the headings and texts, the evidence (id, statement, source, a repeated id), the links (supports, from the evidence to a rationale or an alternative, once for each pair), the nesting and the limits are the checks of explain.ts: a wrong value is an error; a missing one is a warning while drafting and an error in a review; a repeated link and no section are warnings. Nothing here judges an explanation or whether it is true.
        const objects = nodes.filter(n => role(n) === 'object'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeExplain(objects.map(n => { const x = object(meta(n, 'x_explain')); return { key: key(n), title: text(n.record.title), kind: x.kind, text: x.text, id: x.id, source: x.source, diagram: x.diagram, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_explain')); return { key: key(l.item), from: key(l.from), to: key(l.to), title: text(l.item.record.title), kind: x.kind, note: x.note }; }));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'causal.loop@1') {
        // The kinds, the polarity words, the ends of a link, repeated links, the nesting and the limits are the checks of causal.ts: a wrong value is an error; a missing one (a polarity, a variable name) is a warning while drafting and an error in a review; repeated titles, a variable with no link, a repeated link, too many loops or variables and no variable are warnings. Nothing here judges a loop.
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeCausal(objects.map(n => { const x = object(meta(n, 'x_causal')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, members: membersOf(n) }; }), mine.map(l => { const x = object(meta(l.item, 'x_causal')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, polarity: x.polarity, delay: x.delay, note: x.note }; }));
        const targets = new Map([...objects.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'mvote.record@1') {
        // The kind of a round, an item and a ballot (a wrong word is an error; a missing kind is accepted), no round inside a round and no object inside an object (errors); a votes part that does not read as title:number, a number that is not finite or is negative, a vote for an item that is not in the round (errors), a ballot whose votes used exceed the number read from the allowance, a voter on two ballots or two items with one title in a round (warnings), a round with no item or no ballot (warnings); a missing question, and ballots with no allowance, are warnings while drafting and errors in a review (the checks are in mvote.ts). Nothing here picks a winner, orders an item or reads a pin as a vote.
        const objects = nodes.filter(n => role(n) === 'object'), rounds = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeMvote(rounds.map(c => { const x = object(meta(c, 'x_mvote')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, members: membersOf(c) }; }), objects.map(n => { const x = object(meta(n, 'x_mvote')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, voter: x.voter, votes: x.votes, members: membersOf(n) }; }), getPath(view.record, 'projection.options.question'), getPath(view.record, 'projection.options.allowance'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'affinity.record@1') {
        // The kind of a group and of a note (a wrong word is an error; a missing kind is accepted), no group inside a group or a note, no note inside a note (errors), an also name that is the note's own group (an error) or matches no group (a warning), a note outside every group (a warning while drafting, an error in a review), two groups with the same title or two notes with the same text in one group, a group with no note and a view with no note (warnings); the checks are in affinity.ts. Nothing here ranks, scores, counts a pin as a vote or claims that the groups are agreed.
        const notes = nodes.filter(n => role(n) === 'object'), groups = nodes.filter(n => role(n) === 'container');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeAffinity(groups.map(c => { const x = object(meta(c, 'x_affinity')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, note: x.note, members: membersOf(c) }; }), notes.map(n => { const x = object(meta(n, 'x_affinity')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, also: x.also, pin: x.pin, contributor: x.contributor, members: membersOf(n) }; }));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'dd.diamond@1') {
        // The phase word of each phase (unknown, repeated or missing is an error), the kind of a phase and of a record (an unknown one is an error, a missing one a warning while drafting and an error in a review), a record inside a phase, no arrow from a record to itself (errors); an arrow written twice, a deliver phase with no evidence record and a record with no arrow are warnings; an arrow with no why text is a warning while drafting and an error in a review (the checks are in dd.ts). Nothing here judges an arrow that goes back, skips a phase or a phase that is missing.
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const phases = nodes.filter(n => role(n) === 'container');
        const mine = links.filter(l => role(l.item) === 'sysml.trace' && byKey.has(key(l.from)) && byKey.has(key(l.to)));
        const found = computeDd(phases.map(c => { const x = object(meta(c, 'x_dd')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, phase: x.phase, note: x.note, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; }), objects.map(n => { const x = object(meta(n, 'x_dd')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, round: x.round, source: x.source, note: x.note }; }), mine.map(l => { const x = object(meta(l.item, 'x_dd')); return { key: key(l.item), from: key(l.from), to: key(l.to), why: x.why }; }));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'ooo.record@1') {
        // The stage word of each stage (unknown or written twice is an error, missing a warning while drafting and an error in a review), the kind of a stage, an entry inside a stage (errors), a link from a later stage to an earlier or the same stage or to something that is not an entry, a link from an entry to itself (errors); a link written twice, an output with no recorded input and a record with no entry are warnings; a missing prompt is a warning while drafting and an error in a review (the checks are in ooo.ts). Nothing here ranks an entry, measures participation or says that a stage was completed, and nothing judges a missing stage or a link that skips one.
        const objects = nodes.filter(n => role(n) === 'object');
        const stages = nodes.filter(n => role(n) === 'container');
        const mine = links.filter(l => role(l.item) === 'sysml.trace');
        const found = computeOoo(stages.map(c => { const x = object(meta(c, 'x_ooo')); return { key: key(c), title: text(c.record.title) || text(c.record.name), kind: x.kind, stage: x.stage, note: x.note, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; }), objects.map(n => { const x = object(meta(n, 'x_ooo')); return { key: key(n), title: text(n.record.title) || text(n.record.name), who: x.who, note: x.note }; }), mine.map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.prompt'), new Set(nodes.map(n => key(n))));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'qplan.sheet@1') {
        // The plan name (a warning while drafting, an error in a review), the kind of a step, lists longer than the characteristics, a link to something that is not a step, from a step to itself or to an earlier step (errors); a characteristic with no criterion or no method, a step with controls and no owner, a step number or a link written twice and a plan with no step are warnings (the checks are in qplan.ts). Nothing here certifies a plan or says that a criterion was met.
        const objects = nodes.filter(n => role(n) === 'object');
        const mine = links.filter(l => role(l.item) === 'sysml.trace');
        const found = computeQplan(objects.map(n => { const x = object(meta(n, 'x_qplan')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, number: x.number, owner: x.owner, note: x.note, characteristics: x.characteristics, methods: x.methods, criteria: x.criteria, evidence: x.evidence }; }), mine.map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.plan'), new Set(nodes.map(n => key(n))));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'adr.log@1') {
        // The log name and a missing status (warnings while drafting, errors in a review), an unknown status word, a link to something that is not a record, from a record to itself or closing a cycle (errors); a decided record with no decision, a record with no context, a record number or a link written twice, a superseded record and the links that disagree and a log with no record are warnings (the checks are in adr.ts). Nothing here judges a decision.
        const objects = nodes.filter(n => role(n) === 'object');
        const mine = links.filter(l => role(l.item) === 'sysml.trace');
        const found = computeAdr(objects.map(n => { const x = object(meta(n, 'x_adr')); return { key: key(n), title: text(n.record.title) || text(n.record.name), number: x.number, status: x.status, date: x.date, context: x.context, decision: x.decision, alternatives: x.alternatives, rationale: x.rationale, consequences: x.consequences }; }), mine.map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to) })), getPath(view.record, 'projection.options.adr_log'), new Set(nodes.map(n => key(n))));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'tm.model@1') {
        // The checklist and a missing status (warnings while drafting, errors in a review), the kinds, an unknown status word, a target that is missing or matches nothing, a flow whose end is not an asset or that starts and ends at one asset, a boundary three deep, a threat or flow in a container and anything in an asset or a threat (errors); a target that matches more than one thing, a mitigated threat with no mitigations, a mitigated or accepted threat with no evidence, repeated assets, flows and threats and a model with no asset are warnings (the checks are in tm.ts). Nothing here finds a threat, claims coverage or scores a risk.
        const objects = nodes.filter(n => role(n) === 'object'), boundaries = nodes.filter(n => role(n) === 'container'), mine = links.filter(l => role(l.item) === 'assoc');
        const membersOf = (n) => (Array.isArray(n.record.members) ? n.record.members : []).map(m => { const member = object(m); return (text(member.file) || n.file) + '\0' + text(member.id); });
        const found = computeTm(objects.map(n => { const x = object(meta(n, 'x_tm')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, type: x.type, note: x.note, category: x.category, target: x.target, status: x.status, mitigations: x.mitigations, evidence: x.evidence, members: membersOf(n) }; }), boundaries.map(c => ({ key: key(c), title: text(c.record.title) || text(c.record.name), kind: object(meta(c, 'x_tm')).kind, members: membersOf(c) })), mine.map(l => { const x = object(meta(l.item, 'x_tm')); return { key: key(l.item), from: key(l.from), to: key(l.to), kind: x.kind, name: x.name, data: x.data, protocol: x.protocol }; }), getPath(view.record, 'projection.options.tm_checklist'), new Set(nodes.map(n => key(n))));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'csf.profile@1') {
        // The profile name, the levels and a missing state (warnings while drafting, errors in a review), too few or repeated levels, a state that is not a level and an unknown kind (errors); a state claimed without evidence, an outcome below target with no action, an identifier written twice and no outcome are warnings (the checks are in csf.ts). Nothing here certifies a profile, scores it or says that it is complete.
        const found = computeCsf(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_csf')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, outcome: x.outcome, function: x.function, category: x.category, current: x.current, target: x.target, evidence: x.evidence, action: x.action, note: x.note }; }), getPath(view.record, 'projection.options.csf_profile'), getPath(view.record, 'projection.options.csf_levels'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'air.risk@1') {
        // The system name and the purpose and a missing response (warnings while drafting, errors in a review), an unknown kind, response or status, a stakeholder that no element has, a stage that is not in air_stages and a repeated stage name (errors); a risk with no stakeholder or no stage, an accepted or monitored risk with no evaluation, a mitigated, transferred or avoided risk with no action, a repeated title and no risk are warnings (the checks are in air.ts). Nothing here judges a system or scores a risk.
        const found = computeAir(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_air')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, interest: x.interest, stakeholders: x.stakeholders, stage: x.stage, framework: x.framework, evaluation: x.evaluation, response: x.response, action: x.action, status: x.status, note: x.note }; }), getPath(view.record, 'projection.options.air_system'), getPath(view.record, 'projection.options.air_purpose'), getPath(view.record, 'projection.options.air_stages'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'rrp.plan@1') {
        // The plan name, the levels and a response (warnings while drafting, errors in a review), too few or repeated levels, an unknown kind, response or status and an assessment that is not a level (errors); a missing assessment, an accepted plan with no one named, actions with no owner, no trigger, an assessment that rises, a closed plan with no evidence, an id written twice and no plan are warnings (the checks are in rrp.ts). Nothing here accepts a risk, schedules a remedy, scores a risk or says that a plan is adequate.
        const found = computeRrp(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_rrp')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, id: x.id, response: x.response, owner: x.owner, trigger: x.trigger, actions: x.actions, before: x.before, after: x.after, accepted_by: x.accepted_by, evidence: x.evidence, status: x.status, note: x.note }; }), getPath(view.record, 'projection.options.rrp_plan'), getPath(view.record, 'projection.options.rrp_levels'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'pm.record@1') {
        // The title and a missing kind (warnings while drafting, errors in a review), an unknown kind, an unknown status and an address that matches no factor (errors); a factor with no action, an action with no factor or no owner, a done action with no evidence, a factor with no evidence, an event with no time, a title written twice and an empty record are warnings (the checks are in pm.ts). Nothing here infers a cause, names a root cause, assigns blame or says that a follow-up will prevent a recurrence.
        const found = computePm(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_pm')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, time: x.time, source: x.source, category: x.category, evidence: x.evidence, owner: x.owner, due: x.due, status: x.status, addresses: x.addresses, note: x.note }; }), getPath(view.record, 'projection.options.pm_title'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'req.board@1') {
        // The record name and the stages (warnings while drafting, errors in a review), too few or repeated stages, an unknown kind and a stage that is not one of the stages (errors); a missing stage, a provided item that matches no needs item, a request at the last stage with information outstanding or no evidence, a request with no owner, an id written twice and an empty record are warnings (the checks are in req.ts). A missing kind is accepted. Nothing here provisions, fulfils or decides anything, and nothing measures age or service levels.
        const found = computeReq(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_req')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, id: x.id, requester: x.requester, owner: x.owner, needs: x.needs, provided: x.provided, stage: x.stage, evidence: x.evidence, note: x.note }; }), getPath(view.record, 'projection.options.req_board'), getPath(view.record, 'projection.options.req_stages'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'mon.board@1') {
        // The snapshot name and the as-of moment (warnings while drafting, errors in a review), an unknown kind, a number that is not finite or a negative age, a mon_stale that is not above 0, warn and crit on the wrong sides of each other, a bad word that is not above or below, min not below max and an unknown severity (errors); a source with no value, an event whose source matches no source title, a source title written twice and an empty snapshot are warnings (the checks are in mon.ts). A missing kind is accepted as a source. Nothing here ingests, alerts or says that anything is healthy.
        const found = computeMon(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_mon')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, value: x.value, unit: x.unit, age: x.age, observed: x.observed, warn: x.warn, crit: x.crit, bad: x.bad, min: x.min, max: x.max, note: x.note, time: x.time, source: x.source, severity: x.severity }; }), getPath(view.record, 'projection.options.mon_board'), getPath(view.record, 'projection.options.mon_asof'), getPath(view.record, 'projection.options.mon_stale'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'chg.log@1') {
        // The log name (a warning while drafting, an error in a review), an unknown kind, status or outcome word and an approval record that does not parse or whose decision is not approved, rejected or deferred (errors); a met item that matches no criterion, a scheduled, implemented or closed change with no approved record or with a rejected record, an outcome on a change that has not been implemented, a closed change with no outcome, no plan, no affected objects, an id written twice and an empty log are warnings (the checks are in chg.ts). A missing kind is accepted. An approval is only a written record: nothing here approves, blocks or schedules a change.
        const found = computeChg(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_chg')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, id: x.id, type: x.type, affected: x.affected, plan: x.plan, criteria: x.criteria, met: x.met, approvals: x.approvals, status: x.status, outcome: x.outcome, result: x.result, note: x.note }; }), getPath(view.record, 'projection.options.chg_log'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'slr.review@1') {
        // The review name (a warning while drafting, an error in a review), an unknown kind, a value that is not a finite number, a goal that is not atleast or atmost, an observed written with good or total, only one of good and total, a good greater than total and a minimum not below the maximum are errors; a target with no goal or no observation, an objective with no window, an id written twice and an empty review are warnings (the checks are in slr.ts). A missing kind is accepted. Nothing here reads a contract, computes a penalty or says more than met or missed.
        const found = computeSlr(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_slr')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, id: x.id, service: x.service, window: x.window, measure: x.measure, unit: x.unit, target: x.target, goal: x.goal, observed: x.observed, good: x.good, total: x.total, min: x.min, max: x.max, note: x.note }; }), getPath(view.record, 'projection.options.slr_review'));
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'sup.record@1') {
        // The record name and the two party names (warnings while drafting, errors in a review), an unknown or missing kind, an unknown status or agreed word (errors); a party text that matches neither party, a handoff from a party to itself, a commitment text that matches no commitment, a disputed commitment confirmed by both, a delivered or accepted commitment with no evidence, an id written twice and an empty record are warnings (the checks are in sup.ts). Nothing here executes a contract, handles payments, qualifies or ranks a supplier or says that anything is late.
        const o = object(getPath(view.record, 'projection.options'));
        const found = computeSup(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_sup')); return { ...x, key: key(n), title: text(n.record.title) || text(n.record.name) }; }), { record: o.sup_record, buyer: o.sup_buyer, supplier: o.sup_supplier });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.problems)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'val.plan@1') {
        // The plan name and the intended use (warnings while drafting, errors in a review), an unknown or missing kind, an unknown result word and a stakeholder that no element has (errors); a scenario with no stakeholders or no criteria, a met item that matches no criterion, a passed scenario with a criterion not recorded as met or with no observation, a stakeholder named by no scenario, an id or a stakeholder title written twice and a plan with no scenario are warnings (the checks are in val.ts). Nothing here certifies fitness for use, decides that a scenario passed or judges how well the scenarios cover the intended use.
        const o = object(getPath(view.record, 'projection.options'));
        const found = computeVal(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_val')); return { ...x, key: key(n), title: text(n.record.title) || text(n.record.name) }; }), { plan: o.val_plan, use: o.val_use });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.problems)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'rbac.record@1') {
        // The record name and a kind that is missing (warnings while drafting, errors in a review), an unknown kind, an unknown action word and an effect that is not allow or deny (errors); a grant that names no role or no resource of the record, an inherits title that matches no role, a role that inherits from itself or in a cycle, an allow and a deny for the same role, resource and action, two roles or two resources with the same title, a role with no holders, none written with another action and a record with no role are warnings (the checks are in rbac.ts). Nothing here evaluates or enforces access, resolves an inheritance or judges how powerful a role is.
        const o = object(getPath(view.record, 'projection.options'));
        const found = computeRbac(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_rbac')); return { ...x, key: key(n), title: text(n.record.title) || text(n.record.name) }; }), { record: o.rbac_record, scope: o.rbac_scope });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.problems)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'runlin.record@1') {
        // The record name and a kind that is missing (warnings while drafting, errors in a review), an unknown kind, an unknown run state and an unknown event type (errors); a run that names no job or whose job matches none, an input or output that matches no dataset, an event that names no run or whose run matches none, a state that disagrees with the events, a dataset named by no run, a run with no inputs and outputs, two jobs, datasets or runs with the same title and a record with no job are warnings (the checks are in runlin.ts).
        const o = object(getPath(view.record, 'projection.options'));
        const found = computeRunlin(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_runlin')); return { ...x, key: key(n), title: text(n.record.title) || text(n.record.name) }; }), { record: o.runlin_record, namespace: o.runlin_namespace });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.problems)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'prov.record@1') {
        // The record name and a kind that is missing (warnings while drafting, errors in a review), an unknown kind and an unknown relation type (errors); a missing type, a relation end that matches no element, ends of the wrong kinds, a relation from an element to itself, a derivation cycle, a duplicate title or relation, an element named by no relation and a record with no element are warnings (the checks are in prov.ts). Nothing here checks that anything happened or that the provenance is true.
        const o = object(getPath(view.record, 'projection.options'));
        const found = computeProv(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_prov')); return { ...x, key: key(n), title: text(n.record.title) || text(n.record.name) }; }), { record: o.prov_record });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.problems)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'term.glossary@1') {
        // The glossary name and a kind that is missing (warnings while drafting, errors in a review), an unknown kind and an unknown status (errors); a link that matches no term, a link to the term itself, a cycle among the broader and narrower links or a term that is both broader and narrower of another, a deprecated term with no replacement or a replacement on a term that is not deprecated, a term with no definition, a duplicate label or a label that is another term's alias, an alias written twice and a glossary with no term are warnings (the checks are in term.ts). Nothing here decides what a word means or judges a definition.
        const o = object(getPath(view.record, 'projection.options'));
        const found = computeTerm(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_term')); return { ...x, key: key(n), title: text(n.record.title) || text(n.record.name) }; }), { record: o.term_record });
        const targets = new Map(nodes.map(n => [key(n), n.ref]));
        for (const f of found.problems)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'cte.map@1') {
        // The map name (a warning while drafting, an error in a review), an unknown kind or review word, a mapping that does not go from a control to an evidence item or joins an element to itself (errors); a control with no evidence, an evidence item mapped to no control, a reviewed control with no evidence, an id or a mapping written twice and a map with no control are warnings (the checks are in cte.ts). Nothing here certifies compliance, judges evidence or says that two controls are equivalent.
        const mine = links.filter(l => role(l.item) === 'sysml.trace');
        const found = computeCte(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_cte')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, id: x.id, version: x.version, scope: x.scope, owner: x.owner, review: x.review, date: x.date, source: x.source, note: x.note }; }), mine.map(l => ({ key: key(l.item), from: key(l.from), to: key(l.to), coverage: object(meta(l.item, 'x_cte')).coverage })), getPath(view.record, 'projection.options.cte_map'), new Set(nodes.map(n => key(n))));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'smap.map@1') {
        // The kind of a perspective and of an objective (an unknown one is an error, a missing one a warning while drafting and an error in a review), an objective inside a perspective, no hypothesis from an objective to itself (errors); a hypothesis written twice, a perspective with no objective and an objective with no hypothesis are warnings; a hypothesis with no text is a warning while drafting and an error in a review (the checks are in smap.ts). Nothing here judges whether a hypothesis is true.
        const objects = nodes.filter(n => role(n) === 'object'), byKey = new Map(objects.map(n => [key(n), n]));
        const bands = nodes.filter(n => role(n) === 'container');
        const mine = links.filter(l => role(l.item) === 'sysml.trace' && byKey.has(key(l.from)) && byKey.has(key(l.to)));
        const found = computeSmap(bands.map(c => ({ key: key(c), title: text(c.record.title) || text(c.record.name), kind: object(meta(c, 'x_smap')).kind, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) })), objects.map(n => { const x = object(meta(n, 'x_smap')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, owner: x.owner, note: x.note }; }), mine.map(l => { const x = object(meta(l.item, 'x_smap')); return { key: key(l.item), from: key(l.from), to: key(l.to), hypothesis: x.hypothesis, strength: x.strength }; }));
        const targets = new Map([...nodes.map(n => [key(n), n.ref]), ...mine.map(l => [key(l.item), l.item.ref])]);
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? targets.get(f.key) : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'ost.tree@1') {
        // The kind (an unknown one is an error, a missing one a warning while drafting and an error in a review), exactly one outcome (a warning while drafting, an error in a review), the right kind of parent and no cycle (errors); evidence, source, status, an assumption with no test and a node with no parent are warnings (the checks are in ost.ts). Nothing here scores or ranks an opportunity or judges a test result.
        const nodesOf = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodesOf.map(n => [key(n), n]));
        const found = computeOst(nodesOf.map(n => { const x = object(meta(n, 'x_ost')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, owner: x.owner, source: x.source, evidence: x.evidence, status: x.status, result: x.result }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'impact.map@1') {
        // The kind (an unknown one is an error, a missing one a warning while drafting and an error in a review), exactly one goal (a warning while drafting, an error in a review), the right kind of parent and no cycle (errors); status, measure, evidence, an actor or impact with nothing under it and a node with no parent are warnings (the checks are in impact.ts). Nothing here scores anything or counts a deliverable as a realised impact.
        const nodesOf = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodesOf.map(n => [key(n), n]));
        const found = computeImpact(nodesOf.map(n => { const x = object(meta(n, 'x_impact')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, owner: x.owner, measure: x.measure, status: x.status, evidence: x.evidence }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'exp.record@1') {
        // The kind (an unknown one is an error, a missing one a warning while drafting and an error in a review), the right kind of parent and no cycle (errors); a decision word other than accept, reject or inconclusive is an error; the other checks are warnings (the checks are in exp.ts). Nothing here decides a hypothesis or says whether a criterion was met.
        const nodesOf = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodesOf.map(n => [key(n), n]));
        const found = computeExp(nodesOf.map(n => { const x = object(meta(n, 'x_exp')); return { key: key(n), title: text(n.record.title) || text(n.record.name), kind: x.kind, note: x.note, owner: x.owner, decision: x.decision, reason: x.reason, status: x.status, method: x.method, date: x.date, source: x.source }; }), links.filter(l => role(l.item) === 'assoc' && byKey.has(key(l.from)) && byKey.has(key(l.to))).map(l => ({ from: key(l.from), to: key(l.to) })));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.error || (f.incomplete && review) ? 'error' : 'warning');
    }
    if (profileId === 'dmaic.project@1') {
        // Five phases, each named once (a missing name is a warning while drafting, an error in a review); a phase has entries; baseline and target are numbers; a passed gate does not follow an open one and has something to review (the placing is in dmaic.ts).
        const entries = nodes.filter(n => role(n) === 'object'), byKey = new Map(nodes.map(n => [key(n), n]));
        const containers = nodes.filter(n => role(n) === 'container').map(c => { const x = object(meta(c, 'x_dmaic')); return { key: key(c), title: text(c.record.title) || text(c.record.name), phase: x.phase, gate: x.gate, gateNote: x.gate_note, members: (Array.isArray(c.record.members) ? c.record.members : []).map(m => { const member = object(m); return (text(member.file) || c.file) + '\0' + text(member.id); }) }; });
        const found = computeDmaic(containers, entries.map(n => { const x = object(meta(n, 'x_dmaic')); return { key: key(n), title: text(n.record.title) || text(n.record.name), note: x.note, kind: x.kind, baseline: x.baseline, target: x.target, unit: x.unit }; }));
        for (const f of found.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, (f.code === 'SBN-DMAIC-PHASE' && !(f.incomplete && !review)) || f.code === 'SBN-DMAIC-NUMBER' ? 'error' : 'warning');
    }
    if (profileId === 'kanban.board@1') {
        // A card is in one column; a column holds no more cards than its WIP limit; a card in no column is listed under the board.
        const owner = new Map(), held = new Map();
        for (const column of nodes.filter(n => role(n) === 'container')) {
            for (const m of Array.isArray(column.record.members) ? column.record.members : []) {
                const member = object(m), k = (text(member.file) || column.file) + '\0' + text(member.id), first = owner.get(k);
                if (first && first !== column)
                    issue('SBN-KANBAN-COLUMN', 'A card can be in only one column', column.ref);
                else if (!first) {
                    owner.set(k, column);
                    held.set(key(column), (held.get(key(column)) ?? 0) + 1);
                }
            }
            const wip = object(meta(column, 'x_kanban')).wip, cards = held.get(key(column)) ?? 0;
            if (typeof wip === 'number' && cards > wip)
                issue('SBN-KANBAN-WIP', `Column holds ${cards} cards but its limit is ${wip}`, column.ref, 'warning');
        }
        for (const n of nodes.filter(n => role(n) === 'object'))
            if (!owner.has(key(n)))
                issue('SBN-KANBAN-NOCOLUMN', 'This card is in no column; it is listed under the board', n.ref, 'warning');
    }
    if (profileId === 'flow.metrics@1') {
        // The cutoff is declared (an error in a review, a warning while drafting, so that an empty view can still be edited); dates are real and consistent; an item with a date after the cutoff is ignored (the figures are in flow-metrics.ts).
        const byKey = new Map(nodes.map(n => [key(n), n]));
        const flow = computeFlow(nodes.filter(n => role(n) === 'object').map(n => { const x = object(meta(n, 'x_flow')); return { key: key(n), title: text(n.record.title), arrived: x.arrived, started: x.started, finished: x.finished, class: x.class }; }), getPath(view.record, 'projection.options.cutoff'), getPath(view.record, 'projection.options.window_start'));
        for (const f of flow.issues)
            issue(f.code, f.message, (f.key ? byKey.get(f.key)?.ref : undefined) ?? view.ref, f.code === 'SBN-FLOW-AFTERCUTOFF' || (f.code === 'SBN-FLOW-CUTOFF' && !review) ? 'warning' : 'error');
    }
    if (profileId === 'packet.layout@1')
        for (const n of nodes.filter(n => role(n) === 'record')) {
            // Fields come from the record's data table: field (name), bits (width), optional start and variable.
            const data = object(n.record.data), columns = (Array.isArray(data.columns) ? data.columns : []).map(c => text(object(c).id)), rows = Array.isArray(data.rows) ? data.rows : [];
            const bitsAt = columns.indexOf('bits'), startAt = columns.indexOf('start'), nameAt = Math.max(0, columns.indexOf('field'));
            // A record with no fields yet is an empty packet (drawn as its ruler), as when it is first created.
            if (!rows.length)
                continue;
            if (bitsAt < 0) {
                issue('SBN-PACKET-WIDTH', 'A packet record with fields needs an integer bits column in its data table', n.ref);
                continue;
            }
            let next = 0;
            const used = [];
            for (const row of rows) {
                const cells = Array.isArray(row) ? row : [], bits = cells[bitsAt], start = startAt >= 0 ? cells[startAt] : undefined, name = String(cells[nameAt] ?? '');
                if (typeof bits !== 'number' || !Number.isInteger(bits) || bits <= 0) {
                    issue('SBN-PACKET-WIDTH', `Packet field "${name}" needs a positive whole number of bits`, n.ref);
                    continue;
                }
                const from = typeof start === 'number' && Number.isInteger(start) && start >= 0 ? start : next;
                const clash = used.find(([a, b]) => from < b && a < from + bits);
                if (clash)
                    issue('SBN-PACKET-OVERLAP', `Packet field "${name}" overlaps "${clash[2]}"`, n.ref);
                else if (from > next)
                    issue('SBN-PACKET-GAP', `Bits ${next} to ${from - 1} before packet field "${name}" are not covered`, n.ref, 'warning');
                used.push([from, from + bits, name]);
                next = Math.max(next, from + bits);
            }
        }
    if (profileId === 'cynefin.domains@1')
        for (const n of nodes) {
            if (role(n) === 'note')
                continue;
            if (typeof object(meta(n, 'x_cynefin')).domain !== 'string')
                issue('SBN-CYNEFIN-DOMAIN', 'Cynefin item needs x_cynefin.domain (clear, complicated, complex, chaotic or confusion); it is listed under the canvas', n.ref, 'warning');
        }
    if (profileId === 'dimensional.star@1') {
        // Level connectors stay inside one dimension and must not loop; otherwise they are drawn as plain arrows.
        const levels = links.filter(l => role(l.item) === 'part'), next = new Map();
        for (const l of levels) {
            const a = resolve(l.ends[0]?.member, l.item), b = resolve(l.ends[1]?.member, l.item);
            if (!a || !b || key(l.from) !== key(l.to) || role(l.from) !== 'dimension')
                issue('SBN-DIM-LEVEL', 'A hierarchy level connector joins two fields of the same dimension', l.item.ref, 'warning');
            else
                next.set(key(a), [...(next.get(key(a)) ?? []), key(b)]);
        }
        const state = new Map(), loops = (k) => { if (state.get(k) === 1)
            return true; if (state.get(k) === 2)
            return false; state.set(k, 1); const found = (next.get(k) ?? []).some(loops); state.set(k, 2); return found; };
        if ([...next.keys()].some(loops))
            issue('SBN-DIM-LEVEL', 'Hierarchy levels form a cycle and cannot be drawn as a level tree');
    }
    if (profileId === 'uml.deployment@1' || profileId === 'c4.deployment@1')
        for (const region of regions) {
            if (region.scope !== undefined) {
                const scope = resolve(region.scope);
                if (!scope || !['uml.node', 'uml.device', 'uml.executionenv'].includes(role(scope)))
                    issue('SBN-DEPLOYMENT-SCOPE', 'Deployment regions must scope a node, device or execution environment');
            }
        }
    if (profileId.startsWith('c4.')) {
        for (const link of links)
            if (link.ends.some(end => end.member !== undefined))
                issue('SBN-C4-MEMBER', 'C4 relationships connect elements, not fields or ports', link.item.ref);
        if (['c4.container@1', 'c4.component@1'].includes(profileId)) {
            const scopeRole = profileId === 'c4.container@1' ? 'c4.system' : 'c4.container';
            const scoped = regions.filter(region => { const owner = resolve(region.scope); return owner && role(owner) === scopeRole; });
            if (review && scoped.length !== 1)
                incomplete('C4 subtype requires exactly one region scoped to its parent ' + scopeRole);
            if (scoped.length === 1) {
                const members = new Set(array(scoped[0].members).map(ref => resolve(ref)).filter((n) => !!n).map(key));
                const inside = profileId === 'c4.container@1' ? ['c4.container', 'c4.store', 'c4.queue'] : ['c4.component'];
                for (const n of nodes.filter(n => inside.includes(role(n))))
                    if (!members.has(key(n)))
                        issue('SBN-C4-SCOPE', 'Interior element must belong to the enclosing scope', n.ref);
            }
        }
    }
    if (profileId.startsWith('epc.')) {
        const flow = links.filter(l => /flow|next/.test(role(l.item)));
        for (const l of flow)
            if (role(l.from) === role(l.to) && ['epk.event', 'epk.function'].includes(role(l.from)))
                issue('SBN-EPC-ALTERNATION', 'Events and functions cannot connect directly to their own kind', l.item.ref);
        for (const n of nodes.filter(n => role(n) === 'epk.connector')) {
            if (!['and', 'or', 'xor'].includes(text(object(meta(n, 'x_epc')).operator)))
                incomplete('EPC connectors require and/or/xor operator', n.ref);
            if (profileId === 'epc.complete@1' && review && !(incoming(n, flow).length === 1 && outgoing(n, flow).length >= 2 || incoming(n, flow).length >= 2 && outgoing(n, flow).length === 1))
                issue('SBN-EPC-FAN', 'Connector must be a split or a join', n.ref);
        }
    }
    if (profileId.startsWith('bpmn.')) {
        const pool = (n) => { const region = regionOf(n); if (region) {
            let current = region;
            const seen = new Set();
            while (current.parent !== undefined && !seen.has(text(current.id))) {
                seen.add(text(current.id));
                const parent = regions.find(r => r.id === current.parent);
                if (!parent)
                    break;
                current = parent;
            }
            return text(current.id);
        } return text(object(meta(n, 'x_diagram')).owner) || text(object(meta(n, 'x_partition')).lane); };
        for (const l of links) {
            if (/message/.test(role(l.item)) && pool(l.from) && pool(l.from) === pool(l.to))
                issue('SBN-BPMN-MESSAGE-POOL', 'Message flow must cross pool boundaries', l.item.ref);
            if (['flow.next', 'uml.flow'].includes(role(l.item)) && pool(l.from) && pool(l.to) && pool(l.from) !== pool(l.to))
                issue('SBN-BPMN-SEQUENCE-POOL', 'Sequence flow cannot cross pool boundaries', l.item.ref);
        }
        for (const n of nodes) {
            if (/gateway/.test(role(n)) && meta(n, 'x_gateway') === undefined)
                incomplete('Gateway type must be explicit', n.ref);
            if (role(n) === 'flow.gateway' && profileId !== 'bpmn.basic@1') {
                const control = links.filter(link => ['flow.next', 'uml.flow'].includes(role(link.item))), ins = incoming(n, control).length, outs = outgoing(n, control).length, type = object(meta(n, 'x_gateway')).type;
                if (review && (!ins || !outs || ins + outs < 3))
                    incomplete('Gateway needs incoming/outgoing sequence flow and a split or join', n.ref);
                if (['event', 'event_exclusive'].includes(text(type)) && (ins > 1 || review && outs < 2))
                    issue('SBN-BPMN-GATEWAY', 'Event gateways require one incoming flow and at least two outgoing flows', n.ref);
            }
            const event = object(meta(n, 'x_event'));
            if (Object.keys(event).length) {
                const position = text(event.position) || (/start/.test(role(n)) ? 'start' : /end/.test(role(n)) ? 'end' : /boundary/.test(role(n)) ? 'boundary' : 'intermediate'); // BPMN allows error and compensation start events inside an event subprocess (the start sits in a region scoped to that subprocess).
                const owner = regionOwner(n), inEventSubprocess = !!owner && object(meta(owner, 'x_activity')).event_subprocess === true;
                if (position === 'start' && ['terminate', 'cancel', 'error', 'compensation'].includes(text(event.type)) && !(inEventSubprocess && ['error', 'compensation'].includes(text(event.type))) || position === 'end' && ['timer', 'conditional', 'link', 'parallel_multiple'].includes(text(event.type)))
                    issue('SBN-BPMN-TRIGGER', 'Event trigger is not legal at its position', n.ref);
                if (position === 'boundary') {
                    const target = selectedRef(event.on, n);
                    if (!target || !/process|activity|task/.test(role(target)))
                        issue('SBN-BPMN-BOUNDARY', 'Boundary event must attach to a selected activity', n.ref);
                }
            }
            if (/choreotask/.test(role(n))) {
                const bands = array(meta(n, 'x_bands'));
                if (review && (bands.length < 2 || bands.length > 6 || new Set(bands).size !== bands.length))
                    issue('SBN-BPMN-BANDS', 'Choreography requires 2..6 distinct participants', n.ref);
            }
        }
    }
    if (/^state\.|statemachine|^sdl\.process/.test(profileId)) {
        const initials = nodes.filter(n => /initial$|sdl.start$/.test(role(n))), terminals = nodes.filter(n => /final$|terminate$|stop$/.test(role(n)) || object(meta(n, 'x_state')).terminal === true);
        if (profileId === 'state.flat@1') {
            if (review && initials.length !== 1)
                issue('SBN-STATE-INITIAL', 'Flat state machine requires exactly one initial marker');
            if (review && !terminals.length)
                incomplete('Flat state machine requires a terminal state');
            for (const n of nodes)
                if (members(n).length)
                    issue('SBN-STATE-NESTING', 'Flat states do not contain members or regions', n.ref);
        }
        else {
            const regions = new Map();
            for (const n of initials) {
                const region = regionKey(n);
                regions.set(region, (regions.get(region) ?? 0) + 1);
            }
            if ([...regions.values()].some(n => n > 1))
                issue('SBN-STATE-REGION', 'Each region permits at most one initial marker');
        }
        for (const n of nodes) {
            const ins = incoming(n), outs = outgoing(n);
            if (initials.includes(n) && (ins.length || review && outs.length !== 1))
                issue('SBN-STATE-INITIAL-FLOW', 'Initial requires no incoming and one outgoing transition', n.ref);
            if (terminals.includes(n) && outs.length)
                issue('SBN-STATE-TERMINAL', 'Terminal state cannot have outgoing transitions', n.ref);
            if (/choice$/.test(role(n)) && review && outs.length < 2 || /junction$/.test(role(n)) && review && (!ins.length || !outs.length))
                issue('SBN-STATE-FAN', 'Pseudostate fan count is invalid', n.ref);
            if (/history|entrypoint|exitpoint|entry_point|exit_point/.test(role(n)) && !regionKey(n))
                incomplete('History and entry/exit points require a composite region', n.ref);
            const state = object(meta(n, 'x_state'));
            if (role(n) !== 'state.state' && ['entry', 'exit', 'do', 'internal'].some(name => state[name] !== undefined))
                issue('SBN-STATE-COMPARTMENT', 'State behavior compartments belong only to state.state', n.ref);
            const sub = state.submachine;
            if (sub !== undefined && (!resolve(sub, n) || resolve(sub, n) === n || role(resolve(sub, n)) !== 'state.state'))
                issue('SBN-STATE-SUBMACHINE', 'Submachine must reference a different state', n.ref);
        }
        if (profileId === 'state.flat@1' && review && initials.length && terminals.length) {
            const reachable = (origins, reverse) => { const seen = new Set(origins.map(key)), queue = [...origins]; for (let i = 0; i < queue.length; i++)
                for (const edge of reverse ? incoming(queue[i]) : outgoing(queue[i])) {
                    const next = reverse ? edge.from : edge.to;
                    if (!seen.has(key(next))) {
                        seen.add(key(next));
                        queue.push(next);
                    }
                } return seen; };
            const from = reachable(initials, false), to = reachable(terminals, true);
            for (const node of nodes)
                if (!from.has(key(node)) || !to.has(key(node)))
                    issue('SBN-STATE-REACHABILITY', 'Every state must be reachable and able to reach a terminal', node.ref);
        }
        if (profileId === 'state.flat@1') {
            const transitionGroups = new Map();
            for (const l of links) {
                const t = object(meta(l.item, 'x_transition'));
                if (initials.includes(l.from)) {
                    if (t.event || t.guard !== undefined || array(t.actions).length)
                        issue('SBN-STATE-INITIAL-EFFECT', 'Initial transition must be unconditional and action-free', l.item.ref);
                }
                else if (!text(t.event))
                    incomplete('Noninitial transition requires an event', l.item.ref);
                if (t.effect !== undefined || typeof t.guard === 'string')
                    issue('SBN-STATE-EXECUTABLE-TEXT', 'Flat state evaluation accepts typed guard data and referenced actions only', l.item.ref);
                for (const action of array(t.actions))
                    if (!resolve(action, l.item))
                        issue('SBN-STATE-ACTION', 'Flat transition actions must resolve as references', l.item.ref);
                if (t.guard !== undefined && typeof t.guard !== 'string') {
                    const domains = decisionDomains(view, records);
                    if (!domains.length)
                        incomplete('Typed transition guards require declared input domains', l.item.ref);
                    else {
                        const checked = analyzeDecision(domains, [{ id: l.item.ref.id, inputs: {}, guard: t.guard, outputs: { state: l.to.ref.id } }], { hitPolicy: 'first', coverage: 'none' });
                        if (checked.outcome === 'invalid')
                            issue('SBN-STATE-GUARD', checked.errors.join('; '), l.item.ref);
                    }
                }
                const group = key(l.from) + ':' + text(t.event);
                transitionGroups.set(group, [...transitionGroups.get(group) ?? [], l]);
            }
            for (const group of transitionGroups.values())
                if (group.length > 1) {
                    const domains = decisionDomains(view, records);
                    const rules = group.map(l => ({ id: l.item.ref.id, inputs: {}, guard: object(meta(l.item, 'x_transition')).guard, outputs: { state: l.to.ref.id } }));
                    const analysis = analyzeDecision(domains, rules, { hitPolicy: 'unique', coverage: 'none', budget: finite(getPath(view.record, 'projection.options.analysis_budget')) ? getPath(view.record, 'projection.options.analysis_budget') : 4096 });
                    if (analysis.outcome === 'budget_exceeded')
                        issue('SBN-ANALYSIS-BUDGET', 'Transition disjointness exceeded its bounded analysis budget', view.ref, 'warning');
                    else if (analysis.outcome === 'invalid')
                        issue('SBN-STATE-AMBIGUITY', 'Same-state/event alternatives are not provably disjoint', view.ref);
                }
        }
        if (profileId === 'sdl.process@1') {
            if (review && nodes.filter(n => role(n) === 'state.initial').length !== 1)
                issue('SBN-SDL-START', 'SDL process requires exactly one start');
            for (const n of nodes) {
                if (/^sdl\.(input|output|task|save|create|set|reset)$/.test(role(n)) && review && !outgoing(n).length)
                    incomplete('SDL process step needs an outgoing transition', n.ref);
                const timer = object(meta(n, 'x_sdl')).timer;
                if (timer !== undefined && role(resolve(timer, n) ?? n) !== 'sdl.timer')
                    issue('SBN-SDL-TIMER', 'Timer reference must resolve to sdl.timer', n.ref);
            }
        }
    }
    if (profileId.startsWith('uml.object'))
        for (const n of nodes.filter(n => role(n) === 'object' || meta(n, 'x_instance') !== undefined)) {
            const instance = object(meta(n, 'x_instance')), classifier = resolve(instance.classifier, n);
            if (!classifier) {
                incomplete('Instance must name a classifier', n.ref);
                continue;
            }
            const fields = members(classifier);
            for (const [name, value] of Object.entries(object(instance.slots))) {
                const field = fields.find(f => f.record.name === name);
                if (fields.length && !field)
                    issue('SBN-INSTANCE-SLOT', 'Slot does not belong to its declared classifier: ' + name, n.ref);
                if (field && profileId.endsWith('@2')) {
                    const type = text(getPath(field.record, 'content.datatype'));
                    if (/^(int|integer|number|float|double|real)/i.test(type) && !finite(value) || /^(bool)/i.test(type) && typeof value !== 'boolean')
                        issue('SBN-INSTANCE-TYPE', 'Slot value does not match the declared bounded datatype', n.ref);
                }
            }
        }
    if (/communication|c4.dynamic/.test(profileId)) {
        const numbers = [];
        for (const edge of edges) {
            const number = text(object(meta(edge, 'x_message')).seq);
            if (!/^\d+(?:\.\d+)*(?:[a-z])?$/.test(number))
                incomplete('Communication message requires explicit dotted sequence numbering', edge.ref);
            else
                numbers.push(number);
            if (object(meta(edge, 'x_message')).sort === 'reply' && number && !edges.some(request => request !== edge && object(meta(request, 'x_message')).sort !== 'reply' && number.startsWith(text(object(meta(request, 'x_message')).seq) + '.')))
                issue('SBN-MESSAGE-REPLY', 'Reply numbering must be dotted beneath an existing request number', edge.ref);
        }
        unique(numbers, 'SBN-MESSAGE-SEQUENCE', 'Communication sequence numbers must be unique');
    }
    if (profile.projection === 'sequence' || profile.projection === 'timing' || /communication|c4.dynamic/.test(profileId)) {
        for (const l of links) {
            if (!selected.has(key(l.from)) || !selected.has(key(l.to)) || l.ends.some(e => e.member !== undefined))
                issue('SBN-INTERACTION-ENDPOINT', 'Interaction endpoints must be selected participants', l.item.ref);
            const message = object(meta(l.item, 'x_message'));
            if (message.sort === 'lost' && message.gate !== 'target' || message.sort === 'found' && message.gate !== 'source')
                issue('SBN-MESSAGE-GATE', 'Lost/found messages require their respective target/source gate', l.item.ref);
        }
        for (const n of nodes) {
            if (profile.projection === 'sequence' && !incoming(n).length && !outgoing(n).length)
                issue('SBN-SEQUENCE-UNUSED', 'Selected lifeline has no messages', n.ref, 'warning');
            if (profile.projection === 'timing') {
                const states = array(meta(n, 'x_states'));
                let last = -Infinity;
                if (!states.length)
                    incomplete('Timing participants require state entries', n.ref);
                for (const state of states) {
                    const entry = object(state), at = Array.isArray(state) ? state[0] : entry.at ?? entry.time;
                    if (!finite(at) || at <= last || !(Array.isArray(state) ? typeof state[1] === 'string' : typeof (entry.state ?? entry.value) === 'string'))
                        issue('SBN-TIMING-ORDER', 'Timing states require named states and strictly increasing numeric times', n.ref);
                    else
                        last = at;
                }
            }
            for (const activation of array(meta(n, 'x_activation'))) {
                const a = resolve(object(activation).from, n), b = resolve(object(activation).to, n);
                if (!a || !b || !edges.includes(a) || !edges.includes(b) || edges.indexOf(a) > edges.indexOf(b))
                    issue('SBN-SEQUENCE-ACTIVATION', 'Activation anchors must resolve in message order', n.ref);
            }
            for (const invariant of array(meta(n, 'x_invariant')))
                if (!edges.includes(resolve(object(invariant).after, n)))
                    issue('SBN-SEQUENCE-INVARIANT', 'Invariant anchor must resolve to a selected message', n.ref);
        }
        const fragments = (value, owner, depth = 0) => { if (value === undefined)
            return; if (depth > 16) {
            issue('SBN-FRAGMENT-DEPTH', 'Fragment nesting exceeds 16', owner.ref);
            return;
        } const fragment = object(value), used = new Set(); for (const operand of array(fragment.operands)) {
            for (const ref of array(object(operand).messages)) {
                const message = resolve(ref, owner);
                if (!message || !edges.includes(message))
                    issue('SBN-FRAGMENT-MESSAGE', 'Fragment message must resolve to selected interaction', owner.ref);
                else if (used.has(key(message)))
                    issue('SBN-FRAGMENT-OVERLAP', 'Message cannot belong to overlapping sibling operands', owner.ref);
                else
                    used.add(key(message));
            }
            for (const child of array(object(operand).fragments))
                fragments(child, owner, depth + 1);
        } };
        for (const edge of edges)
            fragments(meta(edge, 'x_fragment'), edge);
    }
    if (profileId.startsWith('cmmn.')) {
        if (profileId === 'cmmn.complete@1' && review && nodes.filter(n => role(n) === 'cmmn.caseplan').length !== 1)
            issue('SBN-CMMN-CASEPLAN', 'Completed CMMN view requires exactly one case plan');
        for (const n of nodes.filter(n => role(n) === 'cmmn.sentry')) {
            const sentry = object(meta(n, 'x_sentry'));
            if (!['entry', 'exit'].includes(text(sentry.on)))
                incomplete('Sentry must declare entry or exit', n.ref);
            if ((!regionOwner(n) || role(regionOwner(n)) !== 'cmmn.stage'))
                incomplete('Sentry must belong to a stage', n.ref);
            for (const p of ['attach', 'on_part'])
                if (sentry[p] !== undefined && !selectedRef(sentry[p], n))
                    issue('SBN-CMMN-SENTRY', 'Sentry references must resolve in the selected case', n.ref);
        }
    }
    if (profileId.startsWith('sysml.')) {
        for (const n of nodes)
            for (const member of members(n))
                if (role(member) === 'core::Port' && meta(member, 'x_pin') === undefined && !(profileId.endsWith('@2') ? /^sysml\.(block|interfaceblock|constraint|valuetype|flowspec)$/.test(role(n)) : role(n) === 'sysml.block'))
                    issue('SBN-SYSML-PORT-OWNER', 'Port owner is not admitted by this SysML version', member.ref);
        if (profileId.startsWith('sysml.parametric'))
            for (const n of nodes.filter(n => role(n) === 'sysml.constraint')) {
                const bindings = links.filter(l => l.from === n || l.to === n);
                if (profileId.endsWith('@1') && bindings.length > 2)
                    issue('SBN-PARAMETRIC-BINDINGS', 'Version-1 constraints admit exactly two incident bindings', n.ref);
                else if (profileId.endsWith('@1') ? bindings.length < 2 : bindings.length < 1)
                    incomplete('Constraint has the wrong binding count for this profile version', n.ref);
            }
    }
    if (profileId === 'archimate.basic@1') {
        const layer = (n) => /business/.test(role(n)) ? 2 : /application/.test(role(n)) ? 1 : /technology/.test(role(n)) ? 0 : -1;
        for (const l of links)
            if (layer(l.from) > layer(l.to))
                issue('SBN-ARCHIMATE-LAYER', 'Only same-layer or upward serving relations are supported', l.item.ref);
    }
    if (profileId === 'pert.cpm@1') {
        try {
            if (review || nodes.every(n => finite(meta(n, 'x_estimate'))))
                calculateCriticalPath(nodes.map(n => ({ id: key(n), duration: meta(n, 'x_estimate') })), links.map(l => ({ id: key(l.item), from: key(l.from), to: key(l.to) })));
        }
        catch (error) {
            issue('SBN-CPM', error instanceof Error ? error.message : String(error));
        }
    }
    if (profileId === 'fault.tree@1' || profileId === 'event.tree@1') {
        cycle(links, 'SBN-GATE-CYCLE');
        for (const n of nodes.filter(n => /gate$/.test(role(n))))
            if (review && (!['and', 'or'].includes(text(object(meta(n, 'x_gate')).type)) || incoming(n).length < 2))
                incomplete('Gate needs an and/or type and at least two inputs', n.ref);
    }
    if (profileId.startsWith('network.')) {
        for (const l of links.filter(l => /attach/.test(role(l.item))))
            if (!/bus$/.test(role(l.to)) && !/bus$/.test(role(l.from)) && l.ends.every(e => e.member === undefined))
                issue('SBN-NETWORK-ATTACHMENT', 'Attachment requires a bus or declared port', l.item.ref);
        const slots = new Map();
        for (const n of nodes) {
            const rack = object(meta(n, 'x_rack'));
            if (rack.unit !== undefined && (profileId === 'network.rack@1' || regionOwner(n))) {
                const owner = regionOwner(n), max = owner && object(meta(owner, 'x_rack')).units;
                if (!owner || !finite(max) || !finite(rack.unit) || rack.unit > max)
                    issue('SBN-RACK-SLOT', 'Rack slot must be inside its declared rack', n.ref);
                else {
                    const used = slots.get(key(owner)) ?? new Set();
                    if (used.has(rack.unit))
                        issue('SBN-RACK-DUPLICATE', 'Rack slots must be unique', n.ref);
                    used.add(rack.unit);
                    slots.set(key(owner), used);
                }
            }
        }
    }
    if (profileId === 'wireframe.ui@1' || profileId === 'wireframe.ui@2' || profileId === 'wireframe.flow@1')
        for (const n of nodes.filter(n => role(n) !== 'ui.frame' && role(n) !== 'ui.region'))
            if ((!regionOwner(n) || role(regionOwner(n)) !== 'ui.frame'))
                issue('SBN-UI-FRAME', 'Control is not assigned to a UI frame', n.ref, 'warning');
    if (profileId === 'wireframe.ui@2' || profileId === 'wireframe.flow@1')
        for (const n of nodes.filter(n => role(n) === 'ui.region'))
            issue('SBN-UI-REGION', 'An image region is drawn inside the image that lists it as a member; list it in the image\'s members instead of placing it in the view', n.ref, 'warning');
    if (profileId === 'idef0.basic@1') {
        unique(nodes.map(n => text(object(meta(n, 'x_idef0')).node)), 'SBN-IDEF0-NUMBER', 'IDEF0 node codes must be unique');
        for (const n of nodes)
            for (const member of members(n)) {
                const icom = text(object(meta(member, 'x_icom')).type), rawSide = getPath(member.record, 'content.side') ?? getPath(member.record, 'properties.side'), side = { west: 'left', east: 'right', north: 'top', south: 'bottom' }[String(rawSide)] ?? rawSide;
                if (icom && side !== undefined && side !== { input: 'left', control: 'top', output: 'right', mechanism: 'bottom' }[icom])
                    issue('SBN-IDEF0-SIDE', 'ICOM pin type does not match its declared side', member.ref);
            }
    }
    if (profileId === 'petri.basic@1')
        for (const l of links)
            if (role(l.from) === role(l.to))
                issue('SBN-PETRI-BIPARTITE', 'Petri arcs must connect a place and transition', l.item.ref);
    if (profileId === 'orm.basic@1') {
        for (const n of nodes.filter(n => role(n) === 'orm.facttype'))
            if (!members(n).some(member => role(member) === 'field'))
                incomplete('Fact type requires at least one role field', n.ref);
        for (const link of links.filter(link => role(link.item) === 'orm.plays')) {
            const field = resolve(link.ends[0]?.member, link.item);
            if (!field)
                incomplete('ORM role-player relation requires a fact role field endpoint', link.item.ref);
            else if (role(field) !== 'field' || !members(link.from).includes(field) || link.ends[1]?.member !== undefined)
                issue('SBN-ORM-ROLE-ENDPOINT', 'ORM player links run from a fact role field to an entity/value player', link.item.ref);
        }
    }
    if (profileId === 'fbd.basic@1')
        for (const l of links) {
            const a = resolve(l.ends[0]?.member, l.item), b = resolve(l.ends[1]?.member, l.item);
            if (!a || !b)
                incomplete('Function block wires require pin endpoints', l.item.ref);
            else {
                const type = (n) => text(getPath(n.record, 'metadata.x_fbd.type'));
                for (const pin of [a, b])
                    if (getPath(pin.record, 'metadata.x_fbd.negated') === true && type(pin) !== 'BOOL')
                        issue('SBN-FBD-NEGATION', 'Only BOOL pins can be negated', pin.ref);
                if (type(a) !== type(b) || !['BOOL', 'INT', 'DINT', 'REAL', 'TIME', 'STRING', 'WORD'].includes(type(a)))
                    issue('SBN-FBD-TYPE', 'Wire pin datatypes must match the supported FBD types', l.item.ref);
            }
        }
    if (profileId === 'ladder.basic@1') {
        const layout = getPath(view.record, 'layout.algorithm');
        if (layout !== undefined && layout !== 'ladder')
            issue('SBN-LADDER-LAYOUT', 'Ladder diagrams require ladder layout');
        const rungs = new Map();
        for (const n of nodes) {
            const rung = regionKey(n);
            rungs.set(rung, [...rungs.get(rung) ?? [], n]);
        }
        for (const rung of rungs.values())
            if (review && rung.filter(n => role(n) === 'ladder.coil').length !== 1)
                issue('SBN-LADDER-COIL', 'Each rung requires exactly one output coil');
        for (const l of links)
            if (/series/.test(role(l.item)) && regionKey(l.from) !== regionKey(l.to))
                issue('SBN-LADDER-RUNG', 'Series links must stay in one rung', l.item.ref);
    }
    if (profileId === 'state.flat@1' && array(getPath(view.record, 'projection.options.traces')).length) {
        const traceResult = object(flatTraceAnalysis(view, records));
        if (traceResult.outcome === 'budget_exceeded')
            issue('SBN-ANALYSIS-BUDGET', 'Flat trace evaluation exceeded its work budget', view.ref, 'warning');
        else if (traceResult.outcome === 'incomplete')
            incomplete('Trace requires a declared expected final state');
        else if (traceResult.outcome !== 'valid')
            issue('SBN-STATE-TRACE', 'Declared trace failed input, transition or expected final-state validation');
    }
    else if (profileId !== 'state.flat@1' && array(getPath(view.record, 'projection.options.traces')).length)
        issue('SBN-STATE-TRACE-PROFILE', 'Trace evaluation is available only for state.flat@1');
    if (profileId === 'decision.rules@1') {
        const rules = decisionRules(view, records);
        for (const message of decisionOutputErrors(view, records, rules))
            issue('SBN-DECISION-OUTPUTS', message);
        const options = object(getPath(view.record, 'projection.options')), domains = decisionDomains(view, records);
        if (review || domains.length) {
            const analysis = analyzeDecision(domains, rules, { hitPolicy: text(options.hit_policy) || 'unique', coverage: text(options.coverage) || 'report', budget: finite(options.analysis_budget) ? options.analysis_budget : 4096 });
            if (analysis.outcome === 'budget_exceeded')
                issue('SBN-ANALYSIS-BUDGET', 'Decision proof exceeded its analysis budget', view.ref, 'warning');
            else if (analysis.outcome === 'invalid')
                issue('SBN-DECISION-RULES', analysis.errors.join('; ') || 'Decision overlap or coverage obligation failed');
            else if (analysis.uncovered.length)
                issue('SBN-DECISION-GAPS', 'Decision table has uncovered input cells', view.ref, 'warning');
        }
    }
    result.push(...projectionDiagnostics(view, records, review));
    return result;
}
export function decisionDomains(view, records) {
    const { resolve } = profileSelection(view, records);
    return array(getPath(view.record, 'projection.options.inputs')).flatMap((ref, index) => {
        const target = resolve(ref), raw = target && getPath(target.record, 'content.allowed_values');
        const name = typeof ref === 'string' ? ref : target ? text(target.record.name) || target.ref.id : '';
        if (!name || raw === undefined)
            return [{ name: name || 'input' + index, type: 'enum', values: [] }];
        if (Array.isArray(raw))
            return [{ name, type: 'enum', values: raw }];
        const d = object(raw);
        if (!['enum', 'boolean', 'number'].includes(text(d.type)))
            return [{ name, type: 'enum', values: [] }];
        return [{ name, type: d.type, ...(Array.isArray(d.values) ? { values: d.values } : {}), ...(finite(d.min) ? { min: d.min } : {}), ...(finite(d.max) ? { max: d.max } : {}), nullable: d.nullable === true, optional: d.optional === true }];
    });
}
export function decisionRules(view, records) {
    const { nodes } = profileSelection(view, records);
    if (getPath(view.record, 'projection.options.records') !== undefined)
        return projectionRows(view, records).map((row, index) => {
            const source = records.find(record => record.file === row.source.file && record.ref.id === row.source.id);
            const values = source?.owner === 'data' || source?.record.data !== undefined ? row.values : object(getPath(source?.record, 'metadata.x_rule'));
            return { id: row.source.file + '\0' + row.source.id + '#' + index, inputs: object(values.inputs), outputs: object(values.outputs) };
        });
    return nodes.filter(n => role(n) === 'rule.row').map(n => ({ id: key(n), inputs: object(object(meta(n, 'x_rule')).inputs), outputs: object(object(meta(n, 'x_rule')).outputs) }));
}
export function decisionOutputErrors(view, records, rules) {
    const declared = getPath(view.record, 'projection.options.outputs');
    if (declared === undefined)
        return [];
    const { resolve } = profileSelection(view, records), names = array(declared).map(reference => typeof reference === 'string' ? reference : text(resolve(reference)?.record.name) || resolve(reference)?.ref.id || '');
    if (!names.length || names.length > 20 || names.some(name => !name) || new Set(names).size !== names.length)
        return ['Output declarations require 1..20 unique names or resolved references'];
    return rules.some(rule => Object.keys(rule.outputs).length !== names.length || names.some(name => !Object.hasOwn(rule.outputs, name))) ? ['Every rule must supply exactly the declared output keys'] : [];
}
//# sourceMappingURL=semantic.js.map