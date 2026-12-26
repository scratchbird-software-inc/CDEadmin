/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The shell reads the shared key table when it mounts (G-2); serve the real file, no network.
jest.mock('../../../pgadmin/static/js/api_instance', () => require('./keybindingsApiMock'));

import {act, render} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {ProjectShellProvider, useProjectShell} from 'sources/cdeadmin_ui/shell';

let shellRef = null;
function Grab() {
  shellRef = useProjectShell();
  return null;
}

describe('ProjectShell openInlineTab on an open tab', () => {
  it('keeps what the tab has when the new spec leaves a key undefined', async () => {
    const Themed = withTheme(() => (
      <ProjectShellProvider username="dba@scratchrobin.org"
        applicationFactory={() => ({})} fetchImpl={() => Promise.resolve({ok: true, json: () => Promise.resolve({})})}>
        <Grab />
      </ProjectShellProvider>
    ));
    render(<Themed />);
    const drawer = () => null;
    await act(async () => {
      shellRef.openInlineTab({instanceId: 'search-1', appId: 'data-navigator', title: 'Search', supportsLeftDrawer: true, renderLeftDrawer: drawer});
    });
    await act(async () => {
      shellRef.openInlineTab({instanceId: 'search-1', appId: 'data-navigator', title: 'Search again', renderLeftDrawer: undefined});
    });
    const inst = shellRef.instances.find((i) => i.instanceId === 'search-1');
    expect(inst.title).toBe('Search again');
    expect(inst.renderLeftDrawer).toBe(drawer);
  });
});
