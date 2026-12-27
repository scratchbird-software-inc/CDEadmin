/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The global control panel (HR-NAG-CTL-04, HR-D30): switch checks, notifications or flap detection off for everything, and list the objects whose own switch differs from the global one.
// Switches are state, kept over a restart and left out of the Nagios export. Changing needs the permission to switch features, which an administrator holds.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {healthError} from './healthClient';
import {healthSelection} from './healthSelection';
import {SWITCHES} from './switchNames';

export default function ControlPanel({client}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState(null);
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  useEffect(() => {
    let live = true;
    client.switches().then((a) => { if (live) { setData(a); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, tick]);
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!data) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const set = async (key, name, value) => { setMessage(null); try { await client.setSwitch(key, name, value); reload(); } catch (e) { setMessage(healthError(e).message); } };
  const text = Object.fromEntries(SWITCHES());
  return (
    <Box data-testid="health-control" sx={{padding: 2}}>
      <p role="status" style={{margin: '0 0 8px'}}>{gettext('A feature switched off here is off for every host and service, whatever their own switch says. Switches are kept over a restart. A check switched off shows UNKNOWN "checks off", never OK.')}</p>
      {message ? <div role="alert">{message}</div> : null}
      <table aria-label={gettext('Global switches')} style={{borderCollapse: 'collapse'}}><tbody>
        {SWITCHES().map(([name, label]) => {
          const value = data.global[name];
          return (<tr key={name}><td>{label}</td><td>{value === false ? gettext('Off for everything') : gettext('As configured')}</td>
            <td>{data.can_switch ? (value === false
              ? <Button aria-label={`${label} ${gettext('as configured')}`} onClick={() => set('*', name, null)}>{gettext('Switch back')}</Button>
              : <Button aria-label={`${label} ${gettext('off for everything')}`} onClick={() => set('*', name, false)}>{gettext('Switch off for everything')}</Button>) : null}</td></tr>);
        })}
      </tbody></table>
      {data.can_switch ? null : <p>{gettext('Changing global switches needs the permission to switch features.')}</p>}
      <h3>{gettext('Differs from global')}</h3>
      {data.differs.length === 0 ? <div>{gettext('No host or service has a switch of its own.')}</div> : (
        <table aria-label={gettext('Differs from global')} style={{borderCollapse: 'collapse'}}><tbody>
          {data.differs.map((d) => (
            <tr key={d.key}><td>{d.key}</td><td>{Object.entries(d.switches).map(([n, v]) => `${text[n] || n}: ${v ? gettext('on') : gettext('off')}`).join(', ')}</td>
              <td><Button aria-label={`${gettext('Show')} ${d.key}`} onClick={() => healthSelection.set({view: 'problems', key: d.key})}>{gettext('Show')}</Button></td></tr>))}
        </tbody></table>)}
    </Box>
  );
}
ControlPanel.propTypes = {client: PropTypes.object.isRequired};
