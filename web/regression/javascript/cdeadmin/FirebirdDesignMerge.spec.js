import { refreshDesign } from 'sources/cdeadmin_ui/integrations/ddn/designMerge';
describe('Native SBN refresh with authored source retention', () => {
  it('sends source workspaces to shared server conversion and retains editor metadata', async () => {
    const snapshot = {
      format: 'ddn-source-workspace@1',
      entry: 'a.sbnd',
      view: 'v',
      files: {
        'a.sbnd': 'source'
      }
    };
    const post = jest.fn().mockResolvedValue({
      ...snapshot,
      files: {
        'a.sbnd': 'merged'
      }
    });
    const value = await refreshDesign(post, snapshot, {
      ...snapshot,
      editorState: 'retained'
    }, snapshot);
    expect(post).toHaveBeenCalledWith({
      action: 'ddn_design_merge',
      request: {
        baseline: snapshot,
        draft: snapshot,
        incoming: snapshot
      }
    });
    expect(value.files['a.sbnd']).toBe('merged');
    expect(value.editorState).toBe('retained');
  });
  it('propagates conversion failure without replacing the authored draft', async () => {
    const snapshot = {
      format: 'ddn-source-workspace@1',
      entry: 'a.sbnd',
      view: 'v',
      files: {
        'a.sbnd': 'source'
      }
    };
    await expect(refreshDesign(() => Promise.reject(new Error('Conflict')), snapshot, snapshot, snapshot)).rejects.toThrow('Conflict');
    expect(snapshot.files['a.sbnd']).toBe('source');
  });
});
