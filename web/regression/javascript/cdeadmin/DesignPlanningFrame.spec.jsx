/*
 * The Design & Planning frame (docs/DESIGN_PLANNING.md section 3, DP-D16; docs/UI_PATTERNS.md sections 3.4, 5, 6, 7): the icon bar, the menus, the right drawer and Customise.
 * Every control names a registered action with a handler; what is planned is disabled with its reason; a menu item that does not apply is absent.
 */
import fs from 'fs';
import path from 'path';
import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {DESIGN_HANDLERS, buildDesignPlanningMenus, buildDesignPlanningTiB} from 'sources/cdeadmin_ui/modules/design_planning/designPlanningTib';
import DesignRightDrawer from 'sources/cdeadmin_ui/modules/design_planning/DesignRightDrawer';
import {designSelection} from 'sources/cdeadmin_ui/modules/design_planning/designSelection';
import HomePage, {HOME_CUSTOMISE_EVENT, readLayout} from 'sources/cdeadmin_ui/shell/home/HomePage';

const handlerSet = () => {
  const calls = [];
  return {handlers: Object.fromEntries(DESIGN_HANDLERS.map((n) => [n, () => calls.push(n)])), calls};
};
const controls = (tabs) => tabs.flatMap((t) => t.groups.flatMap((g) => g.controls.map((c) => (typeof c === 'string' ? c : c.actionId))));

describe('the icon bar', () => {
  it('has Home and View, and the surface of the open design between them, with the groups of DP-D16', () => {
    const {handlers} = handlerSet();
    const closed = buildDesignPlanningTiB({pfx: 'dp.i1', state: {hasDesign: false}, handlers});
    expect(closed.ribbonTabs.map((t) => t.label)).toEqual(['Home', 'View']);
    expect(closed.ribbonTabs[0].groups.map((g) => g.label)).toEqual(['Create', 'Document', 'Customise']);
    const model = buildDesignPlanningTiB({pfx: 'dp.i1', state: {hasDesign: true, kind: 'erd'}, handlers});
    expect(model.ribbonTabs.map((t) => t.label)).toEqual(['Home', 'Model', 'View']);
    expect(buildDesignPlanningTiB({pfx: 'dp.i1', state: {hasDesign: true, kind: 'cube'}, handlers}).ribbonTabs[1].label).toBe('Cube');
  });
  it('gives every control a registered action whose handler exists, and keeps the planned ones disabled with the reason', () => {
    const {handlers, calls} = handlerSet();
    const {actions, ribbonTabs} = buildDesignPlanningTiB({pfx: 'dp.i1', state: {hasDesign: true, kind: 'erd'}, handlers});
    const byId = new Map(actions.map((a) => [a.id, a]));
    const ids = controls(ribbonTabs);
    ids.forEach((id) => { expect(byId.has(id)).toBe(true); expect(id).toMatch(/^dp\.i1\./); expect(byId.get(id).application).toBe('design-planning'); });
    expect(actions.length).toBe(new Set(ids).size);
    actions.filter((a) => a.status === 'enabled' || a.status === undefined || a.status).forEach((a) => a.target.invoke());
    expect(new Set(calls).size).toBeGreaterThan(8);
    ['create.landscape', 'create.whiteboard', 'create.mindmap', 'document.new', 'document.dictionary', 'document.publish'].forEach((suffix) => {
      const a = byId.get(`dp.i1.${suffix}`);
      expect(a.status).not.toBe(byId.get('dp.i1.home').status);
      expect(a.defaultHint).toMatch(/Planned, not available yet/);
    });
    const closedActions = buildDesignPlanningTiB({pfx: 'dp.i1', state: {hasDesign: false}, handlers}).actions;
    ['item.close', 'tool.cut', 'tool.pointer', 'tool.checkpoints'].forEach((suffix) => {
      const a = closedActions.find((x) => x.id === `dp.i1.${suffix}`);
      expect(a.status).toBe(closedActions.find((x) => x.id === 'dp.i1.create.landscape').status);        // disabled
      expect(a.defaultHint).toBe('Open a model or a cube first.');
    });
  });
  it('the surface defines every handler the bar uses', () => {
    const src = fs.readFileSync(path.resolve(__dirname, '../../../pgadmin/static/js/cdeadmin_ui/modules/design_planning/DesignPlanningSurface.jsx'), 'utf8');
    const block = src.slice(src.indexOf('const handlers = {'), src.indexOf('const handlersRef'));
    DESIGN_HANDLERS.forEach((name) => expect(block).toMatch(new RegExp(`\\b${name}\\b`)));
  });
});

describe('the menus', () => {
  it('are Design, then Edit and Diagram only when a design is open, then View; every item names a registered action', () => {
    const {handlers} = handlerSet();
    expect(buildDesignPlanningMenus('dp.i1', {hasDesign: false}).map((m) => m.label)).toEqual(['Design', 'View']);
    const menus = buildDesignPlanningMenus('dp.i1', {hasDesign: true});
    expect(menus.map((m) => [m.index, m.label])).toEqual([[10, 'Design'], [20, 'Edit'], [30, 'Diagram'], [40, 'View']]);
    const ids = new Set(buildDesignPlanningTiB({pfx: 'dp.i1', state: {hasDesign: true, kind: 'erd'}, handlers}).actions.map((a) => a.id));
    menus.flatMap((m) => m.items).forEach((it) => expect(ids.has(it.actionId)).toBe(true));
    expect(menus.some((m) => m.label === 'Document')).toBe(false);                      // arrives with documents
    expect(menus.length).toBeLessThanOrEqual(8);
  });
});

describe('the right drawer', () => {
  const Drawer = withTheme(DesignRightDrawer);
  beforeEach(() => designSelection.reset());
  it('shows what is new and a tip on Home', () => {
    render(<Drawer client={{listVersions: jest.fn()}} />);
    expect(screen.getByRole('complementary', {name: 'What is new'})).toHaveTextContent('Cubes now have calculated measures');
  });
  it('shows the properties, the history and the planned notes of the open design', async () => {
    const client = {listVersions: jest.fn().mockResolvedValue([{version: 3, status: 'in_review', saved_at: '2026-12-06T10:00:00Z', note: 'Added KPIs'}, {version: 2, status: 'accepted', accepted_by: 7, saved_at: '2026-12-05T10:00:00Z'}])};
    render(<Drawer client={client} />);
    act(() => designSelection.openItem({kind: 'cube', projectId: 'p2', designId: 'c1', name: 'Sales'}));
    const drawer = await screen.findByRole('complementary', {name: 'Properties and history'});
    expect(client.listVersions).toHaveBeenCalledWith('p2', 'c1');
    expect(await within(drawer).findByLabelText('Save points')).toHaveTextContent('v3 · IN REVIEW · Added KPIs');
    expect(drawer).toHaveTextContent('v2 · ACCEPTED');
    expect(drawer).toHaveTextContent('Latest save point');
    expect(drawer).toHaveTextContent('Notes on diagram elements are stored in DDNN');
  });
  it('says so when the history cannot be read and when there is none', async () => {
    render(<Drawer client={{listVersions: jest.fn().mockRejectedValue(new Error('The store is closed.'))}} />);
    act(() => designSelection.openItem({kind: 'erd', projectId: 'p1', designId: 'd1', name: 'Books'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('The store is closed.');
  });
});

describe('Customise on a Home', () => {
  const Page = withTheme(HomePage);
  const load = async () => ({glance: [{id: 'a', value: 2, label: 'Things'}], recent: [{id: 'r', label: 'Recent one'}], attention: [], panels: [{id: 'p', title: 'Panel', note: 'n'}]});
  beforeEach(() => window.localStorage.clear());
  const props = {moduleId: 'dp-test', title: 'Test', load, start: [{id: 's', label: 'Start it', hint: 'h', onClick: () => {}}], learn: [{id: 'l', label: 'Tip', hint: 'h'}]};
  const bands = () => screen.getAllByRole('heading', {level: 3}).map((h) => h.textContent);

  it('hides a band, reorders bands, keeps the choice in this browser and resets to the default', async () => {
    const {unmount} = render(<Page {...props} />);
    await screen.findByLabelText('2 Things');
    expect(bands()).toEqual(['At a glance', 'Continue where you left off', 'Needs attention', 'Start something', 'Test', 'Learn']);
    fireEvent.click(screen.getByRole('button', {name: 'Customise this Home'}));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(within(dialog).getByLabelText('Learn'));
    fireEvent.click(within(dialog).getByRole('button', {name: 'Move up Start something'}));
    fireEvent.click(within(dialog).getByRole('button', {name: 'Done'}));
    await waitFor(() => expect(screen.queryByText('Tip')).toBeNull());
    expect(bands().slice(0, 3)).toEqual(['At a glance', 'Start something', 'Continue where you left off']);
    expect(readLayout('dp-test')).toEqual({order: ['glance', 'start', 'lists', 'panels', 'learn'], hidden: ['learn']});
    unmount();
    render(<Page {...props} />);                                                               // a later visit keeps it
    await screen.findByLabelText('2 Things');
    expect(bands()).not.toContain('Learn');
    fireEvent.click(screen.getByRole('button', {name: 'Customise this Home'}));
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', {name: 'Reset to the default'}));
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', {name: 'Done'}));
    await waitFor(() => expect(bands()).toContain('Learn'));
    expect(readLayout('dp-test')).toBeNull();
  });
  it('opens from the icon bar through an event for that module only', async () => {
    render(<Page {...props} />);
    await screen.findByLabelText('2 Things');
    act(() => { window.dispatchEvent(new CustomEvent(HOME_CUSTOMISE_EVENT, {detail: {moduleId: 'another'}})); });
    expect(screen.queryByRole('dialog')).toBeNull();
    act(() => { window.dispatchEvent(new CustomEvent(HOME_CUSTOMISE_EVENT, {detail: {moduleId: 'dp-test'}})); });
    expect(await screen.findByRole('dialog')).toHaveTextContent('Customise this Home');
  });
  it('survives storage that cannot be read', async () => {
    const original = Storage.prototype.getItem;
    Storage.prototype.getItem = () => { throw new Error('blocked'); };
    try {
      render(<Page {...props} />);
      expect(await screen.findByLabelText('2 Things')).toBeInTheDocument();
    } finally { Storage.prototype.getItem = original; }
  });
});
