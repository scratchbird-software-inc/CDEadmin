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

describe('initialDraft in create mode', () => {
  const {initialDraft} = require('../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors');
  const field = {field_id: 'authentication_mode', control: 'select', default: 'PASSWORD',
    options: [{value: 'UNCHANGED'}, {value: 'PASSWORD'}], record_derive: {cases: [], default: 'UNCHANGED'}};
  const form = {tabs: [{fields: [field]}]};
  it('uses the field default, not the value derived from an existing record', () => {
    expect(initialDraft(form, {mode: 'create'}).authentication_mode).toBe('PASSWORD');
  });
  it('still derives the value from the inspected record when altering', () => {
    expect(initialDraft(form, {mode: 'alter', record: {}}).authentication_mode).toBe('UNCHANGED');
  });
});

describe('submit_unchanged in alter mode', () => {
  const {toBackendDraft: build} = require('../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors');
  const form = {tabs: [{fields: [{field_id: 'header', control: 'code'},
    {field_id: 'sql_security', control: 'select', submit_unchanged: true}]}]};
  it('sends a field flagged submit_unchanged with the changed ones, and leaves other unchanged fields out', () => {
    const baseline = {header: 'H', sql_security: 'INHERIT'};
    expect(build(form, {header: 'H2', sql_security: 'INHERIT'}, {mode: 'alter', baseline}))
      .toEqual({header: 'H2', sql_security: 'INHERIT'});
    expect(build(form, {header: 'H', sql_security: 'INVOKER'}, {mode: 'alter', baseline}))
      .toEqual({sql_security: 'INVOKER'});
  });
});

describe('submit_unchanged_with_siblings in alter mode', () => {
  const {toBackendDraft: build} = require('../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors');
  const form = {tabs: [{fields: [{field_id: 'returns', control: 'text', submit_unchanged_with_siblings: true},
    {field_id: 'body', control: 'code', submit_unchanged_with_siblings: true},
    {field_id: 'description', control: 'text'}]}]};
  const baseline = {returns: 'INTEGER', body: 'BEGIN RETURN 7; END', description: 'old'};
  it('sends the whole definition when one part changed', () => {
    expect(build(form, {...baseline, body: 'BEGIN RETURN 8; END'}, {mode: 'alter', baseline}))
      .toEqual({returns: 'INTEGER', body: 'BEGIN RETURN 8; END'});
  });
  it('sends only the comment for a comment-only edit', () => {
    expect(build(form, {...baseline, description: 'new'}, {mode: 'alter', baseline})).toEqual({description: 'new'});
  });
});

describe('initialDraft number control', () => {
  const {initialDraft: init} = require('../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors');
  it('turns a numeric text value from a native record into a number', () => {
    const form = {tabs: [{fields: [{field_id: 'position', control: 'number', default: 0}]}]};
    expect(init(form, {mode: 'alter', record: {position: '3'}}).position).toBe(3);
    expect(init(form, {mode: 'alter', record: {}}).position).toBe(0);
    expect(init(form, {mode: 'alter', record: {position: ''}}).position).toBe(0);
  });
});

describe('reference_within', () => {
  const {fieldOptions} = require('../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors');
  const field = {field_id: 'value', control: 'reference', reference_kind: 'column', reference_within: {field: 'table'}};
  const context = {resources: {column: [
    {display_name: 'A', display_path: ['QA_T', 'A']}, {display_name: 'ID', display_path: ['ASSETS', 'ID']}]}};
  it('offers only the columns of the table chosen in the other field', () => {
    expect(fieldOptions(field, {context, draft: {table: 'QA_T'}}).map((o) => o.label)).toEqual(['A']);
    expect(fieldOptions(field, {context, draft: {}})).toEqual([]);
  });
});
