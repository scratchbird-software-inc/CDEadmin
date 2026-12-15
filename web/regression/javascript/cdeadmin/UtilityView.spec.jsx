/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, render} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {PgAdminProvider} from 'sources/PgAdminProvider';
import UtilityView from '../../../pgadmin/static/js/UtilityView';

function makeBrowser() {
  const handlers = {};
  return {
    handlers,
    Browser: {
      Events: {
        on: (name, fn) => { handlers[name] = fn; },
        off: jest.fn(),
        trigger: (name, ...args) => handlers[name]?.(...args),
      },
      tree: {getTreeNodeHierarchy: jest.fn(() => ({}))},
      stdW: {default: 500},
      stdH: {md: 400},
    },
  };
}

describe('UtilityView: inherited dialogs (Backup, Restore, Import/Export, Maintenance) (G1)', () => {
  it('listens for pgadmin:utility:show and opens the dialog as a tab', () => {
    const pgAdmin = makeBrowser();
    const docker = {openDialog: jest.fn(), close: jest.fn()};
    const Component = withTheme(() => (
      <PgAdminProvider value={pgAdmin}>
        <UtilityView dockerObj={docker} />
      </PgAdminProvider>
    ));
    render(<Component />);
    expect(typeof pgAdmin.handlers['pgadmin:utility:show']).toBe('function');
    act(() => {
      pgAdmin.Browser.Events.trigger('pgadmin:utility:show', {}, 'Backup (Table: customers)', {
        schema: {}, urlBase: '/backup/job', sql: '',
      });
    });
    expect(docker.openDialog).toHaveBeenCalledTimes(1);
    const [panel] = docker.openDialog.mock.calls[0];
    expect(panel.title).toBe('Backup (Table: customers)');
    expect(panel.id).toMatch(/^id-utility/);
  });
});
