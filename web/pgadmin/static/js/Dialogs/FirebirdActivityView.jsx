import {useMemo, useState} from 'react';
import FirebirdStatementDetails from './FirebirdStatementDetails';
import PropTypes from 'prop-types';
import {Alert, Box, MenuItem, TextField} from '@mui/material';
import {HostFigure} from '../cdeadmin_ui/integrations/ddn';
import {FIREBIRD_ACTIVITY, RANK_FIELDS} from '../cdeadmin_ui/integrations/ddn/figureChoices';
import FormReference from '../cdeadmin_ui/navigation/FormReference';

// Only the part of the sample a figure needs goes back to the host
const only = (sample, ...names) => (sample ? {status: sample.status, ...(names.includes('findings') ? {findings: sample.findings} : {}),
  groups: Object.fromEntries(names.map((name) => [name, sample.groups?.[name]]))} : null);

export default function FirebirdActivityView({snapshot, serverId, targetId}) {
  const [category, setCategory] = useState('attachment_details');
  const [rankMetric, setRankMetric] = useState('');
  const [filter, setFilter] = useState('');
  const sample = snapshot.samples?.at(-1);
  const group = category === 'findings' && ['available', 'partial'].includes(sample?.status) ?
    {status: 'available', values: {rows: sample.findings || []}, observed_at: sample.ended_at} :
    sample?.groups?.[category];
  const shown = useMemo(() => only(sample, category), [sample, category]);
  const rows = useMemo(() => ({sample: shown, category, filter}), [shown, category, filter]);
  const metric = RANK_FIELDS[category]?.includes(rankMetric) ? rankMetric : RANK_FIELDS[category]?.[0];
  const ranking = useMemo(() => ({sample: shown, category, field: metric}), [shown, category, metric]);
  const publications = useMemo(() => ({sample: only(sample, 'publication_details', 'publication_table_details')}), [sample]);
  const fresh = snapshot.state === 'collecting' && Number.isFinite(snapshot.sample_age_seconds) &&
    snapshot.sample_age_seconds <= snapshot.stale_after_seconds;
  return <Box sx={{minHeight: 350, flexShrink: 0}}>
    <FormReference formKey="firebird-activity-details" />
    <Alert severity={fresh ? 'info' : 'warning'}>
      {fresh ? 'Latest collector snapshot' : 'Past or unavailable collector snapshot'}: {sample?.ended_at || 'Unavailable'}.
      Coverage: {sample?.coverage || 'Unknown'}. Source: {group?.status || 'Unavailable'}.
      Group observed: {group?.observed_at || sample?.started_at || 'Unavailable'}.
      {group?.age_seconds != null && ` Inventory age at sample: ${group.age_seconds} seconds.`}
      Native timestamps retain their source timezone semantics.
      {group?.values?.collector_excluded && ' Collector excluded.'}
      {group?.values?.truncated && ' Truncated to 100 visible rows in native query order.'}
    </Alert>
    <TextField select size="small" label="Activity category" value={category}
      onChange={(event) => setCategory(event.target.value)} sx={{my: 1}}>
      {FIREBIRD_ACTIVITY.map((item) => <MenuItem key={item.id} value={item.id}>{item.label}</MenuItem>)}
    </TextField>
    {RANK_FIELDS[category] && <TextField select size="small" label="Rank captured observations by" value={metric}
      onChange={(event) => setRankMetric(event.target.value)} sx={{my: 1, ml: 1}}>
      {RANK_FIELDS[category].map((field) => <MenuItem key={field} value={field}>{field.replaceAll('_', ' ')}</MenuItem>)}
    </TextField>}
    {metric && <HostFigure name="firebird.ranking" data={ranking} />}
    {['publication_details', 'publication_table_details'].includes(category) && <>
      <Alert severity="info">Publication and membership inventories are bounded independently.
        {sample?.groups?.publication_details?.values?.truncated && ' Publication inventory truncated.'}
        {sample?.groups?.publication_table_details?.values?.truncated && ' Membership inventory truncated.'}
        {sample?.groups?.publication_details?.status !== 'available' && ' Publication attributes unavailable.'}
        {sample?.groups?.publication_table_details?.status !== 'available' && ' Membership source unavailable.'}
      </Alert>
      <HostFigure name="firebird.publications" data={publications} />
    </>}
    <TextField size="small" label="Filter captured detail rows (charts retain full capture)" value={filter}
      onChange={(event) => setFilter(event.target.value)} sx={{my: 1}} />
    <Box>Native state: 0 idle, 1 active; statement state 2 is stalled and does not establish a lock wait.</Box>
    {['statement_details', 'compiled_details'].includes(category) && serverId && targetId && <FirebirdStatementDetails
      key={`${serverId}:${targetId}:${category}`} serverId={serverId} targetId={targetId} sample={sample}
      compiled={category === 'compiled_details'} />}
    <HostFigure name="firebird.activity" data={rows} />
  </Box>;
}
FirebirdActivityView.propTypes = {snapshot: PropTypes.object.isRequired, serverId: PropTypes.number, targetId: PropTypes.string};
