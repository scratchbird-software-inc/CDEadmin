import { str, pathValue, records } from './model.js';
import { layoutNative, decorateEdge, planRoutes, routingScore, graphAdornments, inlineInteractions, resolvedText, provisionalNodes } from './graph-common.js';
import { mindmapEdges } from './mindmap.js';
import { prepareRelationPresentation } from './relation-presentation.js';
/** Native DDN uses the common geometry engine without importing foreign methods. */
export function projectNativeGraph(snapshot, view, entries, options = {}, fallback, supportsFallback) {
    const profile = str(view.record.profile), diagnostics = [], unavailable = [], frame = options.bounds ?? { x: 0, y: 0, width: 960, height: 680 }, all = records(snapshot);
    entries = prepareRelationPresentation(entries, all, options.viewProperties ?? view.record);
    const pending = provisionalNodes(entries, all);
    if (pending.length) {
        const waiting = new Set(pending);
        const result = projectNativeGraph(snapshot, view, entries.filter(entry => !waiting.has(entry)), options, fallback, supportsFallback);
        return { ...result, entries: [...result.entries, ...resolvedText(pending, profile)] };
    }
    const originalNodes = entries.filter(e => e.definition.record.category !== 'relation'), originalEdges = entries.filter(e => e.definition.record.category === 'relation');
    const nodes = layoutNative(originalNodes, originalEdges, all, view, frame, options.viewProperties);
    const reservedLabels = [], labelObstacles = [{ x: frame.x, y: frame.y, width: frame.width, height: 45 }, ...nodes.flatMap(node => node.definition.record.role === 'uml.subject' ? [] : [node.item.bounds])];
    const priorRoutes = [];
    const projectedEdges = profile === 'mindmap.basic@1' ? mindmapEdges(originalEdges, nodes, all, frame, options.viewProperties ?? view.record, diagnostics, unavailable) : (() => {
        // Connector router, with its safety net: keep its drawing only when it scores no worse than before.
        const plan = planRoutes(originalEdges, nodes, all, profile, options.viewProperties ?? view.record), crossings = str(pathValue(options.viewProperties ?? view.record, 'layout.crossings'), 'gap');
        const draw = (use) => { const labels = [...reservedLabels], routes = []; return { edges: originalEdges.map(edge => decorateEdge(edge, nodes, all, profile, frame, labelObstacles, labels, routes, crossings, options.viewProperties, undefined, use ? plan.get(edge) : undefined, use ? [...plan.entries()].filter(([other]) => other !== edge).map(([, route]) => route) : undefined)), labels, routes }; };
        const before = draw(false);
        if (!plan.size) {
            reservedLabels.push(...before.labels.slice(reservedLabels.length));
            return before.edges;
        }
        const after = draw(true), chosen = routingScore(after.edges, nodes) <= routingScore(before.edges, nodes) ? after : before;
        reservedLabels.push(...chosen.labels.slice(reservedLabels.length));
        priorRoutes.push(...chosen.routes);
        return chosen.edges;
    })();
    const output = [...projectedEdges, ...nodes];
    return { entries: inlineInteractions(snapshot, view, resolvedText(graphAdornments(output, view, all, profile, options.viewProperties), profile), all, options, diagnostics, unavailable, fallback, supportsFallback), diagnostics, unavailable };
}
//# sourceMappingURL=graph-native.js.map