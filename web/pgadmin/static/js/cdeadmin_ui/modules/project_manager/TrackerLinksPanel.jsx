/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Tracker links (docs/PROJECT_MANAGER.md PM-LINK, PM-D3, PM-D30): an issue in GitHub, GitLab, Jira or Azure DevOps linked by its web address, with its snapshot as of the last read.
// Read only: Studio never changes the issue. A link that cannot be read keeps its address and says why; a snapshot older than twice the refresh interval is marked stale.

import {useCallback, useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {workErrorMessage} from './workClient';

export default function TrackerLinksPanel({client}) {
  const [data, setData] = useState({items: [], providers: []});
  const [form, setForm] = useState({url: '', link_kind: '', link_id: ''});
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try { setData(await client.trackerLinks()); } catch (e) { setProblem(workErrorMessage(e)); }
  }, [client]);
  useEffect(() => { load(); }, [load]);
  const act = async (work) => {
    setBusy(true); setProblem('');
    try { await work(); await load(); } catch (e) { setProblem(workErrorMessage(e)); } finally { setBusy(false); }
  };
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', gap: 1, padding: 1}} data-testid="tracker-links-panel">
      <h3 style={{margin: 0}}>{gettext('Linked issues')}</h3>
      {problem ? <div role="alert">{problem}</div> : null}
      <table style={{borderCollapse: 'collapse', width: '100%'}} aria-label={gettext('Linked issues table')}>
        <thead><tr><th>{gettext('Tracker')}</th><th>{gettext('Issue')}</th><th>{gettext('Title')}</th><th>{gettext('Status')}</th><th>{gettext('Assignee')}</th><th>{gettext('As of')}</th><th /></tr></thead>
        <tbody>
          {data.items.map((l) => (
            <tr key={l.id}>
              <td>{l.tracker_label}</td><td><a href={l.url} target="_blank" rel="noopener noreferrer">{l.issue_key}</a></td><td>{l.title}</td><td>{l.status}</td><td>{l.assignee}</td>
              <td>{l.snapshot_at ? `${l.snapshot_at}${l.stale ? ` (${gettext('stale')})` : ''}` : gettext('not read')}{l.last_error ? ` — ${l.last_error}` : ''}</td>
              <td>
                <button type="button" disabled={busy} onClick={() => act(() => client.refreshTrackerLink(l.id))} aria-label={`${gettext('Refresh')} ${l.issue_key}`}>{gettext('Refresh')}</button>{' '}
                <button type="button" disabled={busy} onClick={() => act(() => client.removeTrackerLink(l.id))} aria-label={`${gettext('Unlink')} ${l.issue_key}`}>{gettext('Unlink')}</button>
              </td>
            </tr>))}
          {data.items.length ? null : <tr><td colSpan={7}>{gettext('No issues linked.')}</td></tr>}
        </tbody>
      </table>
      <Box sx={{display: 'flex', gap: 0.5, alignItems: 'flex-end', flexWrap: 'wrap'}} role="group" aria-label={gettext('Link an issue')}>
        <TextField label={gettext('Issue web address')} value={form.url} onChange={(e) => setForm({...form, url: e.target.value})} />
        <TextField label={gettext('Linked kind')} value={form.link_kind} onChange={(e) => setForm({...form, link_kind: e.target.value})} />
        <TextField label={gettext('Linked id')} value={form.link_id} onChange={(e) => setForm({...form, link_id: e.target.value})} />
        <Button disabled={busy || !form.url.trim()} onClick={() => act(async () => { await client.addTrackerLink(form); setForm({url: '', link_kind: '', link_id: ''}); })}>{gettext('Link issue')}</Button>
      </Box>
      <p style={{margin: 0}}>{`${gettext('Read only. Reads')} ${data.providers.map((p) => p.label).join(', ')}. ${gettext('A private issue needs sign-in, which is not built yet.')}`}</p>
    </Box>
  );
}
TrackerLinksPanel.propTypes = {client: PropTypes.object.isRequired};
