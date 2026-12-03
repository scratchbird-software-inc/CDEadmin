/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// A typed editor for a structured value (named entries and lists), used where
// a form used to show a raw JSON text box. The value still travels as JSON
// text, so it is a drop-in for TextArea: onChange receives {target: {value}}.
// Each entry is edited as text, a number, yes/no, a group of named entries
// or a list; nothing here asks the person to type braces or quotes.

import {useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from './Button';
import {NumberField, TextField} from './Field';
import {Checkbox, Select} from './Choice';

let nextId = 1;
const newId = () => `sv${nextId++}`;

const KINDS = [
  {value: 'text', label: 'Text'},
  {value: 'number', label: 'Number'},
  {value: 'bool', label: 'Yes / no'},
  {value: 'group', label: 'Group of named entries'},
  {value: 'list', label: 'List'},
  {value: 'none', label: 'Not set'},
];

function fromJson(value) {
  if(Array.isArray(value)) {
    return {id: newId(), kind: 'list', items: value.map(fromJson)};
  }
  if(value && typeof value === 'object') {
    return {id: newId(), kind: 'group',
      entries: Object.entries(value).map(([key, item]) => ({id: newId(), key, node: fromJson(item)}))};
  }
  if(typeof value === 'number') return {id: newId(), kind: 'number', value};
  if(typeof value === 'boolean') return {id: newId(), kind: 'bool', value};
  if(value === null || value === undefined) return {id: newId(), kind: 'none'};
  return {id: newId(), kind: 'text', value: String(value)};
}

function toJson(node) {
  switch(node.kind) {
  case 'group': {
    const out = {};
    node.entries.forEach(({key, node: child}) => { if(key.trim()) out[key.trim()] = toJson(child); });
    return out;
  }
  case 'list': return node.items.map(toJson);
  case 'number': return node.value === '' || node.value === undefined ? 0 : Number(node.value);
  case 'bool': return Boolean(node.value);
  case 'none': return null;
  default: return node.value ?? '';
  }
}

function blank(kind) {
  switch(kind) {
  case 'group': return {id: newId(), kind, entries: []};
  case 'list': return {id: newId(), kind, items: []};
  case 'number': return {id: newId(), kind, value: 0};
  case 'bool': return {id: newId(), kind, value: false};
  case 'none': return {id: newId(), kind};
  default: return {id: newId(), kind: 'text', value: ''};
  }
}

function parse(text, shape) {
  try {
    if(String(text ?? '').trim()) {
      const value = JSON.parse(text);
      if(value && typeof value === 'object') return fromJson(value);
    }
  } catch {
    // An unreadable value starts again from empty rather than showing broken text.
  }
  return blank(shape);
}

function convert(node, kind) {
  if(node.kind === kind) return node;
  const fresh = blank(kind);
  fresh.id = node.id;
  if(kind === 'text' && node.value !== undefined) fresh.value = String(node.value);
  if(kind === 'number' && Number.isFinite(Number(node.value))) fresh.value = Number(node.value);
  return fresh;
}

function Node({node, onChange, disabled, depth}) {
  const indent = {marginLeft: depth ? 12 : 0, paddingLeft: depth ? 8 : 0,
    borderLeft: depth ? '1px solid var(--sr-border, rgba(128,128,128,0.3))' : 'none'};
  const kindPicker = <Select label="Type" size="small" value={node.kind} options={KINDS}
    disabled={disabled} onChange={(kind) => onChange(convert(node, kind))} />;
  const nestedPicker = depth > 0 ? <div style={{maxWidth: 220, marginBottom: 6}}>{kindPicker}</div> : null;
  if(node.kind === 'group') {
    const setEntry = (id, patch) => onChange({...node, entries: node.entries.map(
      (entry) => entry.id === id ? {...entry, ...patch} : entry)});
    return <div style={indent}>
      {nestedPicker}
      {node.entries.map((entry) => <div key={entry.id}
        style={{display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'flex-start', marginBottom: 6}}>
        <div style={{flex: '1 1 130px', minWidth: 110}}>
          <TextField label="Name" size="small" value={entry.key} disabled={disabled}
            onChange={(event) => setEntry(entry.id, {key: event.target.value})} />
        </div>
        <div style={{flex: '2 1 200px', minWidth: 140}}>
          <Node node={entry.node} disabled={disabled} depth={depth + 1}
            onChange={(next) => setEntry(entry.id, {node: next})} />
        </div>
        <Button disabled={disabled} onClick={() => onChange({...node,
          entries: node.entries.filter((item) => item.id !== entry.id)})}>Remove</Button>
      </div>)}
      <Button disabled={disabled} onClick={() => onChange({...node,
        entries: [...node.entries, {id: newId(), key: '', node: blank('text')}]})}>Add entry</Button>
    </div>;
  }
  if(node.kind === 'list') {
    const setItem = (id, next) => onChange({...node, items: node.items.map(
      (item) => item.id === id ? next : item)});
    return <div style={indent}>
      {nestedPicker}
      {node.items.map((item, index) => <div key={item.id}
        style={{display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'flex-start', marginBottom: 6}}>
        <span style={{width: 22, paddingTop: 8, opacity: 0.7}}>{index + 1}.</span>
        <div style={{flex: '1 1 200px', minWidth: 140}}>
          <Node node={item} disabled={disabled} depth={depth + 1}
            onChange={(next) => setItem(item.id, next)} />
        </div>
        <Button disabled={disabled} onClick={() => onChange({...node,
          items: node.items.filter((other) => other.id !== item.id)})}>Remove</Button>
      </div>)}
      <Button disabled={disabled} onClick={() => onChange({...node,
        items: [...node.items, blank(node.itemKind || 'group')]})}>Add item</Button>
    </div>;
  }
  let control = null;
  if(node.kind === 'number') {
    control = <NumberField label="Value" size="small" value={node.value} disabled={disabled}
      onChange={(event) => onChange({...node, value: event.target.value})} />;
  } else if(node.kind === 'bool') {
    control = <Checkbox label="Yes" checked={Boolean(node.value)} disabled={disabled}
      onChange={(checked) => onChange({...node, value: Boolean(checked)})} />;
  } else if(node.kind === 'text') {
    control = <TextField label="Value" size="small" value={node.value ?? ''} disabled={disabled}
      onChange={(event) => onChange({...node, value: event.target.value})} />;
  }
  return <div style={{display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'flex-start'}}>
    <div style={{flex: '1 1 150px', minWidth: 120}}>{kindPicker}</div>
    {control && <div style={{flex: '2 1 150px', minWidth: 120}}>{control}</div>}
  </div>;
}

Node.propTypes = {
  node: PropTypes.object.isRequired, onChange: PropTypes.func.isRequired,
  disabled: PropTypes.bool, depth: PropTypes.number,
};

/**
 * `shape` is the kind used when the value is empty: 'group' or 'list'.
 * `blankWhenEmpty` reports an empty value as '' (for an optional reference).
 */
export function StructuredField({label, value, onChange, shape = 'group', disabled = false,
  blankWhenEmpty = false, helperText}) {
  const [tree, setTree] = useState(() => parse(value, shape));
  const lastEmitted = useRef(value);
  useEffect(() => {
    if(value !== lastEmitted.current) {
      lastEmitted.current = value;
      setTree(parse(value, shape));
    }
  }, [value, shape]);
  const commit = (next) => {
    setTree(next);
    const json = toJson(next);
    const empty = Array.isArray(json) ? json.length === 0 : Object.keys(json).length === 0;
    const text = blankWhenEmpty && empty ? '' : JSON.stringify(json);
    lastEmitted.current = text;
    onChange({target: {value: text}});
  };
  return <fieldset style={{border: '1px solid var(--sr-border, rgba(128,128,128,0.3))',
    borderRadius: 6, padding: '6px 10px', margin: 0, minWidth: 0}}>
    {label && <legend style={{fontSize: '0.75rem', padding: '0 4px'}}>{label}</legend>}
    <Node node={tree} onChange={commit} disabled={disabled} depth={0} />
    {helperText && <div style={{fontSize: '0.7rem', opacity: 0.7, marginTop: 4}}>{helperText}</div>}
  </fieldset>;
}

StructuredField.propTypes = {
  label: PropTypes.node, value: PropTypes.string, onChange: PropTypes.func.isRequired,
  shape: PropTypes.oneOf(['group', 'list']), disabled: PropTypes.bool,
  blankWhenEmpty: PropTypes.bool, helperText: PropTypes.node,
};

export default StructuredField;
