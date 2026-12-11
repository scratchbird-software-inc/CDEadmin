/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render, screen, fireEvent, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import EnvironmentsSurface from 'sources/cdeadmin_ui/modules/data_engine_manager/EnvironmentsSurface';

const env = (name, names = []) => ({name, standard: true, connections: names.map((n, i) => ({server_id: i, name: n}))});
const view = (path = ['Development', 'Staging', 'Production'], isDefault = true) => ({
  path: path.map((n) => env(n, n === 'Production' ? ['Shop'] : [])), outside: [env('Personal', ['Scratch']), env('Analysis')],
  untagged: [{server_id: 9, name: 'Old'}], is_default: isDefault, fixed_outside: ['Personal', 'Analysis']});

describe('environments', () => {
  const Surface = withTheme(EnvironmentsSurface);

  it('shows the path in order with each environment\'s connections, and what sits outside it', async () => {
    render(<Surface client={{read: jest.fn(async () => view())}} />);
    const table = await screen.findByRole('table', {name: 'Promotion path'});
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows.map((r) => within(r).getAllByRole('cell')[1].textContent)).toEqual(['Development', 'Staging', 'Production']);
    expect(within(rows[2]).getByText('Shop')).toBeInTheDocument();
    expect(screen.getByRole('table', {name: 'Outside the path'})).toHaveTextContent('Scratch');
    expect(screen.getByText(/Connections with no environment: Old/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Save path'})).toBeDisabled();
  });

  it('saves a reordered path as the list of names', async () => {
    const client = {read: jest.fn(async () => view()), save: jest.fn(async (path) => view(path, false))};
    render(<Surface client={client} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Move Staging earlier'}));
    fireEvent.click(screen.getByRole('button', {name: 'Save path'}));
    await waitFor(() => expect(client.save).toHaveBeenCalledWith(['Staging', 'Development', 'Production']));
  });

  it('adds a typed environment to the end and cannot add one that sits outside the path', async () => {
    const client = {read: jest.fn(async () => view()), save: jest.fn(async (path) => view(path, false))};
    render(<Surface client={client} />);
    const box = await screen.findByLabelText('Add an environment to the end of the path');
    fireEvent.change(box, {target: {value: 'Personal'}});
    expect(screen.getByRole('button', {name: 'Add to path'})).toBeDisabled();
    fireEvent.change(box, {target: {value: 'QA'}});
    fireEvent.click(screen.getByRole('button', {name: 'Add to path'}));
    fireEvent.click(screen.getByRole('button', {name: 'Save path'}));
    await waitFor(() => expect(client.save).toHaveBeenCalledWith(['Development', 'Staging', 'Production', 'QA']));
  });

  it('keeps a refusal on the screen', async () => {
    const client = {read: jest.fn(async () => view()), save: jest.fn(async () => {throw {response: {data: {errormsg: 'Personal sits outside the path.'}}};})};
    render(<Surface client={client} />);
    fireEvent.click(await screen.findByRole('button', {name: 'Take Staging off the path'}));
    fireEvent.click(screen.getByRole('button', {name: 'Save path'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Personal sits outside the path.');
  });

  it('says so when the path cannot be read', async () => {
    render(<Surface client={{read: jest.fn(async () => {throw {response: {data: {errormsg: 'The environments could not be read.'}}};})}} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('The environments could not be read.');
    expect(screen.queryByRole('table', {name: 'Promotion path'})).not.toBeInTheDocument();
  });
});
