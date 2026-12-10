import { getFontResources, installFontResources } from './fonts.js';
import { UI_THEME_TOKEN_NAMES } from './ui-theme.js';
import { resizeGrip } from './resize-grip.js';
import { label } from './i18n.js';
import './messages-ui-en.js';
const open = new Map();
const FLOAT_CSS = `.ddn-float{box-sizing:border-box;padding-bottom:24px;position:fixed;z-index:70;display:flex;flex-direction:column;min-width:min(240px,calc(100vw - 16px));min-height:min(160px,calc(100vh - 16px));max-width:calc(100vw - 16px);max-height:calc(100vh - 16px);overflow:hidden;background:var(--ddn-ui-surface);color:var(--ddn-ui-text);border:1px solid var(--ddn-ui-border);border-radius:12px;box-shadow:0 18px 50px color-mix(in srgb,var(--ddn-ui-shadow) 80%,transparent);font:var(--ddn-ui-font-size,13px)/1.4 Inter,system-ui,sans-serif}
.ddn-float-head{display:flex;align-items:center;gap:6px;padding:4px 6px 4px 10px;border-bottom:1px solid var(--ddn-ui-border);background:var(--ddn-ui-bg);flex:none}
.ddn-float-head .ddn-float-move{flex:1;min-width:0;text-align:left;justify-content:flex-start;border:0;background:transparent;color:inherit;font:600 12px Inter,system-ui,sans-serif;cursor:grab;padding:4px 2px;touch-action:none}
.ddn-float-head button{min-height:26px;padding:2px 8px;font-size:11px}
.ddn-float-body{flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden}.ddn-float-body.ddn-viewer{display:flex;min-height:0;border:0;border-radius:0;grid-template-columns:none;grid-template-rows:none}
.ddn-float-body>*{flex:1 1 auto;min-height:0;height:auto!important;max-height:none!important;width:auto!important;position:static!important;border-radius:0!important;box-shadow:none!important;border:0!important}
.ddn-float-body>.ddn-designer-dock,.ddn-float-body>.ddn-viewer-outline{display:block;overflow:auto}`;
function remembered(name) {
    try {
        return JSON.parse(localStorage.getItem('ddn.detached.' + name) ?? '{}') ?? {};
    }
    catch {
        return {};
    }
}
function remember(name, value) {
    try {
        localStorage.setItem('ddn.detached.' + name, JSON.stringify(value));
    }
    catch { /* Preferences are optional. */ }
}
/** Copies interface theme tokens so the detached panel looks as it did in place. */
function copyTheme(from, toBody, bodyStyle = true) {
    const source = from.ownerDocument;
    for (const attribute of bodyStyle ? ['data-ddn-ui-theme', 'style'] : ['data-ddn-ui-theme'])
        if (source.body.hasAttribute(attribute))
            toBody.setAttribute(attribute, source.body.getAttribute(attribute));
    const computed = source.defaultView.getComputedStyle(from);
    for (const token of UI_THEME_TOKEN_NAMES) {
        const value = computed.getPropertyValue(token).trim();
        if (value)
            toBody.style.setProperty(token, value);
    }
}
function track(document, item) {
    let set = open.get(document);
    if (!set) {
        set = new Set();
        open.set(document, set);
        // Detached windows belong to this page: they close with it.
        document.defaultView?.addEventListener('pagehide', () => { for (const detached of [...(open.get(document) ?? [])])
            detached.dock(); });
    }
    set.add(item);
}
function untrack(document, item) { open.get(document)?.delete(item); }
/** Detached panels of a document (for a Window menu). */
export function detachedPanels(document) { return [...(open.get(document) ?? [])]; }
/** Re-applies theme tokens after an interface theme change. */
export function floatPanel(element, options) {
    const document = element.ownerDocument, view = document.defaultView;
    if (!document.querySelector('style[data-ddn-float]')) {
        const style = document.createElement('style');
        style.dataset.ddnFloat = '';
        style.textContent = FLOAT_CSS;
        document.head.append(style);
    }
    const frame = document.createElement('section');
    frame.className = 'ddn-float ddn-ui-theme';
    let stack = 70;
    for (let parent = element.parentElement; parent; parent = parent.parentElement) {
        const z = Number.parseInt(view.getComputedStyle(parent).zIndex, 10);
        if (Number.isFinite(z))
            stack = Math.max(stack, z + 1);
    }
    frame.style.zIndex = String(stack);
    frame.setAttribute('role', 'region');
    frame.setAttribute('aria-label', options.title);
    const head = document.createElement('div');
    head.className = 'ddn-float-head';
    const move = document.createElement('button');
    move.type = 'button';
    move.className = 'ddn-float-move';
    move.textContent = options.title;
    label(move, 'ui.float.move.hint', 'title');
    label(move, 'ui.dialog.move', 'aria-label', { title: options.title });
    head.append(move);
    for (const action of options.actions ?? []) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = action.label;
        button.title = action.title;
        button.addEventListener('click', action.run);
        head.append(button);
    }
    const body = document.createElement('div');
    body.className = 'ddn-float-body ' + (options.hostClass ?? '');
    frame.append(head, body);
    const place = remembered('float-' + options.name);
    const width = Math.min(place.width ?? options.width ?? 380, view.innerWidth - 16), height = Math.min(place.height ?? options.height ?? 480, view.innerHeight - 16);
    frame.style.width = width + 'px';
    frame.style.height = height + 'px';
    const position = (left, top) => {
        const bounds = frame.getBoundingClientRect();
        frame.style.left = Math.max(8, Math.min(left, view.innerWidth - bounds.width - 8)) + 'px';
        frame.style.top = Math.max(8, Math.min(top, view.innerHeight - bounds.height - 8)) + 'px';
    };
    copyTheme(element.parentElement ?? document.body, frame, false);
    const marker = document.createComment('ddn-floating:' + options.name);
    element.replaceWith(marker);
    body.append(element);
    document.body.append(frame);
    position(place.left ?? view.innerWidth - width - 24, place.top ?? 96);
    const save = () => { const b = frame.getBoundingClientRect(); remember('float-' + options.name, { left: b.left, top: b.top, width: b.width, height: b.height }); };
    const grip = resizeGrip(frame, { label: options.title, size: () => frame.getBoundingClientRect(), resize(width, height) {
            const bounds = frame.getBoundingClientRect(), maxWidth = Math.max(0, view.innerWidth - bounds.left - 8), maxHeight = Math.max(0, view.innerHeight - bounds.top - 8);
            frame.style.width = Math.min(maxWidth, Math.max(Math.min(240, maxWidth), width)) + 'px';
            frame.style.height = Math.min(maxHeight, Math.max(Math.min(160, maxHeight), height)) + 'px';
        }, end: save });
    let drag;
    move.addEventListener('pointerdown', event => {
        if (event.button !== 0)
            return;
        const b = frame.getBoundingClientRect();
        drag = { id: event.pointerId, x: event.clientX, y: event.clientY, left: b.left, top: b.top };
        move.setPointerCapture(event.pointerId);
        event.preventDefault();
    });
    move.addEventListener('pointermove', event => { if (drag?.id === event.pointerId)
        position(drag.left + event.clientX - drag.x, drag.top + event.clientY - drag.y); });
    const end = () => { if (drag) {
        drag = undefined;
        save();
    } };
    move.addEventListener('pointerup', end);
    move.addEventListener('pointercancel', end);
    move.addEventListener('keydown', event => {
        const step = event.shiftKey ? 40 : 10, offsets = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }, offset = offsets[event.key];
        if (!offset)
            return;
        event.preventDefault();
        const b = frame.getBoundingClientRect();
        position(b.left + offset[0], b.top + offset[1]);
        save();
    });
    const clamp = () => { const b = frame.getBoundingClientRect(); position(b.left, b.top); };
    view.addEventListener('resize', clamp);
    const resize = new view.ResizeObserver(() => save());
    resize.observe(frame);
    let finished = false;
    const observer = new view.MutationObserver(() => { if (!body.contains(element))
        finish(false); });
    observer.observe(body, { childList: true });
    function finish(returnElement) {
        if (finished)
            return;
        finished = true;
        observer.disconnect();
        resize.disconnect();
        grip.dispose();
        view.removeEventListener('resize', clamp);
        untrack(document, detached);
        if (returnElement && body.contains(element) && marker.isConnected)
            marker.replaceWith(element);
        marker.remove();
        frame.remove();
        options.onReturn?.();
    }
    const detached = { kind: 'floating', element, dock: () => finish(true), focus: () => move.focus() };
    track(document, detached);
    return detached;
}
//# sourceMappingURL=popout.js.map