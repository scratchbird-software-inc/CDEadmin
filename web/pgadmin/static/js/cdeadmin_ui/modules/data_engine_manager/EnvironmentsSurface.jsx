/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useCallback, useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box, Stack} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {EnvironmentsClient} from './environmentsClient';

const reason = (failure) => failure?.response?.data?.errormsg || failure?.message || String(failure);

function Connections({items}) {
  if(!items.length) return <Box component="span" sx={{color: 'text.secondary'}}>{gettext('No connections')}</Box>;
  return <span>{items.map((item) => item.name).join(', ')}</span>;
}
Connections.propTypes = {items: PropTypes.array.isRequired};

// The promotion path (DM-ENV-01, DM-D18): the order changes move through. It changes no connection's tag.
export default function EnvironmentsSurface({client}) {
  const api = useMemo(() => client || new EnvironmentsClient(), [client]);
  const [view, setView] = useState(null);
  const [path, setPath] = useState([]);
  const [status, setStatus] = useState('loading');
  const [error, setError] = useState('');
  const [added, setAdded] = useState('');
  const [busy, setBusy] = useState(false);

  const take = useCallback((data) => {
    setView(data);
    setPath(data.path.map((item) => item.name));
    setStatus('ready');
  }, []);
  const load = useCallback(() => {
    setStatus('loading');
    setError('');
    api.read().then(take).catch((failure) => { setError(reason(failure)); setStatus('error'); });
  }, [api, take]);
  useEffect(load, [load]);

  const all = useMemo(() => [...(view?.path || []), ...(view?.outside || [])], [view]);
  const find = (name) => all.find((item) => item.name.toLowerCase() === name.toLowerCase());
  const changed = view && JSON.stringify(path) !== JSON.stringify(view.path.map((item) => item.name));
  const move = (index, step) => setPath((current) => {
    const next = [...current];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    return next;
  });
  const run = async (work) => {
    setBusy(true);
    setError('');
    try { take(await work()); } catch(failure) { setError(reason(failure)); }
    setBusy(false);
  };
  const addLabel = () => {
    const label = added.trim();
    if(!label || path.some((name) => name.toLowerCase() === label.toLowerCase())) return;
    setPath((current) => [...current, find(label)?.name || label]);
    setAdded('');
  };
  const fixed = view?.fixed_outside || [];
  const offPath = (view?.outside || []).filter((item) => !path.some((name) => name.toLowerCase() === item.name.toLowerCase()));
  const dropped = (view?.path || []).filter((item) => !path.includes(item.name));
  const sideRows = [...offPath, ...dropped.filter((item) => !offPath.includes(item))];

  const head = (text) => <Box component="th" sx={{textAlign: 'left', pr: 2, py: 0.5}}>{text}</Box>;
  const connectionsOf = (name) => (find(name)?.connections) || [];
  return <Box component="section" aria-label={gettext('Environments')} sx={{p: 2, overflow: 'auto', height: '100%'}}>
    <Box sx={{mb: 1}}>{gettext('Changes move along this path, in this order. Personal and Analysis sit outside it. Changing the order does not change any connection\'s environment, and a connection tagged Production asks for confirmation wherever Production is placed.')}</Box>
    {status === 'loading' && <Box>{gettext('Loading')}</Box>}
    {status === 'error' && <Box role="alert">{error || gettext('The environments could not be read.')}</Box>}
    {status === 'ready' && <>
      <Box component="table" aria-label={gettext('Promotion path')} sx={{borderCollapse: 'collapse', width: '100%'}}>
        <thead><tr>{head(gettext('Step'))}{head(gettext('Environment'))}{head(gettext('Connections'))}{head('')}</tr></thead>
        <tbody>{path.map((name, index) => <Box component="tr" key={name} sx={{borderTop: 1, borderColor: 'divider'}}>
          <td>{index + 1}</td>
          <td>{name}</td>
          <td><Connections items={connectionsOf(name)} /></td>
          <td><Stack direction="row">
            <Button disabled={busy || index === 0} onClick={() => move(index, -1)} aria-label={gettext('Move %s earlier').replace('%s', name)}>{gettext('Earlier')}</Button>
            <Button disabled={busy || index === path.length - 1} onClick={() => move(index, 1)} aria-label={gettext('Move %s later').replace('%s', name)}>{gettext('Later')}</Button>
            <Button disabled={busy || path.length === 1} onClick={() => setPath((current) => current.filter((item) => item !== name))}
              aria-label={gettext('Take %s off the path').replace('%s', name)}>{gettext('Take off path')}</Button>
          </Stack></td>
        </Box>)}</tbody>
      </Box>
      <Stack direction="row" sx={{mt: 1}}>
        <TextField label={gettext('Add an environment to the end of the path')} value={added} onChange={(event) => setAdded(event?.target ? event.target.value : event)}
          inputProps={{maxLength: 32}} />
        <Button disabled={busy || !added.trim() || fixed.some((name) => name.toLowerCase() === added.trim().toLowerCase())} onClick={addLabel}>{gettext('Add to path')}</Button>
      </Stack>
      {sideRows.length > 0 && <Box component="table" aria-label={gettext('Outside the path')} sx={{borderCollapse: 'collapse', width: '100%', mt: 2}}>
        <thead><tr>{head(gettext('Outside the path'))}{head(gettext('Connections'))}</tr></thead>
        <tbody>{sideRows.map((item) => <Box component="tr" key={item.name} sx={{borderTop: 1, borderColor: 'divider'}}>
          <td>{item.name}</td><td><Connections items={item.connections} /></td></Box>)}</tbody>
      </Box>}
      {view.untagged.length > 0 && <Box sx={{mt: 2, color: 'text.secondary'}}>
        {gettext('Connections with no environment: %s. Set one on the connection\'s registration.').replace('%s', view.untagged.map((item) => item.name).join(', '))}
      </Box>}
      {error && <Box role="alert" sx={{color: 'error.main', mt: 1}}>{error}</Box>}
      <Stack direction="row" sx={{mt: 2}}>
        <Button intent="primary" disabled={busy || !changed} onClick={() => run(() => api.save(path))}>{gettext('Save path')}</Button>
        <Button disabled={busy || !changed} onClick={() => take(view)}>{gettext('Discard changes')}</Button>
        <Button disabled={busy || view.is_default} onClick={() => run(() => api.reset())}>{gettext('Restore the default order')}</Button>
        <Button disabled={busy} onClick={load}>{gettext('Refresh')}</Button>
      </Stack>
    </>}
  </Box>;
}
EnvironmentsSurface.propTypes = {client: PropTypes.object};
