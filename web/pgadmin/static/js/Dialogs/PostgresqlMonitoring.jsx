import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Alert, Box, Button, Checkbox, FormControlLabel, MenuItem, TextField} from '@mui/material';
import getApiInstance from '../api_instance';
import url_for from 'sources/url_for';
import FormReference from '../cdeadmin_ui/navigation/FormReference';
import Alerts from './AlertRules';
import {DDNViewerSurface} from '../cdeadmin_ui/integrations/ddn';
import {dashboardPage, monitoringAddress} from '../cdeadmin_ui/integrations/ddn/monitoringDashboard';
import PostgresqlTrendView from './PostgresqlTrendView';
import FirebirdHistoryView from './FirebirdHistoryView';

export default function PostgresqlMonitoring({serverId, targetId, policyMode=false, engineMode=false, onNavigate}) {
  const [snapshot, setSnapshot] = useState(null);
  const [dashboard, setDashboard] = useState(null), [native, setNative] = useState(null);
  const [page, setPage] = useState('');
  const [display, setDisplay] = useState('dashboard');
  const [error, setError] = useState('');
  const [pollError, setPollError] = useState('');
  const [busy, setBusy] = useState(false);
  const [nativeSources,setNativeSources]=useState(null);
  const [nativeFamily,setNativeFamily]=useState(''),[nativePage,setNativePage]=useState(0);
  const [mode, setMode] = useState('current');
  const [credentials, setCredentials] = useState({username: '', password: '', role: ''});
  const [policy, setPolicy] = useState({interval_seconds: targetId ? 5 : 15,
    retain_samples: 120, lease_seconds: 3600, metadata_interval_seconds: 60,
    native_metric_sources: [], alert_rules: [],
    heartbeat_enabled: false, heartbeat_timeout_seconds: null, history_enabled: false});
  const endpoint = useMemo(() => engineMode ? url_for('cdeadmin_postgresql_monitoring.fleet') : url_for('cdeadmin_postgresql_monitoring.monitoring', {sid: serverId}) +
    (targetId ? `?target_id=${encodeURIComponent(targetId)}` : ''), [serverId, targetId, engineMode]);
  const showPolicy = policyMode && !engineMode, showNative = !engineMode && display === 'native';
  useEffect(() => {
    if(!policyMode || engineMode)return;
    let live=true;
    getApiInstance().get(monitoringAddress('postgresql', 'sources')).then(response => {
      if(live)setNativeSources(response.data.data);
    }).catch(() => {if(live)setNativeSources({state:'unavailable',sources:[]});});
    return () => {live=false;};
  },[policyMode,engineMode,serverId,targetId]);
  useEffect(() => {
    let active = true, pending = false;
    const read = async () => {
      if(pending) return;
      pending = true;
      try {
        const {data} = (await getApiInstance().get(showPolicy ? endpoint : monitoringAddress('postgresql', 'dashboard', {
          ...(engineMode ? {} : {serverId, targetId}), ...(showNative ? {family: nativeFamily, page: nativePage} : {})}))).data;
        if(active) {
          setSnapshot(showPolicy ? data : data.observation); setDashboard(showPolicy ? null : data.dashboard);
          setNative(data.native || null); setPollError('');
        }
      } catch(err) {
        if(active) { setSnapshot(null); setDashboard(null); setNative(null); setPollError(err.response?.data?.errormsg || 'Monitoring unavailable'); }
      } finally { pending = false; }
    };
    read();
    const timer = setInterval(read, 5000);
    return () => { active = false; clearInterval(timer); };
  }, [endpoint, showPolicy, engineMode, serverId, targetId, showNative, nativeFamily, nativePage]);
  const change = async (stop=false) => {
    setBusy(true); setError('');
    try {
      const response = stop ? await getApiInstance().delete(endpoint) :
        await getApiInstance().post(endpoint, {...policy,
          heartbeat_timeout_seconds: policy.heartbeat_enabled ? policy.heartbeat_timeout_seconds : null,
          ...(mode === 'dedicated' ? {credentials} : {})});
      setSnapshot(response.data.data);
    } catch(err) { setError(err.response?.data?.errormsg || 'Monitoring policy change failed'); }
    finally { setBusy(false); setCredentials((value) => ({...value, password: ''})); }
  };
  const pages = dashboard?.pages || [], shown = useMemo(() => dashboardPage(dashboard, page), [dashboard, page]);
  const nativeShown = useMemo(() => dashboardPage(native), [native]);
  const active = snapshot && snapshot.state !== 'disabled';
  const valid = [['interval_seconds', targetId ? 5 : 15, 300], ['retain_samples', 1, 720],
    ['lease_seconds', 5, 86400], ['metadata_interval_seconds', 60, 3600]].every(([key, min, max]) =>
    Number.isInteger(policy[key]) && policy[key] >= min && policy[key] <= max) &&
    (!policy.heartbeat_enabled || policy.heartbeat_timeout_seconds === null ||
      (Number.isInteger(policy.heartbeat_timeout_seconds) && policy.heartbeat_timeout_seconds >= policy.interval_seconds + 5 &&
       policy.heartbeat_timeout_seconds <= 3600));
  return <Box sx={{height: '100%', p: 1, overflow: 'auto'}}>
    <FormReference formKey={showPolicy ? 'postgresql-monitoring-policy' : 'postgresql-dashboard'} />
    {(error || pollError) && <Alert severity="error">{error || pollError}</Alert>}
    {engineMode && onNavigate && snapshot && <TextField select size="small" label="Open dashboard" value=""
      sx={{width: '24rem', maxWidth: '100%', my: 1}} onChange={(event) => {
        const [sid, target, name] = JSON.parse(event.target.value);
        onNavigate(sid, target || undefined, name);
      }}>
      {(snapshot.servers || []).flatMap((server) => [
        <MenuItem key={`server:${server.server_id}`} value={JSON.stringify([server.server_id, null, server.name])}>{server.name}</MenuItem>,
        ...(server.databases || []).map((database) => <MenuItem key={`${server.server_id}:${database.target_id}`}
          value={JSON.stringify([server.server_id, database.target_id, database.name])}>{server.name} / {database.name}</MenuItem>),
      ])}
    </TextField>}
    {showPolicy ? <Box sx={{display: 'grid', gap: 1, gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 20rem))'}}>
      {nativeSources?.state==='available' && <TextField select size="small" label="Additional native statistics families"
        disabled={busy || active} value={active ? snapshot?.policy?.native_metric_sources || [] : policy.native_metric_sources}
        slotProps={{select:{multiple:true}}} onChange={event => setPolicy({...policy,native_metric_sources:event.target.value})}
        helperText="Selected native views retain their scopes and redaction. Each sample has explicit row and byte limits.">
        {nativeSources.sources.map(source => <MenuItem key={source.source_id} value={source.source_id}>{source.source_id} · {source.scope}</MenuItem>)}
      </TextField>}
      <Alert severity="info" sx={{gridColumn: '1 / -1'}}>Collection uses a separate connection and continues without an open dashboard. Stop collection before changing its policy. Samples and credentials last only for this process and lease.</Alert>
      {snapshot?.collection_available === false && <Alert severity="warning" sx={{gridColumn: '1 / -1'}}>
        Monitoring requires worker keys, single-process admission and a process lock.
      </Alert>}
      {snapshot?.authentication && <Alert severity="info" sx={{gridColumn: '1 / -1'}}>
        Monitoring account: {snapshot.authentication.username} {snapshot.authentication.role}
      </Alert>}
      <TextField select size="small" label="Monitoring credentials" value={mode} disabled={busy || active}
        onChange={(event) => { setMode(event.target.value); setCredentials({...credentials, password: ''}); }}>
        <MenuItem value="current">Current connection credentials</MenuItem>
        <MenuItem value="dedicated">Dedicated monitoring account</MenuItem>
      </TextField>
      {mode === 'dedicated' && ['username', 'password', 'role'].map((key) => <TextField key={key} size="small"
        label={`Monitoring ${key}${key === 'role' ? ' (optional)' : ''}`} value={credentials[key]}
        type={key === 'password' ? 'password' : 'text'} autoComplete={key === 'password' ? 'new-password' : 'off'}
        disabled={busy || active} onChange={(event) => setCredentials({...credentials, [key]: event.target.value})} />)}
      {Object.entries({interval_seconds: 'Sample interval (seconds)', retain_samples: 'Retained samples',
        lease_seconds: 'Collection lease (seconds)', metadata_interval_seconds: 'Metadata interval (seconds)'}).map(([key, label]) =>
        <TextField key={key} size="small" type="number" label={label} value={policy[key]} disabled={busy || active}
          onChange={(event) => setPolicy({...policy, [key]: Number(event.target.value)})} />)}
      <FormControlLabel label="Use completed refreshes as availability heartbeats" control={<Checkbox
        checked={policy.heartbeat_enabled} disabled={busy || active}
        onChange={(event) => setPolicy({...policy, heartbeat_enabled: event.target.checked})} />} />
      <FormControlLabel label="Persist observations in ScratchBird" control={<Checkbox
        checked={Boolean(policy.history_enabled)} disabled={busy || active || snapshot?.history_available === false}
        onChange={event => setPolicy({...policy, history_enabled: event.target.checked})} />} />
      {snapshot?.history_storage && <Alert severity={snapshot.history_storage.status === 'unconfirmed' ? 'warning' : 'info'}>
        History: {snapshot.history_storage.status}. Unconfirmed writes: {snapshot.history_storage.failures || 0}.
      </Alert>}
      {policy.heartbeat_enabled && <TextField size="small" type="number" label="Heartbeat overdue after (seconds)"
        value={policy.heartbeat_timeout_seconds ?? ''} disabled={busy || active}
        helperText={`Blank uses ${Math.max(15, policy.interval_seconds * 3)} seconds`}
        onChange={(event) => setPolicy({...policy, heartbeat_timeout_seconds: event.target.value === '' ? null : Number(event.target.value)})} />}
      <Box sx={{gridColumn: '1 / -1', display: 'flex', gap: 1}}>
        <Button size="small" onClick={() => change()} disabled={busy || !snapshot || active || !valid ||
          snapshot.collection_available === false || (mode === 'dedicated' && (!credentials.username || !credentials.password))}>Start collection</Button>
        <Button size="small" onClick={() => change(true)} disabled={busy || snapshot?.state === 'disabled'}>Stop collection</Button>
      </Box>
      {snapshot?.alert_catalog && <Box sx={{gridColumn: '1 / -1'}}>
        <Alerts endpoint={endpoint} catalog={snapshot.alert_catalog} rules={active ? snapshot?.policy?.alert_rules || [] : policy.alert_rules}
          onChange={alert_rules => setPolicy(value => ({...value, alert_rules}))} active={Boolean(active)} busy={busy} alerts={snapshot?.alerts} />
      </Box>}
    </Box> : !error && <>
      {!engineMode && <TextField select size="small" label="Display" value={display} sx={{minWidth: 200, my: 1}}
        onChange={event => setDisplay(event.target.value)}>
        <MenuItem value="dashboard">Current dashboard</MenuItem>
        <MenuItem value="trends">Retained observations</MenuItem>
        <MenuItem value="history">Persistent history</MenuItem>
        <MenuItem value="native">Additional native statistics</MenuItem>
      </TextField>}
      {(engineMode || display === 'dashboard') && pages.length > 1 && <TextField select size="small" label="Dashboard page" value={shown.view}
        sx={{minWidth: 160, my: 1}} onChange={(event) => setPage(event.target.value)}>
        {!pages.includes(shown.view) && <MenuItem value={shown.view}>Published view</MenuItem>}
        {pages.map((id, index) => <MenuItem key={id} value={id}>Page {index + 1} of {pages.length}</MenuItem>)}
      </TextField>}
      {showNative ? native && <>
        <TextField select size="small" label="Native statistics family" value={native.family} sx={{minWidth:240,my:1}}
          onChange={event => {setNativeFamily(event.target.value);setNativePage(0);}}>
          {!native.families.length && <MenuItem value="">No current collected sources</MenuItem>}
          {native.families.map(name => <MenuItem key={name} value={name}>{name}</MenuItem>)}
        </TextField>
        {native.family_pages>1 && <TextField select size="small" label="Native statistics page" value={native.family_page} sx={{minWidth:160,my:1}}
          onChange={event => setNativePage(Number(event.target.value))}>
          {Array.from({length:native.family_pages},(_unused,index) => <MenuItem key={index} value={index}>Page {index+1} of {native.family_pages}</MenuItem>)}
        </TextField>}
        <DDNViewerSurface snapshot={nativeShown} presentation />
      </> : !engineMode && display === 'history' ? <FirebirdHistoryView key={endpoint} serverId={serverId} targetId={targetId} engine="postgresql" /> :
        !engineMode && display === 'trends' ? <PostgresqlTrendView key={endpoint} snapshot={snapshot} scope={targetId ? 'database' : 'server'} /> :
          shown && <DDNViewerSurface snapshot={shown} presentation />}
    </>}
  </Box>;
}
PostgresqlMonitoring.propTypes = {serverId: PropTypes.number, targetId: PropTypes.string, policyMode: PropTypes.bool,
  engineMode: PropTypes.bool, onNavigate: PropTypes.func};
