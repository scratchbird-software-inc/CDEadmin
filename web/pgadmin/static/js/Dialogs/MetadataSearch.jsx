import PagedDataGrid from '../cdeadmin_ui/data/PagedDataGrid';
import {GridAction} from '../cdeadmin_ui/data/GridNavigation';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import {compactFormSx} from '../cdeadmin_ui/foundations/compactFormLayout';
import {useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Alert, Box, Button, Checkbox, FormControlLabel, TextField, Typography} from '@mui/material';
import FormReference from '../cdeadmin_ui/navigation/FormReference';

// A server with no registered database is searched as a whole.
const WHOLE_SERVER = [{target_id: 'cdeadmin-server-scope', label: 'This server'}];

export default function MetadataSearch({targets: registered, post, onOpen}) {
  const targets = registered?.length ? registered : WHOLE_SERVER;
  const [selected, setSelected] = useState([]);
  const [fields, setFields] = useState(['name', 'description', 'source', 'fields']);
  const [query, setQuery] = useState('');
  const [kind, setKind] = useState('');
  const [results, setResults] = useState([]);
  const [busy, setBusy] = useState(false);
  const [stopped, setStopped] = useState(false);
  const stop = useRef(false), generation = useRef(0);
  const targetScope = JSON.stringify(targets.map(target => [target.target_id, target.database, target.label]));
  useEffect(() => {
    generation.current++; stop.current = true; setResults([]); setSelected([]); setBusy(false); setStopped(false);
    return () => {generation.current++; stop.current = true;};
  }, [post, targetScope]);
  const toggle = (values, value) => values.includes(value) ? values.filter(item => item !== value) : [...values, value];
  const run = async () => {
    const serial = ++generation.current;
    stop.current = false; setStopped(false); setBusy(true); setResults([]);
    try {
      for (const target of targets.filter(item => selected.includes(item.target_id))) {
        if (stop.current || serial !== generation.current) break;
        let result;
        try {
          result = await post({action: 'metadata_search', request: {target_id: target.target_id, query, kind, fields}});
          if (result.target_id !== target.target_id) throw new Error('ScopeMismatch');
        } catch {result = {error: 'Database search unavailable. Check registration, credentials and catalog access.'};}
        if (serial === generation.current) setResults(current => [...current, {target, ...result}]);
      }
    } finally {if (serial === generation.current) {setBusy(false); setStopped(stop.current);}}
  };
  return <Box data-cde-compact-form sx={{p: 2, overflow: 'auto', ...compactFormSx}}>
    <FormReference formKey="firebird-metadata-search" />
    <Alert severity="info">Search registered databases on this server using their authorized catalog connections. User SQL transactions are unchanged. Results cover only visible metadata.</Alert>
    <Box>{targets.map(target => <FormControlLabel key={target.target_id} label={target.label || target.database || target.target_id}
      control={<Checkbox disabled={busy} checked={selected.includes(target.target_id)} onChange={() => setSelected(toggle(selected, target.target_id))} />} />)}</Box>
    <TextField label="Metadata search text" value={query} disabled={busy} inputProps={{maxLength: 256}} onChange={event => setQuery(event.target.value)} />
    <TextField label="Exact object kind (optional)" value={kind} disabled={busy} onChange={event => setKind(event.target.value)} />
    <Box>{['name', 'kind', 'description', 'source', 'fields'].map(field => <FormControlLabel key={field} label={field}
      control={<Checkbox checked={fields.includes(field)} disabled={busy} onChange={() => setFields(toggle(fields, field))} />} />)}</Box>
    <Button disabled={busy || !selected.length || !fields.length || !query.trim()} onClick={run}>Search metadata</Button>
    <Button disabled={!busy} onClick={() => {stop.current = true;}}>Stop after current database</Button>
    {stopped && <Alert severity="info">Search stopped. Completed database results remain visible.</Alert>}
    {results.map(result => <Box key={result.target.target_id} sx={{my: 1}}>
      <Typography variant="h6">{result.target.label || result.target.database || result.target.target_id}</Typography>
      {result.error ? <Alert severity="warning">{result.error}</Alert> : <>
        <Typography>{result.match_count} matches. {result.coverage}</Typography>
        {result.truncated && <Alert severity="warning">Only the first 500 matches are shown. Narrow the search.</Alert>}
        {result.missing_ddl_count > 0 && <Alert severity="warning">Native DDL unavailable for {result.missing_ddl_count} objects.</Alert>}
        {(result.catalog_coverage || []).filter(item => item.state === 'partial').map((item, index) => <Alert severity="warning" key={'coverage-' + index}>
          Partial native catalog. Unavailable sections: {(item.unavailable_sections || []).join(', ') || 'not reported'}.
        </Alert>)}
        {(result.catalog_warnings || []).map((warning, index) => <Alert severity="warning" key={'warning-' + index}>{warning}</Alert>)}
        {(result.catalog_observations || []).filter(item => !item.available).map((item, index) => <Alert severity="warning" key={index}>{item.section}: unavailable ({item.error_type}).</Alert>)}
        <Box sx={{height: 360, minWidth: 0, overflow: 'auto'}}>
          <PagedDataGrid readOnly rows={result.matches} rowKeyGetter={row => row.resource_id}
            gridId="provider/metadata-search" aria-label="Metadata search matches" columns={[
              {key: 'resource_kind', name: 'Kind', width: 120},
              {key: 'display_name', name: 'Object', minWidth: 200,
                renderCell: ({row}) => (row.display_path || [row.display_name]).join(' / ')},
              {key: 'matched_fields', name: 'Matched fields', width: 160,
                renderCell: ({row}) => row.matched_fields.join(', ')},
              {key: 'snippet', name: 'Match', minWidth: 300,
                renderCell: ({row}) => <span title={row.snippet}>{row.snippet}{row.snippet_truncated ? ' …' : ''}</span>},
              {key: 'open', name: 'Open', width: 70, renderCell: ({row}) =>
                <GridAction label={`${row.resource_kind}: ${(row.display_path || [row.display_name]).join(' / ')}`}
                  disabled={!onOpen} onClick={() => onOpen(result.target.target_id, row)}><OpenInNewIcon fontSize="small" /></GridAction>},
            ]} />
        </Box>
      </>}
    </Box>)}
  </Box>;
}
MetadataSearch.propTypes = {targets: PropTypes.array, post: PropTypes.func.isRequired, onOpen: PropTypes.func};
