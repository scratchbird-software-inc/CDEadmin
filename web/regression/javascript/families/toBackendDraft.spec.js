/*
 * One backend list can be split by kind in a form (Firebird's table form shows primary, unique, foreign and check
 * keys as separate grids over one `constraints` list). The merge must accept kinds with spaces: PRIMARY KEY and
 * FOREIGN KEY were sent as literal field names and the provider refused the plan, so no Firebird table with a key
 * could be created from the form.
 */
import {toBackendDraft} from '../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors';

const grid = (field_id, discriminator) => ({field_id, control: 'grid', backend_field_id: `constraints[kind=${discriminator}]`});

describe('toBackendDraft merges kind-split lists', () => {
  const form = {tabs: [{fields: [grid('primary_key', 'PRIMARY KEY'), grid('unique_constraints', 'UNIQUE'),
    grid('foreign_keys', 'FOREIGN KEY'), grid('check_constraints', 'CHECK')]}]};
  it('keeps every kind, spaces included, in one constraints list', () => {
    const draft = {primary_key: [{columns: ['ID']}], unique_constraints: [{columns: ['CODE']}],
      foreign_keys: [{columns: ['OWNER'], references_table: 'T'}], check_constraints: [{expression: 'ID > 0'}]};
    const out = toBackendDraft(form, draft);
    expect(Object.keys(out)).toEqual(['constraints']);
    expect(out.constraints.map((row) => row.kind)).toEqual(['PRIMARY KEY', 'UNIQUE', 'FOREIGN KEY', 'CHECK']);
    expect(out.constraints[2]).toMatchObject({columns: ['OWNER'], references_table: 'T'});
  });
});
