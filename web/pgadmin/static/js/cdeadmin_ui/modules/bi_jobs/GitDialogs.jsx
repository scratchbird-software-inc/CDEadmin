/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Git history of jobs (docs/ANALYTICS_JOB_MODEL.md, section 8). The settings dialog edits the application-wide default; the history dialog shows
 * the commits that changed a job's file and commits it on request. Commits stay on this machine: nothing here pushes to anything.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Checkbox} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {GIT_KEYS, commitLine, gitSettingsFromState, gitStateFromSettings, projectGitSettings, projectGitState, remoteHost} from './jobModel';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem', whiteSpace: 'nowrap'};

export function GitSettingsDialog({open, info, credentials = [], note = '', onSave, onSaveCredential, onDeleteCredential, onClone, onClose, busy = false, error = ''}) {
  const [s, setS] = useState(() => gitStateFromSettings(null));
  const [cred, setCred] = useState({host: '', username: '', secret: '', kind: 'token'});
  const [clone, setClone] = useState({url: '', folder: '', branch: 'main'});
  const set = (key, value) => setS((cur) => ({...cur, [key]: value}));
  useEffect(() => {
    if (open) { setS(gitStateFromSettings(info?.application)); setCred({host: '', username: '', secret: '', kind: 'token'}); setClone({url: '', folder: '', branch: 'main'}); }
  }, [open, info]);
  const admin = !!info?.administrator;
  const suggested = remoteHost(s.remote);

  return (
    <Dialog open={open} title={gettext('Git settings')} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!admin} onClick={() => onSave(gitSettingsFromState(s))}>{gettext('Save')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Banner status="info">{gettext('This is the application default. A project can set its own, and a project override wins over both. Commits stay on this machine until you press Push on a job.')}</Banner>
        {note && <Banner status="info">{note}</Banner>}
        {!admin && <Banner status="warning">{gettext('Only an administrator can change the application Git settings.')}</Banner>}
        <Checkbox label={gettext('Keep the history of jobs in Git')} checked={s.enabled} onChange={(on) => set('enabled', on)} />
        <TextField label={gettext('Repository folder')} value={s.repository} onChange={(e) => set('repository', e.target.value)}
          helperText={gettext('An existing Git repository, as a full path. Leave empty and ScratchBird Studio keeps its own (one for each project, and a personal one for a job without a project); those stay on this machine.')} />
        <TextField label={gettext('Remote')} value={s.remote} onChange={(e) => set('remote', e.target.value)}
          helperText={gettext('Where Pull and Push go: an https:// address, or the full path of a repository folder (a shared drive). Only used with a repository folder of your own. Never put a user name or password in it.')} />
        <Box sx={{display: 'flex', gap: 1}}>
          <TextField label={gettext('Branch')} value={s.branch} onChange={(e) => set('branch', e.target.value)} />
          <TextField label={gettext('Folder in the repository')} value={s.directory} onChange={(e) => set('directory', e.target.value)} />
        </Box>
        <Checkbox label={gettext('Commit when a job changes status')} checked={s.commitOnStatus} onChange={(on) => set('commitOnStatus', on)} />

        <Box sx={{fontWeight: 600}}>{gettext('Your saved credentials')}</Box>
        <Banner status="info">{gettext('These are yours alone. They are kept encrypted in your own configuration database, are used only when you press Clone, Pull or Push, and are never shown again, written to a file or put in a job.')}</Banner>
        {credentials.length === 0 && <Box sx={{fontSize: '0.8125rem'}}>{gettext('None saved. A public repository needs none.')}</Box>}
        {credentials.map((c) => (
          <Box key={c.host} sx={{display: 'flex', gap: 1, alignItems: 'center', fontSize: '0.8125rem'}}>
            <b>{c.host}</b><span>{c.username || gettext('(no user name)')}</span><span>{c.kind === 'token' ? gettext('token') : gettext('password')}</span>
            <Button disabled={busy} onClick={() => onDeleteCredential(c.host)}>{gettext('Remove')}</Button>
          </Box>
        ))}
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
          <TextField label={gettext('Host')} value={cred.host} placeholder={suggested} onChange={(e) => setCred({...cred, host: e.target.value})} />
          <TextField label={gettext('User name')} value={cred.username} onChange={(e) => setCred({...cred, username: e.target.value})} />
          <TextField label={gettext('Token or password')} type="password" autoComplete="new-password" value={cred.secret} onChange={(e) => setCred({...cred, secret: e.target.value})} />
          <Button disabled={busy || !(cred.host || suggested) || !cred.secret}
            onClick={() => { onSaveCredential({...cred, host: cred.host || suggested}); setCred({host: '', username: '', secret: '', kind: 'token'}); }}>{gettext('Save credential')}</Button>
        </Box>

        <Box sx={{fontWeight: 600}}>{gettext('Clone an existing repository')}</Box>
        <Box sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
          <TextField label={gettext('Address or folder')} value={clone.url} onChange={(e) => setClone({...clone, url: e.target.value})} />
          <TextField label={gettext('Clone into (new or empty folder)')} value={clone.folder} onChange={(e) => setClone({...clone, folder: e.target.value})} />
          <TextField label={gettext('Branch')} value={clone.branch} onChange={(e) => setClone({...clone, branch: e.target.value})} />
          <Button disabled={busy || !clone.url || !clone.folder}
            onClick={async () => { if (await onClone(clone)) { setS((cur) => ({...cur, repository: clone.folder.trim(), remote: clone.url.trim(), branch: clone.branch.trim() || 'main'})); } }}>{gettext('Clone')}</Button>
        </Box>
      </Stack>
    </Dialog>
  );
}

GitSettingsDialog.propTypes = {
  open: PropTypes.bool, info: PropTypes.object, credentials: PropTypes.array, note: PropTypes.string, onSave: PropTypes.func.isRequired,
  onSaveCredential: PropTypes.func.isRequired, onDeleteCredential: PropTypes.func.isRequired, onClone: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};

const GIT_LABELS = {
  enabled: gettext('Keep the history of jobs in Git'), repository: gettext('Repository folder'), remote: gettext('Remote'),
  branch: gettext('Branch'), directory: gettext('Folder in the repository'), commit_on_status: gettext('Commit when a job changes status'),
};

/*
 * The Git settings of one project at its two scopes. Each setting either inherits (follows the scope below it: the application default, then the
 * project setting) or has its own value. The project setting is for project managers; the project override, which wins over both, and the
 * repository folder (a path on this machine's disk) are for an administrator.
 */
export function ProjectGitDialog({open, info, onSave, onClose, busy = false, error = ''}) {
  const [scope, setScope] = useState('project');
  const [s, setS] = useState(() => projectGitState(null, 'project'));
  useEffect(() => { if (open) { setScope('project'); setS(projectGitState(info, 'project')); } }, [open, info]);
  const pick = (next) => { setScope(next); setS(projectGitState(info, next)); };
  const setField = (key, patch) => setS((cur) => ({...cur, [key]: {...cur[key], ...patch}}));
  const canEdit = scope === 'project' ? !!info?.can_edit_project : !!info?.can_edit_override;
  const locked = (key) => !canEdit || (key === 'repository' && !info?.can_set_repository);

  return (
    <Dialog open={open} title={`${gettext('Project Git settings')}: ${info?.project_ref || ''}`} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!canEdit} onClick={() => onSave(scope, projectGitSettings(s))}>{gettext('Save')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <Box sx={{display: 'flex', gap: 1}}>
          <Button disabled={busy || scope === 'project'} onClick={() => pick('project')}>{gettext('Project setting')}</Button>
          <Button disabled={busy || scope === 'project_override'} onClick={() => pick('project_override')}>{gettext('Project override')}</Button>
        </Box>
        <Banner status="info">{scope === 'project'
          ? gettext('A setting that inherits follows the application default. Project managers can change the project setting.')
          : gettext('The override wins over the project setting. A setting that inherits follows the project setting. Only an administrator can change it.')}</Banner>
        {!canEdit && <Banner status="warning">{scope === 'project'
          ? gettext('You need manager access to this project to change its Git settings.') : gettext('Only an administrator can change a project override.')}</Banner>}
        {GIT_KEYS.map((key) => {
          const f = s[key];
          const boolean = key === 'enabled' || key === 'commit_on_status';
          return (
            <Box key={key} sx={{display: 'flex', gap: 2, alignItems: 'flex-end'}}>
              <Checkbox label={gettext('Inherit')} checked={f.inherit} disabled={locked(key)} onChange={(on) => setField(key, {inherit: on})} />
              {boolean
                ? <Checkbox label={GIT_LABELS[key]} checked={!!f.value} disabled={f.inherit || locked(key)} onChange={(on) => setField(key, {value: on})} />
                : <TextField label={GIT_LABELS[key]} value={String(f.value ?? '')} disabled={f.inherit || locked(key)} onChange={(e) => setField(key, {value: e.target.value})}
                  helperText={key === 'repository' && !info?.can_set_repository ? gettext('Only an administrator can choose the folder') : ''} />}
            </Box>
          );
        })}
        <Box sx={{fontSize: '0.8125rem', color: 'var(--sr-text-muted)'}}>
          {`${gettext('In force now')}: ${info?.effective?.enabled ? gettext('on') : gettext('off')}, ${info?.effective?.repository || gettext('managed repository')}, ${gettext('branch')} ${info?.effective?.branch || ''}`}
        </Box>
      </Stack>
    </Dialog>
  );
}

ProjectGitDialog.propTypes = {open: PropTypes.bool, info: PropTypes.object, onSave: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string};

export function GitHistoryDialog({open, job, history, onCommit, onSync, onRestore, onClose, busy = false, error = '', note = ''}) {
  const [message, setMessage] = useState('');
  useEffect(() => { if (open) setMessage(''); }, [open]);
  const rows = (history?.commits || []).map(commitLine);

  return (
    <Dialog open={open} title={`${gettext('Git history')}: ${job?.name || ''}`} size="large" busy={busy} validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Close')}</Button>
          <Button disabled={busy || !history?.can_sync} title={history?.can_sync ? history.remote : gettext('Set a repository folder and a remote in the Git settings')}
            onClick={() => onSync('pull')}>{gettext('Pull')}</Button>
          <Button disabled={busy || !history?.can_sync} title={history?.can_sync ? history.remote : gettext('Set a repository folder and a remote in the Git settings')}
            onClick={() => onSync('push')}>{gettext('Push')}</Button>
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
                  <thead><tr>{[gettext('Commit'), gettext('Day'), gettext('Status'), gettext('Revision'), gettext('Approved by'), gettext('Author'), gettext('Subject'), '']
                    .map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
                  <tbody>{rows.map((r, i) => (
                    <tr key={r.short + r.day}>
                      <td style={cell}><code>{r.short}</code></td><td style={cell}>{r.day}</td><td style={cell}>{r.status}</td><td style={cell}>{r.revision}</td>
                      <td style={cell}>{r.approvedBy}</td><td style={cell}>{r.author}</td><td style={cell}>{r.subject}</td>
                      <td style={cell}><Button disabled={busy} onClick={() => onRestore(history.commits[i].commit)}>{gettext('Restore as new job')}</Button></td>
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
  open: PropTypes.bool, job: PropTypes.object, history: PropTypes.object, onCommit: PropTypes.func.isRequired, onSync: PropTypes.func.isRequired, onRestore: PropTypes.func.isRequired, onClose: PropTypes.func.isRequired,
  busy: PropTypes.bool, error: PropTypes.string, note: PropTypes.string,
};
