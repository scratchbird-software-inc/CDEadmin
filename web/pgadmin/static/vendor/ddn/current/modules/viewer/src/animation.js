export const highlightColor = '#f59e0b';
const defaultDuration = 1000;
const rec = (v) => v && typeof v === 'object' && !Array.isArray(v) ? v : {};
const list = (v) => Array.isArray(v) ? v : [];
const str = (v) => typeof v === 'string' ? v : '';
const key = (ref) => ref.file + '\0' + ref.id;
const refOf = (v, file) => { const r = rec(v); return typeof r.id === 'string' ? { file: str(r.file) || file, id: r.id } : undefined; };
/** Every animation in the workarea: DDNA animations, then each view's own trace. */
export function plansOf(snapshot) {
    const plans = [], files = list(rec(snapshot.normalized).files).map(rec);
    const relations = files.flatMap(file => list(rec(file.document).definitions).map(rec).filter(d => Array.isArray(d.endpoints)).map(d => ({ file: str(file.location), record: d })));
    const endsOf = (r) => list(r.record.endpoints).map(e => { const end = rec(e); return refOf(end.definition ?? end.target ?? e, r.file); });
    const ends = new Map();
    for (const r of relations) {
        const [a, b] = endsOf(r);
        if (a && b && typeof r.record.id === 'string')
            ends.set(key({ file: r.file, id: r.record.id }), [key(a), key(b)]);
    }
    for (const file of files) {
        const location = str(file.location), document = rec(file.document);
        for (const raw of list(document.animations)) {
            const animation = rec(raw), view = refOf(animation.view, location);
            if (!view)
                continue;
            const duration = typeof animation.duration === 'number' ? animation.duration : defaultDuration;
            plans.push({ name: str(animation.name), view, ends, steps: list(animation.steps).map(s => {
                    const step = rec(s);
                    const actions = list(step.actions).flatMap(a => { const action = rec(a), target = refOf(action.target, location); return target ? [{ effect: str(action.effect), target }] : []; });
                    return { ...(typeof step.caption === 'string' ? { caption: step.caption } : {}), duration: typeof step.duration === 'number' ? step.duration : duration, actions };
                }) });
        }
    }
    for (const file of files) {
        const location = str(file.location);
        for (const raw of list(rec(file.document).views)) {
            const view = rec(raw), trace = rec(view.animation), steps = list(trace.steps).map(s => refOf(s, location)).filter((r) => !!r);
            if (!steps.length || typeof view.id !== 'string')
                continue;
            const color = str(trace.marker_color) || undefined;
            plans.push({ name: str(trace.label) || str(view.title) || str(view.name) || view.id, view: { file: location, id: view.id }, ends, steps: steps.map((target, i) => {
                    const previous = steps[i - 1];
                    const connector = previous && relations.find(r => { const [a, b] = endsOf(r); return !!a && !!b && key(a) === key(previous) && key(b) === key(target); });
                    const actions = [{ effect: 'highlight', target }];
                    if (connector && typeof connector.record.id === 'string')
                        actions.push({ effect: 'flow', target: { file: connector.file, id: connector.record.id }, ...(color ? { color } : {}) });
                    return { duration: defaultDuration, actions };
                }) });
        }
    }
    return plans;
}
/** Which targets are hidden at `step` (1-based; 0 hides nothing). */
export function hiddenAt(plan, step) {
    const hidden = new Set();
    if (step <= 0)
        return hidden;
    const first = new Map();
    for (const s of plan.steps)
        for (const a of s.actions)
            if ((a.effect === 'show' || a.effect === 'hide') && !first.has(key(a.target)))
                first.set(key(a.target), a.effect);
    for (const [target, effect] of first)
        if (effect === 'show')
            hidden.add(target);
    for (const s of plan.steps.slice(0, step))
        for (const a of s.actions) {
            if (a.effect === 'show')
                hidden.delete(key(a.target));
            if (a.effect === 'hide')
                hidden.add(key(a.target));
        }
    return hidden;
}
const fade = (primitives, factor) => primitives.map(p => p.kind === 'text'
    ? { ...p, runs: p.runs.map(run => ({ ...run, style: { ...run.style, opacity: (typeof run.style.opacity === 'number' ? run.style.opacity : 1) * factor } })) }
    : 'paint' in p ? { ...p, paint: { ...p.paint, opacity: (typeof p.paint.opacity === 'number' ? p.paint.opacity : 1) * factor } } : p);
function flowing(primitives, color) {
    const route = primitives.findIndex(p => p.kind === 'path' && (p.paint.fill === 'none' || p.paint.fill === undefined));
    return primitives.map((p, i) => i === route && p.kind === 'path' ? { ...p, paint: { ...p.paint, 'ddn-motion': { kind: 'flow', marker: 'circle', size: 10, rate: 3, speed: 120, color, pulse: color } } } : p);
}
/** The scene drawn at `step` of `plan`. Items of other views are unchanged. */
export function applyStep(items, plan, step) {
    if (step <= 0 || step > plan.steps.length)
        return [...items];
    const view = key(plan.view), hidden = hiddenAt(plan, step), current = plan.steps[step - 1];
    const of = (effect) => new Map(current.actions.filter(a => a.effect === effect).map(a => [key(a.target), a]));
    const highlight = of('highlight'), dim = of('dim'), flow = of('flow');
    const out = [];
    for (const item of items) {
        const target = key(item.target), mine = !!item.view && key(item.view) === view && target !== view;
        if (!mine) {
            out.push(item);
            continue;
        }
        const [a, b] = plan.ends?.get(target) ?? [];
        if (hidden.has(target) || a !== undefined && hidden.has(a) || b !== undefined && hidden.has(b))
            continue;
        let primitives = item.primitives;
        if (dim.has(target))
            primitives = fade(primitives, 0.25);
        if (flow.has(target))
            primitives = flowing(primitives, flow.get(target).color ?? highlightColor);
        out.push(primitives === item.primitives ? item : { ...item, primitives });
        if (highlight.has(target)) {
            const b = item.bounds, pad = 6, bounds = { x: b.x - pad, y: b.y - pad, width: b.width + pad * 2, height: b.height + pad * 2 };
            out.push({ occurrence: 'ddna-highlight:' + item.occurrence, target: item.target, view: item.view, layer: 'overlay', bounds, transform: [1, 0, 0, 1, 0, 0],
                primitives: [{ kind: 'rect', bounds, paint: { fill: 'none', stroke: highlightColor, 'stroke-width': 4, rx: 10, ry: 10, 'ddn-decoration': 'attachment' } }],
                hitTargets: [], accessible: { role: 'presentation', label: 'Highlighted: ' + item.accessible.label }, evidence: item.evidence });
        }
    }
    return out;
}
//# sourceMappingURL=animation.js.map