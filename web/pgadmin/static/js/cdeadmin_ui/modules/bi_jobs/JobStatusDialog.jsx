/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Move a job's status (docs/ANALYTICS_JOB_MODEL.md section 8): WIP, DRAFT, PENDING, APPROVED. The dialog shows the review checks
 * that run before PENDING; an error blocks the move, a warning does not. An approved job is frozen, so its only action is
 * a new revision.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

const NEXT = {WIP: ['DRAFT'], DRAFT: ['WIP', 'PENDING'], PENDING: ['DRAFT', 'APPROVED'], APPROVED: []};
const MEANING = {
  WIP: gettext('Work in progress; only partly implemented.'),
  DRAFT: gettext('Implemented far enough to be shared.'),
  PENDING: gettext('Pending review. It may be sent back to DRAFT.'),
  APPROVED: gettext('Accepted; ready for use. An approved job is frozen: make a new revision to change it.'),
};

export function JobStatusDialog({open, job, client, onMoved, onNewRevision, onClose}) {
  const [target, setTarget] = useState('');
  const [comment, setComment] = useState('');
  const [checks, setChecks] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open || !job) return;
    setTarget((NEXT[job.status] || [])[0] || '');
    setComment('');
    setError('');
    client.checks(job.job_id).then(setChecks).catch((e) => setError(e.message));
  }, [open, job, client]);

  if (!job) return null;
  const options = (NEXT[job.status] || []).map((s) => ({value: s, label: s}));
  const blocking = checks.filter((c) => !c.ok && c.severity === 'error');
  const needsChecks = target === 'PENDING' || target === 'APPROVED';

  const move = async () => {
    setBusy(true);
    setError('');
    try {
      onMoved(await client.moveStatus(job.job_id, target, comment));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const revise = async () => {
    setBusy(true);
    setError('');
    try {
      onNewRevision(await client.newRevision(job.job_id));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} title={`${gettext('Job status')}: ${job.name}`} size="medium" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          {job.status === 'APPROVED'
            ? <Button intent="primary" loading={busy} onClick={revise}>{gettext('New revision')}</Button>
            : <Button intent="primary" loading={busy} disabled={!target || (needsChecks && blocking.length > 0)} onClick={move}>
              {target ? `${gettext('Move to')} ${target}` : gettext('Move')}
            </Button>}
        </>
      )}>
      <Stack gap="standard">
        <Box sx={{fontSize: '0.8125rem'}}>
          {['WIP', 'DRAFT', 'PENDING', 'APPROVED'].map((s) => (
            <Box key={s} sx={{opacity: s === job.status ? 1 : 0.7, fontWeight: s === job.status ? 600 : 400}}>{s}: {MEANING[s]}</Box>
          ))}
        </Box>
        {job.status !== 'APPROVED' && (
          <>
            <Select label={gettext('Move to')} value={target} options={options} onChange={setTarget} />
            <TextField label={gettext('Comment')} value={comment} onChange={(e) => setComment(e.target.value)}
              helperText={gettext('Kept with the change.')} />
            <Box sx={{fontWeight: 600}}>{gettext('Review checks')}</Box>
            <Box component="table" sx={{width: '100%', borderCollapse: 'collapse', fontSize: '0.8125rem'}}>
              <tbody>
                {checks.map((c) => (
                  <tr key={c.name}>
                    <td style={{padding: '3px 8px'}}>{c.name}</td>
                    <td style={{padding: '3px 8px', color: c.ok ? 'var(--sr-success)' : (c.severity === 'error' ? 'var(--sr-danger)' : 'var(--sr-warning)')}}>
                      {c.ok ? gettext('passed') : `${c.severity}${c.detail ? `: ${c.detail}` : ''}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </Box>
            {needsChecks && blocking.length > 0 && <Banner status="error">{gettext('Fix the failed checks before moving to this status.')}</Banner>}
          </>
        )}
      </Stack>
    </Dialog>
  );
}

JobStatusDialog.propTypes = {
  open: PropTypes.bool,
  job: PropTypes.object,
  client: PropTypes.object.isRequired,
  onMoved: PropTypes.func.isRequired,
  onNewRevision: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired,
};
