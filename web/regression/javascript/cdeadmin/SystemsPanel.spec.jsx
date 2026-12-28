/* Version currency (PM-SYS-01): the host decides each state; this screen shows them, worst first, with where the date came from and says when nothing is tracked. */
import {render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import SystemsPanel from 'sources/cdeadmin_ui/modules/project_manager/SystemsPanel';

const Panel = withTheme(SystemsPanel);
const row = (o) => ({id: 'a', name: 'Billing', engine: 'PostgreSQL', version: '14.9', state: 'unsupported', support_ends: '2026-11-12', source: 'policy', days: -46, note: '', ...o});

describe('SystemsPanel', () => {
  it('lists each database with its state, date, days and where the date came from, and the counts', async () => {
    const client = {versionCurrency: jest.fn().mockResolvedValue({counts: {unsupported: 1, ending_soon: 0, supported: 0, unknown: 0, not_tracked: 1},
      items: [row({}), row({id: 'b', name: 'Legacy', engine: 'MySQL', version: '5.7', state: 'not_tracked', support_ends: null, source: 'none', days: null, note: 'No support end date is held'})]})};
    render(<Panel client={client} />);
    const table = await screen.findByRole('table', {name: 'Database versions'});
    const billing = (await within(table).findByText('Billing')).closest('tr');
    expect(billing).toHaveTextContent('Unsupported');
    expect(billing).toHaveTextContent('2026-11-12');
    expect(billing).toHaveTextContent('-46');
    expect(billing).toHaveTextContent('project policy');
    const legacy = within(table).getByText('Legacy').closest('tr');
    expect(legacy).toHaveTextContent('Not tracked');
    expect(legacy).toHaveAttribute('title', 'No support end date is held');
    expect(screen.getByText(/1 unsupported, 0 ending soon, 0 supported, 0 unknown, 1 not tracked/)).toBeInTheDocument();
  });

  it('says so when there are no database assets, and shows a refusal as written', async () => {
    const client = {versionCurrency: jest.fn().mockRejectedValue({response: {data: {errormsg: 'The store is not available.'}}})};
    render(<Panel client={client} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('The store is not available.');
    expect(screen.getByText('No database assets yet.')).toBeInTheDocument();
  });
});
