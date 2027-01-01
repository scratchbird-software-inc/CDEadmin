/*
 * The Analytics job Git and connection dialogs: GitSettingsDialog, ProjectGitDialog, GitHistoryDialog and ConnectionsDialog
 * (docs/ANALYTICS_JOB_MODEL.md sections 4 and 8). The host decides every rule; these tests check what the person sees and which calls the dialogs make.
 */
import {act, fireEvent, render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';

const mockEntries = {list: []};
jest.mock('sources/cdeadmin_ui/editors/SQLConnections', () => ({useSQLConnections: () => ({entries: mockEntries.list, selected: null})}));
jest.mock('sources/api_instance', () => ({__esModule: true, default: () => ({
  get: jest.fn().mockResolvedValue({data: {result: [{_id: 7, username: 'sysdba', db: 'sales'}]}}),
})}));

import {GitSettingsDialog, ProjectGitDialog, GitHistoryDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/GitDialogs';
import {ConnectionsDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/ConnectionsDialog';

const GitSettings = withTheme(GitSettingsDialog);
const ProjectGit = withTheme(ProjectGitDialog);
const GitHistory = withTheme(GitHistoryDialog);
const Connections = withTheme(ConnectionsDialog);

describe('GitSettingsDialog', () => {
  const base = {onSave: jest.fn(), onSaveCredential: jest.fn(), onDeleteCredential: jest.fn(), onClone: jest.fn(), onClose: jest.fn()};

  it('lets an administrator save the edited settings and suggests the host of the remote for a credential', () => {
    const onSave = jest.fn();
    const onSaveCredential = jest.fn();
    render(<GitSettings open {...base} onSave={onSave} onSaveCredential={onSaveCredential}
      info={{administrator: true, application: {enabled: true, repository: '/srv/jobs', branch: 'main', directory: 'jobs', remote: 'https://git.example.org/jobs.git'}}} />);
    expect(screen.getByLabelText('Host')).toHaveAttribute('placeholder', 'git.example.org');
    fireEvent.change(screen.getByLabelText('Token or password'), {target: {value: 's3cret'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save credential'}));
    expect(onSaveCredential).toHaveBeenCalledWith({host: 'git.example.org', username: '', secret: 's3cret', kind: 'token'});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    expect(onSave).toHaveBeenCalledWith({enabled: true, repository: '/srv/jobs', branch: 'main', directory: 'jobs', commit_on_status: true,
      remote: 'https://git.example.org/jobs.git'});
  });

  it('tells a non-administrator the settings cannot be changed and lists saved credentials with a Remove button', () => {
    const onDeleteCredential = jest.fn();
    render(<GitSettings open {...base} onDeleteCredential={onDeleteCredential} info={{administrator: false, application: {}}}
      credentials={[{host: 'git.example.org', username: 'ann', kind: 'token'}]} />);
    expect(screen.getByText('Only an administrator can change the application Git settings.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Save'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Remove'}));
    expect(onDeleteCredential).toHaveBeenCalledWith('git.example.org');
  });
});

describe('ProjectGitDialog', () => {
  const info = {project_ref: 'Alpha', can_edit_project: true, can_edit_override: false, can_set_repository: false,
    project: {branch: 'dev'}, override: {}, effective: {enabled: true, repository: '', branch: 'dev', remote: '', directory: 'jobs', commit_on_status: true}};

  it('saves only the settings that do not inherit, at the project scope', () => {
    const onSave = jest.fn();
    render(<ProjectGit open info={info} onSave={onSave} onClose={jest.fn()} />);
    expect(screen.getByText('Project Git settings: Alpha')).toBeInTheDocument();
    expect(screen.getByLabelText('Branch')).toHaveValue('dev');
    fireEvent.change(screen.getByLabelText('Branch'), {target: {value: 'release'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    expect(onSave).toHaveBeenCalledWith('project', {branch: 'release'});
  });

  it('refuses the override scope to a user who cannot edit it', () => {
    render(<ProjectGit open info={info} onSave={jest.fn()} onClose={jest.fn()} />);
    fireEvent.click(screen.getByRole('button', {name: 'Project override'}));
    expect(screen.getByText('Only an administrator can change a project override.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Save'})).toBeDisabled();
  });
});

describe('GitHistoryDialog', () => {
  const history = {enabled: true, can_sync: true, remote: 'origin', repository: '/srv/jobs', path: 'jobs/j1.sbnd',
    commits: [{commit: 'abcdef1234567890', at: '2026-12-01T10:00:00Z', status: 'APPROVED', revision: '2', approved_by: 'bo', author: 'ann', subject: 'Approve'}]};
  const base = {open: true, job: {name: 'Sales'}, onCommit: jest.fn(), onSync: jest.fn(), onRestore: jest.fn(), onClose: jest.fn()};

  it('shows the commits and hands the message, the sync direction and the full commit id to the callbacks', () => {
    const onCommit = jest.fn(); const onSync = jest.fn(); const onRestore = jest.fn();
    render(<GitHistory {...base} history={history} onCommit={onCommit} onSync={onSync} onRestore={onRestore} />);
    expect(screen.getByText('abcdef12')).toBeInTheDocument();
    expect(screen.getByText('2026-12-01')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Message (optional)'), {target: {value: 'checkpoint'}});
    fireEvent.click(screen.getByRole('button', {name: 'Commit now'}));
    expect(onCommit).toHaveBeenCalledWith('checkpoint');
    fireEvent.click(screen.getByRole('button', {name: 'Push'}));
    expect(onSync).toHaveBeenCalledWith('push');
    fireEvent.click(screen.getByRole('button', {name: 'Restore as new job'}));
    expect(onRestore).toHaveBeenCalledWith('abcdef1234567890');
  });

  it('says Git history is off and disables Commit and sync when it is not enabled', () => {
    render(<GitHistory {...base} history={{enabled: false, can_sync: false, commits: []}} />);
    expect(screen.getByText('Git history is off. An administrator can turn it on in Git settings.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Commit now'})).toBeDisabled();
    expect(screen.getByRole('button', {name: 'Pull'})).toBeDisabled();
  });
});

describe('ConnectionsDialog', () => {
  afterEach(() => { mockEntries.list = []; });

  it('lists the open connections with their account and database and saves the chosen ones as job connection rows', async () => {
    mockEntries.list = [{id: 'a', serverId: 7, databaseTargetId: null, label: 'Sales / Firebird', engine: 'firebird'}];
    const onSave = jest.fn();
    render(<Connections open saved={[]} onSave={onSave} onClose={jest.fn()} />);
    await screen.findByText('sysdba');
    expect(screen.getByText('sales')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('checkbox', {name: 'Sales / Firebird'}));
    fireEvent.click(screen.getByRole('button', {name: 'Use selected'}));
    expect(onSave).toHaveBeenCalledWith([{connection_ref: '7:main', server_id: 7, database_target_id: null, label: 'Sales / Firebird',
      engine: 'firebird', account_name: 'sysdba', database_name: 'sales'}]);
  });

  it('says no connection is open, and keeps a saved connection that is not open as not connected', async () => {
    const saved = {connection_ref: '9:main', server_id: 9, label: 'Old server', engine: 'mysql', account_name: 'root', database_name: 'x'};
    const onSave = jest.fn();
    render(<Connections open saved={[saved]} onSave={onSave} onClose={jest.fn()} />);
    expect(await screen.findByText(/No connection is open/)).toBeInTheDocument();
    await act(async () => {});
    const row = screen.getByText('Old server').closest('tr');
    expect(within(row).getByText('not connected')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Use selected'}));
    expect(onSave).toHaveBeenCalledWith([saved]);
  });
});
