import {fieldOptions} from '../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors';

const field = {field_id: 'references_columns', control: 'multiselect',
  option_values_from_reference: {field: 'references_table', reference_kind: 'table',
    path: ['extensions', 'firebird', 'native', 'columns'], pluck: 'name'}};
const resources = {table: [
  {display_name: 'CUSTOMERS', resource_id: 'r1', extensions: {firebird: {native: {columns: [{name: 'CUSTOMER_ID'}, {name: 'NAME'}]}}}},
  {display_name: 'ASSETS', resource_id: 'r2', extensions: {firebird: {native: {columns: [{name: 'ASSET_ID'}]}}}},
]};

describe('options read from the object chosen in another reference field', () => {
  it('offers the columns of the referenced table chosen in the same row', () => {
    expect(fieldOptions(field, {context: {resources}, draft: {references_table: 'CUSTOMERS'}}).map((o) => o.value))
      .toEqual(['CUSTOMER_ID', 'NAME']);
  });
  it('offers nothing until a table is chosen or when it is unknown', () => {
    expect(fieldOptions(field, {context: {resources}, draft: {}})).toEqual([]);
    expect(fieldOptions(field, {context: {resources}, draft: {references_table: 'MISSING'}})).toEqual([]);
  });
});
