/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Conversion of a project's earlier BI questions and dashboards into this job (docs/ANALYTICS_JOB_MODEL.md). "Check" shows what would be
 * converted and what would not, without changing anything; "Convert" adds it to the job. The earlier designs are not touched.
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

const LEVEL_LABEL = {lost: gettext('Not converted'), skipped: gettext('Left out'), info: gettext('Note')};

export function ConvertDialog({open, job, projects, onCheck, onConvert, onClose, busy = false, error = ''}) {
  const connections = job?.connections || [];
  const [project, setProject] = useState('');
  const [ref, setRef] = useState('');
  const [result, setResult] = useState(null);
  useEffect(() => {
    if (open) { setProject(''); setRef(connections[0]?.connection_ref || ''); setResult(null); }
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  // The project list arrives after the dialog opens, so the first project is chosen once it is here.
  useEffect(() => {
    if (open && !project && projects.length) setProject(projects[0].value);
  }, [open, project, projects]);
  const summary = result ? summariseImport(result) : null;

  return (
    <Dialog open={open} title={gettext('Convert earlier BI designs')} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Close')}</Button>
          <Button disabled={busy || !project || !ref} onClick={async () => setResult(await onCheck(project, ref))}>{gettext('Check')}</Button>
          <Button intent="primary" loading={busy} disabled={!result || !summary.total} onClick={() => onConvert(project, ref)}>{gettext('Convert')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Select label={gettext('Project')} value={project} onChange={(v) => { setProject(v); setResult(null); }} options={projects}
          helperText={projects.length ? gettext('Its questions and dashboards are copied into this job; the originals stay as they are.') : gettext('No project found.')} />
        <Select label={gettext('Read the data through connection')} value={ref} onChange={(v) => { setRef(v); setResult(null); }}
          options={connections.map((c) => ({value: c.connection_ref, label: c.label}))} />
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

ConvertDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, projects: PropTypes.array.isRequired, onCheck: PropTypes.func.isRequired,
  onConvert: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};
