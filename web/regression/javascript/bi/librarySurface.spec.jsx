/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {BILibrarySurface} from 'sources/cdeadmin_ui/integrations/ddn/BILibrarySurface';
import {buildLibraryTiB} from 'sources/cdeadmin_ui/integrations/ddn/libraryTib';

const mockShell = {updateInstance: jest.fn()};
jest.mock('sources/cdeadmin_ui/shell/ProjectShell', () => ({
  ...jest.requireActual('sources/cdeadmin_ui/shell/ProjectShell'),
  useProjectShell: () => mockShell,
  useProjectInstanceScope: () => ({instanceId: 'inst1'}),
}));

const tree = [{id: 'c1', name: 'Sales', parent_id: null, item_count: 1, children: []}];
const items = [
  {id: 'd1', kind: 'question', title: 'Revenue', key: 'rev', head_version: 2, updated_at: '2026-01-02', pinned: 0,
    tags: ['finance']},
  {id: 'd2', kind: 'dashboard', title: 'Board', key: 'brd', head_version: 1, updated_at: '2026-01-01', pinned: 1},
];

function fakeClient() {
  return {
    tree: jest.fn(async () => tree),
    items: jest.fn(async () => items),
    trash: jest.fn(async () => ({})),
    pin: jest.fn(async () => ({})),
    createCollection: jest.fn(async () => ({})),
    duplicate: jest.fn(async () => ({})),
    bookmark: jest.fn(async () => ({})),
    restoreCollection: jest.fn(async () => ({})),
    deleteCollection: jest.fn(async () => ({})),
    collections: jest.fn(async () => [{id: 'tc', name: 'Old', trashed_at: 'x'}]),
    trashUsage: jest.fn(async () => ({mine: {used_bytes: 2048, limit_bytes: 1048576, items: 2, collections: 1},
      users: [{user_id: 7, used_bytes: 4096, limit_bytes: 1048576, items: 1, collections: 0}]})),
    setTrashLimit: jest.fn(async () => ({})),
    emptyTrash: jest.fn(async () => ({})),
  };
}

// The latest actions and tabs the surface registered with the shell.
const tib = () => mockShell.updateInstance.mock.calls.at(-1)[1];
const action = (suffix) => tib().actions.find((a) => a.id === `bi-library.inst1.${suffix}`);
const invoke = async (suffix, detail) => { await act(async () => { await action(suffix).target.invoke(detail); }); };

describe('library TiB definition', () => {
  const state = {canEdit: true, canDelete: false, trashView: false, presentation: 'table', searchOpen: false,
    showProperties: false, sort: 'edited', kind: '', tag: '', bookmarkedOnly: false, allTags: ['finance'],
    filtersActive: false, hasCollection: false, hasTrashedCollection: false, chosenCount: 0, hasOwnTrash: true};
  const handlers = new Proxy({}, {get: () => jest.fn()});

  it('has the Library and View tabs with the specified groups', () => {
    const {ribbonTabs} = buildLibraryTiB({pfx: 'p', state, handlers});
    expect(ribbonTabs.map((t) => t.label)).toEqual(['Library', 'View']);
    expect(ribbonTabs[0].groups.map((g) => g.label)).toEqual(['Create', 'Open', 'Organise', 'Trash', 'Exchange']);
    expect(ribbonTabs[1].groups.map((g) => g.label)).toEqual(['Presentation', 'Find & Filter', 'Show']);
  });

  it('enables actions from the selection, access and trash state', () => {
    const status = (st, id) => buildLibraryTiB({pfx: 'p', state: st, handlers}).actions.find((a) => a.id === `p.${id}`).status;
    expect(status(state, 'open')).toBe('disabled');
    expect(status({...state, chosenCount: 1}, 'open')).toBe('enabled');
    expect(status({...state, canEdit: false}, 'new')).toBe('disabled');
    expect(status({...state, trashView: true, chosenCount: 1}, 'delete')).toBe('disabled');  // not a manager
    expect(status({...state, trashView: true, chosenCount: 1, canDelete: true}, 'delete')).toBe('enabled');
    expect(status({...state, trashView: true, chosenCount: 1}, 'trash')).toBe('disabled');
    expect(status(state, 'empty')).toBe('disabled');  // only inside the trash
    expect(status({...state, trashView: true}, 'empty')).toBe('enabled');
    expect(status({...state, trashView: true, hasOwnTrash: false}, 'empty')).toBe('disabled');
  });
});

describe('BILibrarySurface on the shared TiB', () => {
  beforeEach(() => mockShell.updateInstance.mockClear());

  it('lists items pinned first and trashes the selection through the TiB action', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="editor" client={client} />);
    await screen.findByText(/Board/);
    expect(screen.getAllByRole('treeitem').some((n) => n.textContent.includes('Sales'))).toBe(true);
    expect(screen.getAllByRole('row').slice(1)[0].textContent).toContain('Board');
    expect(client.items).toHaveBeenCalledWith('p', {trashed: false});
    expect(tib().ribbonTabs.map((t) => t.label)).toEqual(['Library', 'View']);
    expect(action('trash').status).toBe('disabled');

    fireEvent.click(screen.getByText(/Revenue/));
    expect(action('trash').status).toBe('enabled');
    await invoke('trash');
    await waitFor(() => expect(client.trash).toHaveBeenCalledWith('p', 'd1'));
  });

  it('disables changes for a viewer and switches to the trash', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="viewer" client={client} />);
    await screen.findByText(/Revenue/);
    expect(action('new').status).toBe('disabled');
    await invoke('trash_view');
    await waitFor(() => expect(client.items).toHaveBeenLastCalledWith('p', {trashed: true}));
  });

  it('offers a project picker, duplicates, bookmarks, filters and switches to cards', async () => {
    const client = fakeClient();
    const projectClient = {listProjects: jest.fn(async () => [{project_id: 'p9', name: 'Nine', access: 'editor'}])};
    const onCreateDesign = jest.fn();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed client={client} projectClient={projectClient} onCreateDesign={onCreateDesign} />);
    await screen.findByText(/Board/);
    expect(client.tree).toHaveBeenCalledWith('p9');
    fireEvent.click(screen.getByText(/Revenue/));
    await invoke('duplicate');
    await waitFor(() => expect(client.duplicate).toHaveBeenCalledWith('p9', 'd1'));
    fireEvent.click(screen.getByText(/Revenue/));  // a refresh clears the selection
    await invoke('bookmark');
    await waitFor(() => expect(client.bookmark).toHaveBeenCalledWith('p9', 'd1', true));
    await invoke('new', {item: 'question'});
    expect(onCreateDesign).toHaveBeenCalledWith('question');

    await invoke('presentation', {item: 'cards'});
    expect(await screen.findByRole('list', {name: 'Item cards'})).toBeTruthy();
    await invoke('filters', {item: 'tag:finance'});
    await waitFor(() => expect(screen.queryByText(/Board/)).toBeNull());
    expect(action('clear_filters').status).toBe('enabled');
    await invoke('clear_filters');
    await screen.findByText(/Board/);
    await invoke('search');
    fireEvent.change(await screen.findByLabelText('Search'), {target: {value: 'zzz'}});
    expect(await screen.findByText('No items match the filters.')).toBeTruthy();
  });

  it('restores and permanently deletes a trashed collection with a typed name', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="manager" client={client} />);
    await screen.findByText(/Revenue/);
    await invoke('trash_view');
    fireEvent.click(await screen.findByText('Old (collection)'));
    expect(action('delete').status).toBe('enabled');
    await invoke('delete');
    const confirm = await screen.findByLabelText(/Type "Old" to confirm/);
    fireEvent.change(confirm, {target: {value: 'Old'}});
    const buttons = screen.getAllByRole('button', {name: 'Delete permanently'});
    fireEvent.click(buttons[buttons.length - 1]);
    await waitFor(() => expect(client.deleteCollection).toHaveBeenCalledWith('p', 'tc', 'Old'));
  });

  it('shows the trash allowance and empties your trash after typing EMPTY', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="editor" client={client} />);
    await screen.findByText(/Revenue/);
    await invoke('trash_view');
    await screen.findByText('Old (collection)');
    expect(mockShell.updateInstance.mock.calls.at(-1)[1].renderStatus().props.children).toContain('Trash: 2 KB of 1 MB');
    await invoke('empty');
    const confirm = await screen.findByLabelText(/Type "EMPTY" to confirm/);
    fireEvent.change(confirm, {target: {value: 'EMPTY'}});
    const buttons = screen.getAllByRole('button', {name: 'Empty trash'});
    fireEvent.click(buttons[buttons.length - 1]);
    await waitFor(() => expect(client.emptyTrash).toHaveBeenCalledWith('p'));
  });

  it('lets a project owner see usage, set limits and empty another user\'s trash (two clicks)', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="owner" client={client} />);
    await screen.findByText(/Revenue/);
    await invoke('trash_view');
    await screen.findByText('Old (collection)');
    await invoke('trash_limits');
    expect(client.trashUsage).toHaveBeenCalledWith('p', {all: true});
    await screen.findByText(/User 7: 4 KB of 1 MB/);
    fireEvent.change(screen.getByLabelText('Limit (MB)'), {target: {value: '2'}});
    fireEvent.click(screen.getByRole('button', {name: 'Set limit'}));
    await waitFor(() => expect(client.setTrashLimit).toHaveBeenCalledWith('p', {userId: 7, limitBytes: 2097152}));
    fireEvent.change(screen.getByLabelText('Project default (MB)'), {target: {value: '5'}});
    fireEvent.click(screen.getByRole('button', {name: 'Set default'}));
    await waitFor(() => expect(client.setTrashLimit).toHaveBeenCalledWith('p', {limitBytes: 5242880}));
    fireEvent.click(await screen.findByRole('button', {name: 'Empty'}));
    expect(client.emptyTrash).not.toHaveBeenCalled();           // armed, not yet done
    fireEvent.click(await screen.findByRole('button', {name: 'Confirm empty'}));
    await waitFor(() => expect(client.emptyTrash).toHaveBeenCalledWith('p', {userId: 7}));
  });

  it('keeps the limits action for managers and out of reach of editors', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="editor" client={client} />);
    await screen.findByText(/Revenue/);
    expect(action('trash_limits').status).toBe('disabled');
  });
});
