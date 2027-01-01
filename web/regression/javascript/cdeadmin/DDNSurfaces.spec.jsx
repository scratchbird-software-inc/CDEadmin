import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { DDNDesignerSurface, DDNViewerSurface } from 'sources/cdeadmin_ui/integrations/ddn';
import { fakeDiagramHost } from './fakeDiagramHost';
import { withTheme } from '../fake_theme';
const files = {
  'model.sbnd': 'version sbnd_v1.00\nview "main" as "sbn@1"\n'
};
describe('standalone SBN surfaces', () => {
  let host;
  beforeAll(() => {
    global.ResizeObserver = global.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} };
  });
  beforeEach(() => {
    host = fakeDiagramHost();
  });
  it('captures presentation SVG through SBN and keeps it display-only', async () => {
    const Component = withTheme(DDNViewerSurface),
      onReady = jest.fn(),
      onSelectionChange = jest.fn();
    const {
      container
    } = render(<Component client={host} files={files} presentation onReady={onReady} onSelectionChange={onSelectionChange} />);
    await waitFor(() => expect(onReady).toHaveBeenCalled());
    expect(screen.getByRole('img', {
      name: 'SBN diagram'
    }).src).toContain('data:image/svg+xml');
    expect(onSelectionChange).toHaveBeenCalledWith({
      entry: 'model.sbnd',
      view: expect.any(String)
    });
    expect(container.querySelector('iframe')).toBeNull();
    expect(screen.queryByRole('button', {
      name: 'Save'
    })).toBeNull();
  });
  it('retains view selection across provider refreshes without an editor', async () => {
    const Component = withTheme(DDNViewerSurface),
      onSelectionChange = jest.fn();
    const pages = {
      'model.sbnd': files['model.sbnd'] + 'view "second" as "sbn@1"\n'
    };
    const {
      rerender
    } = render(<Component client={host} files={pages} presentation viewSelection onSelectionChange={onSelectionChange} />);
    const selector = await screen.findByRole('combobox', {
      name: 'Dashboard view'
    });
    await waitFor(() => expect(onSelectionChange).toHaveBeenCalled());
    fireEvent.mouseDown(selector);
    fireEvent.click(await screen.findByRole('option', {
      name: 'model.sbnd / second'
    }));
    await waitFor(() => expect(onSelectionChange).toHaveBeenCalledWith({
      entry: 'model.sbnd',
      view: 'second'
    }));
    rerender(<Component client={host} files={{
      'model.sbnd': pages['model.sbnd'] + '// refreshed\n'
    }} presentation viewSelection onSelectionChange={onSelectionChange} />);
    await waitFor(() => expect(onSelectionChange.mock.calls.at(-1)[0]).toEqual({
      entry: 'model.sbnd',
      view: 'second'
    }));
  });
  it('exports the actual interactive viewer capture', async () => {
    const Component = withTheme(DDNViewerSurface),
      onExport = jest.fn();
    render(<Component client={host} files={files} onExport={onExport} />);
    const button = screen.getByRole('button', {
      name: 'Export SVG'
    });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    await waitFor(() => expect(onExport).toHaveBeenCalled());
    expect(onExport.mock.calls[0][0]).toContain('<title>main</title>');
  });
  it('uses the viewer for read-only editor assets', async () => {
    const Component = withTheme(DDNDesignerSurface);
    render(<Component client={host} files={files} readOnly />);
    await waitFor(() => expect(screen.getByRole('button', {
      name: 'Export SVG'
    })).toBeEnabled());
    expect(screen.queryByRole('button', {
      name: 'Save'
    })).toBeNull();
  });
  it('flushes structured drafts and persists coherent SBN source artifacts', async () => {
    const Component = withTheme(DDNDesignerSurface),
      onReady = jest.fn();
    const assetRef = {
      projectId: 'p',
      assetId: 'a',
      assetVersion: 2,
      assetType: 'ddn-workspace'
    };
    const saveAsset = jest.fn(async () => ({
      assetRef: {
        ...assetRef,
        assetVersion: 3
      }
    }));
    const {
      container
    } = render(<Component client={host} files={files} assetRef={assetRef} onReady={onReady} saveAsset={saveAsset} />);
    await waitFor(() => expect(onReady).toHaveBeenCalled());
    expect(container.querySelector('iframe')).toBeNull();
    fireEvent.click(screen.getByRole('button', {
      name: 'Save',
      exact: true
    }));
    await waitFor(() => expect(saveAsset).toHaveBeenCalled());
    expect(saveAsset.mock.calls[0][0].snapshot.files).toEqual(files);
    expect(saveAsset.mock.calls[0][1].expectedAssetVersion).toBe(2);
  });
  it('says so when the host cannot draw, and never makes a picture of its own', async () => {
    const Component = withTheme(DDNViewerSurface),
      onError = jest.fn();
    host.compileDdnScene.mockRejectedValue(new Error('no such view'));
    const {container} = render(<Component client={host} files={files} onError={onError} />);
    await waitFor(() => expect(onError).toHaveBeenCalled());
    expect(screen.getByText(/The server could not draw this diagram\. no such view/)).toBeInTheDocument();
    expect(container.querySelector('[data-cdeadmin-host-drawing]')).toBeNull();
  });
});
