/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Git history of jobs (docs/BI_JOB_MODEL.md, section 8). The settings dialog edits the application-wide default; the history dialog shows
 * the commits that changed a job's file and commits it on request. Commits stay on this machine: nothing here pushes to anything.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack, Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {commitLine, gitSettingsFromState, gitStateFromSettings} from './jobModel';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem', whiteSpace: 'nowrap'};

export function GitSettingsDialog({open, info, onSave, onClose, busy = false, error = ''}) {
  const [s, setS] = useState(() => gitStateFromSettings(null));
  const set = (key, value) => setS((cur) => ({...cur, [key]: value}));
  useEffect(() => { if (open) setS(gitStateFromSettings(info?.application)); }, [open, info]);
  const admin = !!info?.administrator;

  return (
    <Dialog open={open} title={gettext('Git settings')} size="medium" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!admin} onClick={() => onSave(gitSettingsFromState(s))}>{gettext('Save')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Banner status="info">{gettext('This is the application default. A project can set its own, and a project override wins over both. Commits stay on this machine: nothing is ever pushed.')}</Banner>
        {!admin && <Banner status="warning">{gettext('Only an administrator can change the application Git settings.')}</Banner>}
        <Checkbox label={gettext('Keep the history of jobs in Git')} checked={s.enabled} onChange={(on) => set('enabled', on)} />
        <TextField label={gettext('Repository folder')} value={s.repository} onChange={(e) => set('repository', e.target.value)}
          helperText={gettext('An existing Git repository, as a full path. Leave empty and ScratchRobin keeps its own: one for each project, and a personal one for a job without a project.')} />
        <Box sx={{display: 'flex', gap: 1}}>
          <TextField label={gettext('Branch')} value={s.branch} onChange={(e) => set('branch', e.target.value)} />
          <TextField label={gettext('Folder in the repository')} value={s.directory} onChange={(e) => set('directory', e.target.value)} />
        </Box>
        <Checkbox label={gettext('Commit when a job changes status')} checked={s.commitOnStatus} onChange={(on) => set('commitOnStatus', on)} />
      </Stack>
    </Dialog>
  );
}

GitSettingsDialog.propTypes = {
  open: PropTypes.bool, info: PropTypes.object, onSave: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool, error: PropTypes.string,
};

export function GitHistoryDialog({open, job, history, onCommit, onClose, busy = false, error = '', note = ''}) {
  const [message, setMessage] = useState('');
  useEffect(() => { if (open) setMessage(''); }, [open]);
  const rows = (history?.commits || []).map(commitLine);

  return (
    <Dialog open={open} title={`${gettext('Git history')}: ${job?.name || ''}`} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Close')}</Button>
          <Button intent="primary" loading={busy} disabled={!history?.enabled} onClick={() => onCommit(message)}>{gettext('Commit now')}</Button>
        </>
      )}>
      <Stack gap="standard">
        {history && !history.enabled && <Banner status="warning">{gettext('Git history is off. An administrator can turn it on in Git settings.')}</Banner>}
        {note && <Banner status="info">{note}</Banner>}
        {history?.enabled && (
          <>
            <Box sx={{fontSize: '0.75rem', color: 'var(--sr-text-muted)'}}>{`${history.repository} · ${history.path}`}</Box>
            <TextField label={gettext('Message (optional)')} value={message} onChange={(e) => setMessage(e.target.value)} />
            {rows.length === 0 && <Box sx={{fontSize: '0.8125rem'}}>{gettext('No commit yet for this job.')}</Box>}
            {rows.length > 0 && (
              <Box sx={{overflow: 'auto', maxHeight: 320, border: '1px solid var(--sr-border-subtle)'}}>
                <Box component="table" sx={{width: '100%', borderCollapse: 'collapse'}}>
                  <thead><tr>{[gettext('Commit'), gettext('Day'), gettext('Status'), gettext('Revision'), gettext('Approved by'), gettext('Author'), gettext('Subject')]
                    .map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
                  <tbody>{rows.map((r) => (
                    <tr key={r.short + r.day}>
                      <td style={cell}><code>{r.short}</code></td><td style={cell}>{r.day}</td><td style={cell}>{r.status}</td><td style={cell}>{r.revision}</td>
                      <td style={cell}>{r.approvedBy}</td><td style={cell}>{r.author}</td><td style={cell}>{r.subject}</td>
                    </tr>
                  ))}</tbody>
                </Box>
              </Box>
            )}
          </>
        )}
      </Stack>
    </Dialog>
  );
}

GitHistoryDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, history: PropTypes.object, onCommit: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool, error: PropTypes.string, note: PropTypes.string,
};
