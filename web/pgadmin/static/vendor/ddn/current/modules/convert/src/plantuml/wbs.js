// PlantUML WBS (work breakdown structure) diagram → DDN work breakdown tree (wbs.tree@1): analysis.task nodes joined by
// analysis.decomposes, parent to child. DDN lays the tree out top-down and calculates nothing from it.
import { Names, q, Writer } from '../common.js';
import { readOutline } from './mindmap.js';
const PROFILE = 'wbs.tree@1';
export function fromPlantUmlWbs(lines, context) {
    const notes = context.notes;
    const { nodes, root } = readOutline(lines, notes, 'wbs');
    if (!root)
        return { ddn: '', diagram: 'wbs', report: [...notes.list, { line: lines[0]?.n ?? 0, kind: 'unsupported', message: 'The work breakdown structure has no items, so there is nothing to draw' }] };
    if (context.header || context.footer)
        notes.dropped(lines[0]?.n ?? 0, 'Header or footer not carried');
    if (nodes.some(t => t.parent === root && t.side === 'left'))
        notes.approximated(nodes.find(t => t.parent === root && t.side === 'left').line, 'Branches marked "-" hang to the left in PlantUML; DDN draws a work breakdown top-down in source order');
    const names = new Names(), out = new Writer();
    const ids = new Map(nodes.map(t => [t, names.fresh(t.text)]));
    const viewName = names.fresh(context.title ?? 'Work breakdown structure');
    out.line(0, `view ${q(viewName)} as ${PROFILE}`);
    for (const t of nodes)
        out.line(1, `element ${q(ids.get(t))} as analysis.task` + (ids.get(t) !== t.text ? ' : ' + q(t.text) : ''));
    for (const t of nodes)
        if (t.parent)
            out.line(1, `connect ${q(ids.get(t.parent))} to ${q(ids.get(t))} as analysis.decomposes`);
    return { ddn: out.toString(), diagram: 'wbs', profile: PROFILE, report: notes.list };
}
//# sourceMappingURL=wbs.js.map