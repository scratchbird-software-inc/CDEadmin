import {validateDDNAssetRef, validateDDNFiles, validateDDNSnapshot} from 'sources/cdeadmin_ui/integrations/ddn';

const files = {'model.sbnd': 'version sbnd_v1.00\nerd main\n    with\n        id main\n    Alpha\n'};
describe('what a source workspace and a stored asset may be', () => {
  it.each([null, {}, {'../bad.sbnd': ''}, {'bad.txt': ''}, {'a.sbnd': 42}])('rejects invalid source files %j', input =>
    expect(() => validateDDNFiles(input)).toThrow());
  it('keeps the text as it is, and refuses another format or kind', () => {
    const text = '\uFEFF' + files['model.sbnd'].replaceAll('\n', '\r\n');
    const snapshot = {format: 'ddn-source-workspace@1', entry: 'model.sbnd', view: 'main', files: {'model.sbnd': text}};
    expect(validateDDNSnapshot(snapshot).files['model.sbnd']).toBe(text);
    expect(() => validateDDNSnapshot({...snapshot, format: 'ddn-workspace@1'})).toThrow('Legacy');
    expect(() => validateDDNAssetRef({projectId: 'p', assetId: 'a', assetVersion: 0, assetType: 'table'})).toThrow();
  });
});
