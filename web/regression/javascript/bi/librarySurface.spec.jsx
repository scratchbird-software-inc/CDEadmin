/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {BILibrarySurface} from 'sources/cdeadmin_ui/integrations/ddn/BILibrarySurface';

const tree = [{id: 'c1', name: 'Sales', parent_id: null, item_count: 1, children: []}];
const items = [
  {id: 'd1', kind: 'question', title: 'Revenue', key: 'rev', head_version: 2, updated_at: '2026-01-02', pinned: 0},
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
  };
}

describe('BILibrarySurface', () => {
  it('lists collections and items, pinned first, and trashes a selected item', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="editor" client={client} />);
    await screen.findByText(/Board/);
    expect(screen.getAllByRole('treeitem').some((n) => n.textContent.includes('Sales'))).toBe(true);
    const bodyRows = screen.getAllByRole('row').slice(1).map((r) => r.textContent);
    expect(bodyRows[0]).toContain('Board');  // pinned first
    expect(client.items).toHaveBeenCalledWith('p', {trashed: false});

    fireEvent.click(screen.getByText(/Revenue/));
    fireEvent.click(screen.getByRole('button', {name: 'Move to trash'}));
    await waitFor(() => expect(client.trash).toHaveBeenCalledWith('p', 'd1'));
  });

  it('disables changes for a viewer and requests the trash view', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="viewer" client={client} />);
    await screen.findByText(/Revenue/);
    expect(screen.getByRole('button', {name: 'New collection'})).toBeDisabled();
    fireEvent.click(screen.getByRole('tab', {name: 'View'}));
    fireEvent.click(screen.getByLabelText('Trash'));
    await waitFor(() => expect(client.items).toHaveBeenLastCalledWith('p', {trashed: true}));
  });

  it('offers a project picker, duplicates, bookmarks, and switches to cards', async () => {
    const client = fakeClient();
    const projectClient = {listProjects: jest.fn(async () => [{project_id: 'p9', name: 'Nine', access: 'editor'}])};
    const onCreateDesign = jest.fn();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed client={client} projectClient={projectClient} onCreateDesign={onCreateDesign} />);
    await screen.findByText(/Board/);
    expect(client.tree).toHaveBeenCalledWith('p9');
    fireEvent.click(screen.getByText(/Revenue/));
    fireEvent.click(screen.getByRole('button', {name: 'Duplicate'}));
    await waitFor(() => expect(client.duplicate).toHaveBeenCalledWith('p9', 'd1'));
    fireEvent.click(screen.getByText(/Revenue/));
    fireEvent.click(screen.getByRole('button', {name: 'Bookmark'}));
    await waitFor(() => expect(client.bookmark).toHaveBeenCalledWith('p9', 'd1', true));
    fireEvent.click(screen.getByRole('button', {name: 'New'}));
    expect(onCreateDesign).toHaveBeenCalledWith('question');

    fireEvent.click(screen.getByRole('tab', {name: 'View'}));
    fireEvent.click(screen.getByRole('button', {name: 'Cards'}));
    expect(await screen.findByRole('list', {name: 'Item cards'})).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Search'), {target: {value: 'zzz'}});
    expect(await screen.findByText('No items match the filters.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', {name: 'Clear filters'}));
    await screen.findByText(/Revenue/);
  });

  it('restores and permanently deletes a trashed collection with a typed name', async () => {
    const client = fakeClient();
    const Themed = withTheme(BILibrarySurface);
    render(<Themed projectId="p" access="manager" client={client} />);
    await screen.findByText(/Revenue/);
    fireEvent.click(screen.getByRole('tab', {name: 'View'}));
    fireEvent.click(screen.getByLabelText('Trash'));
    fireEvent.click(await screen.findByText('Old (collection)'));
    fireEvent.click(screen.getByRole('tab', {name: 'Library'}));
    fireEvent.click(screen.getByRole('button', {name: 'Delete permanently'}));
    const confirm = await screen.findByLabelText(/Type "Old" to confirm/);
    fireEvent.change(confirm, {target: {value: 'Old'}});
    const buttons = screen.getAllByRole('button', {name: 'Delete permanently'});
    fireEvent.click(buttons[buttons.length - 1]);
    await waitFor(() => expect(client.deleteCollection).toHaveBeenCalledWith('p', 'tc', 'Old'));
  });
});
