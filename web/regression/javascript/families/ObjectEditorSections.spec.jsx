/*
 * A form's sections must be visible by name even when the ribbon offers them as icons. A Firebird procedure's
 * Parameters and Procedure body were reachable only through unlabelled ribbon icons, so users reported that the
 * object could not be created. The editor lists every section as a tab in both hosts.
 */
import {fireEvent, render, screen, within} from '@testing-library/react';
import Theme from 'sources/Theme';
import {ObjectEditor} from '../../../pgadmin/static/js/cdeadmin_ui/objects';
import {loadEngineBundle} from './familyFixtures';

jest.mock('../../../pgadmin/static/js/cdeadmin_ui/shell/ProjectShell', () => ({
  ...jest.requireActual('../../../pgadmin/static/js/cdeadmin_ui/shell/ProjectShell'),
  useProjectInstanceScope: jest.fn(),
}));
const {useProjectInstanceScope} = require('../../../pgadmin/static/js/cdeadmin_ui/shell/ProjectShell');

const mount = (form) => render(<Theme><ObjectEditor form={form} mode="create" resourceKind="procedure"
  plan={jest.fn()} apply={jest.fn()} onClose={() => {}} autoPlan={false} /></Theme>);

describe('section tabs by host', () => {
  const form = loadEngineBundle('firebird').forms.routine;
  it('a form outside a module tab lists its sections by name', () => {
    useProjectInstanceScope.mockReturnValue(null);
    mount(form);
    const tablist = screen.getByRole('tablist', {name: `${form.family_title} tabs`});
    const names = within(tablist).getAllByRole('tab').map((tab) => tab.textContent);
    expect(names).toEqual(expect.arrayContaining(['General', 'Parameters', 'Definition']));
    fireEvent.click(within(tablist).getByRole('tab', {name: 'Parameters'}));
    expect(screen.getByRole('tabpanel', {name: 'Parameters'})).toBeInTheDocument();
  });
  it('in a module tab the sections are on the icon bar and the work area names the current one', () => {
    useProjectInstanceScope.mockReturnValue({setSubsections: jest.fn()});
    mount(form);
    expect(screen.queryByRole('tablist', {name: `${form.family_title} tabs`})).toBeNull();
    expect(screen.getByRole('heading', {name: 'General'})).toBeInTheDocument();
  });
});
