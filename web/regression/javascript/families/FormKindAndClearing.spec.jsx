/* Fields that name their resource kinds, and fields cleared when another field hides them
 * (2026-12-24: the two form properties added to settle recorded gaps of the PostgreSQL forms). */
import {kindForm, clearHiddenFields, narrowToKind, fieldVisible} from '../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors';
import {loadEngineBundle} from './familyFixtures';

const fieldIds = (form) => form.tabs.flatMap((tab) => tab.fields.map((f) => f.field_id));

describe('fields by resource kind', () => {
  const bundle = loadEngineBundle('postgresql');

  it('shows a table no foreign-table fields, and a foreign table no table-only fields', () => {
    const table = fieldIds(kindForm(bundle, 'table').form);
    const foreign = fieldIds(kindForm(bundle, 'foreign-table').form);
    expect(table).toEqual(expect.arrayContaining(['is_sys_table', 'relpersistence']));
    expect(table).not.toEqual(expect.arrayContaining(['ftsrvname']));
    expect(table).not.toEqual(expect.arrayContaining(['ftoptions']));
    expect(foreign).toEqual(expect.arrayContaining(['ftsrvname', 'ftoptions']));
    expect(foreign).not.toEqual(expect.arrayContaining(['is_sys_table']));
    expect(foreign).not.toEqual(expect.arrayContaining(['relpersistence']));
  });

  it('keeps table fields for a partition and leaves a form without kind-bound fields untouched', () => {
    expect(fieldIds(kindForm(bundle, 'partition').form)).toContain('relpersistence');
    const form = kindForm(bundle, 'index').form;
    expect(narrowToKind(form, 'index')).toBe(form);
  });
});

describe('fields cleared when hidden', () => {
  const form = {tabs: [{fields: [
    {field_id: 'provider'},
    {field_id: 'locale', visible_when: {field: 'provider', equals: 'icu'}, clear_when_hidden: true},
    {field_id: 'rules', visible_when: {field: 'provider', equals: 'icu'}},
  ]}]};

  it('resets only the flagged field, and only when the change hides it', () => {
    const before = {provider: 'icu', locale: 'en', rules: 'r'};
    const after = clearHiddenFields(form, before, {...before, provider: 'libc'});
    expect(after.locale).toBe('');
    expect(after.rules).toBe('r');
  });

  it('keeps a value when the field stays visible or was already hidden', () => {
    const shown = {provider: 'icu', locale: 'en'};
    expect(clearHiddenFields(form, shown, {...shown, rules: 'x'}).locale).toBe('en');
    const hidden = {provider: 'libc', locale: 'kept'};
    expect(clearHiddenFields(form, hidden, {...hidden, provider: 'builtin'}).locale).toBe('kept');
  });

  it('restores nothing by itself: the value is empty when the field shows again', () => {
    const cleared = clearHiddenFields(form, {provider: 'icu', locale: 'en'}, {provider: 'libc', locale: 'en'});
    expect(fieldVisible(form.tabs[0].fields[1], {...cleared, provider: 'icu'})).toBe(true);
    expect({...cleared, provider: 'icu'}.locale).toBe('');
  });

  it('declares the clearing on the PostgreSQL database and index forms', () => {
    const bundle = loadEngineBundle('postgresql');
    const flagged = (kind) => kindForm(bundle, kind).form.tabs.flatMap((t) => t.fields).filter((f) => f.clear_when_hidden).map((f) => f.field_id);
    expect(flagged('database')).toEqual(expect.arrayContaining(['datcollate', 'daticulocale', 'datbuiltinlocale']));
    expect(flagged('index')).toEqual(expect.arrayContaining(['fillfactor', 'buffering']));
  });
});
