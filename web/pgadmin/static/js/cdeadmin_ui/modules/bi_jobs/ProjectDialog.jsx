/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Attach a job to a project (docs/ANALYTICS_JOB_MODEL.md, section 9). The project keeps the job's identity and reads its status; the job does not need
 * the project to run. Only projects the user may add to are offered, and the server checks that again.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

export function ProjectDialog({open, job, projects, onSave, onClose, busy = false, error = ''}) {
  const [project, setProject] = useState('');
  useEffect(() => { if (open) setProject(job?.project_ref || ''); }, [open, job]);
  const options = [{value: '', label: gettext('(no project)')}, ...projects];
  const missing = job?.project_ref && !projects.some((p) => p.value === job.project_ref);

  return (
    <Dialog open={open} title={gettext('Project')} size="medium" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={project === (job?.project_ref || '')} onClick={() => onSave(project)}>{gettext('Save')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Banner status="info">{gettext('The project keeps this job\'s identity and reads its status. The job runs without the project, and the project\'s own status never changes the job\'s.')}</Banner>
        {missing && <Banner status="warning">{`${gettext('You can no longer add to project')} ${job.project_ref}. ${gettext('Its repository and Git settings stop applying to this job until you detach it or get access again.')}`}</Banner>}
        <Select label={gettext('Attach to project')} value={project} onChange={setProject} options={options}
          helperText={gettext('Only projects you can add to are listed.')} />
      </Stack>
    </Dialog>
  );
}

ProjectDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, projects: PropTypes.array.isRequired, onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};
