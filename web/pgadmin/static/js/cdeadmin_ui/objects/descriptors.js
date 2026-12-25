/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Pure descriptor logic for the object editor and operation dialog.
 *
 * Mirrors web/pgadmin/cdeadmin/ui_descriptors/__init__.py so the same
 * resolution can run against raw descriptor JSON in tests and against the
 * server bundle at runtime. Nothing here knows an engine by name; every
 * difference comes from the descriptor files (design principle 4).
 */

export const SHELL_PRIMITIVES = new Set([
  'sql_preview', 'data_grid', 'readonly_grid', 'readonly_groups', 'privileges',
]);

export const MENU_CATEGORIES = [
  {category: 'create', title: 'Create'},
  {category: 'open', title: 'Open'},
  {category: 'lifecycle', title: 'Definition and lifecycle'},
  {category: 'maintenance', title: 'Maintenance'},
  {category: 'backup_restore', title: 'Backup and restore'},
  {category: 'replication', title: 'Replication and availability'},
  {category: 'security', title: 'Security'},
  {category: 'diagnostics', title: 'Diagnostics'},
  {category: 'refresh', title: 'Refresh'},
];

const TIER1_MENU = {
  create: 'create', alter: 'lifecycle', rename: 'lifecycle', drop: 'lifecycle',
  comment: 'lifecycle', truncate: 'lifecycle', grant: 'security', revoke: 'security',
};

/** Merge a family skeleton and an engine form into render order. */
// A whole number beyond 2**53 (a bigint bound such as 9223372036854775807) cannot be held by a JavaScript number:
// it stays the exact text the provider sent, and the provider reads text as a whole number.
export function isInexactWholeNumber(text) {
  const value = String(text).trim();
  return /^[+-]?\d+$/.test(value) && !Number.isSafeInteger(Number(value));
}

export function resolveForm(family, form) {
  if(!family) throw new Error(`unknown family ${form?.family}`);
  const omitted = Object.fromEntries((form.omitted_tabs || []).map((row) => [row.tab, row.reason]));
  const byTab = {};
  for(const field of form.fields || []) {
    const tab = field.tab || family.tabs[0].tab;
    (byTab[tab] = byTab[tab] || []).push(field);
  }
  const tabs = [];
  for(const tab of family.tabs) {
    const fields = byTab[tab.tab] || [];
    const shellTab = SHELL_PRIMITIVES.has(tab.primitive);
    if((!fields.length && !shellTab) || omitted[tab.tab]) continue;
    tabs.push({
      tab: tab.tab,
      title: tab.tab === 'Engine' ? (form.engine_tab_title || 'Engine') : tab.tab,
      primitive: tab.primitive,
      required: Boolean(tab.required),
      fields,
      grid_columns: tab.grid_columns || [],
      nested: tab.nested || [],
      notes: tab.notes,
    });
  }
  const present = new Set(tabs.map((tab) => tab.tab));
  return {
    ...form,
    tabs,
    family_title: family.title || form.family,
    family_tabs: family.tabs.map((tab) => tab.tab),
    missing_required_tabs: family.tabs
      .filter((tab) => tab.required && !present.has(tab.tab) && !omitted[tab.tab] &&
        tab.primitive !== 'sql_preview')
      .map((tab) => tab.tab),
  };
}

/**
 * Bundle key of the form that edits a kind: its family, or engine_object:<kind>.
 * Owner direction 2026-10-29 (ui_unified_design.rst decision 15): kinds that
 * fit no family get one Engine-object form each, so several can coexist.
 */
export function formKey(family, resourceKind) {
  return family === 'engine_object' ? `engine_object:${resourceKind}` : family;
}

/** Build the same bundle shape the server serves, from raw descriptor files. */
export function resolveBundle({engine, families, capabilities, operations=[], navigator={}, forms={}, options={dialect: {}, catalog: {}}, security={}}) {
  const resolvedForms = {};
  for(const form of Object.values(forms)) {
    resolvedForms[formKey(form.family, (form.resource_kinds || [])[0])] = resolveForm(families[form.family], form);
  }
  const opsByKind = {};
  for(const op of operations) (opsByKind[op.resource_kind] = opsByKind[op.resource_kind] || []).push(op);
  const kinds = {};
  for(const kind of capabilities.kinds || []) {
    const form = resolvedForms[formKey(kind.family, kind.resource_kind)] || null;
    kinds[kind.resource_kind] = {
      resource_kind: kind.resource_kind,
      family: kind.family,
      variant: kind.variant || null,
      title: kind.title || null,
      form_status: form?.status || null,
      tier1: (kind.operations || []).map((op) => op.operation_id),
      operations: opsByKind[kind.resource_kind] || [],
    };
  }
  return {schema: 'cdeadmin.ui-bundle.v1', engine, capabilities, operations, navigator, options, security,
    forms: resolvedForms, kinds};
}

/**
 * A resolved form built from a provider-native lifecycle form (owner decision
 * 2026-11-11, option 1): kinds with no form in the descriptor bundle are
 * edited with the form their provider declares in the visual-administration
 * catalog. Its fields go on General; the SQL tab shows the provider plan.
 */
export function nativeEditorForm(resourceKind, nativeOperation, {title=null}={}) {
  if(!nativeOperation || !Array.isArray(nativeOperation.fields)) return null;
  const fields = nativeOperation.fields.filter((field) => field.field_id !== 'confirmation');
  const familyTitle = title || resourceKind.replace(/-/g, ' ');
  return {
    family: 'engine_object', resource_kinds: [resourceKind], status: 'complete', native: true,
    title: nativeOperation.title || familyTitle, notes: nativeOperation.notes || null, fields,
    tabs: [
      {tab: 'General', title: 'General', primitive: 'group', required: true, fields, grid_columns: [], nested: []},
      {tab: 'SQL', title: 'SQL', primitive: 'sql_preview', required: true, fields: [], grid_columns: [], nested: []},
    ],
    family_title: familyTitle, family_tabs: ['General', 'SQL'], missing_required_tabs: [],
  };
}

/** Read a native form field's initial value from the inspected resource's native block. */
export function nativeInitialValues(form, native={}) {
  const record = {};
  for(const field of form?.fields || []) {
    const path = field.initial_value_path;
    if(!Array.isArray(path) || !path.length) continue;
    let value = native;
    for(const part of path) value = value == null ? undefined : value[part];
    if(value !== undefined) record[field.field_id] = value;
  }
  return record;
}

/** The resolved form that edits a resource kind, or null when none is declared. */
export function formForKind(bundle, resourceKind) {
  const kind = bundle?.kinds?.[resourceKind];
  if(!kind) return null;
  return bundle.forms?.[formKey(kind.family, resourceKind)] || null;
}

/**
 * The form as one resource kind edits it. Kinds that share a family form each own the
 * variant they declare, so a kind without its own (MySQL `view` beside `materialized-view`,
 * PostgreSQL `type` beside `domain`) is offered only the variants no sibling declares; the
 * backend acts on the resource kind, so a sibling's variant would be silently ignored.
 * `fixed` names the fields the host decides: the variant, when the kind declares one or
 * at most one remains; `variant` is that value, for the record.
 */
export function kindForm(bundle, resourceKind) {
  const shared = sharedKindForm(bundle, resourceKind);
  return {...shared, form: narrowToKind(shared.form, resourceKind)};
}

/**
 * The form without the fields that name other resource kinds (`resource_kinds` on a field), so a
 * form shared by several kinds shows each only its own fields. A form with no such field is returned as is.
 */
export function narrowToKind(form, resourceKind) {
  const applies = (field) => !Array.isArray(field.resource_kinds) || field.resource_kinds.includes(resourceKind);
  if(!form?.tabs || !form.tabs.some((tab) => (tab.fields || []).some((field) => !applies(field)))) return form;
  return {...form, tabs: form.tabs.map((tab) => ({...tab, fields: (tab.fields || []).filter(applies)}))};
}

/**
 * The draft after a field changed, with every `clear_when_hidden` field that the change hid reset to its
 * default (empty when it has none). Fields hidden before the change keep what they hold.
 */
export function clearHiddenFields(form, before, after) {
  let next = after;
  for(const tab of form?.tabs || []) {
    for(const field of tab.fields || []) {
      if(!field.clear_when_hidden || !Object.hasOwn(next, field.field_id)) continue;
      if(fieldVisible(field, before) && !fieldVisible(field, after)) {
        if(next === after) next = {...after};
        next[field.field_id] = field.default !== undefined ? field.default : '';
      }
    }
  }
  return next;
}

function sharedKindForm(bundle, resourceKind) {
  const form = formForKind(bundle, resourceKind);
  if(!form) return {form, fixed: [], variant: null};
  const own = bundle.kinds[resourceKind]?.variant;
  if(own) return {form, fixed: ['variant'], variant: own};
  const taken = new Set(Object.keys(bundle.kinds)
    .filter((kind) => kind !== resourceKind && bundle.kinds[kind].variant && formForKind(bundle, kind) === form)
    .map((kind) => bundle.kinds[kind].variant));
  let remaining = null;
  let only = null;
  const tabs = form.tabs.map((tab) => ({...tab, fields: tab.fields.map((field) => {
    if(field.field_id !== 'variant' || !field.ui_only || !taken.size) return field;
    const options = (field.options || []).filter((option) => !taken.has(option.value));
    remaining = options.length;
    only = options.length === 1 ? options[0].value : null;
    return {...field, options};
  })}));
  if(remaining === null) return {form, fixed: [], variant: null};
  return {form: {...form, tabs}, fixed: remaining <= 1 ? ['variant'] : [], variant: only};
}

/** Whether the shell should open the family editor for this kind. */
export function editorAvailable(bundle, resourceKind) {
  const form = formForKind(bundle, resourceKind);
  return Boolean(form && form.status !== 'pending' && form.tabs.some((tab) => tab.fields.length));
}

/** Evaluate a descriptor visible_when against the current draft. */
export function fieldVisible(field, draft={}) {
  const rule = field?.visible_when;
  const target = rule?.field || rule?.field_id;
  if(!rule || !target) return true;
  const value = draft[target];
  if(Object.hasOwn(rule, 'equals')) return value === rule.equals;
  if(Object.hasOwn(rule, 'not_equals')) return value !== rule.not_equals;
  if(Array.isArray(rule.in)) return rule.in.includes(value);
  if(Object.hasOwn(rule, 'truthy')) return Boolean(value) === Boolean(rule.truthy);
  return true;
}

/** Fields of a tab that apply in this mode and are visible for the draft. */
export function activeFields(fields, {mode='create', draft={}}={}) {
  return (fields || []).filter((field) =>
    (!field.modes || field.modes.includes(mode)) && fieldVisible(field, draft));
}

function readPath(root, path) {
  let node = root;
  for(const part of path) {
    if(node == null) return undefined;
    node = node[part];
  }
  return node;
}

/**
 * Notice for a verified runtime that is not the reference or a tested
 * version (server `version_support`); null when nothing needs saying.
 */
export function versionSupportNotice(support) {
  if(!support?.observed_version) return null;
  if(support.status === 'newer_than_tracked') {
    return `Server version ${support.observed_version} is newer than the versions this release ` +
      `was built against (reference ${support.reference_version}); only features known to work are offered.`;
  }
  if(support.status === 'untested_in_range') {
    return `Server version ${support.observed_version} is supported (${support.requirement}) but not ` +
      'separately tested; features are offered from the nearest older compatibility baseline.';
  }
  return null;
}

/**
 * Whether an option is offered on this connection (owner direction
 * 2026-10-29: surface every feature, filter per engine). A value the
 * resolver marked unavailable for the runtime version is not offered, and a
 * value declaring `requires_resource` is offered only when the endpoint
 * reports a resource of that kind with that native name.
 */
export function optionOffered(option, context={}, draft=null) {
  if(typeof option !== 'object' || option === null) return true;
  if(option.available === false) return false;
  if(draft && option.visible_when && !fieldVisible(option, draft)) return false;
  const required = option.requires_resource;
  if(!required) return true;
  const rows = context.resources?.[required.resource_kind] || [];
  return rows.some((row) => [row.display_name, row.native?.native_name, row.native?.name]
    .includes(required.native_name));
}

/**
 * Options for a select/multiselect/reference field.
 *
 * `context` carries whatever the host can supply: `dialect` (type lists,
 * collations, privileges), `catalog` (tablespaces, databases), `target`
 * (columns of the object being edited), `resources` (for reference pickers,
 * keyed by kind). `draft` resolves ["draft","columns"] to the names in the
 * current Columns grid. Path segments starting with `$` are substituted
 * from the draft (`$resource_kind`, `$object_type`).
 */
export function fieldOptions(field, {context={}, draft={}, resourceKind}={}) {
  if(Array.isArray(field.options) && field.options.length) {
    // An existing object's current value stays visible even when it is not
    // offered for new choices (for example a module not loaded this session).
    const current = draft?.[field.field_id];
    return field.options.filter((option) => optionOffered(option, context, draft) ||
      (current !== undefined && option?.value === current));
  }
  const from = field.option_values_from_reference;
  if(from) {
    // Values of the object chosen in another reference field (the columns of the referenced table).
    const chosen = draft?.[from.field];
    const row = chosen ? (context.resources?.[from.reference_kind] || []).find((candidate) =>
      candidate.display_name === chosen || candidate.resource_id === chosen ||
      (Array.isArray(candidate.display_path) && candidate.display_path.join('.') === chosen)) : undefined;
    const list = row ? readPath(row, from.path) : undefined;
    return Array.isArray(list) ? list.map((item) => {
      const value = item !== null && typeof item === 'object' ? item[from.pluck || 'name'] : item;
      return {value, label: String(value)};
    }).filter((option) => option.value !== undefined && option.value !== null) : [];
  }
  const path = field.option_values_path;
  if(Array.isArray(path) && path.length) {
    const [head, ...rest] = path;
    const substituted = rest.map((part) =>
      part === '$resource_kind' ? resourceKind : part.startsWith('$') ? draft[part.slice(1)] : part);
    let values;
    if(head === 'draft') {
      const rows = draft[substituted[0]];
      values = Array.isArray(rows) ? rows.map((row) => row?.name ?? row).filter(Boolean) : [];
    } else {
      values = readPath(context[head], substituted);
    }
    if(Array.isArray(values)) {
      return values.filter((item) => optionOffered(item, context)).map((item) => typeof item === 'object' && item !== null ?
        {value: item.value ?? item.name ?? item.resource_id, label: item.label ?? item.display_name ?? item.name ?? String(item.value)} :
        {value: item, label: String(item)});
    }
  }
  if(field.control === 'reference' && field.reference_kind) {
    const within = field.reference_within?.field;
    const owner = within ? draft?.[within] : undefined;
    const rows = (context.resources?.[field.reference_kind] || []).filter((row) => referenceOffered(field, row, context))
      // Offered only under the object chosen in another field (the columns of the index's table); none until it is chosen.
      .filter((row) => !within || (Boolean(owner) && Array.isArray(row.display_path) &&
        row.display_path.slice(0, -1).join('.') === owner));
    return rows.map((row) => ({value: referenceValue(field, row), label: row.display_name ?? row.label ?? String(row)}));
  }
  return [];
}

/**
 * Whether a reference picker offers a resource row. `reference_filter`
 * ({key, equals}) keeps rows whose dotted key equals the value; a row without
 * the key is not offered (nothing unconfirmed is offered). `reference_scope`
 * ({target_path_prefix: n}) keeps rows sharing the first n display_path
 * segments with the target resource (context.target_resource), such as the
 * backups of the target tablet's keyspace and shard.
 */
export function referenceOffered(field, row, context={}) {
  const filter = field.reference_filter;
  if(filter && readPath(row, String(filter.key).split('.')) !== filter.equals) return false;
  const size = field.reference_scope?.target_path_prefix;
  if(size) {
    const own = context.target_resource?.display_path;
    if(!Array.isArray(own) || !Array.isArray(row.display_path) || own.length < size) return false;
    if(own.slice(0, size).some((part, index) => row.display_path[index] !== part)) return false;
  }
  return true;
}

import {resolveSmartDefault} from './smartFieldDefaults';

const UNQUALIFIED_REFERENCE_KINDS = new Set([
  'schema',
  'role',
  'user',
  'database',
  'tablespace',
  'language',
  'access-method',
  'extension',
  'foreign-data-wrapper',
  'foreign-server',
]);

/**
 * The value a reference picker sends. Providers take object references as
 * dotted display paths (schema.name) unless the field names another part
 * (`reference_value`: display_name for engine names such as a tablet alias)
 * or the referenced kind is itself a top-level/unqualified SQL identifier
 * (such as `schema`, `role`, `tablespace`, or `language`, whose display_path
 * starts with the database or server name).
 */
export function referenceValue(field, row) {
  if(field.reference_value === 'display_name') return row.display_name ?? row.resource_id;
  if(field.reference_value === 'resource_id') return row.resource_id;
  if(!field.reference_value && UNQUALIFIED_REFERENCE_KINDS.has(field.reference_kind)) {
    return row.display_name ?? row.resource_id;
  }
  return Array.isArray(row.display_path) && row.display_path.length ? row.display_path.join('.') :
    row.display_name ?? row.resource_id ?? row.value ?? row;
}

/** Initial draft for a form in a mode, from field defaults and an existing record. */
export function initialDraft(form, {mode='create', record={}}={}) {
  const draft = {};
  for(const tab of form.tabs || []) {
    for(const field of tab.fields) {
      if(field.modes && !field.modes.includes(mode)) continue;
      const backendId = field.backend_field_id || field.field_id;
      // `record_derive` reads the state of an existing object; a new object has none, so its own default stands
      // (MariaDB's new-user form preselected "Unchanged", which the provider refuses on create).
      let existing = (mode === 'create' && field.record_derive) ? undefined : recordValue(field, record);
      if(existing === undefined) existing = readDotted(record, backendId);
      const smartDefault = resolveSmartDefault(field);
      // A native record can hold a number as text ("0"); a number control sends a number.
      if(field.control === 'number' && typeof existing === 'string') {
        if(existing.trim() === '') existing = undefined; // no value in the record: the field's own default applies
        else if(Number.isFinite(Number(existing)) && !isInexactWholeNumber(existing)) existing = Number(existing);
      }
      if(existing !== undefined && !(existing === '' && smartDefault !== undefined)) {
        draft[field.field_id] = field.control === 'grid' && Array.isArray(existing) ?
          existing.map((row, index) => gridRowFromRecord(field, row, index)) : existing;
      }
      else if(field.default !== undefined) draft[field.field_id] = field.default;
      else if(smartDefault !== undefined) draft[field.field_id] = smartDefault;
      else if(field.control === 'grid') draft[field.field_id] = [];
      else if(field.control === 'boolean') draft[field.field_id] = false;
    }
  }
  return draft;
}

/**
 * Re-key a flat backend payload (the servers API properties response, whose keys are
 * the form's backend_field_id) by form field_id, so initialDraft can pre-fill an edit.
 * JSON-text values arrive as strings for grid/keyvalue controls and are decoded.
 */
export function recordFromBackend(form, data={}) {
  const record = {};
  for(const tab of form.tabs || []) {
    for(const field of tab.fields) {
      const target = field.backend_field_id || field.field_id;
      let value = Object.hasOwn(data, target) ? data[target] : readDotted(data, target);
      if(value === undefined || value === null) continue;
      if(['grid', 'keyvalue'].includes(field.control) && typeof value === 'string') {
        try {
          value = JSON.parse(value);
        } catch {
          continue;
        }
      }
      record[field.field_id] = value;
    }
  }
  return record;
}

// Record truthiness: catalog flags arrive as '0'/'1' strings too.
const EMPTYISH = new Set([null, undefined, '', 0, '0', false, 'false', 'FALSE']);

/**
 * The record value that pre-fills a field or grid column, or undefined.
 * Order: record_derive rule, record_key (dotted path allowed), field_id.
 */
export function recordValue(field, record) {
  if(!record || typeof record !== 'object') return undefined;
  if(field.record_derive) {
    for(const rule of field.record_derive.cases || []) {
      const found = readPath(record, rule.key.split('.'));
      if('equals' in rule) {
        if(found !== undefined && found === rule.equals) return rule.value;
      } else if('matches' in rule) {
        if(typeof found === 'string' && new RegExp(rule.matches, 'si').test(found)) return rule.value;
      } else if(!EMPTYISH.has(found) === (rule.truthy ?? true)) {
        return rule.value;
      }
    }
    return field.record_derive.default;
  }
  let value = field.record_key ? readPath(record, field.record_key.split('.')) : undefined;
  if(value === undefined && Object.hasOwn(record, field.field_id)) value = record[field.field_id];
  if(value === undefined) return undefined;
  if(field.record_filter && Array.isArray(value)) {
    const rule = field.record_filter;
    value = value.filter((row) => row && typeof row === 'object' && readPath(row, rule.key.split('.')) === rule.equals);
  }
  if(field.record_pluck && Array.isArray(value)) {
    value = value.map((row) => (row && typeof row === 'object') ? row[field.record_pluck] : row);
  }
  if(field.record_pattern && typeof value === 'string') {
    const match = new RegExp(field.record_pattern, 'si').exec(value);
    if(match) value = match[1];
  }
  if(field.control === 'multiselect' && typeof value === 'string') value = value ? [value] : [];
  return field.record_truthy ? !EMPTYISH.has(value) : value;
}

/** A grid row pre-filled from an inspected record row, keyed by column record_key. */
export function gridRowFromRecord(field, row, index) {
  if(field.item_kind === 'string' && (typeof row !== 'object' || row === null)) {
    return {[field.columns?.[0]?.field_id || 'value']: row, _id: `${index}`};
  }
  if(!row || typeof row !== 'object') return row;
  const out = {...row};
  for(const column of field.columns || []) {
    const found = recordValue(column, row);
    if(found !== undefined) out[column.field_id] = found;
  }
  if(!out._id) out._id = `${index}`;
  return out;
}

function readDotted(record, path) {
  if(!path || !path.includes('.')) return undefined;
  return readPath(record, path.split('.'));
}

/** Required-field validation across visible fields; returns {field_id: message}. */
export function validateDraft(form, draft, {mode='create', baseline=null}={}) {
  const errors = {};
  for(const tab of form.tabs || []) {
    for(const field of activeFields(tab.fields, {mode, draft})) {
      if(field.readonly || field.available === false) continue;
      const value = draft[field.field_id];
      const empty = value === undefined || value === null || value === '' ||
        (Array.isArray(value) && value.length === 0);
      // In alter mode a required field the provider did not report (and the
      // user has not touched) is not the user's omission; only changes are checked.
      const untouched = mode === 'alter' && baseline !== null &&
        JSON.stringify(value ?? null) === JSON.stringify(baseline[field.field_id] ?? null);
      if(field.required && empty && !untouched) errors[field.field_id] = `${field.label} is required.`;
      if(field.control === 'number' && !empty && Number.isNaN(Number(value))) {
        errors[field.field_id] = `${field.label} must be a number.`;
      }
      if(field.control === 'grid' && Array.isArray(value)) {
        const cols = (field.columns && field.columns.length) ? field.columns :
          (field.item_kind === 'string' ? [{field_id: 'value', label: field.label, control: 'text', required: Boolean(field.required)}] : []);
        value.forEach((row, index) => {
          const rowObj = (typeof row === 'object' && row !== null) ? row : {value: row};
          for(const column of activeFields(cols, {mode, draft: {...draft, ...rowObj}})) {
            // A hidden or readonly column cannot be the user's omission.
            if(column.hidden || column.readonly) continue;
            if(column.required && (rowObj?.[column.field_id] === undefined || rowObj?.[column.field_id] === '')) {
              errors[`${field.field_id}[${index}].${column.field_id}`] = `${column.label} is required in row ${index + 1}.`;
            }
          }
        });
      }
    }
  }
  return errors;
}

/**
 * Diff two column grids into the add/drop/rename lists an ALTER path takes.
 * Rows are matched by a stable `_id` the editor assigns when it loads a
 * record (falling back to name); a changed name on a matched row is a rename.
 * A matched row whose other grid cells changed becomes an alter_columns entry
 * ({name, changes}, name after any rename; an emptied cell is null), so an
 * edit the provider cannot apply is refused there rather than lost here.
 * Only the grid's own columns are compared (`fields`; all keys when absent).
 */
export function diffColumns(before=[], after=[], fields=null) {
  const key = (row, index) => row?._id ?? `${row?.name ?? ''}#${index}`;
  const beforeByKey = new Map(before.map((row, index) => [key(row, index), row]));
  const afterKeys = new Set(after.map((row, index) => key(row, index)));
  const add_columns = [], rename_columns = [], alter_columns = [];
  const blank = (value) => value === undefined || value === null || value === '';
  const same = (left, right) => (blank(left) && blank(right)) || JSON.stringify(left) === JSON.stringify(right);
  for(const [index, row] of after.entries()) {
    const previous = beforeByKey.get(key(row, index));
    if(!previous) {
      add_columns.push(stripMeta(row));
      continue;
    }
    if(previous.name !== row.name && row.name) {
      rename_columns.push({from: previous.name, to: row.name});
    }
    const compared = (fields || [...new Set([...Object.keys(previous), ...Object.keys(row)])])
      .filter((id) => id !== 'name' && id !== '_id');
    const changes = {};
    for(const id of compared) {
      if(!same(previous[id], row[id])) changes[id] = blank(row[id]) ? null : row[id];
    }
    if(Object.keys(changes).length) alter_columns.push({name: row.name || previous.name, changes});
  }
  const drop_columns = before.filter((row, index) => !afterKeys.has(key(row, index))).map((row) => row.name);
  return {add_columns, drop_columns, rename_columns, alter_columns};
}

function stripMeta(row) {
  const copy = {};
  for(const [key, value] of Object.entries(row)) {
    if(key === '_id' || value === undefined || value === null || value === '') continue;
    copy[key] = value;
  }
  return copy;
}

/** An empty list, object or string: what a field with `empty_as_null` sends as null. */
function emptyValue(value) {
  if(value === '' || (Array.isArray(value) && !value.length)) return true;
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value) && !Object.keys(value).length;
}

/** Map a UI draft onto the provider's field ids (backend_field_id) for plan/apply. */
export function toBackendDraft(form, draft, {mode='create', baseline=null}={}) {
  const out = {};
  // A whole-definition alter (a Firebird routine) needs its parts together, but a comment-only edit must not resend them.
  const sameAsBaseline = (field) => JSON.stringify(draft[field.field_id] ?? null) === JSON.stringify(baseline?.[field.field_id] ?? null);
  const definitionChanged = mode === 'alter' && Boolean(baseline) && (form.tabs || []).some((tab) =>
    activeFields(tab.fields, {mode, draft}).some((field) => field.submit_unchanged_with_siblings &&
      Object.hasOwn(draft, field.field_id) && !sameAsBaseline(field)));
  for(const tab of form.tabs || []) {
    for(const field of activeFields(tab.fields, {mode, draft})) {
      if(!Object.hasOwn(draft, field.field_id) || field.ui_only || field.readonly) continue;
      let value = draft[field.field_id];
      if(field.wrap_list && !Array.isArray(value)) value = (value === undefined || value === null || value === '') ? [] : [value];
      if(mode === 'alter' && field.control === 'grid' && field.field_id === 'columns' && baseline) {
        // The Columns grid diff is what ALTER paths consume (design 6.1).
        const diff = diffColumns(baseline.columns || [], value || [],
          (field.columns || []).map((column) => column.field_id));
        for(const list of ['add_columns', 'drop_columns', 'rename_columns', 'alter_columns']) {
          if(diff[list].length) out[list] = diff[list];
        }
        continue;
      }
      if(mode === 'alter' && baseline && !field.submit_unchanged && !(field.submit_unchanged_with_siblings && definitionChanged) &&
          JSON.stringify(value ?? null) === JSON.stringify(baseline[field.field_id] ?? null)) {
        continue; // unchanged fields are not part of the ALTER set, required or not (the target names the object)
      }
      const target = field.backend_field_id || field.field_id;
      // The discriminator may hold spaces (PRIMARY KEY, FOREIGN KEY): Firebird's table form splits one backend list by kind.
      const bracket = target.match(/^([a-z0-9_]+)\[([a-z0-9_]+)=([^\]]+)\]$/i);
      if(bracket) {
        const [, list, key, discriminator] = bracket;
        out[list] = (out[list] || []).concat((Array.isArray(value) ? value : []).map((row) => ({[key]: discriminator, ...stripMeta(row)})));
        continue;
      }
      if(field.control === 'grid' && field.item_kind === 'string') {
        const column = field.columns?.[0]?.field_id || 'value';
        value = (Array.isArray(value) ? value : []).map((row) => (row && typeof row === 'object') ? row[column] : row)
          .filter((item) => item !== undefined && item !== null && item !== '');
      } else if(Array.isArray(value)) {
        value = value.map((row) => (row && typeof row === 'object' && '_id' in row) ? stripMeta(row) : row);
      }
      if(field.empty_as_null && emptyValue(value)) value = null;
      if(target.includes('.')) {
        const parts = target.split('.');
        let node = out;
        for(const part of parts.slice(0, -1)) node = (node[part] = node[part] || {});
        node[parts.at(-1)] = value;
      } else {
        out[target] = value;
      }
    }
  }
  return out;
}

/**
 * Map an OperationDialog's values onto the provider draft, as toBackendDraft
 * does for editors: string grids become plain lists, grid rows lose their
 * _id, dotted backend ids nest. A typed-name confirmation travels as-is.
 */
export function toOperationDraft(operation, values) {
  const out = toBackendDraft({tabs: [{fields: operation.fields || []}]}, values);
  if(Object.hasOwn(values, 'confirmation')) out.confirmation = values.confirmation;
  return out;
}

/** Categorised menu for a resource kind, in the fixed category order. */
export function menuForKind(bundle, resourceKind, {connected=true, childKinds=[]}={}) {
  const kind = bundle?.kinds?.[resourceKind];
  if(!kind) return [];
  const items = {};
  const add = (category, item) => (items[category] = items[category] || []).push(item);
  for(const child of childKinds) add('create', {id: `create:${child}`, label: childLabel(bundle, child), operation_id: 'create', resource_kind: child, tier: 1});
  add('open', {id: 'open:properties', label: 'Properties', action: 'properties'});
  for(const op of kind.tier1) {
    if(['inspect', 'insert', 'update', 'delete', 'create'].includes(op)) continue;
    add(TIER1_MENU[op] || 'lifecycle', {id: `op:${op}`, label: tier1Label(op), operation_id: op, resource_kind: resourceKind, tier: 1, enabled: connected});
  }
  for(const op of kind.operations) {
    add(op.menu?.category || 'maintenance', {id: `op:${op.operation_id}`, label: op.title, operation_id: op.operation_id,
      resource_kind: resourceKind, tier: op.tier, enabled: connected && op.available !== false,
      disabled_reason: op.unavailable_reason, submenu: op.menu?.submenu, order: op.menu?.order ?? 0});
  }
  add('refresh', {id: 'refresh', label: 'Refresh', action: 'refresh'});
  return MENU_CATEGORIES
    .filter((entry) => items[entry.category]?.length)
    .map((entry) => ({...entry, items: items[entry.category].sort((a, b) => (a.order ?? 0) - (b.order ?? 0))}));
}

function tier1Label(op) {
  return {alter: 'Edit...', rename: 'Rename...', drop: 'Drop...', comment: 'Comment...', truncate: 'Truncate...',
    grant: 'Grant...', revoke: 'Revoke...', create_or_alter: 'Create or alter...', recreate: 'Recreate...'}[op] ||
    op.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase()) + '...';
}

function childLabel(bundle, kind) {
  const entry = bundle?.kinds?.[kind];
  return (entry?.title || kind).replace(/-/g, ' ').replace(/^./, (c) => c.toUpperCase()) + '...';
}

/**
 * Build the editor option context for an engine from its bundle options and
 * the endpoint's resources: `dialect` lists come from options.json,
 * `catalog` lists from resources of the kinds options.json names, and
 * `resources` (for reference pickers) are grouped by kind.
 */
export function buildOptionContext(bundle, resources=[]) {
  const byKind = {};
  for(const resource of resources) {
    (byKind[resource.resource_kind] = byKind[resource.resource_kind] || []).push(resource);
  }
  const catalog = {};
  for(const [key, source] of Object.entries(bundle?.options?.catalog || {})) {
    const rows = byKind[source.resource_kind] || [];
    catalog[key] = rows.map((row) => ({
      value: row[source.value || 'display_name'] ?? row.display_name,
      label: row[source.label || 'display_name'] ?? row.display_name,
    }));
  }
  return {dialect: bundle?.options?.dialect || {}, catalog, resources: byKind, bundle};
}

/**
 * The OperationDialog's option context: the editor's (dialect, catalog and
 * reference resources) plus the resource the operation targets, which
 * reference_scope compares against.
 */
export function operationContext(bundle, resources=[], target=null) {
  return {...buildOptionContext(bundle, resources), target_resource: target};
}
