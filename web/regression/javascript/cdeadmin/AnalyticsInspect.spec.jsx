import {render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {CompareDialog, UsageDialog} from 'sources/cdeadmin_ui/modules/bi_jobs/InspectDialogs';

describe('where used and revision compare', () => {
  it('lists what uses a part, and says when nothing does', () => {
    const Usage = withTheme(UsageDialog);
    const {unmount} = render(<Usage open usage={{kind: 'display', name: 'By region', used_by: [{kind: 'dashboard', name: 'Ops', how: '1 card(s)'}]}} onClose={jest.fn()} />);
    const table = screen.getByRole('table', {name: 'Used by'});
    expect(within(table).getByText('Ops')).toBeInTheDocument();
    expect(within(table).getByText('1 card(s)')).toBeInTheDocument();
    unmount();
    render(<Usage open usage={{kind: 'datasource', name: 'notes', used_by: []}} onClose={jest.fn()} />);
    expect(screen.getByText(/Nothing uses this datasource/)).toBeInTheDocument();
  });

  it('shows added, removed and changed parts by name, and an identical pair as identical', () => {
    const Compare = withTheme(CompareDialog);
    const diff = {old: {revision: 1}, new: {revision: 2}, job: ['name'], parameters_changed: false, identical: false,
      datasources: {added: ['c'], removed: ['b'], changed: [{name: 'a', keys: ['limit']}]}, displays: {added: [], removed: [], changed: []},
      dashboards: {added: [], removed: [], changed: []}};
    const {unmount} = render(<Compare open diff={diff} onClose={jest.fn()} />);
    const group = screen.getByRole('group', {name: 'Datasources'});
    expect(within(group).getByText('+ c (added)')).toBeInTheDocument();
    expect(within(group).getByText('− b (removed)')).toBeInTheDocument();
    expect(within(group).getByText('~ a (changed: limit)')).toBeInTheDocument();
    expect(screen.queryByRole('group', {name: 'Displays'})).not.toBeInTheDocument();
    expect(screen.getByText('The job changed: name')).toBeInTheDocument();
    unmount();
    render(<Compare open diff={{...diff, job: [], identical: true, datasources: {added: [], removed: [], changed: []}}} onClose={jest.fn()} />);
    expect(screen.getByText('The two revisions have the same content.')).toBeInTheDocument();
  });
});
