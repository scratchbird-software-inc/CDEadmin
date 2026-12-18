/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {fireEvent, render, screen} from '@testing-library/react';
import '@testing-library/jest-dom';
import {withTheme} from '../fake_theme';
import SqlHistoryPanel from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/SqlHistoryPanel';
import {filterHistory, formatElapsed, groupByDay} from '../../../pgadmin/static/js/cdeadmin_ui/surfaces/sqlHistory';

const Panel = withTheme(SqlHistoryPanel);
const at = (day, time) => new Date(`${day}T${time}`).toISOString();
const entries = [
  {id: 'a', timestamp: at('2026-12-15', '10:00:00'), mode: 'statement', sql: 'select * from orders', status: 'ok', elapsed_ms: 12.4, rows: 40},
  {id: 'b', timestamp: at('2026-12-15', '09:00:00'), mode: 'script', sql: 'update orders set x = 1', status: 'error', elapsed_ms: 1500},
  {id: 'c', timestamp: at('2026-12-14', '08:00:00'), mode: 'statement', sql: 'select 1', status: 'cancelled', elapsed_ms: 3},
];

describe('history helpers', () => {
  it('filters by SQL text and outcome, groups by local day and formats durations', () => {
    expect(filterHistory(entries, 'ORDERS').map((e) => e.id)).toEqual(['a', 'b']);
    expect(filterHistory(entries, 'orders', 'error').map((e) => e.id)).toEqual(['b']);
    expect(filterHistory(entries, '', 'cancelled').map((e) => e.id)).toEqual(['c']);
    expect(groupByDay(entries).map((g) => [g.day, g.entries.length])).toEqual([['2026-12-15', 2], ['2026-12-14', 1]]);
    expect(groupByDay([{id: 'x', timestamp: 'nonsense'}])[0].day).toBe('');
    expect([formatElapsed(12.4), formatElapsed(1500), formatElapsed(undefined)]).toEqual(['12 ms', '1.50 s', '']);
  });
});

describe('History panel', () => {
  const handlers = () => ({onReplace: jest.fn(), onInsert: jest.fn(), onRemove: jest.fn(), onClear: jest.fn()});

  it('shows the rows a statement affected, zero included, apart from rows returned (HIS-05)', () => {
    render(<Panel entries={[
      {id: 'u', timestamp: at('2026-12-15', '11:00:00'), mode: 'statement', sql: 'update t set a = 1', status: 'ok', elapsed_ms: 4, rows_affected: 7},
      {id: 'd', timestamp: at('2026-12-15', '11:01:00'), mode: 'statement', sql: 'delete from t where 1 = 0', status: 'ok', elapsed_ms: 2, rows_affected: 0},
      {id: 'c', timestamp: at('2026-12-15', '11:02:00'), mode: 'statement', sql: 'create table u (a int)', status: 'ok', elapsed_ms: 2},
    ]} {...handlers()} />);
    expect(screen.getByText(/4 ms · 7 rows affected/)).toBeInTheDocument();
    expect(screen.getByText(/2 ms · 0 rows affected/)).toBeInTheDocument();
    expect(screen.queryAllByText(/rows affected/)).toHaveLength(2);
  });

  it('lists entries by day with outcome, time taken and rows, and filters them', () => {
    render(<Panel entries={entries} {...handlers()} />);
    expect(screen.getByText('2026-12-15')).toBeInTheDocument();
    expect(screen.getByText('2026-12-14')).toBeInTheDocument();
    expect(screen.getByText(/12 ms · 40 rows/)).toBeInTheDocument();
    expect(screen.getByText(/1\.50 s/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Search history'), {target: {value: 'update'}});
    expect(screen.queryByText('select * from orders')).toBeNull();
    expect(screen.getByText('update orders set x = 1')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Search history'), {target: {value: 'zzz'}});
    expect(screen.getByText('No history matches.')).toBeInTheDocument();
  });

  it('loads, removes and clears (clearing only after confirmation)', () => {
    const h = handlers();
    render(<Panel entries={entries} {...h} />);
    fireEvent.click(screen.getAllByText('Replace Editor')[0]);
    fireEvent.click(screen.getAllByText('Insert')[1]);
    fireEvent.click(screen.getAllByText('Remove')[2]);
    expect(h.onReplace).toHaveBeenCalledWith('select * from orders');
    expect(h.onInsert).toHaveBeenCalledWith('update orders set x = 1');
    expect(h.onRemove).toHaveBeenCalledWith('c');
    expect(screen.getByText('Remove all history')).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/Confirm removing all history/));
    fireEvent.click(screen.getByText('Remove all history'));
    expect(h.onClear).toHaveBeenCalledTimes(1);
  });

  it('shows entries whose SQL was not kept, without a way to load them', () => {
    render(<Panel entries={[{id: 'x', timestamp: at('2026-12-15', '10:00:00'), mode: 'statement', sql: null,
      omitted: 'Sensitive source omitted', status: 'ok', elapsed_ms: 2}]} {...handlers()} />);
    expect(screen.getByText(/SQL not kept \(Sensitive source omitted\)/)).toBeInTheDocument();
    expect(screen.queryByText('Replace Editor')).toBeNull();
    expect(screen.queryByText('Insert')).toBeNull();
    expect(screen.getByText('Remove')).toBeInTheDocument();
  });

  it('says history is off and saves the settings the person chooses', () => {
    const onConfigure = jest.fn();
    render(<Panel entries={[]} policy={{capture_source: false, retention_days: 30, max_records: 500}}
      onConfigure={onConfigure} {...handlers()} />);
    expect(screen.getByText(/SQL history is off/)).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('Keep the SQL I run in history'));
    fireEvent.change(screen.getByLabelText('Keep for (days)'), {target: {value: '7'}});
    fireEvent.change(screen.getByLabelText('Most entries kept'), {target: {value: '250'}});
    fireEvent.click(screen.getByText('Save history settings'));
    expect(onConfigure).toHaveBeenCalledWith({capture_source: true, retention_days: 7, max_records: 250});
  });

  it('says so when there is no history', () => {
    render(<Panel entries={[]} {...handlers()} />);
    expect(screen.getByText(/Statements run against this database/)).toBeInTheDocument();
    expect(screen.queryByText('Remove all history')).toBeNull();
  });
});
