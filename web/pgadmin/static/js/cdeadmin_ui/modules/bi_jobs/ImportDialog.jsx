/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Import of a Superset or Metabase export into the job (docs/ANALYTICS_JOB_MODEL.md). "Check" reads the file and shows what would be
 * imported and what would not, without changing the job; "Import" then applies it. Nothing is dropped without a line in the report.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {summariseImport} from './jobModel';

const LEVEL_LABEL = {lost: gettext('Not imported'), skipped: gettext('Left out'), info: gettext('Note')};

export function ImportDialog({open, job, onCheck, onImport, onClose, busy = false, error = ''}) {
  const connections = job?.connections || [];
  const [source, setSource] = useState('superset');
  const [file, setFile] = useState(null);
  const [ref, setRef] = useState('');
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (open) { setSource('superset'); setFile(null); setResult(null); setRef(connections[0]?.connection_ref || ''); }
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps

  const check = async () => { setResult(await onCheck(source, file, ref)); };
  const summary = result ? summariseImport(result) : null;

  return (
    <Dialog open={open} title={gettext('Import dashboards')} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Close')}</Button>
          <Button disabled={busy || !file || !ref} onClick={check}>{gettext('Check file')}</Button>
          <Button intent="primary" loading={busy} disabled={!result || !summary.total}
            onClick={() => onImport(source, file, ref)}>{gettext('Import')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Select label={gettext('Export from')} value={source} onChange={(v) => { setSource(v); setResult(null); }}
          options={[{value: 'superset', label: gettext('Apache Superset (ZIP)')}, {value: 'metabase', label: gettext('Metabase (serialization ZIP or API JSON)')}, {value: 'ddn', label: gettext('Job file (DDN)')}]} />
        <Box component="label" sx={{fontSize: '0.8125rem'}}>
          {gettext('Export file')}
          <input type="file" accept=".zip,.json,.ddn,application/zip,application/json,text/plain" style={{display: 'block', marginTop: 4}}
            onChange={(e) => { setFile(e.target.files?.[0] || null); setResult(null); }} />
        </Box>
        <Select label={gettext('Read the data through connection')} value={ref} onChange={(v) => { setRef(v); setResult(null); }}
          options={connections.map((c) => ({value: c.connection_ref, label: c.label}))}
          helperText={gettext('Connection details inside the file are never imported.')} />
        {summary && (
          <Box>
            <Banner status={summary.total ? 'info' : 'warning'}>{summary.text}</Banner>
            {summary.groups.map((g) => (
              <Box key={g.level} sx={{mt: 1}}>
                <Box sx={{fontWeight: 600}}>{`${LEVEL_LABEL[g.level] || g.level} (${g.items.length})`}</Box>
                <Box component="ul" sx={{margin: 0, paddingLeft: 2, fontSize: '0.8125rem', maxHeight: 220, overflow: 'auto'}}>
                  {g.items.map((r, i) => <li key={`${r.kind}-${r.name}-${i}`}><b>{r.name}</b>: {r.message}</li>)}
                </Box>
              </Box>
            ))}
          </Box>
        )}
      </Stack>
    </Dialog>
  );
}

ImportDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, onCheck: PropTypes.func.isRequired, onImport: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};
