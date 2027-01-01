/*
 * The Data Developer as one module (docs/DATA_DEVELOPER.md, UI_PATTERNS.md, UI_DATA_DEVELOPER_SCREENS.md): the Streams board, the limits drawer, the icon bar and menus, the Home and the status
 * pages for what is not built. Nothing is offered as working that is not; an unknown outcome is never shown as done.
 */
import fs from 'fs';
import path from 'path';
import {act, fireEvent, render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';

jest.mock('sources/cdeadmin_ui/modules/data_developer/MaskedCopyWorkspace', () => function MaskedCopyWorkspaceStub() {
  return <div data-testid="copy-workspace">copy workspace</div>;
});
jest.mock('sources/cdeadmin_ui/modules/data_developer/TestDataLauncher', () => function TestDataLauncherStub() {
  return <div data-testid="testdata-launcher">test data launcher</div>;
});
jest.mock('sources/cdeadmin_ui/editors/SQLConnections', () => ({
  useSQLConnections: () => ({entries: global.__connections || [], selected: (global.__connections || [])[0]?.id || ''}),
}));

import DataDeveloperSurface from 'sources/cdeadmin_ui/modules/data_developer/DataDeveloperSurface';
import DataDeveloperHome from 'sources/cdeadmin_ui/modules/data_developer/DataDeveloperHome';
import DeveloperStreams from 'sources/cdeadmin_ui/modules/data_developer/DeveloperStreams';
import DeveloperRightDrawer from 'sources/cdeadmin_ui/modules/data_developer/DeveloperRightDrawer';
import {developerSelection} from 'sources/cdeadmin_ui/modules/data_developer/developerSelection';
import {STATUS_PAGES, statusPage} from 'sources/cdeadmin_ui/modules/data_developer/statusPages';
import {ENGINES, FEATURES, engineOf, limitsFor, summaryFor} from 'sources/cdeadmin_ui/modules/data_developer/limits';
import {TActionsRegistry} from 'sources/cdeadmin_ui/actions/t_actions';
import {DEVELOPER_HANDLERS, buildDataDeveloperMenus, buildDataDeveloperTiB} from 'sources/cdeadmin_ui/modules/data_developer/dataDeveloperTib';

const STREAMS = {
  needs_action: [{id: 'a', kind: 'job.masked_copy', label: 'Masked copy', outcome: 'failed', summary: 'A masked copy failed', at: '2026-12-06T10:05:00Z'},
    {id: 'b', kind: 'job.pipeline', label: 'Pipeline', outcome: 'unknown', summary: 'A pipeline ended', at: '2026-12-06T09:00:00Z'}],
  running: [], idle: [{id: 'c', kind: 'job.test_data', label: 'Test data', outcome: 'ok', summary: 'Test data finished', at: '2026-12-05T10:00:00Z'},
    {id: 'd', kind: 'job.masked_copy', label: 'Masked copy', outcome: 'cancelled', summary: 'A masked copy was cancelled', at: '2026-12-04T10:00:00Z'}],
  counts: {needs_action: 2, running: 0, idle: 2}, running_note: 'A run is recorded when it ends, so nothing is shown as running yet.',
};
const PATH = {path: [{name: 'Development', connections: []}, {name: 'Staging', connections: []}, {name: 'Production', connections: [{name: 'Shop'}]}]};
const client = (over = {}) => ({streams: jest.fn().mockResolvedValue(STREAMS), environments: jest.fn().mockResolvedValue(PATH), ...over});
beforeEach(() => { developerSelection.reset(); global.__connections = [{id: 'c1', label: 'Orders', engine: 'postgresql'}, {id: 'c2', label: 'Notes', engine: 'SQLite'}]; });

describe('the limits table', () => {
  it('has a state and a reason for every engine and every feature, never blank, and does not claim what is not built', () => {
    FEATURES.forEach((f) => ENGINES.forEach((e) => {
      const cell = f.cells[e];
      expect(['supported', 'limited', 'not_viable', 'unknown']).toContain(cell.state);
      expect(cell.reason.length).toBeGreaterThan(10);
    }));
    const get = (feature, engine) => FEATURES.find((f) => f.id === feature).cells[engine];
    expect(get('replication', 'sqlite').state).toBe('not_viable');
    expect(get('replication', 'duckdb').reason).toMatch(/embedded file/);
    expect(get('replication', 'firebird').state).toBe('limited');                             // peers and lag are not visible to a client
    expect(get('structure_files', 'postgresql').state).toBe('unknown');                       // not built: never "supported"
    expect(get('migration_record', 'firebird').state).toBe('unknown');
    expect(get('snapshot', 'postgresql').reason).toMatch(/data snapshot is not offered/);
    expect(get('snapshot', 'sqlite').reason).toMatch(/copy of the database file/);
    expect(get('cdc', 'duckdb')).toMatchObject({state: 'limited'});
    expect(get('compare_plan', 'mysql').reason).toMatch(/Nothing is applied/);
  });
  it('reads an engine, and says an unknown engine is unknown instead of guessing', () => {
    expect(engineOf({engine: 'PostgreSQL 18'})).toBe('postgresql');
    expect(engineOf({engine: 'SQLite'})).toBe('sqlite');
    expect(limitsFor('cockroachdb').every((r) => r.state === 'unknown')).toBe(true);
    expect(summaryFor('sqlite').not_viable).toBe(2);
    expect(limitsFor('postgresql').map((r) => r.id)).toEqual(FEATURES.map((f) => f.id));
  });
});

describe('the status pages', () => {
  it('cover every area the specification names and name the requirement, the state and what exists', () => {
    expect(STATUS_PAGES.map((p) => p.id)).toEqual(['source', 'compare', 'deploy', 'migrations', 'move', 'pipelines', 'capture', 'replication', 'environments']);
    STATUS_PAGES.forEach((p) => p.rows.forEach(([id, what, state, note]) => {
      expect(id).toMatch(/^DD-/);
      expect(['built', 'partly', 'not_built']).toContain(state);
      expect(what.length).toBeGreaterThan(10);
      if (state === 'partly') expect(note.length).toBeGreaterThan(20);
    }));
    expect(statusPage('deploy').rows.every((r) => r[2] !== 'built')).toBe(true);
    expect(statusPage('nope')).toBeNull();
    ['compare', 'pipelines', 'capture', 'replication', 'move'].forEach((id) => expect(statusPage(id).member).toBeTruthy());
  });
});

describe('the Streams drawer', () => {
  const Drawer = withTheme(DeveloperStreams);
  it('groups the work by what needs doing with counts, shows an unknown outcome as unknown, and opens the surface of an item', async () => {
    render(<Drawer client={client()} />);
    const needs = await screen.findByRole('region', {name: 'Needs action'});
    expect(needs).toHaveTextContent('A masked copy failed');
    expect(needs).toHaveTextContent('CRITICAL');
    expect(needs).toHaveTextContent('A pipeline ended');
    expect(needs).toHaveTextContent('UNKNOWN');                                           // the word, not only a colour
    expect(screen.getByRole('region', {name: 'Running'})).toHaveTextContent('nothing is shown as running yet');
    expect(screen.getByRole('region', {name: 'Idle'})).toHaveTextContent('○ cancelled');
    fireEvent.click(screen.getByRole('button', {name: 'Masked copy: failed'}));
    expect(developerSelection.get()).toMatchObject({tab: 'copy'});
    fireEvent.click(screen.getByRole('button', {name: 'Pipeline: outcome unknown'}));
    expect(developerSelection.get()).toMatchObject({tab: 'status', status: 'pipelines'});
  });
  it('lists the surfaces, marking each Planned or Partly built from its rows, and says so when nothing has finished', async () => {
    render(<Drawer client={client({streams: jest.fn().mockResolvedValue({needs_action: [], running: [], idle: [], counts: {needs_action: 0, running: 0, idle: 0}})})} />);
    expect(await screen.findByText(/Nothing failed and no outcome is unknown/)).toBeInTheDocument();
    expect(screen.getByText(/Nothing has finished yet/)).toBeInTheDocument();
    const tree = screen.getByRole('tree', {name: 'Surfaces'});
    expect(within(tree).getAllByRole('treeitem').map((n) => n.textContent.replace(/○/g, '').replace(/\s+/g, ' ').trim())).toEqual(
      ['Home', 'Test data', 'Masked copy', ...STATUS_PAGES.map((p) => `${p.label}${p.rows.some((r) => r[2] !== 'not_built') ? 'Partly built' : 'PLANNED'}`)]);
    fireEvent.click(within(tree).getByRole('treeitem', {name: /Deploy/}));
    expect(developerSelection.get()).toMatchObject({tab: 'status', status: 'deploy'});
  });
  it('says what went wrong when the board cannot be read', async () => {
    render(<Drawer client={client({streams: jest.fn().mockRejectedValue({response: {data: {errormsg: 'The journal is closed.'}}})})} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('The journal is closed.');
  });
});

describe('the right drawer', () => {
  const Drawer = withTheme(DeveloperRightDrawer);
  it('shows the limits of the selected connection\'s engine with every reason, and another engine on request', async () => {
    render(<Drawer />);
    const drawer = screen.getByRole('complementary', {name: 'Limits: PostgreSQL'});
    expect(drawer).toHaveTextContent('From the selected connection (Orders)');
    expect(within(drawer).getByLabelText('Limits')).toHaveTextContent('Replication management (DD-REP)');
    expect(drawer).toHaveTextContent('To establish');
    act(() => developerSelection.chooseEngine('sqlite'));
    const sqlite = await screen.findByRole('complementary', {name: 'Limits: SQLite'});
    expect(sqlite).toHaveTextContent('An embedded file with no replication service.');
    expect(sqlite).toHaveTextContent('Not viable');
    expect(sqlite).toHaveTextContent('NOT AVAILABLE');                                    // an engine that does not offer it is not a failure
  });
});

describe('the Home', () => {
  const Home = withTheme(DataDeveloperHome);
  it('shows real figures from the Streams board, unknown for what has no source, and a way to start', async () => {
    render(<Home client={client()} connections={global.__connections} />);
    expect(await screen.findByLabelText('2 Need action')).toBeInTheDocument();
    expect(screen.getByLabelText('2 Finished')).toBeInTheDocument();
    expect(screen.getByLabelText('2 Connections open')).toBeInTheDocument();
    expect(screen.getByLabelText('Unknown Pipelines')).toBeInTheDocument();
    expect(screen.getByLabelText('Unknown Drift found')).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', {name: 'Masked copy: failed'}));
    expect(developerSelection.get().tab).toBe('copy');
    act(() => developerSelection.home());
    expect(screen.queryByRole('button', {name: /Make test data/})).toBeNull();            // the shortcuts are in the icon bar
    const path = screen.getByRole('group', {name: 'Environments'});
    expect(path).toHaveTextContent('1. Development');
    expect(path).toHaveTextContent('3. Production');
    expect(path).toHaveTextContent('1 connection');
    expect(path).not.toHaveTextContent('PLANNED');
  });
  it('says the path could not be read and shows no default in its place', async () => {
    global.__connections = [];
    render(<Home client={client({environments: jest.fn().mockRejectedValue(new Error('x'))})} connections={[]} />);
    const path = await screen.findByRole('group', {name: 'Environments'});
    expect(path).toHaveTextContent('The path could not be read.');
    expect(path).not.toHaveTextContent('Development');
  });
  it('is never blank with no work and no connection', async () => {
    global.__connections = [];
    render(<Home client={client({streams: jest.fn().mockResolvedValue({needs_action: [], running: [], idle: [], counts: {needs_action: 0, running: 0, idle: 0}})})} connections={[]} />);
    expect(await screen.findByText(/No finished work yet/)).toBeInTheDocument();
    expect(screen.getByText(/No connection is open/)).toBeInTheDocument();
  });
});

describe('the icon bar and menus', () => {
  const handlerSet = () => { const calls = []; return {handlers: Object.fromEntries(DEVELOPER_HANDLERS.map((n) => [n, () => calls.push(n)])), calls}; };
  it('has Home and View, the open working surface between them, the groups of the design, and planned controls disabled with their reason', () => {
    const {handlers, calls} = handlerSet();
    expect(buildDataDeveloperTiB({pfx: 'dd.i1', state: {tab: 'home'}, handlers}).ribbonTabs.map((t) => t.label)).toEqual(['Home', 'View']);
    // every surface in the list is its own work area with its own bar, and the View tab can go to each
    const compare = buildDataDeveloperTiB({pfx: 'dd.i1', state: {tab: 'status', status: 'compare'}, handlers}).ribbonTabs;
    expect(compare.map((t) => t.label)).toEqual(['Home', 'Compare', 'View']);
    expect(compare[1].groups.map((g) => g.label)).toEqual(expect.arrayContaining(['Compare', 'Plan', 'Mapping']));
    expect(compare[2].groups[0].controls).toHaveLength(3 + STATUS_PAGES.length);
    const {actions, ribbonTabs} = buildDataDeveloperTiB({pfx: 'dd.i1', state: {tab: 'copy'}, handlers});
    expect(ribbonTabs.map((t) => t.label)).toEqual(['Home', 'Masked copy', 'View']);
    expect(ribbonTabs[0].groups.map((g) => g.label)).toEqual(['Compare', 'Move data', 'Test data', 'Customise']);
    const byId = new Map(actions.map((a) => [a.id, a]));
    const ids = ribbonTabs.flatMap((t) => t.groups.flatMap((g) => g.controls.map((c) => (typeof c === 'string' ? c : c.actionId))));
    ids.forEach((id) => expect(byId.has(id)).toBe(true));
    // the shortcuts open the work area that does the job; the per-area controls (areaBars.js) stay disabled with their reason until wired
    const area = jest.fn();
    const shortcuts = buildDataDeveloperTiB({pfx: 'dd.i1', state: {tab: 'home'}, handlers: {...handlers, area}}).actions;
    const compareShortcut = shortcuts.find((a) => a.id === 'dd.i1.compare.compare');
    compareShortcut.target.invoke();
    expect(area).toHaveBeenCalledWith('compare');
    const inArea = buildDataDeveloperTiB({pfx: 'dd.i1', state: {tab: 'status', status: 'compare'}, handlers}).actions.find((a) => a.id.startsWith('dd.i1.area.compare.compare.'));
    expect(inArea.defaultHint).toMatch(/Not wired to this bar yet/);
    expect(inArea.status).not.toBe(byId.get('dd.i1.data.copy').status);
    byId.get('dd.i1.data.copy').target.invoke();
    byId.get('dd.i1.view.right').target.invoke();
    expect(calls).toEqual(['maskedCopy', 'toggleRightDrawer']);
  });
  it.each(STATUS_PAGES.map((p) => p.id))('gives the action registry a bar it accepts when %s opens', (status) => {
    const {handlers} = handlerSet();
    const {actions} = buildDataDeveloperTiB({pfx: 'data-developer.data-developer-1', state: {tab: 'status', status}, handlers});
    const registry = new TActionsRegistry();
    actions.forEach((a) => registry.register(a));
    expect(new Set(actions.map((a) => a.id)).size).toBe(actions.length);
  });
  it('offers menus only for what works: Data and View', () => {
    const {handlers} = handlerSet();
    const menus = buildDataDeveloperMenus('dd.i1');
    expect(menus.map((m) => m.label)).toEqual(['Data', 'View']);
    const ids = new Set(buildDataDeveloperTiB({pfx: 'dd.i1', state: {tab: 'home'}, handlers}).actions.map((a) => a.id));
    menus.flatMap((m) => m.items).forEach((it) => expect(ids.has(it.actionId)).toBe(true));
  });
  it('the surface defines every handler the bar uses', () => {
    const src = fs.readFileSync(path.resolve(__dirname, '../../../pgadmin/static/js/cdeadmin_ui/modules/data_developer/DataDeveloperSurface.jsx'), 'utf8');
    const block = src.slice(src.indexOf('const handlers = {'), src.indexOf('const handlersRef'));
    DEVELOPER_HANDLERS.forEach((name) => expect(block).toMatch(new RegExp(`\\b${name}\\b`)));
  });
});

describe('the surface', () => {
  const Surface = withTheme(DataDeveloperSurface);
  it('opens on Home, has the working tabs, and shows a status page for what is not built', async () => {
    render(<Surface client={client()} />);
    expect(await screen.findByTestId('module-home-data-developer')).toBeInTheDocument();
    expect(screen.queryAllByRole('tab')).toHaveLength(0);                                    // navigation is in the tabbed icon bar
    act(() => developerSelection.show('testdata'));
    expect(await screen.findByTestId('testdata-launcher')).toBeInTheDocument();
    act(() => developerSelection.show('copy'));
    expect(await screen.findByTestId('copy-workspace')).toBeInTheDocument();
    act(() => developerSelection.showStatus('deploy'));
    const page = await screen.findByTestId('status-deploy');
    expect(within(page).getByRole('table', {name: 'Requirements'})).toHaveTextContent('DD-DEP-02');
    expect(page).toHaveTextContent('planned and not offered as working');
    fireEvent.click(within(page).getByRole('button', {name: 'Back to Home'}));
    expect(await screen.findByTestId('module-home-data-developer')).toBeInTheDocument();
  });
});
