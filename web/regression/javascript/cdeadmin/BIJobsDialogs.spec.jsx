/*
 * The Analytics job dialogs: ProjectDialog, ConvertDialog, DrillDialog, JobStatusDialog and JoinDialog (docs/ANALYTICS_JOB_MODEL.md). The host decides
 * every rule; these tests check what the person sees and which arguments the dialogs hand to their callbacks.
 */
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {ProjectDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/ProjectDialog';
import {ConvertDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/ConvertDialog';
import {DrillDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/DrillDialog';
import {JobStatusDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/JobStatusDialog';
import {JoinDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/JoinDialog';

const Project = withTheme(ProjectDialog);
const Convert = withTheme(ConvertDialog);
const Drill = withTheme(DrillDialog);
const Status = withTheme(JobStatusDialog);
const Join = withTheme(JoinDialog);

const PROJECTS = [{value: 'p1', label: 'Alpha'}, {value: 'p2', label: 'Beta'}];
const choose = (name, option) => {
  fireEvent.mouseDown(screen.getByRole('combobox', {name}));
  fireEvent.click(screen.getByRole('option', {name: option}));
};

describe('ProjectDialog', () => {
  it('keeps Save disabled until another project is chosen, then saves the chosen project', () => {
    const onSave = jest.fn();
    render(<Project open job={{project_ref: 'p1'}} projects={PROJECTS} onSave={onSave} onClose={jest.fn()} />);
    expect(screen.getByRole('button', {name: 'Save'})).toBeDisabled();
    choose('Attach to project', 'Beta');
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    expect(onSave).toHaveBeenCalledWith('p2');
  });

  it('warns when the job points at a project the user can no longer add to', () => {
    render(<Project open job={{project_ref: 'gone'}} projects={PROJECTS} onSave={jest.fn()} onClose={jest.fn()} />);
    expect(screen.getByText(/You can no longer add to project gone/)).toBeInTheDocument();
  });
});

describe('ConvertDialog', () => {
  const job = {connections: [{connection_ref: '1:main', label: 'Warehouse'}]};

  it('checks first, lists what is not converted, and converts with the same project and connection', async () => {
    const onCheck = jest.fn().mockResolvedValue({counts: {datasources: 2, displays: 1, dashboards: 0},
      report: [{level: 'lost', kind: 'question', name: 'Old question', message: 'uses a feature with no equivalent'}]});
    const onConvert = jest.fn();
    render(<Convert open job={job} projects={PROJECTS} onCheck={onCheck} onConvert={onConvert} onClose={jest.fn()} />);
    expect(screen.getByRole('button', {name: 'Convert'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Check'}));
    await screen.findByText('2 datasources, 1 displays, 0 dashboards');
    expect(onCheck).toHaveBeenCalledWith('p1', '1:main');
    expect(screen.getByText('Not converted (1)')).toBeInTheDocument();
    expect(screen.getByText('Old question')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Convert'}));
    expect(onConvert).toHaveBeenCalledWith('p1', '1:main');
  });

  it('keeps Convert disabled when the check finds nothing to convert', async () => {
    const onCheck = jest.fn().mockResolvedValue({counts: {}, report: []});
    render(<Convert open job={job} projects={PROJECTS} onCheck={onCheck} onConvert={jest.fn()} onClose={jest.fn()} />);
    fireEvent.click(screen.getByRole('button', {name: 'Check'}));
    await screen.findByText('0 datasources, 0 displays, 0 dashboards');
    expect(screen.getByRole('button', {name: 'Convert'})).toBeDisabled();
  });
});

describe('DrillDialog', () => {
  const display = {title: 'Sales by region'};

  it('shows the carried filters, the columns and the rows, and says when the list was cut', () => {
    const result = {applied: {region: ['North', 'South']}, ignored: ['year'], warnings: [{message: 'Fan-out on the join'}],
      columns: ['id', 'amount'], rows: [[1, 10.5], [2, null]], row_count: 40, truncated: true};
    render(<Drill open display={display} result={result} onClose={jest.fn()} />);
    expect(screen.getByText('region = North, South')).toBeInTheDocument();
    expect(screen.getByText(/Not carried over \(no such column here\): year/)).toBeInTheDocument();
    expect(screen.getByText('Fan-out on the join')).toBeInTheDocument();
    expect(screen.getByText('First 2 of 40 rows')).toBeInTheDocument();
    expect(screen.getByRole('columnheader', {name: 'amount'})).toBeInTheDocument();
    expect(screen.getByText('10.5')).toBeInTheDocument();
  });

  it('says so when no filter is active, and shows a loading line before the rows arrive', () => {
    const {rerender} = render(<Drill open display={display} result={null} onClose={jest.fn()} />);
    expect(screen.getByText('Loading…')).toBeInTheDocument();
    rerender(<Drill open display={display} onClose={jest.fn()}
      result={{applied: {}, ignored: [], columns: ['id'], rows: [[1]], row_count: 1, truncated: false}} />);
    expect(screen.getByText('No filter is active: all rows.')).toBeInTheDocument();
    expect(screen.getByText('1 rows')).toBeInTheDocument();
  });
});

describe('JobStatusDialog', () => {
  const CHECKS = [{name: 'Has a datasource', ok: true}, {name: 'Has a display', ok: false, severity: 'error', detail: 'none yet'}];
  const clientWith = (over = {}) => ({checks: jest.fn().mockResolvedValue(CHECKS), moveStatus: jest.fn().mockResolvedValue({status: 'WIP'}),
    newRevision: jest.fn().mockResolvedValue({job_id: 'j2'}), ...over});

  it('lists the review checks, blocks a move to PENDING while one fails, and moves with the comment', async () => {
    const client = clientWith();
    const onMoved = jest.fn();
    render(<Status open job={{job_id: 'j1', name: 'Sales', status: 'DRAFT'}} client={client} onMoved={onMoved} onNewRevision={jest.fn()} onClose={jest.fn()} />);
    await screen.findByText('Has a datasource');
    expect(client.checks).toHaveBeenCalledWith('j1');
    expect(screen.getByText('error: none yet')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Comment'), {target: {value: 'back to work'}});
    fireEvent.click(screen.getByRole('button', {name: 'Move to WIP'}));
    await waitFor(() => expect(onMoved).toHaveBeenCalledWith({status: 'WIP'}));
    expect(client.moveStatus).toHaveBeenCalledWith('j1', 'WIP', 'back to work');
    choose('Move to', 'PENDING');
    expect(screen.getByText('Fix the failed checks before moving to this status.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Move to PENDING'})).toBeDisabled();
  });

  it('offers only a new revision for an approved job and shows a refusal from the host', async () => {
    const client = clientWith({newRevision: jest.fn().mockRejectedValue(new Error('Not allowed to revise'))});
    render(<Status open job={{job_id: 'j1', name: 'Sales', status: 'APPROVED'}} client={client} onMoved={jest.fn()} onNewRevision={jest.fn()} onClose={jest.fn()} />);
    expect(screen.queryByLabelText('Comment')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'New revision'}));
    await screen.findByText('Not allowed to revise');
    expect(client.newRevision).toHaveBeenCalledWith('j1');
  });
});

describe('JoinDialog', () => {
  const col = (name) => ({name});
  const ds = (name, mode, columns) => ({name, mode, columns});

  it('warns when fewer than two cached or local datasources have columns, and cannot be saved', () => {
    const job = {datasources: [ds('orders', 'cached', [col('id')]), ds('live_one', 'live', [col('id')])]};
    render(<Join open job={job} datasource={null} onPreview={jest.fn()} onSave={jest.fn()} onClose={jest.fn()} />);
    expect(screen.getByText('Add at least two cached or local datasources with columns first.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Create datasource'})).toBeDisabled();
  });

  it('offers cached and local datasources as inputs and lists their output columns before a condition is set', () => {
    const job = {datasources: [ds('orders', 'cached', [col('id'), col('amount')]), ds('customers', 'local', [col('id'), col('name')])]};
    const onPreview = jest.fn();
    render(<Join open job={job} datasource={null} onPreview={onPreview} onSave={jest.fn()} onClose={jest.fn()} />);
    expect(screen.getByRole('combobox', {name: 'Left'})).toHaveTextContent('orders (cached)');
    expect(screen.getByRole('combobox', {name: 'Right'})).toHaveTextContent('customers (local)');
    expect(screen.getByLabelText('orders.amount')).toBeChecked();
    expect(screen.getByText('Generated from the join builder once it is complete.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Create datasource'})).toBeDisabled();
    expect(onPreview).not.toHaveBeenCalled();
  });
});
