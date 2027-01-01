// Files saved before the notation was renamed open in today's form. The Python
// side (tools/tests/test_sbn_format.py) is tested against the same cases.
import cases from './fixtures/notation_rename.json';
import {upgradeFiles, upgradeSnapshot, upgradeSource} from '../../../pgadmin/static/js/cdeadmin_ui/integrations/ddn/format';
import {validateDDNSnapshot} from '../../../pgadmin/static/js/cdeadmin_ui/integrations/ddn/contracts';

describe('notation files written before the rename', () => {
  test.each(cases.map(item => [item.name, item]))('%s', (_, item) => {
    expect(upgradeSnapshot(item.old)).toEqual(item.new);
    expect(upgradeSnapshot(item.new)).toEqual(item.new);
  });
  test('a saved chart is accepted and a name clash is refused', () => {
    expect(validateDDNSnapshot(cases[0].old).files).toEqual(cases[0].new.files);
    expect(() => upgradeFiles({'a.ddn': '', 'a.sbnd': ''})).toThrow('same name');
    expect(upgradeSource(undefined)).toBeUndefined();
  });
});
