/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Engine settings (docs/HEALTH_REPORTER.md 5.1 HR-NAG-CFG-14, table 5.11): every main-configuration option of Nagios Core with what Studio does with it. Only the options
// the engine reads today can be changed here; the rest are shown with their value and why they are not changeable. A change takes effect when the engine next starts.
// The defaults in the table were written from memory and are marked unverified in the specification.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {TextField} from '../../primitives/Field';
import {healthError} from './healthClient';

const FATE = () => ({Mapped: gettext('Has a field'), Kept: gettext('Kept as written'), Skipped: gettext('Not used by Studio'), Obsolete: gettext('Obsolete in Nagios 4'), Unknown: gettext('Not in the table')});

function Row({client, item, onSaved, setMessage}) {
  const [value, setValue] = useState(item.value ?? '');
  useEffect(() => setValue(item.value ?? ''), [item.value]);
  const run = async (work) => { setMessage(null); try { await work(); onSaved(); } catch (e) { setMessage(healthError(e).message); } };
  return (
    <tr>
      <td><code>{item.name}</code></td>
      <td>{FATE()[item.disposition] || item.disposition}{item.in_effect ? ` (${gettext('the engine reads it')})` : ''}</td>
      <td>{item.editable
        ? <TextField aria-label={item.name} value={value} placeholder={item.default} onChange={(e) => setValue(e.target.value)} />
        : (item.value ?? '')}{item.repeats ? ` (${gettext('set more than once; the last counts')})` : ''}</td>
      <td>{item.default}</td>
      <td>{item.field || item.note}</td>
      <td>{item.editable ? <>
        <Button aria-label={`${gettext('Save')} ${item.name}`} onClick={() => run(() => client.setOption(item.name, value))}>{gettext('Save')}</Button>
        {item.value !== null ? <Button aria-label={`${gettext('Use default for')} ${item.name}`} onClick={() => run(() => client.resetOption(item.name))}>{gettext('Use default')}</Button> : null}</> : null}</td>
    </tr>
  );
}
Row.propTypes = {client: PropTypes.object.isRequired, item: PropTypes.object.isRequired, onSaved: PropTypes.func.isRequired, setMessage: PropTypes.func.isRequired};

export default function SettingsPanel({client}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState(null);
  const [filter, setFilter] = useState('');
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    client.options().then((a) => { if (live) { setData(a); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, tick]);
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!data) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const shown = data.items.filter((i) => !filter || i.name.includes(filter.toLowerCase()) || (i.field || '').toLowerCase().includes(filter.toLowerCase()));
  return (
    <Box data-testid="health-settings" sx={{padding: 2}}>
      <p role="status" style={{margin: '0 0 8px'}}>
        {gettext('Only options the engine reads today can be changed here, and a change takes effect when the engine next starts. Commands, event handlers, notices and the passive listener stay off; nothing here switches them on.')}
        {data.can_edit ? '' : ` ${gettext('Changing needs the permission to edit the configuration.')}`}
      </p>
      <TextField label={gettext('Find an option')} value={filter} onChange={(e) => setFilter(e.target.value)} />
      {message ? <div role="alert">{message}</div> : null}
      <table aria-label={gettext('Main configuration options')} style={{borderCollapse: 'collapse', width: '100%'}}>
        <thead><tr>{[gettext('Option'), gettext('Studio'), gettext('Value'), gettext('Nagios default'), gettext('Where or why'), ''].map((h, i) => <th key={i} scope="col" style={{textAlign: 'left'}}>{h}</th>)}</tr></thead>
        <tbody>{shown.map((item) => <Row key={item.name} client={client} item={data.can_edit ? item : {...item, editable: false}} onSaved={reload} setMessage={setMessage} />)}</tbody>
      </table>
    </Box>
  );
}
SettingsPanel.propTypes = {client: PropTypes.object.isRequired};
