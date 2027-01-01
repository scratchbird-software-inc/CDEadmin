/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render, screen, fireEvent, waitFor} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import EstateSurface from 'sources/cdeadmin_ui/modules/data_engine_manager/EstateSurface';

const rows = [
  {server_id: 7, name: 'Shop', engine: 'mariadb', version: '10.6.9', support: {state: 'ended', end_date: '2026-07-06'},
    last_backup: {result: 'failed', happened_at: '2026-12-02T10:00:00Z', source: 'robin'},
    last_restore_test: {result: 'passed', happened_at: '2026-12-01T10:00:00Z', source: 'outside'}},
  {server_id: 8, name: 'Ledger', engine: 'firebird', version: null, support: {state: 'unknown', end_date: null},
    last_backup: null, last_restore_test: null},
];

describe('versions and backups', () => {
  const Surface = withTheme(EstateSurface);

  it('shows what is known and says what is not', async () => {
    const client = {estate: jest.fn(async () => ({rows, support_dates_read_on: '2026-12-11'}))};
    render(<Surface client={client} />);
    expect(await screen.findByText('Shop')).toBeInTheDocument();
    expect(screen.getByText(/Support ended 2026-07-06/)).toBeInTheDocument();
    expect(screen.getByText(/No published end date/)).toBeInTheDocument();
    expect(screen.getByText('Not verified')).toBeInTheDocument();
    expect(screen.getAllByText('None recorded')).toHaveLength(2);
    expect(screen.getByText('made outside Studio, not verified')).toBeInTheDocument();
  });

  it('keeps a refusal on the screen and never an empty list that looks complete', async () => {
    const client = {estate: jest.fn(async () => {throw {response: {data: {errormsg: 'The estate could not be read.'}}};})};
    render(<Surface client={client} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('The estate could not be read.');
    expect(screen.queryByText('No connections are registered.')).not.toBeInTheDocument();
  });

  it('records an outside backup only once a connection is chosen', async () => {
    const client = {estate: jest.fn(async () => ({rows, support_dates_read_on: '2026-12-11'})), record: jest.fn(async () => ({}))};
    render(<Surface client={client} />);
    await screen.findByText('Shop');
    fireEvent.click(screen.getByRole('button', {name: 'Record a backup'}));
    expect(screen.getByRole('button', {name: 'Add record'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button', {name: 'Cancel'}));
    await waitFor(() => expect(screen.queryByRole('button', {name: 'Add record'})).not.toBeInTheDocument());
    expect(client.record).not.toHaveBeenCalled();
  });
});
