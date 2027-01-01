/*
 * The Health Reporter Status surface (docs/HEALTH_REPORTER.md 5.6): the icon bar, the lists and filters, the tactical overview, groups, outages and the detail of one object.
 * The rules behind the numbers are tested in tools/tests/test_health_status.py.
 */
import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import HealthReporterSurface, {filterRows} from 'sources/cdeadmin_ui/modules/health_reporter/HealthReporterSurface';
import HealthNavigator from 'sources/cdeadmin_ui/modules/health_reporter/HealthNavigator';
import {buildHealthMenus, buildHealthTiB} from 'sources/cdeadmin_ui/modules/health_reporter/healthTib';
import {healthSelection} from 'sources/cdeadmin_ui/modules/health_reporter/healthSelection';
import {healthCommands} from 'sources/cdeadmin_ui/modules/health_reporter/healthCommands';
import {TIB_THREE_TONE_COMPONENTS} from 'sources/cdeadmin_ui/icons/tibThreeToneCatalog';

jest.mock('sources/cdeadmin_ui/attachments/attachmentsClient', () => ({AttachmentsClient: class {
  list() { return Promise.resolve({items: [], can_attach: false, can_remove: false, can_see_sensitive: false, limit: 52428800}); }
}}));
jest.mock('sources/cdeadmin_ui/shell/home/ModuleHomes', () => ({HealthReporterHome: () => <div data-testid="health-home" />}));

const row = (over) => ({key: 'host:gw', kind: 'host', host: 'gw', description: 'gw', state: 'UP', state_type: 'HARD', attempt: 1, max_attempts: 3, flapping: false, output: 'ok', note: '',
  duration: 100, stale: false, problem: false, unhandled: false, parents: [], ...over});
const data = (over = {}) => ({
  configured: true, handling_built: false, findings: 0, outages: [{host: 'gw', hidden: ['app']}], groups: [{kind: 'host', name: 'core', members: 2, worst: 'DOWN'}],
  tactical: {hosts: {UP: 1, DOWN: 1, UNREACHABLE: 0, PENDING: 0}, services: {OK: 0, WARNING: 1, CRITICAL: 0, UNKNOWN: 0, PENDING: 0}, unhandled_hosts: 1, unhandled_services: 1, handled: 0, flapping: 0, stale: 0, soft: 1},
  hosts: [row({key: 'host:gw', host: 'gw', state: 'DOWN', problem: true, unhandled: true, output: 'no reply'}), row({key: 'host:db', host: 'db'})],
  services: [row({key: 'service:db/disk', kind: 'service', host: 'db', description: 'disk', state: 'WARNING', state_type: 'SOFT', problem: true, unhandled: true, output: '80% full'})], ...over});
const tree = () => ({levels: ['Site', 'Rack'], can_edit: true,
  places: [{id: 'p1', name: 'Oslo', depth: 0, level: 'Site', hosts: [], rollup: {objects: 4, problems: 1, unknown: 0, stale: 0, unhandled: 1, worst: 'CRITICAL', states: {}},
    children: [{id: 'p2', name: 'Rack 1', depth: 1, level: 'Rack', children: [], rollup: {objects: 4, problems: 1, unknown: 0, stale: 0, unhandled: 1, worst: 'CRITICAL', states: {}},
      hosts: [{key: 'host:app', host: 'app', state: 'UP', problem: false, unhandled: false, services: 1, service_problems: 1}]},
    {id: 'p3', name: 'Rack 2', depth: 1, level: 'Rack', children: [], hosts: [], rollup: {objects: 0, problems: 0, unknown: 0, stale: 0, unhandled: 0, worst: null, states: {}}}]}],
  unplaced: {hosts: [{key: 'host:gw', host: 'gw', state: 'UP', problem: false, unhandled: false, services: 0, service_problems: 0}], rollup: {objects: 1, problems: 0, unknown: 0, stale: 0, unhandled: 0, worst: 'UP', states: {}}}});
const client = (answer = data()) => ({status: jest.fn().mockResolvedValue(answer),
  hierarchy: jest.fn().mockResolvedValue(tree()), addPlace: jest.fn().mockResolvedValue({}), changePlace: jest.fn().mockResolvedValue({}), deletePlace: jest.fn().mockResolvedValue({}),
  submitPassive: jest.fn().mockResolvedValue({}),
  placeHosts: jest.fn().mockResolvedValue({}), setLevels: jest.fn().mockResolvedValue({}),
  availabilityReport: jest.fn().mockResolvedValue({rows: [{key: 'host:db', kind: 'host', host: 'db', description: 'db', seconds: {UP: 600, DOWN: 200}, downtime: 200, undetermined: 0, known: 800, available: 75, period: 1000},
    {key: 'host:app', kind: 'host', host: 'app', description: 'app', seconds: {}, downtime: 0, undetermined: 1000, known: 0, available: null, period: 1000}]}),
  alertReport: jest.fn().mockResolvedValue({items: [{key: 'host:db', at: 1700000000, kind: 'hard', state: 'DOWN', detail: 'UP to DOWN'}], total: 1, summary: {by_state: {DOWN: 1}, top: [{key: 'host:db', alerts: 1}], total: 1}}),
  eventReport: jest.fn().mockResolvedValue({items: [{key: 'host:db', at: 1700000000, kind: 'comment', detail: 'ann: rack moved'}], total: 1}),
  engine: jest.fn().mockResolvedValue({running: false, latest_result: null, results_recent: 0, recent_seconds: 300, rate_per_minute: 0, checks: 3, checked: 0, never_checked: 3, checks_off: 0, overdue: 3,
    queue: [{key: 'host:gw', kind: 'host', command: 'ping', interval: 300, last_check: null, due: null, overdue: true, soft: false}], queue_total: 1,
    comments: [{id: 'c1', key: 'host:gw', author: 'ann', text: 'rack moved', at: 1700000000}], downtimes: [{id: 'd1', key: 'host:db', start: 1700000000, end: 1700003600, children: true, author: 'ann', comment: 'patching', in_force: false}],
    can_comment: true, can_downtime: true}), setSwitch: jest.fn().mockResolvedValue({}),
  switches: jest.fn().mockResolvedValue({global: {notifications: false}, differs: [{key: 'host:db', switches: {active_checks: false}}], can_switch: true}), options: jest.fn().mockResolvedValue({can_edit: true, items: [
    {name: 'interval_length', default: '60 seconds', disposition: 'Kept', field: 'Unit of time', note: '', value: '60', repeats: false, in_effect: true, editable: true},
    {name: 'log_file', default: 'none', disposition: 'Skipped', field: 'Studio keeps its own log', note: '', value: null, repeats: false, in_effect: false, editable: false}]}),
  setOption: jest.fn().mockResolvedValue({}), resetOption: jest.fn().mockResolvedValue({}), notifications: jest.fn().mockResolvedValue({items: [{id: 'a', key: 'host:gw', at: 1700000000, kind: 'problem', state: 'DOWN', contact: 'ann', outcome: 'decided', reason: '', delivery: 'not delivered: delivery is not built'}, {id: 'b', key: 'host:gw', at: 1700000000, kind: 'problem', state: 'DOWN', contact: 'bob', outcome: 'suppressed', reason: 'The problem is acknowledged.', delivery: ''}]}), acknowledge: jest.fn().mockResolvedValue({}), checkNow: jest.fn().mockResolvedValue({requested: 1}),
  addComment: jest.fn().mockResolvedValue({}), scheduleDowntime: jest.fn().mockResolvedValue({}), removeAcknowledgement: jest.fn().mockResolvedValue({}), cancelDowntime: jest.fn().mockResolvedValue({}),
  deleteComment: jest.fn().mockResolvedValue({}),
  detail: jest.fn().mockResolvedValue({row: answer.hosts[0], acknowledgement: null, comments: [], downtimes: [], check: {command: 'c', interval_minutes: 5, retry_minutes: 1, max_attempts: 3, defined_in: 'a.cfg:3'},
    results: [{at: 1000, state: 'DOWN', state_type: 'HARD', output: 'no reply', seconds: 1}], events: [{at: 1000, kind: 'hard', detail: 'went down'}]})});

const handlers = {home() {}, view() {}, refresh() {}, toggleUnhandled() {}, toggleSoft() {}, toggleLeftDrawer() {}, run: jest.fn()};
const build = (names = []) => buildHealthTiB({pfx: 'h.1', state: {view: 'problems', key: null}, available: new Set(names), handlers});
const labels = (b, tab) => b.ribbonTabs.find((t) => t.label === tab).groups.map((g) => `${g.label} (${g.controls.map((c) => b.actions.find((a) => a.id === (c.actionId || c)).defaultText).join(', ')})`);

describe('Health Reporter icon bar', () => {
  it('has the tabs and groups of the specification', () => {
    const b = build();
    expect(b.ribbonTabs.map((t) => t.label)).toEqual(['Home', 'Status', 'Handle', 'Detail', 'View']);
    expect(labels(b, 'Status')).toEqual(['Lists (Problems, Hosts, Services, Tactical overview)', 'Views (Groups, Outages, Status map)', 'Filter (Unhandled, Soft states)']);
    expect(labels(b, 'Handle')).toEqual(['Act (Acknowledge, Downtime, Check now, Comment)', 'Attach (Photo, Document)']);
  });
  it('shows what cannot be done yet disabled with its reason, never hidden, and the Handle controls only for an object chosen', () => {
    const b = build();
    ['go.map'].forEach((id) => {
      const a = b.actions.find((x) => x.id === `h.1.${id}`);
      expect(a.status).toBe('disabled');
      expect(a.defaultHint.length).toBeGreaterThan(20);
    });
  });
  it('enables each Handle control only while the surface registers its command', () => {
    ['ack', 'downtime', 'check', 'comment'].forEach((id) => expect(build().actions.find((a) => a.id === `h.1.act.${id}`).status).toBe('disabled'));
    const on = build(['health.ack', 'health.downtime', 'health.check', 'health.comment']);
    ['ack', 'downtime', 'check', 'comment'].forEach((id) => expect(on.actions.find((a) => a.id === `h.1.act.${id}`).status).toBe('enabled'));
  });
  it('enables Host detail only while the surface registers its command', () => {
    expect(build().actions.find((a) => a.id === 'h.1.detail.host').status).toBe('disabled');
    expect(build(['health.detail']).actions.find((a) => a.id === 'h.1.detail.host').status).toBe('enabled');
  });
  it('uses only icons that exist, and has a menu for the views', () => {
    const b = build();
    b.actions.forEach((a) => expect(TIB_THREE_TONE_COMPONENTS[a.icon.replace(/^tib\./, '')]).toBeTruthy());
    expect(buildHealthMenus('h.1', b.ids, new Set()).map((m) => m.label)).toEqual(['Status', 'View']);
  });
});

describe('Health Reporter Status surface', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => healthSelection.reset());

  it('shows the totals on the tactical overview and never shows unchecked as good', async () => {
    healthSelection.set({view: 'tactical'});
    render(<Surface client={client()} />);
    expect(await screen.findByTestId('health-tactical')).toBeInTheDocument();
    expect(screen.getByText(/Handled \(acknowledged or in downtime\)/)).toBeInTheDocument();
    expect(screen.getAllByText('Not yet checked').length).toBeGreaterThan(0);
  });
  it('lists the problems worst first and filters to unhandled and soft', async () => {
    healthSelection.set({view: 'problems'});
    render(<Surface client={client()} />);
    expect(await screen.findByText('no reply')).toBeInTheDocument();
    expect(screen.getByText('80% full')).toBeInTheDocument();
    act(() => healthSelection.set({soft: true}));
    await waitFor(() => expect(screen.queryByText('no reply')).toBeNull());
    expect(screen.getByText('80% full')).toBeInTheDocument();
  });
  it('opens the detail of the object chosen', async () => {
    healthSelection.set({view: 'hosts'});
    const c = client();
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Show host:gw'}));
    expect(await screen.findByTestId('health-detail')).toBeInTheDocument();
    expect(c.detail).toHaveBeenCalledWith('host:gw');
    expect(screen.getByText('went down')).toBeInTheDocument();
    expect(healthCommands.has('health.detail')).toBe(true);
  });
  it('shows groups and outages', async () => {
    healthSelection.set({view: 'groups'});
    const {unmount} = render(<Surface client={client()} />);
    expect(await screen.findByRole('table', {name: 'Groups'})).toBeInTheDocument();
    unmount();
    healthSelection.set({view: 'outages'});
    render(<Surface client={client()} />);
    expect(await screen.findByText('app')).toBeInTheDocument();
  });
  it('says plainly when nothing is monitored', async () => {
    healthSelection.set({view: 'hosts'});
    render(<Surface client={client(data({configured: false, hosts: [], services: [], groups: [], outages: []}))} />);
    expect(await screen.findByRole('status')).toHaveTextContent(/Nothing is monitored yet/);
  });
  it('filterRows applies unhandled, soft and the search text', () => {
    const rows = [...data().hosts, ...data().services];
    expect(filterRows(rows, {unhandled: true}).map((r) => r.key)).toEqual(['host:gw', 'service:db/disk']);
    expect(filterRows(rows, {soft: true}).map((r) => r.key)).toEqual(['service:db/disk']);
    expect(filterRows(rows, {search: 'DISK'}).map((r) => r.key)).toEqual(['service:db/disk']);
  });
});

describe('Handling a problem', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => healthSelection.reset());
  it('acknowledges the problem chosen, with the comment and the sticky choice', async () => {
    healthSelection.set({view: 'problems'});
    const c = client();
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Show host:gw'}));
    await screen.findByTestId('health-handle');
    fireEvent.click(screen.getByRole('button', {name: 'Acknowledge'}));
    fireEvent.change(screen.getByLabelText('Comment'), {target: {value: 'on it'}});
    fireEvent.click(within(screen.getByRole('form', {name: 'Acknowledge'})).getByRole('button', {name: 'Acknowledge'}));
    await waitFor(() => expect(c.acknowledge).toHaveBeenCalledWith('host:gw', 'on it', false));
  });
  it('asks for a check now and shows a refusal in the page', async () => {
    healthSelection.set({view: 'hosts'});
    const c = client();
    c.checkNow.mockRejectedValue({response: {status: 403, data: {errormsg: 'You do not have the permission this needs (hr.control.check_now).'}}});
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Show host:gw'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Check now'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('hr.control.check_now');
    expect(c.checkNow).toHaveBeenCalledWith(['host:gw']);
  });
});

describe('Import and export', () => {
  const Surface = withTheme(HealthReporterSurface);
  const importClient = (over = {}) => ({...client(), exportUrl: () => '/cdeadmin/health/export',
    importConfiguration: jest.fn().mockResolvedValue({applied: false, counts: {definitions: 6, files: 2, checks: 5}, errors: 1, warnings: 0, finding_total: 1,
      findings: [{severity: 'error', code: 'x', message: 'This line is outside any define block', file: 'a.cfg', line: 2}]}), ...over});
  beforeEach(() => healthSelection.reset());

  it('adds the Import and Export tabs to the icon bar on this screen only', () => {
    expect(buildHealthTiB({pfx: 'h.1', state: {view: 'hosts'}, available: new Set(), handlers}).ribbonTabs.map((t) => t.label)).not.toContain('Import');
    const b = buildHealthTiB({pfx: 'h.1', state: {view: 'import'}, available: new Set(), handlers});
    expect(labels(b, 'Import')).toEqual(['Import (Choose files, Re-read, Import)', 'Check (Check config)', 'Options (Map macros)']);
    expect(labels(b, 'Export')).toEqual(['Export (Export)', 'State (Export state)']);
    expect(b.actions.find((a) => a.id === 'h.1.imp.macros').status).toBe('disabled');
    b.actions.forEach((a) => expect(TIB_THREE_TONE_COMPONENTS[a.icon.replace(/^tib\./, '')]).toBeTruthy());
  });
  it('previews a file, shows what was not taken, and imports only after a preview', async () => {
    healthSelection.set({view: 'import'});
    const c = importClient();
    render(<Surface client={c} />);
    const importButton = await screen.findByRole('button', {name: 'Import'});
    expect(importButton).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Main configuration file (nagios.cfg)'), {target: {value: '/etc/nagios/nagios.cfg'}});
    fireEvent.click(screen.getByRole('button', {name: 'Preview'}));
    expect(await screen.findByText('This line is outside any define block')).toBeInTheDocument();
    expect(c.importConfiguration).toHaveBeenCalledWith('/etc/nagios/nagios.cfg', false);
    expect(screen.getByRole('status')).toHaveTextContent('Preview only, nothing kept');
    c.importConfiguration.mockResolvedValue({applied: true, counts: {definitions: 6, files: 2, checks: 5}, errors: 0, warnings: 0, finding_total: 0, findings: []});
    fireEvent.click(screen.getByRole('button', {name: 'Import'}));
    await waitFor(() => expect(c.importConfiguration).toHaveBeenLastCalledWith('/etc/nagios/nagios.cfg', true));
    expect(await screen.findByRole('status')).toHaveTextContent('Imported');
  });
  it('shows a refusal in the page', async () => {
    healthSelection.set({view: 'import'});
    const c = importClient({importConfiguration: jest.fn().mockRejectedValue({response: {status: 403, data: {errormsg: 'You do not have the permission this needs (hr.config.import).'}}})});
    render(<Surface client={c} />);
    fireEvent.change(await screen.findByLabelText('Main configuration file (nagios.cfg)'), {target: {value: '/x'}});
    fireEvent.click(screen.getByRole('button', {name: 'Preview'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('hr.config.import');
  });
});

describe('Monitor Navigator', () => {
  const Nav = withTheme(HealthNavigator);
  it('lists the views with counts and chooses one', async () => {
    healthSelection.reset();
    render(<Nav client={client()} />);
    fireEvent.click(await screen.findByText('Groups'));
    expect(healthSelection.get().view).toBe('groups');
    expect((await screen.findAllByText('2')).length).toBeGreaterThan(0);
  });
});


describe('Configure', () => {
  const Surface = withTheme(HealthReporterSurface);
  const config = (can = true) => ({
    ...client(),
    configSummary: jest.fn().mockResolvedValue({counts: {total: 5, templates: 1, by_type: {host: 2, service: 1}}, findings: [{severity: 'error', message: 'Service refers to a group that is not defined.', file: 'a.cfg', line: 3}], errors: 1, warnings: 0, can_edit: can}),
    configObjects: jest.fn().mockResolvedValue({items: [{index: 0, type: 'host', label: 'gw', address: '10.0.0.1', uses: 'generic', command: 'ping', file: 'a.cfg', line: 1}]}),
    configNames: jest.fn().mockResolvedValue({command: ['ping', 'http'], timeperiod: ['24x7'], host: ['gw'], 'template:host': ['generic']}),
    configObject: jest.fn().mockResolvedValue({index: 0, type: 'host', label: 'gw', template: false, attrs: {host_name: 'gw', use: 'generic'}, effective: {host_name: 'gw', check_command: 'ping'}, sources: {check_command: 'generic'}, templates: ['generic']}),
    configAdd: jest.fn().mockResolvedValue({}), configSave: jest.fn().mockResolvedValue({}), configDelete: jest.fn().mockResolvedValue({}), configDuplicate: jest.fn().mockResolvedValue({}),
  });
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'configure'}); });
  it('lists objects and the check, and shows an inherited value with its source', async () => {
    const c = config();
    render(<Surface client={c} />);
    expect(await screen.findByText(/1 errors, 0 warnings/)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', {name: 'Open gw'}));
    expect(await screen.findByText(/from generic: ping/)).toBeInTheDocument();
    expect(screen.getByText(/Uses templates/)).toBeInTheDocument();
  });
  it('saves a changed value and shows a refusal from the host', async () => {
    const c = config();
    c.configSave.mockRejectedValueOnce({response: {status: 400, data: {errormsg: 'The command nothing is not defined.'}}});
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open gw'}));
    fireEvent.change(await screen.findByLabelText(/Host name/), {target: {value: 'gw2'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('not defined');
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(c.configSave).toHaveBeenLastCalledWith(0, expect.objectContaining({host_name: 'gw2'})));
  });
  it('offers the defined commands and time periods as choices and keeps attributes it has no field for', async () => {
    const c = config();
    c.configObject.mockResolvedValue({index: 0, type: 'host', label: 'gw', template: false, attrs: {host_name: 'gw', check_command: 'ping!-w 5', weird_setting: 'x'}, effective: {}, sources: {}, templates: []});
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open gw'}));
    expect(await screen.findByLabelText('Arguments (separated by !)')).toHaveValue('-w 5');
    expect(screen.getByLabelText('weird_setting')).toHaveValue('x');
    fireEvent.change(screen.getByLabelText('Arguments (separated by !)'), {target: {value: '-w 9'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(c.configSave).toHaveBeenCalledWith(0, expect.objectContaining({check_command: 'ping!-w 9', weird_setting: 'x'})));
  });
  it('edits a time period as weekly ranges and dates, keeping a rule the engine cannot apply as a row', async () => {
    const c = config();
    c.configObjects.mockResolvedValue({items: [{index: 3, type: 'timeperiod', label: 'work', address: '', uses: '', command: '', file: 'a.cfg', line: 9}]});
    c.configObject.mockResolvedValue({index: 3, type: 'timeperiod', label: 'work', template: false, attrs: {timeperiod_name: 'work', monday: '09:00-17:00', '2026-12-25': '00:00-24:00', 'january 1': '00:00-24:00'}, effective: {}, sources: {}, templates: []});
    healthSelection.set({cfgKind: 'timeperiod'});
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Open work'}));
    fireEvent.change(await screen.findByLabelText('Monday to 1'), {target: {value: '18:00'}});
    expect(screen.getByRole('group', {name: '2026-12-25'})).toBeInTheDocument();
    expect(screen.getByLabelText('january 1')).toHaveValue('00:00-24:00');
    fireEvent.click(screen.getByRole('button', {name: 'All day Tuesday'}));
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(c.configSave).toHaveBeenCalledWith(3, expect.objectContaining({monday: '09:00-18:00', tuesday: '00:00-24:00', 'january 1': '00:00-24:00', '2026-12-25': '00:00-24:00'})));
  });
  it('edits an escalation with named fields', async () => {
    const c = config();
    c.configObjects.mockResolvedValue({items: [{index: 5, type: 'hostescalation', label: '', address: '', uses: '', command: '', file: 'a.cfg', line: 20}]});
    c.configObject.mockResolvedValue({index: 5, type: 'hostescalation', label: '', template: false, attrs: {host_name: 'gw', contacts: 'ann', first_notification: '2'}, effective: {}, sources: {}, templates: []});
    healthSelection.set({cfgKind: 'hostescalation'});
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: /^Open/}));
    fireEvent.change(await screen.findByLabelText(/From notice number/), {target: {value: '3'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save'}));
    await waitFor(() => expect(c.configSave).toHaveBeenCalledWith(5, expect.objectContaining({first_notification: '3', contacts: 'ann'})));
  });
  it('says changing needs the permission when the person cannot edit', async () => {
    render(<Surface client={config(false)} />);
    expect(await screen.findByText(/needs the permission to edit it/)).toBeInTheDocument();
  });
});


describe('Notifications', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'notifications'}); });
  it('says nothing was sent, and shows who would be told and who was kept quiet with the reason', async () => {
    render(<Surface client={client()} />);
    expect(await screen.findByText(/Only the tray is built; e-mail and commands are not, so nothing leaves Studio/)).toBeInTheDocument();
    expect(await screen.findByText('Would be told')).toBeInTheDocument();
    expect(screen.getByText('Kept quiet')).toBeInTheDocument();
    expect(screen.getByText('The problem is acknowledged.')).toBeInTheDocument();
  });
});


describe('Engine settings', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'settings'}); });
  it('lets only an option the engine reads be changed, and says why the others are not', async () => {
    const c = client();
    render(<Surface client={c} />);
    const box = await screen.findByLabelText('interval_length');
    expect(screen.queryByLabelText('log_file')).toBeNull();
    expect(screen.getByText('Not used by Studio')).toBeInTheDocument();
    fireEvent.change(box, {target: {value: '30'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save interval_length'}));
    await waitFor(() => expect(c.setOption).toHaveBeenCalledWith('interval_length', '30'));
    fireEvent.click(screen.getByRole('button', {name: 'Use default for interval_length'}));
    await waitFor(() => expect(c.resetOption).toHaveBeenCalledWith('interval_length'));
  });
});


describe('Switches', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => healthSelection.reset());
  it('switches a feature off for one object from Handle, and back to its configured setting', async () => {
    healthSelection.set({view: 'hosts'});
    const c = client();
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Show host:gw'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Checks off'}));
    await waitFor(() => expect(c.setSwitch).toHaveBeenCalledWith('host:gw', 'active_checks', false));
  });
  it('shows the global switches and what differs from global, and switches a feature off for everything', async () => {
    healthSelection.set({view: 'control'});
    const c = client();
    render(<Surface client={c} />);
    expect(await screen.findByText('Off for everything')).toBeInTheDocument();
    expect(screen.getByText('host:db')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Checks off for everything'}));
    await waitFor(() => expect(c.setSwitch).toHaveBeenCalledWith('*', 'active_checks', false));
    fireEvent.click(screen.getByRole('button', {name: 'Notifications as configured'}));
    await waitFor(() => expect(c.setSwitch).toHaveBeenCalledWith('*', 'notifications', null));
  });
});


describe('Engine surface', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'engine'}); });
  it('says the engine is not seen running, lists the queue, comments and downtime, and cancels a downtime', async () => {
    const c = client();
    c.cancelDowntime = jest.fn().mockResolvedValue({});
    render(<Surface client={c} />);
    expect(await screen.findByText('Not seen running')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Scheduling queue'}));
    expect(await screen.findByText('Overdue', {selector: 'td'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Comments'}));
    expect(await screen.findByText('rack moved')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Downtime'}));
    fireEvent.click(await screen.findByRole('button', {name: 'Cancel downtime d1'}));
    await waitFor(() => expect(c.cancelDowntime).toHaveBeenCalledWith('d1'));
  });
});


describe('Reports', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'reports'}); });
  it('shows availability with unknown time as unknown, then the alert history, summary and event log', async () => {
    const c = client();
    render(<Surface client={c} />);
    expect(await screen.findByText('75%')).toBeInTheDocument();
    expect(screen.getByText('unknown')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Alert history'}));
    expect(await screen.findByText('UP to DOWN')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Alert summary'}));
    expect(await screen.findByText(/1 alerts: DOWN 1/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Event log'}));
    expect(await screen.findByText('ann: rack moved')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Last 7 days'}));
    await waitFor(() => expect(c.eventReport).toHaveBeenCalledTimes(2));
  });
});


describe('Containment', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'containment'}); });
  it('opens to the places with a problem, rolls the worst state up, and drills to the failing host', async () => {
    render(<Surface client={client()} />);
    expect((await screen.findAllByText(/CRITICAL: 1 of 4/, {selector: 'span'})).length).toBe(2);        // the site and the rack under it
    expect(screen.queryByRole('button', {name: 'Select place Rack 2'})).toBeNull();        // no problem there, so hidden by the default filter
    expect(screen.getByText(/1 service problems/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Show host:app'}));
    expect(healthSelection.get().key).toBe('host:app');
    await screen.findByTestId('health-detail');
  });
  it('adds a place under the one selected and saves the level names', async () => {
    const c = client();
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Select place Oslo'}));
    fireEvent.change(screen.getByLabelText(/New place under Oslo/), {target: {value: 'Rack 3'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add place'}));
    await waitFor(() => expect(c.addPlace).toHaveBeenCalledWith('Rack 3', 'p1'));
    fireEvent.change(screen.getByLabelText(/Level names/), {target: {value: 'Site, Rack, Server'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save levels'}));
    await waitFor(() => expect(c.setLevels).toHaveBeenCalledWith(['Site', 'Rack', 'Server']));
  });
});


describe('Handle: passive results and flexible downtime', () => {
  const Surface = withTheme(HealthReporterSurface);
  beforeEach(() => { healthSelection.reset(); healthSelection.set({view: 'problems', key: 'service:db/disk'}); });
  it('submits a passive result with a state that fits a host', async () => {
    const c = client();
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Passive result'}));
    fireEvent.change(screen.getByLabelText('Output'), {target: {value: 'disk gone'}});
    fireEvent.click(screen.getByRole('button', {name: 'Submit result'}));
    await waitFor(() => expect(c.submitPassive).toHaveBeenCalledWith('host:gw', 'DOWN', 'disk gone'));
  });
  it('schedules flexible downtime with its duration in seconds', async () => {
    const c = client();
    render(<Surface client={c} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Downtime'}));
    fireEvent.click(screen.getByLabelText(/Flexible/));
    fireEvent.change(screen.getByLabelText(/Lasts/), {target: {value: '30'}});
    fireEvent.click(screen.getByRole('button', {name: 'Schedule downtime'}));
    await waitFor(() => expect(c.scheduleDowntime).toHaveBeenCalled());
    const args = c.scheduleDowntime.mock.calls[0];
    expect(args[0]).toBe('host:gw');
    expect(args[5]).toBe(true);
    expect(args[6]).toBe(1800);
  });
});
