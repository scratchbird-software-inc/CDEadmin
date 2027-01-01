import { act, configure, getConfig, fireEvent, render, screen, waitFor } from '@testing-library/react';
import FirebirdDashboardEditor from 'sources/Dialogs/FirebirdDashboardEditor';
import getApiInstance from 'sources/api_instance';
import pgAdmin from 'sources/pgadmin';
import { withTheme } from '../fake_theme';
const previousAsyncTimeout = getConfig().asyncUtilTimeout;
beforeAll(() => configure({
  asyncUtilTimeout: Math.max(previousAsyncTimeout, 5000)
}));
afterAll(() => configure({
  asyncUtilTimeout: previousAsyncTimeout
}));
jest.mock('sources/api_instance');
const mockDraft = {format: 'ddn-source-workspace@1', entry: 'dashboard.sbnd', view: 'dashboard', files: {'dashboard.sbnd': 'observations Unavailable'}};
const definition = '/cdeadmin/api/monitoring/firebird/definition';
const session = persistence => ({state: () => ({persistence})});
let mockProps;
jest.mock('sources/cdeadmin_ui/integrations/ddn', () => ({
  DDNDesignerSurface: props => {
    mockProps = props;
    return <button onClick={() => props.saveAsset({
      schema: 'draft'
    })}>Save test draft</button>;
  }
}));
describe('separate Firebird dashboard draft editor', () => {
  const Component = withTheme(FirebirdDashboardEditor);
  let api, close, closing, remove;
  beforeEach(() => {
    close = jest.fn();
    remove = jest.fn();
    pgAdmin.Browser = {
      docker: {
        default_workspace: {
          close,
          eventBus: {
            registerListener: (_event, callback) => {
              closing = callback;
              return remove;
            }
          }
        }
      },
      notifier: {
        confirm: jest.fn(),
        alert: jest.fn()
      }
    };
    api = {
      get: jest.fn(async url => ({data: {data: url.includes('draft=1') ? {dashboard: mockDraft} : {assetRef: {assetVersion: 0}, snapshot: null}}})),
      put: jest.fn(async () => ({
        data: {
          data: {
            assetRef: {
              assetVersion: 1
            },
            state: 'draft'
          }
        }
      }))
    };
    getApiInstance.mockReturnValue(api);
  });
  it('loads scoped definitions, seeds no live telemetry, saves only through definition route', async () => {
    const {
      unmount
    } = render(<Component serverId={7} targetId="db" panelId="editor" />);
    await screen.findByRole('button', {
      name: 'Save test draft'
    });
    expect(api.get).toHaveBeenCalledWith(`${definition}?sid=7&target_id=db`);
    expect(api.get).toHaveBeenCalledWith('/cdeadmin/api/monitoring/firebird/dashboard?sid=7&target_id=db&draft=1');
    expect(mockProps.snapshot).toEqual(mockDraft);
    expect(screen.getByText('SR-F-001353')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {
      name: 'Save test draft'
    }));
    await waitFor(() => expect(api.put).toHaveBeenCalledWith(`${definition}?sid=7&target_id=db`, {
      schema: 'draft'
    }));
    unmount();
    expect(remove).toHaveBeenCalled();
  });
  it('imports the dashboard into Analytics as a job of static metric panels, and shows what the server says', async () => {
    api.post = jest.fn(async () => ({data: {data: {name: 'firebird dashboard', report: ['1 measure(s) of database had no value and were left out']}}}));
    const opened = jest.fn();
    window.addEventListener('scratchrobin:open-app-surface', opened);
    try {
      render(<Component serverId={7} targetId="db" panelId="editor" />);
      await screen.findByRole('button', {name: 'Save test draft'});
      expect(screen.queryByRole('button', {name: 'Open in BI Designer'})).not.toBeInTheDocument();           // the earlier designer is no longer the hand-off
      fireEvent.click(screen.getByRole('button', {name: 'Import into Analytics'}));
      await waitFor(() => expect(api.post).toHaveBeenCalledWith('/cdeadmin/api/bi/jobs/import/monitoring', {
        ddn_text: expect.stringContaining('observations'), title: 'firebird dashboard'}));
      expect(await screen.findByText(/Imported as the job "firebird dashboard" \(WIP\)\. 1 measure\(s\) of database had no value/)).toBeInTheDocument();
      expect(opened.mock.calls[0][0].detail.appId).toBe('analytics');
    } finally {
      window.removeEventListener('scratchrobin:open-app-surface', opened);
    }
  });
  it.each([['postgresql', 'SR-F-001380'], ['mysql', 'SR-F-001396'], ['mariadb', 'SR-F-001405']])('opens a %s draft under its own address and form', async (engine, form) => {
    const {unmount} = render(<Component engine={engine} serverId={7} targetId="db:42" panelId="editor" />);
    await screen.findByRole('button', {name: 'Save test draft'});
    expect(api.get.mock.calls.map(([url]) => url)).toEqual([
      `/cdeadmin/api/monitoring/${engine}/definition?sid=7&target_id=db%3A42`,
      `/cdeadmin/api/monitoring/${engine}/dashboard?sid=7&target_id=db%3A42&draft=1`]);
    expect(screen.getByText(form)).toBeInTheDocument();
    unmount();
  });
  it('opens a saved draft as it was saved, and says why it cannot be published', async () => {
    const saved = {...mockDraft, view: 'mine'};
    api.get.mockResolvedValue({data: {data: {assetRef: {assetVersion: 2}, snapshot: saved}}});
    api.put.mockResolvedValue({data: {data: {assetRef: {assetVersion: 3}, state: 'draft', problem: 'Panel x has no view.'}}});
    const {unmount} = render(<Component serverId={7} panelId="editor" />);
    fireEvent.click(await screen.findByRole('button', {name: 'Save test draft'}));
    await screen.findByText(/cannot be published yet: Panel x has no view\./);
    expect(mockProps.snapshot).toEqual(saved);
    expect(api.get).toHaveBeenCalledTimes(1);
    unmount();
  });
  it('guards dirty and unapplied drafts while allowing clean close', async () => {
    const {
      unmount
    } = render(<Component panelId="editor" />);
    await screen.findByRole('button', {
      name: 'Save test draft'
    });
    act(() => mockProps.onReady(session('dirty')));
    closing('another');
    expect(close).not.toHaveBeenCalled();
    await closing('editor');
    expect(pgAdmin.Browser.notifier.confirm).toHaveBeenCalled();
    expect(close).not.toHaveBeenCalled();
    act(() => mockProps.onReady(session('clean')));
    await closing('editor');
    expect(close).toHaveBeenCalledWith('editor', true);
    unmount();
  });
  it.each(['save-failed', 'external-conflict', 'saved-newer-edits'])('asks before closing after %s', async state => {
    const {unmount} = render(<Component panelId="editor" />);
    await screen.findByRole('button', {name: 'Save test draft'});
    act(() => mockProps.onReady(session(state)));
    await closing('editor');
    expect(pgAdmin.Browser.notifier.confirm).toHaveBeenCalled();
    expect(close).not.toHaveBeenCalled();
    unmount();
  });
  it('does not offer discard while a save is in flight', async () => {
    const {
      unmount
    } = render(<Component panelId="editor" />);
    await screen.findByRole('button', {
      name: 'Save test draft'
    });
    let complete;
    api.put.mockImplementation(() => new Promise(resolve => {
      complete = resolve;
    }));
    const pending = mockProps.saveAsset({});
    await closing('editor');
    expect(pgAdmin.Browser.notifier.alert).toHaveBeenCalled();
    expect(pgAdmin.Browser.notifier.confirm).not.toHaveBeenCalled();
    expect(close).not.toHaveBeenCalled();
    complete({
      data: {
        data: {
          assetRef: {
            assetVersion: 1
          }
        }
      }
    });
    await act(async () => {
      await pending;
    });
    unmount();
  });
  it('publishes the exact saved revision only after the draft is clean', async () => {
    const {
      unmount
    } = render(<Component panelId="editor" />);
    await screen.findByRole('button', {
      name: 'Save test draft'
    });
    act(() => mockProps.onReady(session('dirty')));
    await act(async () => {
      await mockProps.saveAsset({});
    });
    fireEvent.click(screen.getByRole('button', {
      name: 'Publish saved revision'
    }));
    await screen.findByText('Save the current draft before publishing.');
    api.post = jest.fn(async () => ({
      data: {
        data: {
          version: 1
        }
      }
    }));
    act(() => mockProps.onReady(session('clean')));
    fireEvent.click(screen.getByRole('button', {
      name: 'Publish saved revision'
    }));
    await screen.findByText('Published revision 1');
    expect(api.post).toHaveBeenCalledWith(definition, {
      source_version: 1,
      expected_version: 0
    });
    unmount();
  });
  it('preserves conflict codes for SBN session conflict handling', async () => {
    const {
      unmount
    } = render(<Component panelId="editor" />);
    await screen.findByRole('button', {
      name: 'Save test draft'
    });
    api.put.mockRejectedValue({
      response: {
        data: {
          code: 'asset_conflict',
          errormsg: 'Changed'
        }
      }
    });
    await expect(mockProps.saveAsset({})).rejects.toMatchObject({
      code: 'asset_conflict',
      message: 'Changed'
    });
    unmount();
  });
});
