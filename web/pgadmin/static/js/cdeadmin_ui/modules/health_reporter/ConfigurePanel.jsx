/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Configure (docs/HEALTH_REPORTER.md 5.1, HR-NAG-CFG-01 to 04, CFG-15, HR-NAG-VIEW-07): the objects the engine holds, with what each ends up with after templates and where
// each value came from, forms to add, change, copy and remove hosts, services and groups, and the check of the whole configuration. Reading needs only the sign-in; changing
// needs the permission to edit the configuration. A change that would add an error is refused with the reason and nothing is kept. The running engine reads the
// configuration when it starts, so a change takes effect at its next start.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {MultiSelect} from '../../primitives/AdvancedControls';
import TimePeriodFields, {periodKeys} from './TimePeriodFields';
import {fieldsFor, joinCall, joinList, splitCall, splitList} from './configFields';
import {CommandBinder} from './healthCommands';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';

export const KINDS = [['host', gettext('Hosts')], ['service', gettext('Services')], ['hostgroup', gettext('Host groups')], ['servicegroup', gettext('Service groups')],
  ['template', gettext('Templates')], ['contact', gettext('Contacts')], ['contactgroup', gettext('Contact groups')], ['timeperiod', gettext('Time periods')], ['command', gettext('Commands')],
  ['servicedependency', gettext('Service dependencies')], ['hostdependency', gettext('Host dependencies')], ['serviceescalation', gettext('Service escalations')], ['hostescalation', gettext('Host escalations')]];

const EXTRA_HINT = () => gettext('Other attributes');

function Typed({field, values, set, names, template, kind}) {
  const raw = values[field.name] ?? '';
  const pool = field.pick === 'template' ? (names[`template:${kind}`] || []) : (names[field.pick] || []);
  const unknown = (name) => !pool.includes(name);
  if (field.type === 'one') {
    const options = [{value: '', label: gettext('(none)')}, ...[...new Set([...pool, ...(raw && unknown(raw) ? [raw] : [])])].map((n) => ({value: n, label: n}))];
    return <Select label={field.label} value={raw} options={options} onChange={(v) => set(field.name, v)} validationMessage={raw && unknown(raw) ? `${raw} ${gettext('is not defined')}` : undefined} />;
  }
  if (field.type === 'many') {
    const picked = splitList(raw);
    const bad = picked.filter((n) => n !== '*' && !n.startsWith('!') && unknown(n));
    return <MultiSelect label={field.label} options={[...new Set([...pool, ...picked])]} value={picked} onChange={(v) => set(field.name, joinList(v))} validationMessage={bad.length ? `${bad.join(', ')} ${gettext('is not defined')}` : undefined} />;
  }
  if (field.type === 'call') {
    const [name, args] = splitCall(raw);
    const options = [{value: '', label: gettext('(none)')}, ...[...new Set([...pool, ...(name && unknown(name) ? [name] : [])])].map((n) => ({value: n, label: n}))];
    return (<Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
      <Select label={field.label} value={name} options={options} onChange={(v) => set(field.name, joinCall(v, args))} validationMessage={name && unknown(name) ? `${name} ${gettext('is not defined')}` : undefined} />
      <TextField label={gettext('Arguments (separated by !)')} value={args} onChange={(e) => set(field.name, joinCall(name, e.target.value))} /></Box>);
  }
  return <TextField label={field.label} type={field.type === 'number' ? 'number' : 'text'} required={Boolean(field.required) && !template} helperText={field.help} value={raw} onChange={(e) => set(field.name, e.target.value)} />;
}
Typed.propTypes = {field: PropTypes.object.isRequired, values: PropTypes.object.isRequired, set: PropTypes.func.isRequired, names: PropTypes.object.isRequired, template: PropTypes.bool, kind: PropTypes.string};

function Editor({client, kind, index, onDone, onClose}) {
  const [detail, setDetail] = useState(null);
  const [values, setValues] = useState(null);
  const [extra, setExtra] = useState([]);
  const [names, setNames] = useState({});
  const [message, setMessage] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [copy, setCopy] = useState('');
  const template = kind === 'template' || Boolean(detail?.template);
  const type = detail?.type || (kind === 'template' ? 'host' : kind);
  const fields = fieldsFor(type, template);
  useEffect(() => {
    let live = true;
    setMessage(null);
    client.configNames().then((a) => { if (live) setNames(a); }).catch(() => {});
    if (index === null) { setDetail(null); setValues(kind === 'template' ? {register: '0'} : {}); setExtra([]); return () => { live = false; }; }
    client.configObject(index).then((answer) => { if (live) { setDetail(answer); setValues(answer.attrs); setExtra([]); } }).catch((e) => { if (live) setMessage(healthError(e).message); });
    return () => { live = false; };
  }, [client, kind, index]);
  if (!values) return <Box sx={{padding: 2}}>{message || gettext('Reading…')}</Box>;
  const isPeriod = type === 'timeperiod';
  const typed = new Set([...fields.map((f) => f.name), 'register', ...(isPeriod ? periodKeys(values) : [])]);
  const others = Object.keys(values).filter((name) => !typed.has(name) && name !== '__newDate');
  const set = (name, value) => setValues({...values, [name]: value});
  const attrs = () => {
    const out = Object.fromEntries(Object.entries(values).filter(([name, value]) => name !== '__newDate' && String(value).trim() !== ''));
    extra.forEach(([name, value]) => { if (name.trim() && String(value).trim() !== '') out[name.trim()] = value; });
    return out;
  };
  const guard = async (work) => { setMessage(null); try { await work(); } catch (e) { setMessage(healthError(e).message); } };
  const save = () => guard(async () => { if (index === null) await client.configAdd(type, attrs()); else await client.configSave(index, attrs()); onDone(); });
  const origin = (name) => (detail && detail.attrs[name] === undefined && detail.sources[name] ? `${gettext('from')} ${detail.sources[name]}: ${detail.effective[name]}` : '');
  return (
    <Box component="section" aria-label={gettext('Object')} data-testid="health-config-editor" sx={{padding: 2, borderTop: '1px solid', borderColor: 'divider'}}>
      <Stack sx={{gap: 1}}>
        <h3 style={{margin: 0}}>{index === null ? gettext('New') : detail?.label}</h3>
        {fields.map((field) => (
          <Box key={field.name}>
            <Typed field={field} values={values} set={set} names={names} template={template} kind={type} />
            {origin(field.name) ? <div style={{opacity: 0.8}}>{origin(field.name)}</div> : null}
          </Box>))}
        {isPeriod ? <TimePeriodFields values={values} set={set} setValues={setValues} /> : null}
        {others.length || extra.length ? <h4 style={{margin: '8px 0 0'}}>{EXTRA_HINT()}</h4> : null}
        <table aria-label={gettext('Attributes')} style={{borderCollapse: 'collapse'}}><tbody>
          {others.map((name) => (
            <tr key={name}><td>{name}</td><td><TextField aria-label={name} value={values[name]} onChange={(e) => set(name, e.target.value)} /></td></tr>))}
          {extra.map(([name, value], i) => (
            <tr key={`new${i}`}><td><TextField aria-label={gettext('Attribute name')} value={name} onChange={(e) => setExtra(extra.map((r, j) => (j === i ? [e.target.value, r[1]] : r)))} /></td>
              <td><TextField aria-label={gettext('Value')} value={value} onChange={(e) => setExtra(extra.map((r, j) => (j === i ? [r[0], e.target.value] : r)))} /></td></tr>))}
        </tbody></table>
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          <Button onClick={() => setExtra([...extra, ['', '']])}>{gettext('Add attribute')}</Button>
          <Button intent="primary" onClick={save}>{index === null ? gettext('Add') : gettext('Save')}</Button>
          <Button onClick={onClose}>{gettext('Close')}</Button>
        </Box>
        {index !== null ? (
          <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end', flexWrap: 'wrap'}}>
            <TextField label={gettext('Name of the copy')} value={copy} onChange={(e) => setCopy(e.target.value)} />
            <Button disabled={!copy.trim()} onClick={() => guard(async () => { await client.configDuplicate(index, copy.trim()); onDone(); })}>{gettext('Duplicate')}</Button>
            {confirmDelete
              ? <Button intent="danger" onClick={() => guard(async () => { await client.configDelete(index); onDone(); onClose(); })}>{gettext('Confirm delete')}</Button>
              : <Button onClick={() => setConfirmDelete(true)}>{gettext('Delete')}</Button>}
          </Box>) : null}
        {detail && detail.templates.length ? <div>{gettext('Uses templates')}: {detail.templates.join(', ')}</div> : null}
        {message ? <div role="alert">{message}</div> : null}
      </Stack>
    </Box>
  );
}
Editor.propTypes = {client: PropTypes.object.isRequired, kind: PropTypes.string.isRequired, index: PropTypes.number, onDone: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired};

export default function ConfigurePanel({client, selection}) {
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [error, setError] = useState(null);
  const [tick, setTick] = useState(0);
  const kind = selection.cfgKind;
  const reload = useCallback(() => { setTick((n) => n + 1); healthSelection.changed(); }, []);
  useEffect(() => {
    let live = true;
    client.configSummary().then((a) => { if (live) { setSummary(a); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    client.configObjects(kind === 'template' ? 'host' : kind, kind === 'template').then((a) => { if (live) setItems(a.items); }).catch(() => {});
    return () => { live = false; };
  }, [client, kind, tick]);
  const can = Boolean(summary?.can_edit);
  const commands = {'health.cfg.check': () => reload(), 'health.cfg.edit': selection.cfgIndex !== null ? () => healthSelection.set({cfgNew: null}) : null};
  ['host', 'service', 'hostgroup', 'servicegroup', 'template'].forEach((k) => { commands[`health.cfg.add.${k}`] = can ? () => healthSelection.set({cfgKind: k, cfgIndex: null, cfgNew: k}) : null; });
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!summary) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const editing = selection.cfgNew || selection.cfgIndex !== null;
  return (
    <Box data-testid="health-configure">
      <CommandBinder commands={commands} />
      <Box sx={{padding: 2}}>
        <p role="status" style={{margin: '0 0 8px'}}>
          {summary.counts.total} {gettext('definitions')}, {summary.counts.templates} {gettext('templates')}. {summary.errors} {gettext('errors')}, {summary.warnings} {gettext('warnings')} {gettext('in the configuration check')}.
          {' '}{can ? gettext('A change takes effect when the engine next starts.') : gettext('You can read the configuration; changing it needs the permission to edit it.')}
        </p>
        {summary.findings.length ? (
          <details><summary>{gettext('Configuration check')}</summary>
            <table aria-label={gettext('Configuration check')} style={{borderCollapse: 'collapse', width: '100%'}}><tbody>
              {summary.findings.map((f, i) => <tr key={i}><td>{f.severity === 'error' ? gettext('Error') : gettext('Warning')}</td><td>{f.message}</td><td>{f.file ? `${f.file}${f.line ? `:${f.line}` : ''}` : ''}</td></tr>)}
            </tbody></table></details>) : <div>{gettext('The configuration check found nothing to report.')}</div>}
      </Box>
      <Box role="tablist" aria-label={gettext('Kinds of object')} sx={{display: 'flex', gap: 1, padding: 1, flexWrap: 'wrap'}}>
        {KINDS.map(([id, label]) => (
          <Button key={id} role="tab" aria-selected={kind === id} intent={kind === id ? 'primary' : 'neutral'}
            onClick={() => healthSelection.set({cfgKind: id, cfgIndex: null, cfgNew: null})}>{label}{id !== 'template' && summary.counts.by_type[id] !== undefined ? ` (${summary.counts.by_type[id]})` : ''}</Button>))}
      </Box>
      <Box sx={{padding: 1}}>
        {items.length === 0 ? <div>{gettext('None.')}</div> : (
          <table aria-label={gettext('Objects')} style={{borderCollapse: 'collapse', width: '100%'}}>
            <thead><tr><th scope="col" style={{textAlign: 'left'}}>{gettext('Name')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Address')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Uses')}</th>
              <th scope="col" style={{textAlign: 'left'}}>{gettext('Check command')}</th><th scope="col" style={{textAlign: 'left'}}>{gettext('Where defined')}</th><th scope="col" /></tr></thead>
            <tbody>{items.map((item) => (
              <tr key={item.index} aria-selected={selection.cfgIndex === item.index}>
                <td>{item.label || item.name}</td><td>{item.address}</td><td>{item.uses}</td><td>{item.command}</td><td>{item.file}{item.line ? `:${item.line}` : ''}</td>
                <td><Button aria-label={`${gettext('Open')} ${item.label || item.name}`} onClick={() => healthSelection.set({cfgIndex: item.index, cfgNew: null})}>{can ? gettext('Edit') : gettext('Show')}</Button></td></tr>))}</tbody>
          </table>)}
      </Box>
      {editing ? (
        <Editor key={`${kind}-${selection.cfgNew || selection.cfgIndex}`} client={client} kind={selection.cfgNew || kind} index={selection.cfgNew ? null : selection.cfgIndex}
          onDone={() => { healthSelection.set({cfgIndex: null, cfgNew: null}); reload(); }} onClose={() => healthSelection.set({cfgIndex: null, cfgNew: null})} />) : null}
    </Box>
  );
}
ConfigurePanel.propTypes = {client: PropTypes.object.isRequired, selection: PropTypes.object.isRequired};
