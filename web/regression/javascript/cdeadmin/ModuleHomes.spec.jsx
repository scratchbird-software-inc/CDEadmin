/*
 * Module Homes (docs/UI_PATTERNS.md section 3, docs/UI_HOME_DESIGNS.md): every module opens to real content in the standard bands, never an empty area; an empty band says what would
 * appear and offers an action; unknown is never zero; a new person sees Start something first.
 */
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import HomePage from 'sources/cdeadmin_ui/shell/home/HomePage';
import AnalyticsHome, {analyticsHomeData} from 'sources/cdeadmin_ui/modules/bi_jobs/AnalyticsHome';
import ReportingHome from 'sources/cdeadmin_ui/modules/reporting/ReportingHome';
import ProjectManagerHome from 'sources/cdeadmin_ui/modules/project_manager/ProjectManagerHome';
import {HealthReporterHome} from 'sources/cdeadmin_ui/shell/home/ModuleHomes';
import {reportSelection} from 'sources/cdeadmin_ui/modules/reporting/reportSelection';
import {workSelection} from 'sources/cdeadmin_ui/modules/project_manager/workSelection';

const Page = withTheme(HomePage);
const bandNames = () => screen.getAllByRole('heading', {level: 3}).map((h) => h.textContent);

describe('HomePage', () => {
  it('shows every band in the standard order for a returning person, with figures first', async () => {
    const load = async () => ({glance: [{id: 'a', value: 4, label: 'Jobs'}], recent: [{id: 'r', label: 'Sales analysis', when: '2026-12-06'}], attention: [{id: 'n', label: 'Check this', severity: 'warning'}],
      panels: [{id: 'p', title: 'Panel', note: 'hello'}]});
    render(<Page moduleId="x" title="X" load={load} start={[{id: 's', label: 'Do it', hint: 'now', onClick: () => {}}]} learn={[{id: 'l', label: 'Tip', hint: 'read'}]} />);
    await screen.findByLabelText('4 Jobs');
    expect(bandNames()).toEqual(['At a glance', 'Continue where you left off', 'Needs attention', 'Start something', 'X', 'Learn']);
    expect(within(screen.getByLabelText('Needs attention', {selector: 'ul'})).getByText('WARNING')).toBeInTheDocument();       // the word, not only a colour
  });

  it('puts Start something and Learn first for a new person and says what empty bands will hold', async () => {
    render(<Page moduleId="x" title="X" load={async () => ({glance: [{id: 'a', value: 0, label: 'Jobs'}]})} start={[{id: 's', label: 'Do it', hint: 'now', onClick: () => {}}]} learn={[{id: 'l', label: 'Tip', hint: 'read'}]}
      empty={{attention: 'Nothing needs you.', recent: 'Nothing recent yet.'}} />);
    await screen.findByText('Nothing recent yet.');
    expect(bandNames().slice(0, 2)).toEqual(['Start something', 'Learn']);
    expect(screen.getByText('Nothing needs you.')).toBeInTheDocument();
  });

  it('shows an unknown figure as Unknown, never as zero, and a failed source in the page instead of a blank', async () => {
    render(<Page moduleId="x" title="X" load={async () => ({glance: [{id: 'u', value: 0, unknown: true, label: 'Failed sends'}]})} />);
    expect(await screen.findByLabelText('Unknown Failed sends')).toHaveTextContent('Unknown');
    expect(screen.queryByText('0')).toBeNull();
    const {unmount} = render(<Page moduleId="y" title="Y" load={async () => { throw {response: {data: {errormsg: 'The store is unavailable.'}}}; }} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('The store is unavailable.');
    unmount();
  });

  it('disables a tile with its reason and runs a tile that can run', async () => {
    const run = jest.fn();
    render(<Page moduleId="x" title="X" load={async () => ({})} start={[{id: 'a', label: 'Works', hint: 'ok', onClick: run}, {id: 'b', label: 'Planned', hint: 'later', disabled: true, reason: 'Planned, not available yet.'}]} />);
    fireEvent.click(await screen.findByRole('button', {name: /Works/}));
    expect(run).toHaveBeenCalled();
    expect(screen.getByRole('button', {name: /Planned/})).toBeDisabled();
    expect(screen.getByText('Planned, not available yet.')).toBeInTheDocument();
  });
});

describe('Analytics Home', () => {
  const jobs = [{job_id: 'j1', name: 'Sales analysis', status: 'WIP', updated_at: '2026-12-06T10:00:00Z'}, {job_id: 'j2', name: 'Quarterly review', status: 'PENDING', updated_at: '2026-12-05T10:00:00Z'},
    {job_id: 'j3', name: 'Executive KPIs', status: 'APPROVED', updated_at: '2026-12-04T10:00:00Z'}, {job_id: 'j4', name: 'Old', status: 'DEPRECATED', updated_at: '2026-11-01T10:00:00Z'}];
  it('counts jobs by status without the deprecated ones, lists what awaits approval and opens a job', async () => {
    const data = analyticsHomeData(jobs, {recents: ['j1']}, () => {});
    expect(data.glance.map((g) => [g.id, g.value])).toEqual([['jobs', 3], ['wip', 1], ['draft', 0], ['pending', 1], ['approved', 1], ['refresh', 0]]);
    expect(data.glance.find((g) => g.id === 'refresh').unknown).toBe(true);
    const open = jest.fn();
    const Home = withTheme(AnalyticsHome);
    render(<Home jobs={jobs} library={{recents: ['j1']}} handlers={{newJob: jest.fn(), importBundle: jest.fn(), showMonitor: jest.fn()}} open={open} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Quarterly review awaits approval'}));
    expect(open).toHaveBeenCalledWith('j2');
    expect(screen.getByRole('button', {name: /Use a template/})).toBeDisabled();
  });
  it('is never blank with no jobs', async () => {
    const Home = withTheme(AnalyticsHome);
    render(<Home jobs={[]} library={{}} handlers={{newJob: jest.fn(), importBundle: jest.fn(), showMonitor: jest.fn()}} open={() => {}} />);
    expect(await screen.findByText(/No recent jobs/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /New job/})).toBeEnabled();
  });
});

describe('Reporting Home', () => {
  const Home = withTheme(ReportingHome);
  it('reads the report store and opens a report awaiting sign-off', async () => {
    reportSelection.reset();
    const client = {
      list: jest.fn().mockResolvedValue({items: [{id: 't1', name: 'Estate', status: 'APPROVED', updated_at: '2026-12-05'}, {id: 't2', name: 'Weekly', status: 'WIP', updated_at: '2026-12-06'}]}),
      reports: jest.fn().mockResolvedValue({items: [{id: 'r1', name: 'Access review', status: 'PENDING', updated_at: '2026-12-06', approvals: {done: 0, total: 1}, conflicts: 0}]}),
      schedules: jest.fn().mockResolvedValue({items: [{id: 's1', name: 'Monday', next_run_at: '2026-12-07T07:00:00Z', enabled: true}]}),
      delivery: jest.fn().mockResolvedValue({email: {enabled: false}, folder: {enabled: false}}), copyStandard: jest.fn().mockResolvedValue({id: 't9'}),
    };
    render(<Home client={client} canEdit onChanged={() => {}} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Access review awaits sign-off'}));
    expect(reportSelection.get()).toEqual(expect.objectContaining({tab: 'reports', reportId: 'r1'}));
    expect(screen.getByRole('group', {name: 'Delivery'})).toHaveTextContent('E-mail: OFF');
    expect(screen.getByRole('group', {name: 'Scheduled'})).toHaveTextContent('Monday');
    fireEvent.click(screen.getByRole('button', {name: /Incident report/}));
    await waitFor(() => expect(client.copyStandard).toHaveBeenCalledWith('incident', undefined));
    await waitFor(() => expect(reportSelection.get().templateId).toBe('t9'));
  });
});

describe('Project Manager Home', () => {
  const Home = withTheme(ProjectManagerHome);
  it('shows the registry, what has expired or is due soon, and starts incidents and handovers from it', async () => {
    workSelection.reset();
    const asset = (id, name, state, label, date) => ({id, name, updated_at: '2026-12-05', status: {state, label, date}});
    const client = {
      types: jest.fn().mockResolvedValue([{id: 't1', name: 'Certificate', asset_count: 3}, {id: 't2', name: 'Server', asset_count: 2}]),
      assets: jest.fn().mockImplementation(async (typeId, {status}) => {
        if (typeId === 't1' && status === 'expired') return {total: 1, assets: [asset('a1', 'api.example.com', 'expired', 'Expired 3 days ago', '2026-12-03')]};
        if (typeId === 't1' && status === 'due_soon') return {total: 1, assets: [asset('a2', 'www', 'due_soon', 'Due in 12 days', '2026-12-18')]};
        return {total: 0, assets: [asset('a3', 'db-1', 'ok', '', '')]};
      }),
    };
    render(<Home client={client} />);
    const list = await screen.findByLabelText('Needs attention', {selector: 'ul'});
    expect(list).toHaveTextContent('api.example.com: Expired 3 days ago');
    expect(list.textContent.indexOf('CRITICAL')).toBeLessThan(list.textContent.indexOf('WARNING'));                // worst first
    expect(screen.getByLabelText('5 Assets')).toBeInTheDocument();
    expect(screen.getByLabelText('Unknown Open incidents')).toBeInTheDocument();
    expect(screen.getByRole('group', {name: 'Asset registry'})).toHaveTextContent('Certificate');
    // The shortcuts and Customise are in the tabbed icon bar (Create group), not in the work area.
    expect(screen.queryByRole('button', {name: /Start an incident/})).toBeNull();
    expect(screen.queryByRole('button', {name: /Import assets/})).toBeNull();
    expect(screen.queryByRole('button', {name: /Customise/})).toBeNull();
  });
});

describe('the other Homes are never blank', () => {
  it('Health Reporter does not claim good health when nothing is monitored', async () => {
    const {HealthClient} = require('sources/cdeadmin_ui/modules/health_reporter/healthClient');
    jest.spyOn(HealthClient.prototype, 'status').mockResolvedValue({configured: false, hosts: [], services: [], tactical: {unhandled_hosts: 0, unhandled_services: 0}});
    const Home = withTheme(HealthReporterHome);
    render(<Home />);
    expect(await screen.findByRole('group', {name: 'Monitoring'})).toHaveTextContent('never as good');
    expect(screen.queryByText('OK')).toBeNull();
    expect(screen.getByLabelText('0 Hosts and services monitored')).toBeInTheDocument();
  });
  it('Health Reporter shows the figure as Unknown, not zero, when the states cannot be read', async () => {
    const {HealthClient} = require('sources/cdeadmin_ui/modules/health_reporter/healthClient');
    jest.spyOn(HealthClient.prototype, 'status').mockRejectedValue(new Error('down'));
    const Home = withTheme(HealthReporterHome);
    render(<Home />);
    expect(await screen.findByLabelText('Unknown Hosts and services monitored')).toHaveTextContent('Unknown');
  });
});
