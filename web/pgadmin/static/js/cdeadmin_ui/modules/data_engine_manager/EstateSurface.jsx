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
import {Select} from '../../primitives/Choice';
import {TextField} from '../../primitives/Field';
import {StatusMark} from '../../status/StatusMark';
import {EstateClient} from './estateClient';

const SUPPORT_STATE = {supported: 'ok', ending: 'warning', ended: 'failed', unknown: 'unknown'};
const RESULT_STATE = {passed: 'ok', failed: 'failed', unknown: 'unknown'};

function supportText(support) {
  const text = {supported: gettext('Supported until %s'), ending: gettext('Support ends %s'), ended: gettext('Support ended %s')};
  if(support.end_date) return text[support.state].replace('%s', support.end_date);
  return support.state === 'ended' ? gettext('Support has ended') : gettext('No published end date');
}

function Proof({row}) {
  if(!row) return <Box component="span" sx={{color: 'text.secondary'}}>{gettext('None recorded')}</Box>;
  const result = {passed: gettext('Passed'), failed: gettext('Failed'), unknown: gettext('Unknown')}[row.result];
  return <Stack direction="row" gap="compact">
    <StatusMark state={RESULT_STATE[row.result] || 'unknown'} detail={result} />
    <span>{row.happened_at.slice(0, 10)}</span>
    {row.source === 'outside' && <span>{gettext('made outside Studio, not verified')}</span>}
  </Stack>;
}
Proof.propTypes = {row: PropTypes.object};

const blank = {sid: '', database: '', kind: 'backup', result: 'unknown', when: '', detail: ''};

function RecordForm({rows, client, onSaved, onClose}) {
  const [entry, setEntry] = useState(blank);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (key) => (value) => setEntry((current) => ({...current, [key]: value?.target ? value.target.value : value}));
  const save = async () => {
    setBusy(true);
    setError('');
    try {
      await client.record({sid: Number(entry.sid), database: entry.database, kind: entry.kind, result: entry.result,
        detail: entry.detail, ...(entry.when ? {happened_at: `${entry.when}T00:00:00Z`} : {})});
      onSaved();
    } catch(failure) {
      setError(failure?.response?.data?.errormsg || failure?.message || String(failure));
      setBusy(false);
    }
  };
  return <Box component="form" aria-label={gettext('Record a backup made outside Studio')} onSubmit={(event) => event.preventDefault()}
    sx={{display: 'flex', flexDirection: 'column', gap: 1, maxWidth: 420, border: 1, borderColor: 'divider', p: 1.5}}>
    <Box component="strong">{gettext('Record a backup made outside Studio')}</Box>
    <Box component="span">{gettext('This only adds to Studio\'s own record. It changes no database, and the entry is shown as not verified.')}</Box>
    <Select label={gettext('Connection')} value={entry.sid} onChange={set('sid')}
      options={rows.map((row) => ({value: String(row.server_id), label: row.name}))} />
    <TextField label={gettext('Database')} value={entry.database} onChange={set('database')} inputProps={{maxLength: 200}} />
    <Select label={gettext('What was done')} value={entry.kind} onChange={set('kind')} options={[
      {value: 'backup', label: gettext('Backup')}, {value: 'restore', label: gettext('Restore')},
      {value: 'restore_test', label: gettext('Restore test')}]} />
    <Select label={gettext('Result')} value={entry.result} onChange={set('result')} options={[
      {value: 'passed', label: gettext('Passed')}, {value: 'failed', label: gettext('Failed')},
      {value: 'unknown', label: gettext('Unknown')}]} />
    <TextField label={gettext('Date (YYYY-MM-DD, empty for today)')} value={entry.when} onChange={set('when')} />
    <TextField label={gettext('Note')} value={entry.detail} onChange={set('detail')} inputProps={{maxLength: 400}} />
    {error && <Box role="alert" sx={{color: 'error.main'}}>{error}</Box>}
    <Stack direction="row">
      <Button intent="primary" disabled={busy || !entry.sid} onClick={save}>{gettext('Add record')}</Button>
      <Button onClick={onClose}>{gettext('Cancel')}</Button>
    </Stack>
  </Box>;
}
RecordForm.propTypes = {rows: PropTypes.array.isRequired, client: PropTypes.object.isRequired, onSaved: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired};

export default function EstateSurface({client}) {
  const api = useMemo(() => client || new EstateClient(), [client]);
  const [state, setState] = useState({status: 'loading', rows: []});
  const [recording, setRecording] = useState(false);
  const load = useCallback(() => {
    api.estate().then((data) => setState({status: 'ready', rows: data.rows, readOn: data.support_dates_read_on}))
      .catch((failure) => setState({status: 'error', rows: [], error: failure?.response?.data?.errormsg || failure?.message}));
  }, [api]);
  useEffect(load, [load]);

  const head = (text) => <Box component="th" sx={{textAlign: 'left', pr: 2, py: 0.5}}>{text}</Box>;
  return <Box component="section" aria-label={gettext('Versions and backups')} sx={{p: 2, overflow: 'auto', height: '100%'}}>
    <Stack direction="row">
      <Button onClick={load}>{gettext('Refresh')}</Button>
      <Button disabled={!state.rows.length} onClick={() => setRecording(true)}>{gettext('Record a backup')}</Button>
    </Stack>
    {recording && <RecordForm rows={state.rows} client={api} onClose={() => setRecording(false)}
      onSaved={() => { setRecording(false); load(); }} />}
    {state.status === 'loading' && <Box>{gettext('Loading')}</Box>}
    {state.status === 'error' && <Box role="alert">{state.error || gettext('The estate could not be read.')}</Box>}
    {state.status === 'ready' && (state.rows.length === 0 ? <Box>{gettext('No connections are registered.')}</Box> : <>
      <Box component="table" aria-label={gettext('Connections')} sx={{borderCollapse: 'collapse', width: '100%', mt: 1}}>
        <thead><tr>{head(gettext('Connection'))}{head(gettext('Engine'))}{head(gettext('Version'))}{head(gettext('Support'))}
          {head(gettext('Last backup'))}{head(gettext('Last restore test'))}</tr></thead>
        <tbody>{state.rows.map((row) => <Box component="tr" key={row.server_id} sx={{borderTop: 1, borderColor: 'divider'}}>
          <td>{row.name}</td>
          <td>{row.engine}</td>
          <td>{row.version || gettext('Not verified')}</td>
          <td><StatusMark state={SUPPORT_STATE[row.support.state] || 'unknown'} detail={supportText(row.support)} /></td>
          <td><Proof row={row.last_backup} /></td>
          <td><Proof row={row.last_restore_test} /></td>
        </Box>)}</tbody>
      </Box>
      <Box sx={{mt: 1, color: 'text.secondary', fontSize: '0.8rem'}}>
        {gettext('Support dates are those each project published, last checked no earlier than %s. Advice only: nothing is upgraded.').replace('%s', state.readOn)}
      </Box>
    </>)}
  </Box>;
}
EstateSurface.propTypes = {client: PropTypes.object};
