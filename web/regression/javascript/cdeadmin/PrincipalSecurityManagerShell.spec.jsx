import {useState} from 'react';
import {act, render, waitFor} from '@testing-library/react';
import Theme from 'sources/Theme';
import PrincipalSecurityManager from '../../../pgadmin/static/js/cdeadmin_ui/security/PrincipalSecurityManager';

// The shell hands out a context object rebuilt on every instance update, and its updateInstance callback
// is stable. The manager must not re-register its actions each time that object changes (React error 185,
// "Maximum update depth exceeded", crashed the Data Navigator drawer when the manager opened).
const mockUpdate = jest.fn();
let mockSetTick = null;
jest.mock('../../../pgadmin/static/js/cdeadmin_ui/shell/ProjectShell', () => ({
  __esModule: true,
  useProjectShell: () => {
    const [tick, setTick] = require('react').useState(0);
    mockSetTick = setTick;
    return {tick, updateInstance: mockStable};
  },
}));
const mockStable = (...args) => { mockUpdate(...args); mockSetTick?.((n) => n + 1); };

function Wrapper() {
  const [open] = useState(true);
  return open ? <Theme><PrincipalSecurityManager instanceId="sec-1" sid={1} engine="mariadb" scope="server"
    fetchImpl={async () => ({ok: true, json: async () => ({engine: 'mariadb', capabilities: {}, users: [], roles: []})})} /></Theme> : null;
}

describe('PrincipalSecurityManager in the project shell', () => {
  it('registers its actions a bounded number of times when the shell object changes on each update', async () => {
    await act(async () => { render(<Wrapper />); });
    await waitFor(() => expect(mockUpdate).toHaveBeenCalled());
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 300)); });
    expect(mockUpdate.mock.calls.length).toBeLessThan(10);
  });
});
