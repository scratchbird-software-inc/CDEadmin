import {useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Alert, Box, Button} from '@mui/material';
import gettext from 'sources/gettext';
import pgAdmin from 'sources/pgadmin';
import getApiInstance from '../api_instance';
import {LAYOUT_EVENTS} from '../helpers/Layout';
import {DDNDesignerSurface} from '../cdeadmin_ui/integrations/ddn';
import {monitoringAddress} from '../cdeadmin_ui/integrations/ddn/monitoringDashboard';
import FormReference from '../cdeadmin_ui/navigation/FormReference';

export default function FirebirdDashboardEditor({serverId, targetId, panelId, engine='firebird'}) {
  const [definition, setDefinition] = useState(null);
  const [error, setError] = useState('');
  const [sourceVersion, setSourceVersion] = useState(0);
  const [publicationVersion, setPublicationVersion] = useState(0);
  const [publishing, setPublishing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [imported, setImported] = useState('');
  const [problem, setProblem] = useState('');
  const [ready, setReady] = useState(false);
  const controller = useRef(null);
  const saving = useRef(false);
  const endpoint = monitoringAddress(engine, 'definition', {serverId, targetId});
  useEffect(() => {
    let active = true;
    getApiInstance().get(endpoint).then(async ({data: {data}}) => {
      // A first draft starts from the standard dashboard, without its measured values.
      const snapshot = data.snapshot ||
        (await getApiInstance().get(monitoringAddress(engine, 'dashboard', {serverId, targetId, draft: 1}))).data.data.dashboard;
      if(active) {
        setDefinition({...data, snapshot});
        setSourceVersion(data.assetRef.assetVersion);
        setPublicationVersion(data.publication_version || 0);
      }
    }).catch((err) => {
      if(active) setError(err.response?.data?.errormsg || 'Dashboard draft is unavailable.');
    });
    return () => { active = false; };
  }, [endpoint, engine, serverId, targetId]);
  useEffect(() => {
    const workspace = pgAdmin.Browser.docker.default_workspace;
    const dirty = () => {
      // Anything but "clean" is work not in the store yet, also after a failed or refused save.
      return Boolean(controller.current && controller.current.state().persistence !== 'clean');
    };
    const unload = (event) => {
      if(dirty()) { event.preventDefault(); event.returnValue = ''; }
    };
    const remove = workspace.eventBus.registerListener(LAYOUT_EVENTS.CLOSING, async (id) => {
      if(id !== panelId) return;
      if(saving.current) {
        pgAdmin.Browser.notifier.alert('Saving dashboard draft', 'Wait for the save to finish before closing.');
        return;
      }
      if(!dirty()) return workspace.close(panelId, true);
      pgAdmin.Browser.notifier.confirm('Unsaved dashboard draft',
        'Discard the unsaved dashboard changes?', () => workspace.close(panelId, true), () => true);
    });
    window.addEventListener('beforeunload', unload);
    return () => { remove(); window.removeEventListener('beforeunload', unload); };
  }, [panelId]);
  const snapshot = definition?.snapshot;
  const save = async (payload) => {
    if(saving.current) throw new Error('Wait for the current save or publication to finish.');
    saving.current = true;
    try {
      const response = await getApiInstance().put(endpoint, payload);
      setSourceVersion(response.data.data.assetRef.assetVersion);
      setProblem(response.data.data.problem || '');
      return response.data.data;
    } catch(err) {
      const failure = new Error(err.response?.data?.errormsg || 'Dashboard draft save failed.');
      failure.code = err.response?.data?.code;
      throw failure;
    } finally { saving.current = false; }
  };
  const publish = async () => {
    let acquired = false;
    try {
      if(saving.current || controller.current.state().persistence !== 'clean') throw new Error('Save the current draft before publishing.');
      setPublishing(true); saving.current = true; acquired = true; setError('');
      const response = await getApiInstance().post(endpoint, {
        source_version: sourceVersion, expected_version: publicationVersion,
      });
      setPublicationVersion(response.data.data.version);
    } catch(err) {
      setError(err.response?.data?.errormsg || err.message || 'Dashboard publication failed.');
    } finally { if(acquired) { setPublishing(false); saving.current = false; } }
  };
  // The dashboard as static metric panels in a new Analytics job (AN-DASH-13): a snapshot of the values, never live, with no binding or credential.
  const importIntoAnalytics = async () => {
    setImporting(true); setError(''); setImported('');
    try {
      const text = snapshot?.files?.[snapshot?.entry || 'dashboard.sbnd'] || Object.values(snapshot?.files || {})[0] || '';
      const response = await getApiInstance().post('/cdeadmin/api/bi/jobs/import/monitoring', {ddn_text: text, title: `${engine} dashboard`});
      const job = response.data.data;
      setImported(`Imported as the job "${job.name}" (WIP).${(job.report || []).length ? ` ${job.report.join(' ')}` : ''}`);
      window.dispatchEvent(new CustomEvent('scratchrobin:open-app-surface', {detail: {appId: 'analytics', payload: {}}}));
    } catch(err) {
      setError(err.response?.data?.errormsg || err.message || 'The dashboard could not be imported.');
    } finally { setImporting(false); }
  };
  const exportSVG = (svg) => {
    const url = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'}));
    const link = document.createElement('a');
    link.href = url; link.download = `${engine}-dashboard-draft.svg`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return <Box sx={{height: '100%', display: 'flex', flexDirection: 'column', gap: 1}}>
    <FormReference formKey={`${engine}-dashboard-editor`} />
    <Alert severity="info">Saving preserves a draft. Publish a saved revision to use its layout in the read-only dashboard. Metric values come from authorized collectors; publishing does not change collection.</Alert>
    <Box sx={{display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1}}>
      <Button variant="outlined" disabled={importing || !definition} onClick={importIntoAnalytics}>Import into Analytics</Button>
      <Button disabled={!ready || !sourceVersion || publishing} onClick={publish}>Publish saved revision</Button>
      <span>{publicationVersion ? `Published revision ${publicationVersion}` : 'Standard dashboard is active'}</span>
    </Box>
    {imported && <Alert severity="success">{imported}</Alert>}
    {error && <Alert severity="error">{error}</Alert>}
    {problem && <Alert severity="warning">{gettext('The draft is saved. It cannot be published yet: %s', problem)}</Alert>}
    {definition && <DDNDesignerSurface snapshot={snapshot} assetRef={definition.assetRef}
      saveAsset={save} onExport={exportSVG} onReady={(value) => { controller.current = value; setReady(true); }} />}
  </Box>;
}
FirebirdDashboardEditor.propTypes = {engine: PropTypes.oneOf(['firebird', 'postgresql', 'mysql', 'mariadb', 'duckdb', 'sqlite']), serverId: PropTypes.number,
  targetId: PropTypes.string, panelId: PropTypes.string.isRequired};
