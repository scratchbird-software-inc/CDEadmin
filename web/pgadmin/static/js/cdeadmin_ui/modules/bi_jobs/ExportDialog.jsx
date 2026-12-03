/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Export of the job as another BI tool's bundle (docs/ANALYTICS_JOB_MODEL.md). "Prepare" builds the bundle and shows what it holds and what it
 * cannot hold; "Download" saves the file. No credential or real connection address is ever in the file.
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

const LEVEL_LABEL = {lost: gettext('Changed'), skipped: gettext('Not exported'), info: gettext('Note')};

export function ExportDialog({open, onPrepare, onDownload, onClose, busy = false, error = ''}) {
  const [target, setTarget] = useState('superset');
  const [result, setResult] = useState(null);
  useEffect(() => { if (open) { setTarget('superset'); setResult(null); } }, [open]);
  const prepare = async () => { setResult(await onPrepare(target)); };
  const summary = result ? summariseImport({counts: {datasources: result.counts.datasets, displays: result.counts.charts, dashboards: result.counts.dashboards},
    report: result.report}) : null;

  return (
    <Dialog open={open} title={gettext('Export dashboards')} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Close')}</Button>
          <Button disabled={busy} onClick={prepare}>{gettext('Prepare')}</Button>
          <Button intent="primary" disabled={busy || !result} onClick={() => onDownload(result)}>{gettext('Download')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Select label={gettext('Export for')} value={target} onChange={(v) => { setTarget(v); setResult(null); }}
          options={[{value: 'superset', label: gettext('Apache Superset (ZIP)')}, {value: 'metabase', label: gettext('Metabase (serialization ZIP)')}, {value: 'ddn', label: gettext('Job file (DDN, for git)')}]}
          helperText={gettext('The file holds no credentials. Another tool needs its connection set up; a job file is read back through a connection of the job it is added to.')} />
        {summary && (
          <Box>
            <Banner status="info">{`${result.counts.datasets} ${gettext('datasets')}, ${result.counts.charts} ${gettext('charts')}, ${result.counts.dashboards} ${gettext('dashboards')}`}</Banner>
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

ExportDialog.propTypes = {
  open: PropTypes.bool, onPrepare: PropTypes.func.isRequired, onDownload: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool, error: PropTypes.string,
};
