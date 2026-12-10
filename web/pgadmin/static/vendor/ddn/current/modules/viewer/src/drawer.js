import { floatPanel } from './popout.js';
import { uiIcon } from './ui-icons.js';
import { label as labelled } from './i18n.js';
import './messages-ui-en.js';
let serial = 0;
const drawers = new WeakMap();
export function drawerFor(container, id) { return container ? drawers.get(container)?.get(id) : undefined; }
const CSS = `.ddn-drawer-controls{display:inline-flex;gap:2px;margin-left:auto;align-items:center;flex:none}.ddn-viewer .ddn-drawer-controls button,.ddn-drawer-controls button{display:inline-flex!important;align-items:center;justify-content:center;width:25px!important;min-width:25px;min-height:26px;margin:0!important;padding:3px!important;border:1px solid transparent;border-radius:5px;color:var(--ddn-ui-muted);background:transparent;cursor:pointer}.ddn-drawer-controls button:hover{color:var(--ddn-ui-accent);background:color-mix(in srgb,var(--ddn-ui-accent) 12%,transparent)}.ddn-drawer-controls button:focus-visible,.ddn-drawer-rail button:focus-visible{outline:var(--ddn-ui-focus-width,2px) solid var(--ddn-ui-accent);outline-offset:1px}.ddn-drawer-controls button[hidden],.ddn-drawer-rail[hidden],[data-ddn-drawer][hidden]{display:none!important}.ddn-drawer-rail{position:absolute;z-index:8;top:112px;bottom:48px;left:0;pointer-events:none;display:flex;align-items:flex-start}.ddn-drawer-rail[data-side=right]{left:auto;right:0}.ddn-drawer-rail button{pointer-events:auto;writing-mode:vertical-rl;display:flex;align-items:center;gap:7px;border:1px solid var(--ddn-ui-border);border-radius:0 7px 7px 0;background:var(--ddn-ui-surface);color:var(--ddn-ui-text);padding:10px 5px;font:600 11px system-ui,sans-serif;cursor:pointer;box-shadow:0 2px 6px #0002}.ddn-drawer-rail[data-side=right] button{border-radius:7px 0 0 7px}.ddn-drawer-rail[data-drawer=navigator]{top:245px}@media(max-width:760px){.ddn-drawer-rail{top:auto;bottom:36px}.ddn-drawer-rail[data-drawer=navigator]{top:auto;bottom:180px}}`;
/** One owner for embedded drawers and host menus; detach keeps the same DOM and runtime. */
export function createDrawer(element, options) {
    const { container, id, title } = options, document = container.ownerDocument, window = document.defaultView;
    if (!document.querySelector('style[data-ddn-drawers]')) {
        const style = document.createElement('style');
        style.dataset.ddnDrawers = '';
        style.textContent = CSS;
        document.head.append(style);
    }
    let entries = drawers.get(container);
    if (!entries) {
        entries = new Map();
        drawers.set(container, entries);
    }
    entries.get(id)?.destroy();
    const windowKey = id + '-' + (++serial);
    let mode = 'docked', detached, disposed = false, moving = false;
    element.dataset.ddnDrawer = id;
    const rail = document.createElement('div');
    rail.className = 'ddn-drawer-rail';
    rail.dataset.side = options.side ?? 'left';
    rail.dataset.drawer = id;
    rail.hidden = true;
    const reopen = document.createElement('button');
    reopen.type = 'button';
    // `label` keeps one parameter set per element, so both attributes share it.
    const reopenParams = { title, name: title.toLowerCase() };
    labelled(reopen, 'ui.drawer.show', 'aria-label', reopenParams);
    labelled(reopen, 'ui.drawer.open.hint', 'title', reopenParams);
    reopen.setAttribute('aria-expanded', 'false');
    reopen.append(uiIcon(document, options.side === 'right' ? 'arrow-left' : 'arrow-right'), document.createTextNode(title));
    rail.append(reopen);
    container.append(rail);
    const controls = document.createElement('div');
    controls.className = 'ddn-drawer-controls';
    controls.setAttribute('role', 'group');
    labelled(controls, 'ui.drawer.controls', 'aria-label', { title });
    const buttons = new Map();
    for (const [value, key, icon, hint] of [
        ['floating', 'ui.drawer.float', 'layers', 'ui.drawer.float.hint'],
        ['docked', 'ui.drawer.dock', 'fit', 'ui.drawer.dock.hint'],
        ['hidden', 'ui.drawer.close', 'minus', 'ui.drawer.close.hint'],
    ]) {
        const button = document.createElement('button');
        button.type = 'button';
        if (value === 'hidden' && options.closeLabel !== undefined)
            button.setAttribute('aria-label', options.closeLabel);
        else
            labelled(button, key, 'aria-label', { title });
        labelled(button, hint, 'title');
        button.append(uiIcon(document, icon));
        button.addEventListener('click', () => setMode(value));
        controls.append(button);
        buttons.set(value, button);
    }
    function announce(notify = true) {
        element.dataset.ddnDrawerMode = mode;
        rail.hidden = mode !== 'hidden';
        reopen.setAttribute('aria-expanded', String(mode !== 'hidden'));
        for (const [value, button] of buttons)
            button.hidden = value === mode;
        options.onMode?.(mode);
        if (notify)
            container.dispatchEvent(new window.CustomEvent('ddn:drawer-change', { bubbles: true, detail: { id, drawer } }));
    }
    function setMode(next) {
        if (disposed)
            return;
        if (mode === next) {
            detached?.focus();
            return;
        }
        moving = true;
        detached?.dock();
        detached = undefined;
        moving = false;
        mode = next;
        element.hidden = next === 'hidden';
        if (next === 'floating') {
            const detachOptions = { title, name: windowKey, width: options.width ?? 400, hostClass: options.hostClass ?? 'ddn-viewer', ...(options.onKeydown ? { onKeydown: options.onKeydown } : {}), onReturn() {
                    if (disposed || moving)
                        return;
                    detached = undefined;
                    mode = 'docked';
                    element.hidden = false;
                    announce();
                } };
            detached = floatPanel(element, detachOptions);
        }
        if (next === 'hidden')
            options.onHide?.();
        announce();
    }
    reopen.addEventListener('click', () => { setMode('docked'); element.querySelector('input,button')?.focus(); });
    const observer = new window.MutationObserver(() => { if (!container.isConnected)
        drawer.destroy(); });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    const drawer = { element, get mode() { return mode; }, get detached() { return detached; }, setMode,
        setHeader(header) { header.append(controls); },
        destroy() { if (disposed)
            return; disposed = true; observer.disconnect(); moving = true; detached?.dock(); detached = undefined; rail.remove(); controls.remove(); entries?.delete(id); delete element.dataset.ddnDrawer; delete element.dataset.ddnDrawerMode; },
    };
    entries.set(id, drawer);
    drawer.setHeader(options.header);
    announce(false);
    return drawer;
}
//# sourceMappingURL=drawer.js.map