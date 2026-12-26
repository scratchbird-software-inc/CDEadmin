/*
 * Tools that live in their own panel (the debugger) register the commands their keys run here; the keyboard dispatcher
 * looks them up when a key in the table targets that tool (`target.kind === 'tool'`). A tool registers while it is mounted,
 * so its keys exist only while it is open.
 */
const tools = new Map();

/* `handlers` maps a command name to `{run(), enabled?()}`; returns the function that unregisters them. */
export function registerToolKeys(tool, handlers) {
  const entry = {handlers};
  tools.set(tool, entry);
  return () => {
    if(tools.get(tool) === entry) tools.delete(tool);
  };
}

export function toolKey(tool, command) {
  return tools.get(tool)?.handlers?.[command] ?? null;
}
