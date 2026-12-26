/*
 * A tool that runs in its own frame (the debugger) cannot put buttons in the shell's tabbed icon bar directly. It publishes
 * its commands here instead; the shell (ToolBarHost) reads them from the frame and shows them in the icon bar of the
 * tab, then calls `run(id)` when one is pressed.
 *
 *   publishToolBar({groups: [{id, label, items: [{id, label, hint, icon, enabled}]}], run(id)})
 *
 * `hostedByShell()` tells the tool whether to leave its own buttons out: a tool opened in a window of its own has no shell
 * to carry them.
 */
const KEY = '__cdeadminToolBar';
const listeners = new Set();
let current = null;

export function publishToolBar(spec) {
  current = spec;
  listeners.forEach((listener) => listener(spec));
}

export function clearToolBar(spec) {
  if(current === spec) {
    current = null;
    listeners.forEach((listener) => listener(null));
  }
}

export function installToolBarBridge(target = globalThis.window) {
  if(!target) return;
  target[KEY] = {
    get: () => current,
    run: (id) => current?.run?.(id),
    subscribe: (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}

/* The bridge of a frame, or null while it has not loaded or does not offer one. */
export function toolBarBridgeOf(frameWindow) {
  try {
    return frameWindow?.[KEY] ?? null;
  } catch {
    return null;
  }
}

export function hostedByShell(target = globalThis.window) {
  try {
    return Boolean(target && target.parent && target.parent !== target && target.parent.document);
  } catch {
    return false;
  }
}
