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
import {CommandBinder} from './healthCommands';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';

export const KINDS = [['host', gettext('Hosts')], ['service', gettext('Services')], ['hostgroup', gettext('Host groups')], ['servicegroup', gettext('Service groups')],
  ['template', gettext('Templates')], ['contact', gettext('Contacts')], ['contactgroup', gettext('Contact groups')], ['timeperiod', gettext('Time periods')], ['command', gettext('Commands')],
  ['servicedependency', gettext('Service dependencies')], ['hostdependency', gettext('Host dependencies')], ['serviceescalation', gettext('Service escalations')], ['hostescalation', gettext('Host escalations')]];
const PRESETS = {
  host: ['host_name', 'alias', 'address', 'parents', 'hostgroups', 'use', 'check_command', 'check_period', 'check_interval', 'retry_interval', 'max_check_attempts'],
  service: ['host_name', 'service_description', 'use', 'check_command', 'check_period', 'check_interval', 'retry_interval', 'max_check_attempts', 'servicegroups'],
  hostgroup: ['hostgroup_name', 'alias', 'members'], servicegroup: ['servicegroup_name', 'alias', 'members'],
  template: ['name', 'register', 'use', 'check_command', 'check_period', 'check_interval', 'retry_interval', 'max_check_attempts'],
};

export function rowsOf(attrs, kind) {
  const present = Object.keys(attrs || {});
  const preset = PRESETS[kind] || [];
  return [...preset, ...present.filter((name) => !preset.includes(name))].map((name) => [name, (attrs || {})[name] ?? (name === 'register' ? '0' : '')]);
}

function Editor({client, kind, index, onDone, onClose}) {
  const [detail, setDetail] = useState(null);
  const [rows, setRows] = useState(null);
  const [message, setMessage] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [copy, setCopy] = useState('');
  useEffect(() => {
    let live = true;
    setMessage(null);
    if (index === null) { setDetail(null); setRows(rowsOf({}, kind)); return undefined; }
    client.configObject(index).then((answer) => { if (live) { setDetail(answer); setRows(rowsOf(answer.attrs, answer.template ? 'template' : answer.type)); } }).catch((e) => { if (live) setMessage(healthError(e).message); });
    return () => { live = false; };
  }, [client, kind, index]);
  if (!rows) return <Box sx={{padding: 2}}>{message || gettext('Reading…')}</Box>;
  const attrs = () => Object.fromEntries(rows.filter(([name, value]) => name.trim() && String(value).trim() !== '').map(([name, value]) => [name.trim(), value]));
  const guard = async (work) => { setMessage(null); try { await work(); } catch (e) { setMessage(healthError(e).message); } };
  const type = kind === 'template' ? 'host' : kind;
  const save = () => guard(async () => { if (index === null) await client.configAdd(type, attrs()); else await client.configSave(index, attrs()); onDone(); });
  return (
    <Box component="section" aria-label={gettext('Object')} data-testid="health-config-editor" sx={{padding: 2, borderTop: '1px solid', borderColor: 'divider'}}>
      <Stack sx={{gap: 1}}>
        <h3 style={{margin: 0}}>{index === null ? gettext('New') : detail?.label}</h3>
        <table aria-label={gettext('Attributes')} style={{borderCollapse: 'collapse'}}><tbody>
          {rows.map(([name, value], i) => (
            <tr key={i}><td>{PRESETS[kind]?.includes(name) || detail?.attrs?.[name] !== undefined ? name : <TextField aria-label={gettext('Attribute name')} value={name} onChange={(e) => setRows(rows.map((r, j) => (j === i ? [e.target.value, r[1]] : r)))} />}</td>
              <td><TextField aria-label={name || gettext('Value')} value={value} onChange={(e) => setRows(rows.map((r, j) => (j === i ? [r[0], e.target.value] : r)))} /></td>
              <td style={{opacity: 0.8}}>{detail && detail.sources[name] && !(detail.attrs[name] !== undefined) ? `${gettext('from')} ${detail.sources[name]}: ${detail.effective[name]}` : ''}</td></tr>))}
        </tbody></table>
        <Box sx={{display: 'flex', gap: 1, flexWrap: 'wrap'}}>
          <Button onClick={() => setRows([...rows, ['', '']])}>{gettext('Add attribute')}</Button>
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
