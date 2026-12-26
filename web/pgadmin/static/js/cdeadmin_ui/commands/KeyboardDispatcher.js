/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Keyboard dispatch for the project shell (G-2, owner direction 2026-12-25).
 *
 * The default keys are the shared, engine-neutral table `ui_descriptors/keybindings.json`
 * (served by /cdeadmin/api/ui/keybindings). A key runs a command in a scope. For a tree key
 * the command is a *role* (properties, drop, create, ...) found among the actions the selected
 * node itself declares, so the engine and the object kind decide what happens; a role the node
 * does not declare, or declares disabled, is reported with its reason and never throws.
 *
 * Users map their own keys by writing overrides (a new key for a table entry) and
 * `userBindings` (a key for any registered command or macro); see loadUserKeys.
 */

import gettext from 'sources/gettext';
import {toolKey} from './toolKeys';

export const KEY_SCOPES = Object.freeze(['global', 'tree', 'editor', 'grid', 'form', 'debugger']);
export const USER_KEYS_STORAGE = 'cdeadmin.keybindings.user.v1';

const NAMED = Object.freeze({
  esc: 'Escape', escape: 'Escape', space: ' ', tab: 'Tab', enter: 'Enter',
  delete: 'Delete', insert: 'Insert',
});
const CODES = Object.freeze({
  '[': 'BracketLeft', ']': 'BracketRight', '/': 'Slash',
});

export function parseCombo(text) {
  const parts = String(text ?? '').split('+').map((part) => part.trim()).filter(Boolean);
  const key = parts.pop();
  if(!key) throw new TypeError('A key combination needs a key.');
  const flags = new Set(parts.map((part) => part.toLowerCase()));
  const named = NAMED[key.toLowerCase()];
  return Object.freeze({
    text: String(text),
    ctrl: flags.has('ctrl'), meta: flags.has('meta') || flags.has('cmd'),
    mod: flags.has('mod'), alt: flags.has('alt'), shift: flags.has('shift'),
    key: named ?? (key.length === 1 ? key.toLowerCase() : key),
    code: /^[a-z]$/i.test(key) ? `Key${key.toUpperCase()}` :
      /^[0-9]$/.test(key) ? `Digit${key}` : (CODES[key] ?? null),
  });
}

/*
 * Letters, digits and brackets are matched on the physical key (`event.code`): with Alt or Shift held
 * `event.key` is a different character (Alt+Shift+[ gives "{", Alt+letter gives a symbol on macOS).
 */
export function eventMatches(combo, event) {
  const primary = combo.mod ? (event.ctrlKey || event.metaKey) :
    (event.ctrlKey === combo.ctrl && event.metaKey === combo.meta);
  if(!primary || event.altKey !== combo.alt || event.shiftKey !== combo.shift) return false;
  if(combo.mod && combo.ctrl && !event.ctrlKey) return false;
  if(combo.code && event.code) return event.code === combo.code;
  return String(event.key).toLowerCase() === String(combo.key).toLowerCase();
}

export function scopeOfTarget(target) {
  const element = target?.closest ? target : target?.parentElement;
  if(!element?.closest) return 'global';
  const declared = element.closest('[data-cdeadmin-scope]')?.getAttribute('data-cdeadmin-scope');
  if(KEY_SCOPES.includes(declared)) return declared;
  if(element.closest('.cm-editor')) return 'editor';
  if(element.closest('[role="tree"]')) return 'tree';
  if(element.closest('[role="grid"], [role="treegrid"]')) return 'grid';
  if(element.closest('[role="dialog"]')) return 'form';
  return 'global';
}

/*
 * Focus falls to the page body when a menu or dialog closes, but the user is still "in" the tree or the editor they
 * last used. The tracker remembers the last area a pointer or focus landed in and answers for events aimed at the body.
 */
export function createScopeTracker(target = globalThis.window) {
  let last = 'global';
  const remember = (event) => {
    last = scopeOfTarget(event.target);
  };
  target?.addEventListener?.('pointerdown', remember, true);
  target?.addEventListener?.('focusin', remember, true);
  return {
    scopeFor(event) {
      const own = scopeOfTarget(event.target);
      const bare = !event.target || event.target === globalThis.document?.body || event.target === globalThis.document?.documentElement;
      return own === 'global' && bare ? last : own;
    },
    dispose() {
      target?.removeEventListener?.('pointerdown', remember, true);
      target?.removeEventListener?.('focusin', remember, true);
    },
  };
}

export function isProviderNodeData(data) {
  return Array.isArray(data?.cde_context_actions);
}

function flattenActions(actions) {
  const flat = [];
  (actions ?? []).forEach((action) => {
    if(!action || action.type === 'separator') return;
    if(action.children?.length) flat.push(...flattenActions(action.children));
    if(typeof action.execute === 'function' || action.id) flat.push(action);
  });
  return flat;
}

export const SURFACE_PREFIX = Object.freeze({data_grid: 'ds', sql_editor: 'sql-surf'});

function isEditableTarget(target) {
  const element = target?.closest ? target : target?.parentElement;
  return Boolean(element?.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"]'));
}

function lastSegment(id) {
  return String(id ?? '').split('.').pop();
}

/*
 * An action fills a role by its id, tried from the most exact reading to the loosest:
 *   `resource.<engine>.<kind>.drop`        the provider's own operation
 *   `family-editor-drop`, `family-editor-create-<kind>`   the family editor the descriptor declares
 *   `database-target-properties`           a promoted entry ending in the role
 * A script that merely ends the same way (`...generate_sql_ddl_drop`) or another operation
 * (`...drop-owned`) never fills the role.
 */
function roleTier(id, suffix) {
  const last = lastSegment(id);
  if(last === suffix) return 0;
  if(last === `family-editor-${suffix}` || last.startsWith(`family-editor-${suffix}-`)) return 1;
  if(last.endsWith(`-${suffix}`) && !last.startsWith('family-editor-')) return 2;
  return -1;
}

export function findRoleActions(actions, suffixes) {
  const flat = flattenActions(actions);
  for(const suffix of suffixes) {
    for(const tier of [0, 1, 2]) {
      const found = flat.filter((action) => roleTier(action.id, suffix) === tier);
      if(found.length) return found;
    }
  }
  return [];
}

export function loadUserKeys(storage = globalThis.localStorage) {
  try {
    const parsed = JSON.parse(storage?.getItem(USER_KEYS_STORAGE) ?? '{}');
    return {
      overrides: parsed.overrides && typeof parsed.overrides === 'object' ? parsed.overrides : {},
      userBindings: Array.isArray(parsed.userBindings) ? parsed.userBindings : [],
    };
  } catch {
    return {overrides: {}, userBindings: []};
  }
}

export const KEYS_CHANGED_EVENT = 'cdeadmin:keys-changed';

let userKeysSink = null;
/** Registers who hears each save of the user's keys (the shell sends them to the server); null removes it. */
export function setUserKeysSink(sink) {
  userKeysSink = typeof sink === 'function' ? sink : null;
}

export function saveUserKeys(keys, storage = globalThis.localStorage) {
  const kept = {overrides: keys.overrides ?? {}, userBindings: keys.userBindings ?? []};
  storage?.setItem(USER_KEYS_STORAGE, JSON.stringify(kept));
  userKeysSink?.(kept);
  // Open dispatchers (the shell's, the debugger's) re-read the keys at once, so a change needs no restart.
  globalThis.window?.dispatchEvent?.(new Event(KEYS_CHANGED_EVENT));
}

const CODE_NAMES = Object.freeze({BracketLeft: '[', BracketRight: ']', Slash: '/'});
const MODIFIER_KEYS = new Set(['Control', 'Shift', 'Alt', 'Meta', 'AltGraph', 'OS', 'Dead']);

/** The text form ("Alt+Shift+F") of the combination a key event stands for; null while only a modifier is held. */
export function comboFromEvent(event) {
  if(!event || MODIFIER_KEYS.has(event.key)) return null;
  let key = null;
  const code = String(event.code ?? '');
  if(/^Key[A-Z]$/.test(code)) key = code.slice(3);
  else if(/^Digit[0-9]$/.test(code)) key = code.slice(5);
  else if(CODE_NAMES[code]) key = CODE_NAMES[code];
  else if(event.key === ' ') key = 'Space';
  else if(event.key?.length === 1) key = event.key.toUpperCase();
  else key = event.key;
  if(!key) return null;
  const parts = [];
  if(event.ctrlKey) parts.push('Ctrl');
  if(event.metaKey) parts.push('Meta');
  if(event.altKey) parts.push('Alt');
  if(event.shiftKey) parts.push('Shift');
  return [...parts, key].join('+');
}

/** Why a combination cannot be a command key (it would break typing or navigation), or '' when it can. */
export function keyRejection(text) {
  let combo;
  try {
    combo = parseCombo(text);
  } catch {
    return 'That is not a key combination.';
  }
  const withModifier = combo.ctrl || combo.meta || combo.mod || combo.alt;
  if(/^F([1-9]|1[0-2])$/.test(combo.key.toUpperCase?.() ?? '')) return '';
  if(!withModifier) return 'Hold Ctrl or Alt with the key (only the function keys can stand alone).';
  if(['Tab', 'Escape', 'Enter', ' '].includes(combo.key) && !combo.ctrl && !combo.alt && !combo.meta) {
    return 'That key is needed for moving around and closing things.';
  }
  return '';
}

/** Two combinations are the same key when everything that selects them matches (Mod counts as Ctrl). */
export function comboSignature(combo) {
  return [combo.ctrl || combo.mod, combo.meta, combo.alt, combo.shift, combo.code ?? String(combo.key).toLowerCase()].join('|');
}

export function effectiveKeys(binding, overrides = {}) {
  // An override of '' means the user took the key away: the command has no key until they reset it or choose another.
  if(Object.prototype.hasOwnProperty.call(overrides, binding.id)) return overrides[binding.id] ? [overrides[binding.id]] : [];
  return [binding.key, ...(binding.aliases ?? [])].filter(Boolean);
}

/** A user's own key (a registered command on a key) as the table's shape, so one comparison covers both. */
function userRow(entry) {
  return {
    id: entry.id, label: entry.label ?? entry.commandId ?? 'Macro', status: 'active', key: entry.key,
    scope: KEY_SCOPES.includes(entry.scope) ? entry.scope : 'global',
  };
}

/** The other active bindings (table and the user's own) that the combination would collide with: the same scope, or either one global. */
export function keyConflicts(table, overrides, bindingId, text, userBindings = []) {
  let wanted;
  try {
    wanted = comboSignature(parseCombo(text));
  } catch {
    return [];
  }
  const all = [...(table?.bindings ?? []), ...userBindings.map(userRow)];
  const own = all.find((binding) => binding.id === bindingId);
  return all.filter((other) => other.id !== bindingId && other.status === 'active' &&
    (!own || own.scope === other.scope || own.scope === 'global' || other.scope === 'global') &&
    effectiveKeys(other, overrides).some((key) => {
      try {
        return comboSignature(parseCombo(key)) === wanted;
      } catch {
        return false;
      }
    }));
}

export class KeyboardDispatcher {
  /**
   * @param {object} options
   * @param {object} options.table the keybindings.json document
   * @param {object} options.shell handlers by action name; `menu` receives a menu name
   * @param {object} options.tree {selected(), actions(itemData, item), refresh(item), openActionsMenu(item)}
   * @param {function} options.notify shows a short message (a disabled reason)
   * @param {object} [options.commands] a CommandRegistry, for user bindings
   * @param {object} [options.user] {overrides, userBindings}
   */
  constructor({table, shell = {}, tree = {}, notify = () => {}, commands = null, actions = null, user = {}} = {}) {
    this.shell = shell;
    this.actions = actions;
    this.tree = tree;
    // Every message (a disabled reason from the key table, or a built-in one) is shown in the interface language.
    this.notify = (message) => notify(gettext(message));
    this.commands = commands;
    this.setTable(table, user);
  }

  setTable(table, user = {}) {
    const overrides = user.overrides ?? {};
    const rows = [];
    (table?.bindings ?? []).forEach((binding) => {
      const keys = effectiveKeys(binding, overrides);
      keys.forEach((key) => {
        try {
          rows.push({binding, combo: parseCombo(key), user: false});
        } catch {
          // an unusable override is ignored; the default stays out of the way until it is fixed
        }
      });
    });
    (user.userBindings ?? []).forEach((entry) => {
      try {
        rows.push({
          binding: {
            id: entry.id ?? `user.${entry.commandId ?? entry.macro?.name ?? rows.length}`,
            scope: KEY_SCOPES.includes(entry.scope) ? entry.scope : 'global',
            label: entry.label ?? entry.commandId ?? 'Macro', status: 'active',
            target: entry.macro ? {kind: 'macro', macro: entry.macro} :
              {kind: 'command', commandId: entry.commandId, arguments: entry.arguments ?? {}},
          },
          combo: parseCombo(entry.key), user: true,
        });
      } catch {
        // skip the entry
      }
    });
    this.rows = rows;
  }

  candidates(event, scope) {
    const chain = scope === 'global' ? ['global'] : [scope, 'global'];
    return this.rows.filter((row) => row.binding.status === 'active' &&
      chain.includes(row.binding.scope) && eventMatches(row.combo, event))
      .sort((a, b) => chain.indexOf(a.binding.scope) - chain.indexOf(b.binding.scope) ||
        Number(b.user) - Number(a.user));
  }

  async handle(event, scope = scopeOfTarget(event.target)) {
    if(event.defaultPrevented || event.isComposing) return false;
    for(const row of this.candidates(event, scope)) {
      const outcome = await this.run(row.binding, event);
      if(outcome !== 'skip') return true;
    }
    return false;
  }

  /* Returns 'skip' when the binding does not apply (the key stays free for the next candidate or the browser). */
  async run(binding, event) {
    const {target} = binding;
    if(target.kind === 'shell') {
      const action = target.action;
      if(action.startsWith('menu:')) {
        event.preventDefault();
        const name = action.slice(5);
        if(this.shell.menu?.(name) === false) this.notify(gettext('There is no %s menu in this window.', name));
        return 'done';
      }
      if(action === 'tree_refresh') return this.treeRefresh(event);
      if(action === 'tree_actions_menu') return this.treeActionsMenu(event);
      const handler = this.shell[action];
      if(typeof handler !== 'function') return 'skip';
      event.preventDefault();
      handler(event);
      return 'done';
    }
    if(target.kind === 'tree_role') return this.treeRole(binding, event);
    if(target.kind === 'surface' && target.command) return this.surfaceCommand(binding, event);
    if(target.kind === 'tool') return this.toolCommand(binding, event);
    if(target.kind === 'command' && this.commands) return this.userCommand(binding, event);
    if(target.kind === 'macro' && this.commands) return this.userMacro(binding, event);
    return 'skip';
  }

  /*
   * A surface key runs the action the focused surface registered under the same command name (`ds.<instance>.<command>`
   * for the data grid, `sql-surf.<instance>.<command>` for the SQL editor); the surface keeps owning what the action does.
   * An action that is present but disabled says why (the binding's `unavailable` text); a surface without the action
   * leaves the key alone.
   */
  async surfaceCommand(binding, event) {
    const registry = this.actions;
    const instance = registry?.getActiveInstance?.();
    if(!registry || !instance) return 'skip';
    const target = binding.target;
    if(binding.scope === 'grid' && isEditableTarget(event.target)) return 'skip';
    const surfaces = [target.surface, ...Object.keys(SURFACE_PREFIX).filter((name) => name !== target.surface)];
    const id = surfaces.map((name) => `${SURFACE_PREFIX[name]}.${instance}.${target.command}`).find((candidate) => registry.has?.(candidate));
    if(!id) return 'skip';
    event.preventDefault();
    const resolved = registry.resolve(id);
    if(!resolved.enabled) {
      this.notify(target.unavailable || gettext('%s is not available right now.', resolved.text));
      return 'done';
    }
    try {
      await registry.execute(id);
    } catch(error) {
      this.notify(error?.message || String(error));
    }
    return 'done';
  }

  /* A key for a tool panel (the debugger) runs the command the open tool registered; a disabled one says why. */
  async toolCommand(binding, event) {
    const {tool, command, unavailable} = binding.target;
    const handler = toolKey(tool, command);
    if(!handler) return 'skip';
    event.preventDefault();
    if(handler.enabled && !handler.enabled()) {
      this.notify(unavailable || 'This command is not available right now.');
      return 'done';
    }
    try {
      await handler.run();
    } catch(error) {
      this.notify(error?.message || String(error));
    }
    return 'done';
  }

  selectedProviderNode() {
    const selection = this.tree.selected?.();
    return selection && isProviderNodeData(selection.itemData) ? selection : null;
  }

  treeRefresh(event) {
    const selection = this.selectedProviderNode();
    if(!selection) return 'skip';
    event.preventDefault();
    this.tree.refresh?.(selection.item);
    return 'done';
  }

  treeActionsMenu(event) {
    const selection = this.selectedProviderNode();
    if(!selection) return 'skip';
    event.preventDefault();
    this.tree.openActionsMenu?.(selection.item);
    return 'done';
  }

  async treeRole(binding, event) {
    const selection = this.selectedProviderNode();
    if(!selection) return 'skip';
    event.preventDefault();
    const found = findRoleActions(
      this.tree.actions?.(selection.itemData, selection.item), binding.target.suffixes
    );
    if(found.length === 0) {
      this.notify(binding.target.unavailable || 'This key does not apply to the selected object.');
      return 'done';
    }
    if(found.length > 1) {
      this.tree.openActionsMenu?.(selection.item);
      return 'done';
    }
    const [action] = found;
    if(action.enabled === false) {
      this.notify(action.disabledReason || binding.target.unavailable || 'This is not available for the selected object.');
      return 'done';
    }
    try {
      await action.execute?.();
    } catch(error) {
      this.notify(String(error?.message || error));
    }
    return 'done';
  }

  async userCommand(binding, event) {
    const {commandId, arguments: args} = binding.target;
    if(!this.commands.has(commandId)) return 'skip';
    event.preventDefault();
    const context = {activeScope: binding.scope};
    const resolved = this.commands.resolve(commandId, context);
    if(!resolved.enabled) {
      this.notify(resolved.disabledReason || 'This command is not available now.');
      return 'done';
    }
    try {
      await this.commands.execute(commandId, args, context);
    } catch(error) {
      this.notify(String(error?.message || error));
    }
    return 'done';
  }

  async userMacro(binding, event) {
    event.preventDefault();
    try {
      await this.commands.executeMacro(binding.target.macro, {activeScope: binding.scope});
    } catch(error) {
      this.notify(String(error?.message || error));
    }
    return 'done';
  }
}
