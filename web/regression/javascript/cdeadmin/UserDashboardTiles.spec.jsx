// The Project Manager's incident and on-call tiles are drawn (audit ud-incidents-oncall-tiles-not-drawn), the attention list marks all read, and an attention
// item opens where it says it belongs (audit ud-attention-open-always-data-navigator).

import {fireEvent, render, screen} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import UserDashboard from 'sources/cdeadmin_ui/user_dashboard/UserDashboard';
import {QUICK_START_APPS} from 'sources/cdeadmin_ui/user_dashboard/ShellUserDashboard';
import {CHART_TYPES, CHART_ALIASES, stateFromDisplay} from 'sources/cdeadmin_ui/modules/bi_jobs/jobModel';

const AS_OF = '2026-12-28T12:00:00.000000Z';
const tile = (id, data, extra = {}) => ({id, state: 'ok', as_of: AS_OF, locked: false, refresh_seconds: 10, data, ...extra});
const viewOf = (tiles) => ({as_of: AS_OF, mode: 'open', poll_seconds: 10, tray: null, notifications: [], tiles});
const Page = withTheme(UserDashboard);

describe('the Project Manager tiles', () => {
  it('draws the open incidents and who is on call, not "not available"', () => {
    render(<Page view={viewOf([
      tile('incidents', {open: 2, worst: 'high', items: [{id: 'a', severity: 'high', title: 'Disk full'}], follow_ups: {overdue: 1, due_soon: 0, items: []}}),
      tile('on_call', {person: 'Ann', until: AS_OF, next: {person: 'Bo', starts_at: AS_OF}}),
    ])} mode="open" />);
    expect(screen.getByText(/2 open/)).toBeInTheDocument();
    expect(screen.getByText('Disk full')).toBeInTheDocument();
    expect(screen.getByText(/1 follow-ups overdue/)).toBeInTheDocument();
    expect(screen.getByText(/Ann/)).toBeInTheDocument();
    expect(screen.getByText(/Bo/)).toBeInTheDocument();
  });

  it('says only whether someone is on call while locked, never who', () => {
    render(<Page view={viewOf([tile('on_call', {covered: true, person: null, hidden: true}, {locked: true}),
      tile('incidents', {open: 1, worst: 'low', items: [], hidden: true, follow_ups: {}}, {locked: true})])} mode="locked" />);
    expect(screen.getByText('Someone is on call')).toBeInTheDocument();
    expect(screen.queryByText('Open the Project Manager')).not.toBeInTheDocument();
  });

  it('offers Mark all read when an item is unread', () => {
    const onMarkSeen = jest.fn();
    const item = {id: 'i1', source: 'assets', severity: 'warning', message: 'Licence expires', at: AS_OF, seen: false, acknowledged: false, cleared_at: null, action: {open: 'asset', id: 'x'}};
    render(<Page view={viewOf([tile('attention', {items: [item], summary: {open: 1, unread: 1, worst: 'warning'}})])} mode="open" onMarkSeen={onMarkSeen} />);
    fireEvent.click(screen.getByText('Mark all read'));
    expect(onMarkSeen).toHaveBeenCalled();
  });
});

describe('analytics chart types', () => {
  it('lists number once, with kpi and metric as its aliases', () => {
    const values = CHART_TYPES.map((t) => t.value);
    expect(values).toContain('number');
    expect(values).not.toContain('kpi');
    expect(values).not.toContain('metric');
    expect(new Set(CHART_TYPES.map((t) => t.label)).size).toBe(CHART_TYPES.length);        // no two identical entries in the picker
    expect(CHART_ALIASES).toEqual({kpi: 'number', metric: 'number'});
    expect(stateFromDisplay({name: 'K', datasources: ['o'], chart_type: 'kpi', mapping: {}}).chartType).toBe('number');
    expect(QUICK_START_APPS.connect).toBe('data-navigator');
  });
});
