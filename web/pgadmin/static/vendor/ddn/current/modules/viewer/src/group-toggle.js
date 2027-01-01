import { t } from './i18n.js';
import './messages-toggle-en.js';
const installed = new WeakSet();
/** Flip the group a control stands for: an open group is closed, a closed one opened. */
function flip(state, control) {
    const view = control.getAttribute('data-view') ?? '', group = decodeURIComponent(control.getAttribute('data-sbn-toggle') ?? '');
    const entry = (state[view] ??= { 'projection.options.session': { open: [], closed: [] } })['projection.options.session'];
    const without = (list) => list.filter(id => id !== group);
    if (control.getAttribute('aria-expanded') === 'true') {
        entry.open = without(entry.open);
        entry.closed = [...without(entry.closed), group];
    }
    else {
        entry.closed = without(entry.closed);
        entry.open = [...without(entry.open), group];
    }
}
/** Put the controls of one drawn item (the marker of each group row) into its element, and listen once on the drawing for a click or Enter or Space on one. */
export function controls(svg, item, scene, state, redraw) {
    const document = svg.ownerDocument;
    // The first call waits for this file to load, so several drawings of the same item can be waiting at once, and each
    // then arrives here for the same element. Each drawing's controls replace the last's rather than add to them.
    for (const old of Array.from(item.querySelectorAll('[data-sbn-toggle]')))
        old.remove();
    for (const hit of scene.hitTargets) {
        const found = /:toggle:(open|closed):(.*)$/.exec(hit.id);
        if (!found)
            continue;
        const control = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        for (const [name, value] of Object.entries({ x: hit.bounds.x, y: hit.bounds.y, width: hit.bounds.width, height: hit.bounds.height, fill: 'transparent', 'pointer-events': 'all', style: 'cursor:pointer', tabindex: 0, role: 'button', 'aria-expanded': found[1] === 'open', 'data-sbn-toggle': found[2], 'data-view': JSON.stringify([scene.view.file, scene.view.id]) }))
            control.setAttribute(name, String(value));
        control.setAttribute('aria-label', t(found[1] === 'open' ? 'viewer.group.collapse' : 'viewer.group.expand', { title: scene.accessible.label }));
        item.append(control);
    }
    if (installed.has(svg))
        return;
    installed.add(svg);
    const act = (event, control) => { if (!control)
        return; event.preventDefault(); event.stopPropagation(); flip(state, control); redraw(); };
    svg.addEventListener('click', event => act(event, event.target.closest('[data-sbn-toggle]')), true);
    svg.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ')
        act(event, event.target.closest('[data-sbn-toggle]')); }, true);
}
//# sourceMappingURL=group-toggle.js.map